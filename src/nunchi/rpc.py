"""JSON-RPC 2.0 with one UTF-8 JSON value per line."""

import asyncio
import json
import logging
import os
import select
import traceback
from collections.abc import Callable, Mapping
from contextlib import suppress
from dataclasses import dataclass
from io import FileIO
from queue import SimpleQueue
from threading import Thread
from typing import Any, TypeGuard

from pydantic import BaseModel

from nunchi.configuration import Settings
from nunchi.operations import (
    Context,
    InputError,
    Operation,
    OperationError,
    ParameterError,
    RpcError,
)

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INTERNAL_ERROR = -32603

CANCEL_METHOD = "$/cancelRequest"
MEMBERS = {"jsonrpc", "id", "method", "params"}

type Id = str | int

CHUNK = 65536

log = logging.getLogger("nunchi")


class TransportError(Exception):
    """Standard input or output failed before the conversation was complete."""


@dataclass(frozen=True)
class _Call:
    """A request whose operation is running."""

    id: Id
    operation: Operation[Any, Any]
    work: asyncio.Task[BaseModel]


@dataclass(frozen=True)
class _Refusal:
    """A request that starts nothing. A null ID ties the error to no request."""

    id: Id | None
    error: RpcError


class Session:
    """Admits request lines, runs their operations concurrently and replies once to each."""

    def __init__(
        self,
        operations: Mapping[str, Operation[Any, Any]],
        settings: Settings,
        send: Callable[[bytes], None],
    ) -> None:
        self._operations = operations
        self._settings = settings
        self._send = send
        self._active: dict[Id, _Call | _Refusal] = {}
        self._replies: set[asyncio.Task[None]] = set()
        self._open = True

    def receive(self, line: bytes) -> None:
        """Admit one line. Admission never waits, so a later line can cancel this one."""
        if not self._open:
            return
        try:
            message = _decode(line)
        except ValueError, RecursionError:
            self._reject(PARSE_ERROR, "Send one JSON value per line, encoded as UTF-8.")
            return
        if message == []:
            self._reject(INVALID_REQUEST, "Send at least one request in a batch.")
            return
        batch = isinstance(message, list)
        entries = message if isinstance(message, list) else [message]
        calls = [call for entry in entries if (call := self._admit(entry)) is not None]
        if calls:
            reply = asyncio.create_task(self._reply(calls, batch))
            self._replies.add(reply)
            reply.add_done_callback(self._replies.discard)

    def close(self) -> None:
        """Admit nothing more."""
        self._open = False

    async def drain(self) -> None:
        """Wait until every accepted call has its reply."""
        while self._replies:
            await asyncio.wait(self._replies)

    async def abort(self) -> None:
        """Admit nothing more and cancel what is outstanding.

        A change already being committed still finishes.
        """
        self.close()
        for request_id in self._active:
            self._cancel(request_id)
        await self.drain()

    def _reject(self, code: int, message: str) -> None:
        self._send(_encode(_failure(None, RpcError(code, message))))

    def _admit(self, entry: object) -> _Call | _Refusal | None:
        """Start one entry of a line, or return None for a notification."""
        supplied = entry.get("id") if isinstance(entry, dict) else None
        request_id = supplied if _is_id(supplied) else None
        if request_id is not None and request_id in self._active:
            message = "This ID belongs to a request still in progress. Use another."
            return _Refusal(None, RpcError(INVALID_REQUEST, message))
        try:
            request = _check_request(entry)
            if request_id is None:
                self._notify(request)
                return None
            call: _Call | _Refusal = self._start(request_id, request)
        except RpcError as error:
            call = _Refusal(request_id, error)
        if request_id is not None:
            self._active[request_id] = call
        return call

    def _start(self, request_id: Id, request: dict[str, Any]) -> _Call:
        operation = self._operations.get(request["method"])
        if operation is None:
            available = ", ".join(self._operations)
            raise RpcError(METHOD_NOT_FOUND, f"Unknown method. This version has {available}.")
        params = operation.parse(request)
        # Later changes to the settings leave this call on the configuration it starts with.
        context = Context(self._settings.current, self._settings)
        work = asyncio.create_task(operation.handler(context, params))
        return _Call(request_id, operation, work)

    def _notify(self, notification: dict[str, Any]) -> None:
        """Act on a cancellation. Ignore every other notification."""
        params = notification.get("params")
        if notification["method"] != CANCEL_METHOD or not isinstance(params, dict):
            return
        if params.keys() == {"id"} and _is_id(params["id"]):
            self._cancel(params["id"])

    def _cancel(self, request_id: Id) -> None:
        call = self._active.get(request_id)
        if isinstance(call, _Call):
            call.work.cancel()

    async def _reply(self, calls: list[_Call | _Refusal], batch: bool) -> None:
        replies = [await self._outcome(call) for call in calls]
        # An ID stays taken until its reply goes out, including inside an unfinished batch.
        for call in calls:
            if call.id is not None:
                del self._active[call.id]
        self._send(_encode(replies if batch else replies[0]))

    async def _outcome(self, call: _Call | _Refusal) -> dict[str, Any]:
        if isinstance(call, _Refusal):
            return _failure(call.id, call.error)
        await asyncio.wait({call.work})
        try:
            result = call.work.result().model_dump(mode="json")
        except asyncio.CancelledError:
            return _failure(call.id, call.operation.failed("cancelled", "Request cancelled."))
        except OperationError as error:
            return _failure(call.id, call.operation.failed(error.name, error.message))
        except ParameterError as error:
            return _failure(call.id, call.operation.invalid(error.problem))
        except InputError as error:
            return _failure(call.id, call.operation.refused(error.problem))
        except Exception as error:
            # An exception's text can quote its input, so log only its type and origin.
            origin = traceback.extract_tb(error.__traceback__)[-1]
            where = f"{origin.filename}:{origin.lineno}"
            log.error(
                "Internal error in %s: %s at %s", call.operation.name, type(error).__name__, where
            )
            return _failure(call.id, RpcError(INTERNAL_ERROR, "Internal error."))
        return {"jsonrpc": "2.0", "id": call.id, "result": result}


async def serve(
    operations: Mapping[str, Operation[Any, Any]], settings: Settings, source: int, sink: int
) -> None:
    """Answer requests from one file descriptor on another until the input ends.

    Raises TransportError if either descriptor fails. Accepted calls still get their replies
    after a failed read. A caller that stops reading replies has gone, so they are cancelled.
    """
    loop = asyncio.get_running_loop()
    ended: asyncio.Future[OSError | None] = loop.create_future()
    written: asyncio.Future[OSError | None] = loop.create_future()
    output: SimpleQueue[bytes | None] = SimpleQueue()
    session = Session(operations, settings, output.put)

    def settle(future: asyncio.Future[OSError | None], failure: OSError | None) -> None:
        if not future.done():  # An interrupt cancels it.
            future.set_result(failure)

    def run(future: asyncio.Future[OSError | None], work: Callable[[], None]) -> None:
        failure = None
        # The loop refuses calls once it has closed, when nobody is waiting for them.
        with suppress(RuntimeError):
            try:
                work()
            except OSError as error:
                failure = error
            loop.call_soon_threadsafe(settle, future, failure)

    def read() -> None:
        _read_lines(source, lambda line: loop.call_soon_threadsafe(session.receive, line))

    # Blocking threads work for pipes, files and terminals on every platform. As daemons
    # they cannot hold up the exit if the caller neither writes, reads nor closes.
    Thread(target=run, args=(ended, read), daemon=True).start()
    Thread(target=run, args=(written, lambda: _write_lines(sink, output)), daemon=True).start()

    async def finish() -> None:
        await ended
        await session.drain()
        output.put(None)

    finishing = asyncio.create_task(finish())
    try:
        failure = await written
    finally:
        # After an interrupt too, when lines already read are still on their way.
        session.close()
    if failure:
        finishing.cancel()
        await session.abort()
        raise TransportError(
            f"Standard output failed: {failure.strerror}. Outstanding calls were cancelled."
        )
    if failure := ended.result():
        raise TransportError(f"Standard input failed: {failure.strerror}.")


def _read_lines(source: int, deliver: Callable[[bytes], object]) -> None:
    parts: list[bytes] = []
    # Unlike os.read, a file object gives UTF-8 on a Windows terminal.
    with open(source, "rb", buffering=0, closefd=False) as stream:
        while chunk := _read(stream):
            *lines, rest = chunk.split(b"\n")
            for line in lines:
                deliver(b"".join([*parts, line]))
                parts.clear()
            if rest:
                parts.append(rest)
    if parts:
        deliver(b"".join(parts))


def _write_lines(sink: int, lines: SimpleQueue[bytes | None]) -> None:
    while (line := lines.get()) is not None:
        remaining = memoryview(line)
        while remaining:
            remaining = remaining[_write(sink, remaining) :]


# A process that shares a descriptor can make it non-blocking for everyone. Wait, rather than
# mistake that for the end of the input or a closed output.
def _read(stream: FileIO) -> bytes:
    while (chunk := stream.read(CHUNK)) is None:
        select.select([stream], [], [])
    return chunk


def _write(sink: int, data: memoryview) -> int:
    while True:
        try:
            return os.write(sink, data)
        except BlockingIOError:
            select.select([], [sink], [])


def _decode(line: bytes) -> object:
    def reject(name: str) -> None:
        raise ValueError(name)

    # JSON has no NaN or infinity, though Python's decoder accepts their names.
    return json.loads(line.decode(), parse_constant=reject)


def _encode(message: object) -> bytes:
    # ASCII escapes keep a line intact for readers that also split at Unicode separators.
    return json.dumps(message, separators=(",", ":"), allow_nan=False).encode() + b"\n"


def _failure(request_id: Id | None, error: RpcError) -> dict[str, Any]:
    body: dict[str, Any] = {"code": error.code, "message": error.message}
    if error.data is not None:
        body["data"] = error.data
    return {"jsonrpc": "2.0", "id": request_id, "error": body}


def _is_id(value: object) -> TypeGuard[Id]:
    """Accept a string or an integer literal.

    The decoder returns a float for every number written with a decimal point or exponent, so
    the type still shows how the ID was written after its value has been rounded.
    """
    return isinstance(value, str | int) and not isinstance(value, bool)


def _check_request(entry: object) -> dict[str, Any]:
    """Return a well-formed request object or raise the first rule it breaks."""
    if not isinstance(entry, dict):
        problem = "Send a request object."
    elif entry.get("jsonrpc") != "2.0":
        problem = 'Set jsonrpc to "2.0".'
    elif not isinstance(entry.get("method"), str):
        problem = "Supply the method as a string."
    elif "id" in entry and not _is_id(entry["id"]):
        problem = "Supply the id as a string or an integer without a decimal point or exponent."
    elif "params" in entry and not isinstance(entry["params"], dict | list):
        problem = "Supply params as an object."
    elif entry.keys() - MEMBERS:
        problem = "Send only jsonrpc, id, method and params."
    else:
        return entry
    raise RpcError(INVALID_REQUEST, problem)
