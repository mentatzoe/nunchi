"""JSON-RPC framing, envelopes, batches, request IDs, cancellation and process lifetime."""

import asyncio
import json
import logging
import os
import signal
import socket
import struct
import sys
import time
import unittest
from pathlib import Path

from support import TIMEOUT, Case, call, encode

from nunchi.configuration import Configuration, Settings
from nunchi.contract import Contract
from nunchi.operations import CONFIGURE, Effect, Operation, OperationError
from nunchi.rpc import Session, serve

VALID = call(1, store_path="a.sqlite")
CANCEL = "$/cancelRequest"


# Each is, or rounds to, a whole number. None is an integer literal.
INVALID_ID_TOKENS = ("2.0", "2e0", "2E+0", "20e-1", "1.0000000000000001", "1e-400", "-0.0",
                     "9007199254740993.0", "1e400")


def cancel(request_id):
    return {"jsonrpc": "2.0", "method": CANCEL, "params": {"id": request_id}}


def spell(message, token):
    """Encode a message with its "ID" placeholder replaced by the exact JSON token."""
    text = json.dumps(message)
    assert text.count('"ID"') == 1
    return text.replace('"ID"', token).encode() + b"\n"


class Framing(Case):
    """Run the installed command and send it raw lines."""

    def error(self, reply, code, request_id=None):
        self.check("types/rpc#/$defs/ProtocolFailure", reply)
        self.assertEqual((reply["error"]["code"], reply["id"]), (code, request_id))

    def test_malformed_lines_leave_the_next_request_readable(self):
        lines = (b"{\n", b"nonsense\n", b"\n", b"\xff\xfe{}\n", b'{"jsonrpc":"2.0",\n',
                 b'{"id":NaN}\n', b"[-Infinity]\n", b"{} {}\n", b"[" * 200_000 + b"\n",
                 json.dumps(VALID).encode("utf-16-le") + b"\n")
        with self.host.start() as nunchi:
            for line in lines:
                with self.subTest(line=line[:30]):
                    self.error(nunchi.ask(line), -32700)
                    self.result(nunchi.ask(VALID))
            self.assertEqual(nunchi.finish(), (0, ""))

    def test_line_endings_unicode_and_an_unterminated_last_line(self):
        text = json.dumps(call("caf\u00e9 \u2028\U0001f44d", store_path="\u00e9\u2028.sqlite"),
                          ensure_ascii=False)
        for line in (text.encode() + b"\r\n", text.encode()):
            outcome = self.host.run(line)
            reply, = outcome.replies
            self.assertEqual(reply["id"], "caf\u00e9 \u2028\U0001f44d")
            self.assertEqual(self.result(reply)["store_path"],
                             str(self.host.work / "\u00e9\u2028.sqlite"))
            # A reader that splits at any Unicode line boundary still sees one line.
            self.assertEqual(len(outcome.stdout.decode().splitlines()), 1)

    def test_a_line_larger_than_any_pipe_buffer(self):
        names = {f"connection-{n}": {"url": f"http://localhost/{n}"} for n in range(20_000)}
        outcome = self.host.run(call(1, connections=names), call(2, store_path="b.sqlite"))
        self.assertEqual({reply["id"] for reply in outcome.replies}, {1, 2})
        first, = (reply for reply in outcome.replies if reply["id"] == 1)
        self.assertEqual(self.result(first)["connections"], names)

    def test_no_input_and_no_side_effects(self):
        outcome = self.host.run()
        self.assertEqual((outcome.status, outcome.stdout, outcome.stderr), (0, b"", ""))
        self.assertEqual(self.host.files(), set())

    def test_usage_errors_keep_standard_output_empty(self):
        unsafe = "https://user:EXAMPLE_ONLY@gateway.example"
        for args in ((), (unsafe,), ("rpc", unsafe), ("rpc", "--endpoint", unsafe)):
            outcome = self.host.run(VALID, args=args)
            self.assertEqual((outcome.status, outcome.stdout), (2, b""))
            self.assertIn("usage: nunchi", outcome.stderr)
            self.assertNotIn("EXAMPLE_ONLY", outcome.stderr)

    def test_invalid_request_objects(self):
        entries = [
            (1, None), ("text", None), (None, None), ({}, None), ({"id": 5}, 5),
            ({"jsonrpc": "1.0", "id": 5, "method": "configure"}, 5),
            ({"id": 5, "method": "configure", "params": {}}, 5),
            ({"jsonrpc": "2.0", "id": "a"}, "a"),
            ({"jsonrpc": "2.0", "id": 5, "method": 1}, 5),
            ({"jsonrpc": "2.0", "method": 1, "params": "bar"}, None),
            ({"jsonrpc": "2.0", "id": None, "method": "configure", "params": {}}, None),
            ({"jsonrpc": "2.0", "id": True, "method": "configure", "params": {}}, None),
            ({"jsonrpc": "2.0", "id": 1.5, "method": "configure", "params": {}}, None),
            ({"jsonrpc": "2.0", "id": [1], "method": "configure", "params": {}}, None),
            ({"jsonrpc": "2.0", "id": 5, "method": "configure", "params": None}, 5),
            ({"jsonrpc": "2.0", "id": 5, "method": "configure", "params": "text"}, 5),
            ({"jsonrpc": "2.0", "id": 5, "method": "configure", "params": {}, "more": 1}, 5),
            ({"jsonrpc": "2.0", "ID": 5, "method": "configure", "params": {}}, None),
            ([], None),
        ]
        with self.host.start() as nunchi:
            for entry, request_id in entries:
                with self.subTest(entry=entry):
                    self.check("requests", entry, False)
                    self.error(nunchi.ask(entry), -32600, request_id)
                    # The same entry fails alone inside a batch.
                    replies = nunchi.ask([entry, call("ok", store_path="a")])
                    self.error(replies[0], -32600, request_id)
                    self.result(replies[1])

    def test_unknown_methods_and_parameter_shapes(self):
        bare = {"jsonrpc": "2.0", "id": 1, "method": "configure"}
        with self.host.start() as nunchi:
            for method in ("unknown", "fetch", "rpc.discover", "", CANCEL):
                self.error(nunchi.ask(call("x", method, id=1)), -32601, "x")
            for request, path in ((bare, ""), (bare | {"params": []}, "/params"),
                                  (bare | {"params": [{"save": True}]}, "/params")):
                self.rejected(nunchi.ask(request), "invalid_parameter", path)

    def test_ids_keep_their_type_and_exact_value(self):
        tokens = ("0", "-1", "2", '""', '"0"', '"2"', '"2.0"', "9007199254740992",
                  "9007199254740993", '"9007199254740993"', str(10**30))
        with self.host.start() as nunchi:
            for token in tokens:
                with self.subTest(token=token):
                    nunchi.send(spell(call("ID", store_path="a"), token))
                    line = nunchi.line()
                    self.result(json.loads(line))
                    self.assertIn(b'"id":' + token.encode() + b",", line)
            # All of them are distinct, so they can be active together.
            entries = [spell(call("ID", store_path="a"), token).strip() for token in tokens]
            replies = nunchi.ask(b"[" + b",".join(entries) + b"]\n")
            for token, reply in zip(tokens, replies, strict=True):
                self.result(reply)
                self.assertEqual(json.dumps(reply["id"]), token)

    def test_a_decimal_or_exponent_id_has_no_effect(self):
        self.host.write_config('store_path = "saved.sqlite"\n')
        before = self.host.config.read_bytes()
        probe = call("probe", connections={"probe": {"url": "http://localhost"}})
        change = call("ID", store_path="rejected.sqlite", save=True)
        with self.host.start() as nunchi:
            active = self.result(nunchi.ask(probe))
            for token in INVALID_ID_TOKENS:
                with self.subTest(token=token):
                    self.error(nunchi.ask(spell(change, token)), -32600)
                    self.assertEqual(self.result(nunchi.ask(probe)), active)
                    # Only that entry of a batch fails, whichever valid ID it rounds to.
                    valid = [call(n, connections={"probe": {"url": "http://localhost"}})
                             for n in (0, 1, 2, 9007199254740992)]
                    batch = b"[" + spell(change, token).strip() + b"," + encode(valid)[1:]
                    first, *others = nunchi.ask(batch)
                    self.error(first, -32600)
                    self.assertEqual([reply["id"] for reply in others], [0, 1, 2, 9007199254740992])
                    self.assertEqual([self.result(reply) for reply in others], [active] * 4)
            self.assertEqual(nunchi.finish(), (0, ""))
        self.assertEqual(self.host.config.read_bytes(), before)
        self.assertEqual(self.started()[0]["store_path"],
                         str(self.host.config.parent / "saved.sqlite"))

    def test_batches(self):
        notification = {"jsonrpc": "2.0", "method": "configure", "params": {"store_path": "no"}}
        with self.host.start() as nunchi:
            replies = nunchi.ask([call(1, store_path="a"), notification, 7,
                                  call(1, store_path="b"), call(2, "unknown")])
            self.check("responses", replies)
            self.assertIsInstance(replies, list)
            self.assertCountEqual([reply["id"] for reply in replies], [1, None, None, 2])
            # Neither an all-notification batch nor a lone notification gets a reply or acts.
            nunchi.send([notification, cancel(9)], notification, cancel(1), cancel("absent"))
            store = self.result(nunchi.ask(call(3, connections={"a": {"url": "http://b"}})))
            self.assertEqual(store["store_path"], str(self.host.work / "a"))
            replies = nunchi.ask([1, 2])
            self.assertEqual([reply["error"]["code"] for reply in replies], [-32600, -32600])
            self.assertEqual(nunchi.finish(), (0, ""))

    def test_the_process_ends_once_nobody_reads_its_replies(self):
        output, inherited = os.pipe()
        with self.host.popen(stdout=inherited) as nunchi:
            os.close(inherited)
            nunchi.stdin.write(encode(VALID))
            nunchi.stdin.flush()
            self.result(json.loads(os.read(output, 65536)))
            os.close(output)
            nunchi.stdin.write(encode(call(2, store_path="b")))
            nunchi.stdin.flush()
            # Standard input stays open, as it would if the caller had lost only one pipe.
            self.assertEqual(nunchi.wait(TIMEOUT), 1)
            diagnostics = nunchi.stderr.read().decode()
        self.assertIn("Standard output failed", diagnostics)
        self.assertNotIn("Traceback", diagnostics)


@unittest.skipIf(sys.platform == "win32", "Windows has no equivalent descriptors or signals")
class Descriptors(Case):
    """Unusual but legitimate descriptors and signals."""

    def setUp(self):
        super().setUp()
        # A shell can start its background jobs with interrupts ignored. Children inherit that.
        previous = signal.signal(signal.SIGINT, signal.default_int_handler)
        self.addCleanup(signal.signal, signal.SIGINT, previous)

    def test_non_blocking_input_is_not_the_end_of_the_input(self):
        inherited, requests = os.pipe()
        os.set_blocking(inherited, False)
        with open(inherited), self.host.popen(stdin=inherited) as nunchi:
            line = encode(VALID)
            for part in (b"", line[:20], line[20:]):
                time.sleep(0.3)  # Let it find the pipe empty before each part.
                os.write(requests, part)
            self.result(json.loads(nunchi.stdout.readline()))
            os.close(requests)
            self.assertEqual(nunchi.wait(TIMEOUT), 0)

    def test_non_blocking_output_is_not_a_closed_output(self):
        replies, inherited = os.pipe()
        os.set_blocking(inherited, False)
        names = {f"connection-{n}": {"url": f"http://localhost/{n}"} for n in range(5_000)}
        with open(replies, "rb") as output, self.host.popen(stdout=inherited) as nunchi:
            os.close(inherited)
            nunchi.stdin.write(encode(call(1, connections=names)) + encode(call(2, store_path="b")))
            nunchi.stdin.close()
            time.sleep(0.5)  # Let it fill the pipe.
            first, second = map(json.loads, output)
            self.assertEqual(self.result(first)["connections"], names)
            self.result(second)
            self.assertEqual((nunchi.wait(TIMEOUT), nunchi.stderr.read()), (0, b""))

    def test_a_failed_input_is_reported(self):
        with (socket.create_server(("127.0.0.1", 0)) as server,
              socket.create_connection(server.getsockname()) as caller):
            inherited, _ = server.accept()
            with inherited, self.host.popen(stdin=inherited) as nunchi:
                caller.sendall(encode(VALID))
                self.result(json.loads(nunchi.stdout.readline()))
                # Reset the connection, which is an error, instead of ending it.
                caller.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
                caller.close()
                self.assertEqual(nunchi.wait(TIMEOUT), 1)
                self.assertIn("Standard input failed", nunchi.stderr.read().decode())

    def test_an_interrupt_is_quiet(self):
        with self.host.start() as nunchi:
            self.result(nunchi.ask(VALID))
            nunchi.interrupt()
            self.assertEqual(nunchi.wait(), (130, ""))

    def test_an_interrupt_ends_a_wait_during_start_up(self):
        path = self.host.work / ".env"
        os.mkfifo(path)
        with self.host.start() as nunchi:
            for _ in range(TIMEOUT * 20):
                try:
                    writer = os.open(path, os.O_WRONLY | os.O_NONBLOCK)
                    break
                except OSError:  # Nobody has the pipe open yet.
                    time.sleep(0.05)
            with open(writer, "wb"):
                nunchi.interrupt()
                self.assertEqual(nunchi.wait(), (130, ""))

    def test_an_interrupted_pipeline_is_quiet(self):
        # Ctrl-C reaches both ends of a pipeline, here while a long reply is half written.
        names = {f"connection-{n}": {"url": f"http://localhost/{n}"} for n in range(5_000)}
        for delay in (0, 0.005, 0.02):
            replies, inherited = os.pipe()
            with self.host.popen(stdout=inherited) as nunchi:
                os.close(inherited)
                nunchi.stdin.write(encode(call(1, connections=names)))
                nunchi.stdin.flush()
                os.read(replies, 1)
                nunchi.send_signal(signal.SIGINT)
                time.sleep(delay)
                os.close(replies)
                self.assertEqual((nunchi.wait(TIMEOUT), nunchi.stderr.read()), (130, b""))


class Nothing(Contract):
    """Params and result for the stand-in operations below."""


class Report(Contract):
    store_path: str


class Concurrency(unittest.IsolatedAsyncioTestCase, Case):
    """Drive the dispatcher with stand-in operations that wait, as later operations will."""

    async def asyncSetUp(self):
        self.gate = asyncio.Event()
        self.sent = []

        async def wait(context, params):
            await self.gate.wait()
            return Report(store_path=context.configuration.store_path)

        async def refuse(context, params):
            raise OperationError("storage_unavailable", "The store cannot be opened.")

        async def crash(context, params):
            raise KeyError("EXAMPLE_ONLY")

        handlers = {"request_reading": wait, "fetch": refuse, "classify": crash}
        operations = {name: Operation(name, Nothing, Report, Effect.NONE, handler)
                      for name, handler in handlers.items()}
        initial = Configuration("/a", None, {})
        self.settings = Settings(initial, self.host.work, Path(self.host.config), {})
        self.session = Session(operations | {"configure": CONFIGURE}, self.settings,
                               lambda line: self.sent.append(json.loads(line)))

    def send(self, *messages):
        for message in messages:
            self.session.receive(json.dumps(message).encode())

    async def settle(self):
        for _ in range(20):
            await asyncio.sleep(0)

    async def test_independent_calls_finish_while_another_waits(self):
        self.send(call(1, "request_reading"), call(2, "fetch"))
        await self.settle()
        reply, = self.sent
        self.check("responses/fetch", reply)
        self.assertEqual(reply["error"], {
            "code": 1004, "message": "The store cannot be opened.",
            "data": {"code": "storage_unavailable", "part": "fetch"}})
        self.gate.set()
        await self.session.drain()
        self.assertEqual(self.sent[1]["id"], 1)

    async def test_an_accepted_call_keeps_its_configuration(self):
        self.send(call(1, "request_reading"))
        self.send(call(2, store_path="b.sqlite"))
        await self.settle()
        self.send(call(3, "request_reading"))
        self.gate.set()
        await self.session.drain()
        stores = {reply["id"]: reply["result"]["store_path"] for reply in self.sent}
        changed = str(self.host.work / "b.sqlite")
        self.assertEqual(stores, {1: "/a", 2: changed, 3: changed})

    async def test_a_conflicting_id_leaves_the_original_running(self):
        self.send(call(1, "request_reading"), call(1, "fetch"),
                  {"jsonrpc": "2.0", "id": 1}, call("1", "fetch"))
        await self.settle()
        codes = [(reply["id"], reply["error"]["code"]) for reply in self.sent]
        self.assertCountEqual(codes, [(None, -32600)] * 2 + [("1", 1004)])
        self.gate.set()
        await self.session.drain()
        self.assertEqual(self.sent[-1], {"jsonrpc": "2.0", "id": 1, "result": {"store_path": "/a"}})
        self.send(call(1, "fetch"))
        await self.session.drain()
        self.assertEqual(self.sent[-1]["id"], 1, "The ID is free after its reply")

    async def test_an_id_stays_taken_until_its_batch_replies(self):
        self.send([call(1, "fetch"), call(2, "request_reading")])
        await self.settle()
        self.assertEqual(self.sent, [])
        self.send(call(1, "fetch"))
        await self.settle()
        self.assertEqual(self.sent[0]["error"]["code"], -32600)
        self.gate.set()
        await self.session.drain()
        self.assertEqual([reply["id"] for reply in self.sent[1]], [1, 2])

    async def test_cancellation(self):
        # Before the operation starts, once it is waiting, and inside a batch.
        self.send(call(1, "request_reading"), cancel(1), call(2, "request_reading"))
        await self.settle()
        self.send(cancel(2), [call(3, "request_reading"), cancel(3)], cancel(3))
        await self.session.drain()
        self.assertEqual([reply["id"] if isinstance(reply, dict) else [r["id"] for r in reply]
                          for reply in self.sent], [1, 2, [3]])
        for reply in (*self.sent[:2], *self.sent[2]):
            self.check("responses/request_reading", reply)
            self.assertEqual(reply["error"], {
                "code": 1008, "message": "Request cancelled.",
                "data": {"code": "cancelled", "part": "request_reading"}})

    async def test_cancellation_needs_the_exact_id(self):
        ids = (0, 1, 2, "2", 9007199254740992, 9007199254740993)
        self.send(*(call(n, "request_reading") for n in ids))
        await self.settle()
        for token in INVALID_ID_TOKENS:
            self.session.receive(spell(cancel("ID"), token))
        await self.settle()
        self.assertEqual(self.sent, [], "An invalid target cancels nothing and has no reply")
        self.send(cancel("2"), cancel(9007199254740993))
        await self.settle()
        self.assertEqual([(reply["id"], reply["error"]["code"]) for reply in self.sent],
                         [("2", 1008), (9007199254740993, 1008)])
        self.gate.set()
        await self.session.drain()
        self.assertEqual([reply["id"] for reply in self.sent[2:]], [0, 1, 2, 9007199254740992])
        for reply in self.sent[2:]:
            self.assertIn("result", reply)

    async def test_cancellation_ignores_other_and_malformed_targets(self):
        self.send(call(1, "request_reading"), cancel(2), cancel("1"), cancel(True),
                  cancel(None), cancel([1]), cancel({}),
                  {"jsonrpc": "2.0", "method": CANCEL},
                  {"jsonrpc": "2.0", "method": CANCEL, "params": [1]},
                  {"jsonrpc": "2.0", "method": CANCEL, "params": {"id": 1, "more": 2}})
        self.gate.set()
        await self.session.drain()
        self.send(cancel(1))
        await self.session.drain()
        reply, = self.sent
        self.assertIn("result", reply)

    async def test_a_defect_is_reported_without_its_text(self):
        with self.assertLogs("nunchi", logging.ERROR) as logs:
            self.send(call(1, "classify"), call(2, "fetch"))
            await self.session.drain()
        by_id = {reply["id"]: reply["error"] for reply in self.sent}
        self.assertEqual(by_id[1], {"code": -32603, "message": "Internal error."})
        self.assertEqual(by_id[2]["code"], 1004)
        entry, = logs.output
        self.assertIn("KeyError", entry)
        self.assertIn("test_rpc.py", entry)
        self.assertNotIn("EXAMPLE_ONLY", entry)

    async def test_an_interrupted_server_admits_nothing_more(self):
        (source, requests), (replies, sink) = os.pipe(), os.pipe()
        for descriptor in (source, requests, replies, sink):
            self.addCleanup(os.close, descriptor)  # In reverse, so that the input ends first.
        server = asyncio.create_task(
            serve({"configure": CONFIGURE}, self.settings, source, sink))
        os.write(requests, encode(VALID))
        self.result(json.loads(await asyncio.to_thread(os.read, replies, 65536)))
        before = self.settings.current
        server.cancel()
        await asyncio.wait({server})
        # An interrupted event loop keeps running for a while as it cancels its tasks.
        os.write(requests, encode(call(2, store_path="late.sqlite")))
        await asyncio.sleep(0.2)
        self.assertIs(self.settings.current, before)

    async def test_abort_cancels_outstanding_calls_and_admits_no_more(self):
        self.send(call(1, "request_reading"), call(2, "request_reading"))
        await self.settle()
        await self.session.abort()
        self.assertEqual([reply["error"]["code"] for reply in self.sent], [1008, 1008])
        self.send(call(3, "fetch"))
        await self.session.drain()
        self.assertEqual(len(self.sent), 2)


if __name__ == "__main__":
    unittest.main()
