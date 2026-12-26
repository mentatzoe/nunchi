"""One-shot commands and the long-lived standard-stream transport."""

import argparse
import asyncio
import os
import sys
import threading

from .api import METHODS, Library
from .common import Fault
from .protocol import Session, decode, encode, error


def _receive(loop, inbox, closed):
    # A daemon reader can be abandoned when stdout closes, including on Windows.
    try:
        # Keep the daemon off Python's shared stdin lock during shutdown.
        with os.fdopen(os.dup(sys.stdin.fileno()), "rb") as source:
            for line in source:
                if closed.is_set():
                    break
                loop.call_soon_threadsafe(inbox.put_nowait, line)
    finally:
        if not closed.is_set():
            loop.call_soon_threadsafe(inbox.put_nowait, None)


def _send(value):
    try:
        sys.stdout.buffer.write(encode(value))
        sys.stdout.buffer.flush()
    except BrokenPipeError:
        # Prevent a second flush of the broken pipe at interpreter shutdown.
        with open(os.devnull, "wb") as sink:
            os.dup2(sink.fileno(), sys.stdout.fileno())
        raise


async def serve(library):
    session = Session(library)
    inbox = asyncio.Queue()
    closed = threading.Event()
    writer = asyncio.Lock()
    tasks = set()

    async def respond(pending):
        try:
            response = await session.finish(pending)
            if response is not None:
                async with writer:
                    # Release at the write boundary so the peer can reuse the ID.
                    session.release(pending)
                    await asyncio.to_thread(_send, response)
        except BrokenPipeError, OSError:
            closed.set()
            inbox.put_nowait(None)
        finally:
            if closed.is_set():
                session.release(pending)

    threading.Thread(
        target=_receive, args=(asyncio.get_running_loop(), inbox, closed), daemon=True
    ).start()
    try:
        while not closed.is_set():
            line = await inbox.get()
            if line is None:
                break
            pending = session.accept(line)
            reply = asyncio.create_task(respond(pending))
            tasks.add(reply)
            reply.add_done_callback(tasks.discard)
            await asyncio.sleep(0)
        if closed.is_set():
            for job in session.active.values():
                job.cancel()
        if tasks:
            await asyncio.gather(*tasks)
        return 1 if closed.is_set() else 0
    finally:
        closed.set()


async def _run(method):
    library = Library()
    try:
        if method == "rpc":
            return await serve(library)
        raw = sys.stdin.buffer.read()
        try:
            params = decode(raw) if raw.strip() else {}
        except ValueError, RecursionError:
            reply = error(1, -32700, "Parse error")
        else:
            reply = await Session(library).execute(1, method, params)
        if "error" in reply:
            _send({"error": reply["error"]})
            return 1
        _send(reply["result"])
        return 0
    finally:
        await library.close()


def main():
    parser = argparse.ArgumentParser(
        description="Read shared conversations through standard streams."
    )
    commands = parser.add_subparsers(dest="method", required=True)
    commands.add_parser("rpc", help="JSON-RPC 2.0 over stdin/stdout, one JSON value per line")
    for name, model in METHODS.items():
        commands.add_parser(
            name, help=model.__doc__, description=model.__doc__ + " Pass a JSON object on stdin."
        )
    try:
        return asyncio.run(_run(parser.parse_args().method))
    except Fault as exc:
        print(exc.message, file=sys.stderr)
        return 1
    except BrokenPipeError:
        return 1
    except KeyboardInterrupt:
        return 130
