"""A client of the public wire protocol. No imports from the candidate."""

import asyncio
import json
import os
import tempfile
import tomllib
import unittest
from contextlib import asynccontextmanager
from functools import cache
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from isolated import ROOT, environment, locations


API = ROOT / "api"
TIMEOUT = 15  # Test harness watchdog, not an application latency requirement.
KEY = "SYNTHETIC_KEY_75c63"
REJECTED = "REJECTED_VALUE_eba91"
PROBE = {"observe": {"url": "https://observe.example/v1"}}
FORMATS = FormatChecker()


@FORMATS.checks("nunchi-rpc-id")
def rpc_id(value):
    # json.loads preserves an integer token as int, but decimals and exponents
    # become floats. Even a float equal to an integer is not an RPC ID.
    return type(value) in (int, str)


def example(name):
    return json.loads((API / "examples" / (name + ".json")).read_bytes())


@cache
def registry():
    return Registry().with_resources(
        (path.as_uri(), Resource.from_contents(json.loads(path.read_bytes())))
        for path in API.rglob("*.schema.json")
    )


@cache
def schema(name, fragment=""):
    uri = (API / (name + ".schema.json")).as_uri() + fragment
    return Draft202012Validator({"$ref": uri}, registry=registry(), format_checker=FORMATS)


def request(identity, **params):
    return {"jsonrpc": "2.0", "id": identity, "method": "configure", "params": params}


def encoded(value):
    return (json.dumps(value, allow_nan=False, ensure_ascii=False) + "\n").encode()


def check_private(data, where):
    for marker in (KEY, REJECTED, "EXAMPLE_ONLY"):
        if marker.encode() in data:
            raise AssertionError(f"Exposed a test credential or rejected value in {where}")


def non_json(token):
    raise ValueError(f"Non-JSON constant {token}")


def decode(line):
    check_private(line, "stdout")
    if not line.endswith(b"\n"):
        raise AssertionError("Expected one newline-terminated UTF-8 reply")
    value = json.loads(line.decode("utf-8"), parse_constant=non_json)
    check_private(encoded(value), "decoded reply")
    schema("responses").validate(value)
    for item in value if isinstance(value, list) else [value]:
        schema("responses/configure").validate(item)
    return value


def by_id(replies, *expected):
    """Check cardinality before indexing, so duplicate replies cannot disappear."""
    if not isinstance(replies, list):
        raise AssertionError("Expected a batch array")
    ids = [reply["id"] for reply in replies]
    if (
        len(ids) != len(expected)
        or len(set(ids)) != len(ids)
        or {(type(i), i) for i in ids} != {(type(i), i) for i in expected}
    ):
        raise AssertionError(f"Expected IDs {expected!r}, got {ids!r}")
    return {reply["id"]: reply for reply in replies}


def success(reply):
    if "result" not in reply:
        raise AssertionError(f"Expected configure success, got {reply!r}")
    return reply["result"]


def failure(reply, code):
    if "error" not in reply or reply["error"]["code"] != code:
        raise AssertionError(f"Expected error {code}, got {reply!r}")
    return reply["error"].get("data")


def parameter_error(reply, path, reason=None):
    data = failure(reply, -32602)
    paths = (path,) if isinstance(path, str) else path
    if data["path"] not in paths or (reason and data["reason"] != reason):
        raise AssertionError(f"Expected {reason or 'a reason'} at {path!r}, got {data!r}")
    return data["reason"]


class Session:
    def __init__(self, process):
        self.process = process
        self.counter = 0
        self.stderr = ""

    async def send(self, *values):
        for value in values:
            self.process.stdin.write(value if isinstance(value, bytes) else encoded(value))
        await asyncio.wait_for(self.process.stdin.drain(), TIMEOUT)

    async def receive(self):
        line = await asyncio.wait_for(self.process.stdout.readline(), TIMEOUT)
        if not line:
            raise AssertionError("RPC exited before replying")
        return decode(line)

    async def exchange(self, call):
        await self.send(call)
        reply = await self.receive()
        if (
            not isinstance(reply, dict)
            or type(reply["id"]) is not type(call["id"])
            or reply["id"] != call["id"]
        ):
            raise AssertionError(f"Expected one reply for {call['id']!r}, got {reply!r}")
        return reply

    async def configure(self, **params):
        self.counter += 1
        call = request(f"step-{self.counter}", **params)
        schema("requests/configure").validate(call)
        return success(await self.exchange(call))

    async def observe(self):
        # The schema forbids empty params. Add only a known unrelated name.
        return await self.configure(connections=PROBE)


@asynccontextmanager
async def session(command, cwd, env):
    process = await asyncio.create_subprocess_exec(
        *command,
        cwd=cwd,
        env=env,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    rpc = Session(process)
    diagnostics = asyncio.create_task(process.stderr.read())
    try:
        yield rpc
        process.stdin.close()
        async with asyncio.timeout(TIMEOUT):
            tail = await process.stdout.read()
            status = await process.wait()
            stderr = await diagnostics
        check_private(stderr, "stderr")
        rpc.stderr = stderr.decode("utf-8", errors="replace")
        check_private(tail, "extra stdout")
        if tail or status:
            raise AssertionError(
                f"exit={status}, unexpected stdout={tail[:300]!r}, stderr={rpc.stderr[:600]!r}"
            )
    finally:
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass  # It exited between the poll and kill.
            async with asyncio.timeout(TIMEOUT):
                await process.stdout.read()
                await process.wait()
        if not diagnostics.done():
            diagnostics.cancel()
        await asyncio.gather(diagnostics, return_exceptions=True)


class Host:
    """All process inputs, saved settings and candidate outputs are temporary."""

    def __init__(self, root, *, xdg=True, scripts=None):
        self.root = root
        self.cwd = root / "start"
        self.cwd.mkdir(parents=True)
        self.env = environment(root / "home", scripts)
        if not xdg:
            del self.env["XDG_CONFIG_HOME"], self.env["XDG_DATA_HOME"]
        self.config, self.default = locations(self.env)
        self.dotenv = self.cwd / ".env"

    def write(self, contents):
        self.config.parent.mkdir(parents=True, exist_ok=True)
        self.config.write_text(contents, encoding="utf-8")

    def config_bytes(self):
        return self.config.read_bytes() if self.config.exists() else None

    def saved(self):
        contents = self.config.read_bytes()
        check_private(contents, "user file")
        saved = tomllib.loads(contents.decode("utf-8"))
        check_private(encoded(saved), "parsed user file")
        return saved

    def check_files(self, *rejected):
        for path in self.root.rglob("*"):
            if path.is_file() and not path.is_symlink():
                contents = path.read_bytes()
                check_private(contents, path.name)
                if any(text and text.encode() in contents for text in rejected):
                    raise AssertionError(f"Exposed a rejected name in {path.name}")


class RpcCase(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.command = (os.environ["ACCEPTANCE_COMMAND"], "rpc")
        self.host = self.new_host()

    def new_host(self, *, xdg=True):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Host(Path(tmp.name).resolve(), xdg=xdg, scripts=Path(self.command[0]).parent)

    def rpc(self, host=None, *, cwd=None, **variables):
        host = host or self.host
        return session(self.command, cwd or host.cwd, host.env | variables)

    def assertState(self, result, path, connections, provider=None):
        self.assertEqual(
            result, {"store_path": str(path), "provider": provider, "connections": connections}
        )

    def assertConnectionError(self, reply, reason, params):
        path = "/params/provider/endpoint" if "provider" in params else "/params/connections"
        data = failure(reply, 1001)
        self.assertEqual(data["code"], "invalid_input")
        self.assertEqual(data["part"], "configure")
        self.assertEqual(data["reason"], reason)
        self.assertEqual(data["path"], path)
        self.assertIs(data["settings_changed"], False)

    async def assertConnectionRejected(self, host, rpc, active, reason, **params):
        call = request("reject", **params)
        # This must be a well-formed patch, distinct from parameter validation.
        schema("requests/configure").validate(call)
        before = host.config_bytes()
        reply = await rpc.exchange(call)
        after = host.config_bytes()
        observed = await rpc.observe()
        expected = active | {"connections": active["connections"] | PROBE}
        if "result" in reply:
            self.fail(
                f"Expected 1001 {reason}, got success. "
                f"Active settings changed: {observed != expected}. File changed: {before != after}."
            )
        self.assertConnectionError(reply, reason, params)
        self.assertEqual(after, before)
        self.assertEqual(observed, expected)
        self.assertEqual(host.config_bytes(), before)
