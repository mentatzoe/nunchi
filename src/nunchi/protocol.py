"""JSON-RPC 2.0 with one JSON value per line and process-wide request IDs."""

import asyncio
import json
import math

from pydantic import ValidationError

from .api import METHODS
from .common import CODES, Fault


def _number(s):
    value = float(s)
    if not math.isfinite(value):
        raise ValueError("Non-finite number")
    return value


def _object(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("Duplicate member")
    return obj


def decode(raw):
    value = json.loads(
        raw.decode("utf-8"), parse_float=_number, parse_constant=_number, object_pairs_hook=_object
    )
    # Reject unpaired surrogates before writing strings to SQLite or a provider.
    json.dumps(value, ensure_ascii=False).encode("utf-8")
    return value


def encode(value):
    return (
        json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n"
    ).encode()


def error(req_id, number, message, **details):
    obj = {"code": number, "message": message}
    if details:
        obj["data"] = details
    return {"jsonrpc": "2.0", "id": req_id, "error": obj}


def failure(req_id, method, exc):
    return error(
        req_id, CODES[exc.code], exc.message, **{"part": method, "code": exc.code, **exc.details}
    )


def valid_id(value):
    return type(value) in (int, str)


class Session:
    def __init__(self, library):
        self.library = library
        self.active = {}

    async def execute(self, req_id, method, params):
        if method not in METHODS:
            return error(req_id, -32601, "Method not found")
        if not isinstance(params, dict):
            return error(req_id, -32602, "Expected named parameters")
        try:
            result = await self.library.call(method, params)
        except ValidationError as exc:
            fields = [".".join(map(str, e["loc"])) for e in exc.errors(include_input=False)[:10]]
            return error(req_id, -32602, "Invalid parameters", fields=fields)
        except Fault as exc:
            return failure(req_id, method, exc)
        except Exception:
            # Exception strings may expose credentials, local paths or conversation data.
            return error(req_id, -32603, "Internal error")
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def start(self, req):
        if (
            not isinstance(req, dict)
            or req.get("jsonrpc") != "2.0"
            or not isinstance(req.get("method"), str)
        ):
            return error(None, -32600, "Invalid request")
        method, params = req["method"], req.get("params", {})
        if "id" not in req:
            if method == "$/cancelRequest" and isinstance(params, dict):
                key = params.get("id")
                task = self.active.get(key) if valid_id(key) else None
                if task and not task.done() and not task.cancelling():
                    task.cancel()
            return None
        key = req["id"]
        if not valid_id(key) or key in self.active:
            return error(None, -32600, "Invalid or duplicate active ID")
        task = asyncio.create_task(self.execute(key, method, params))
        self.active[key] = task
        return key, method, task

    def accept(self, line):
        """Reserve IDs and process cancellation immediately, before awaiting any requests."""
        try:
            obj = decode(line)
        except ValueError, RecursionError:
            return False, [error(None, -32700, "Parse error")]
        if isinstance(obj, list):
            if not obj:
                return False, [error(None, -32600, "Empty batch")]
            return True, [self.start(req) for req in obj]
        return False, [self.start(obj)]

    async def finish(self, pending):
        batch, items = pending
        replies = []
        for item in items:
            if item is None:
                continue
            if isinstance(item, dict):
                replies.append(item)
                continue
            key, method, task = item
            try:
                replies.append(await task)
            except asyncio.CancelledError:
                replies.append(failure(key, method, Fault("cancelled", "Request cancelled")))
        if not replies:
            return None
        return replies if batch else replies[0]

    def release(self, pending):
        for item in pending[1]:
            if isinstance(item, tuple):
                self.active.pop(item[0], None)
