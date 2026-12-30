"""Design § Calling the API and Technical Design § Protocol behaviour."""

import asyncio
import os
import subprocess

from harness import (
    PROBE,
    REJECTED,
    TIMEOUT,
    RpcCase,
    by_id,
    decode,
    encoded,
    example,
    failure,
    parameter_error,
    request,
    success,
)


def notice():
    call = request(None, store_path="ignored.sqlite", save=True)
    del call["id"]
    return call


CANCEL = example("variants/cancel-notification")
# Send the literal JSON tokens, including exponents and values that would be
# rounded away by a float conversion. The second column is the integer at risk.
INVALID_IDS = ((b"2.0", 2), (b"2e0", 2), (b"1.0000000000000001", 1), (b"1e-400", 0))


def invalid_call(token):
    return (
        b'{"jsonrpc":"2.0","method":"configure","id":'
        + token
        + b',"params":{"store_path":"rejected.sqlite","save":true}}\n'
    )


class Protocol(RpcCase):
    async def test_malformed_line_then_valid_call_before_eof(self):
        async with self.rpc() as rpc:
            await rpc.send(b'{"jsonrpc":\n', request("日本語 🌱", store_path="café.sqlite"))
            replies = by_id([await rpc.receive(), await rpc.receive()], None, "日本語 🌱")
            failure(replies[None], -32700)
            self.assertState(success(replies["日本語 🌱"]), self.host.cwd / "café.sqlite", {})
            # A completed ID can be reused.
            success(await rpc.exchange(request("日本語 🌱", store_path="again.sqlite")))

    async def test_invalid_envelopes_never_execute(self):
        bad = request(1, store_path="forbidden.sqlite", save=True)
        async with self.rpc() as rpc:
            missing = [{k: v for k, v in bad.items() if k != field} for field in ("jsonrpc", "method")]
            for value in (
                [],
                12,
                None,
                *missing,
                bad | {"jsonrpc": "1.0"},
                bad | {"method": 1},
                bad | {"extra": 1},
                *(bad | {"id": i} for i in (None, True, 1.5, [])),
            ):
                with self.subTest(value=value):
                    await rpc.send(value)
                    reply = await rpc.receive()
                    failure(reply, -32600)
                    if not isinstance(value, dict) or type(value["id"]) is not int:
                        self.assertIsNone(reply["id"])
            self.assertState(await rpc.observe(), self.host.default, PROBE)
        self.assertFalse(self.host.config.exists())

    async def test_unknown_method_and_request_relative_pointers(self):
        async with self.rpc() as rpc:
            failure(await rpc.exchange(request(0) | {"method": "no_such_operation"}), -32601)
            missing = request("no-params")
            del missing["params"]
            parameter_error(await rpc.exchange(missing), "")
            for params in ([], ["store.sqlite"], {}, {"save": True}):
                with self.subTest(params=params):
                    parameter_error(await rpc.exchange(request(1) | {"params": params}), "/params")
            self.assertState(await rpc.observe(), self.host.default, PROBE)

    async def test_invalid_id_tokens_cannot_change_settings(self):
        host = self.host
        async with self.rpc() as rpc:
            await rpc.configure(store_path="saved.sqlite", save=True)
            before = host.config.read_bytes()
            await rpc.configure(store_path="active.sqlite")
            for token, _ in INVALID_IDS:
                with self.subTest(token=token):
                    await rpc.send(invalid_call(token))
                    reply = await rpc.receive()
                    failure(reply, -32600)
                    self.assertIsNone(reply["id"])
                    self.assertState(await rpc.observe(), host.cwd / "active.sqlite", PROBE)
                    self.assertEqual(host.config.read_bytes(), before)
        async with self.rpc() as rpc:
            self.assertState(await rpc.observe(), host.cwd / "saved.sqlite", PROBE)

    async def test_batch_preserves_id_type_and_integer_precision(self):
        large = 9007199254740992
        async with self.rpc() as rpc:
            valid = encoded(request(large, store_path="valid.sqlite")).rstrip()
            invalid = invalid_call(b"9007199254740993.0").rstrip()
            await rpc.send(b"[" + valid + b"," + invalid + b"]\n")
            replies = by_id(await rpc.receive(), large, None)
            failure(replies[None], -32600)
            self.assertState(success(replies[large]), self.host.cwd / "valid.sqlite", {})
            self.assertState(await rpc.observe(), self.host.cwd / "valid.sqlite", PROBE)
            self.assertFalse(self.host.config.exists())

            ids = (large, large + 1, 2, "2", "2.0")
            calls = [request(i, store_path=f"batch-{n}.sqlite") for n, i in enumerate(ids)]
            await rpc.send(calls)
            replies = by_id(await rpc.receive(), *ids)
            for n, identity in enumerate(ids):
                self.assertState(success(replies[identity]), self.host.cwd / f"batch-{n}.sqlite", PROBE)

    async def test_notifications_are_silent_and_have_no_effect(self):
        # EOF checks for extra bytes, including an empty array after a batch.
        async with self.rpc() as rpc:
            await rpc.send(notice(), [notice(), CANCEL, {"jsonrpc": "2.0", "method": "unknown"}])
            self.assertState(await rpc.observe(), self.host.default, PROBE)
        async with self.rpc() as rpc:
            await rpc.send([notice(), CANCEL])
        self.assertFalse(self.host.config.exists())

    async def test_mixed_batch(self):
        missing = example("variants/incomplete-provider")["request"]
        typo = request("0", save=True, store_path="bad.sqlite", **{"x/y~z": REJECTED})
        batch = [
            request(0, store_path="batch.sqlite"),
            42,
            notice(),
            typo,
            missing,
            request("unknown") | {"method": "no_such_operation"},
            CANCEL,
        ]
        async with self.rpc() as rpc:
            await rpc.send(batch)
            items = by_id(await rpc.receive(), 0, None, "0", missing["id"], "unknown")
            self.assertState(success(items[0]), self.host.cwd / "batch.sqlite", {})
            failure(items[None], -32600)
            failure(items["unknown"], -32601)
            parameter_error(items["0"], "/params/x~1y~0z")
            parameter_error(items[missing["id"]], "/params/provider", "incomplete_provider")
            self.assertState(await rpc.observe(), self.host.cwd / "batch.sqlite", PROBE)
            await rpc.send([request(9, store_path="single.sqlite")])
            success(by_id(await rpc.receive(), 9)[9])
        self.assertFalse(self.host.config.exists())
        self.host.check_files()

    async def test_eof_drains_independent_lines_and_batch(self):
        # Deliver EOF before reading. Integer and string IDs are distinct.
        calls = [request(i, store_path=f"{i}.sqlite") for i in (1, 2, 3, 4, 5)]
        lines = [
            calls[0],
            b"{\n",
            calls[1:3],
            notice(),
            *calls[3:],
            request("1", store_path="string.sqlite"),
        ]
        done = subprocess.run(
            self.command,
            cwd=self.host.cwd,
            env=self.host.env,
            input=b"".join(x if isinstance(x, bytes) else encoded(x) for x in lines),
            capture_output=True,
            timeout=TIMEOUT,
            check=True,
        )
        frames = [decode(line) for line in done.stdout.splitlines(keepends=True)]
        (batch,) = (value for value in frames if isinstance(value, list))
        singles = [value for value in frames if not isinstance(value, list)]
        replies = by_id(singles, None, 1, "1", 4, 5) | by_id(batch, 2, 3)
        failure(replies.pop(None), -32700)
        for identity, reply in replies.items():
            stem = "string" if identity == "1" else identity
            self.assertState(success(reply), self.host.cwd / f"{stem}.sqlite", {})
        self.assertFalse(self.host.config.exists())

    async def test_late_repeated_and_racing_cancellation(self):
        identity = CANCEL["params"]["id"]
        async with self.rpc() as rpc:
            await rpc.send(CANCEL)  # Unknown ID
            success(await rpc.exchange(request(identity, store_path="first.sqlite")))
            await rpc.send(CANCEL, CANCEL)
            self.assertState(await rpc.observe(), self.host.cwd / "first.sqlite", PROBE)
            await rpc.send(request(identity, store_path="next.sqlite"), CANCEL, CANCEL)
            reply = await rpc.receive()
            self.assertEqual(reply["id"], identity)
            if "error" in reply:
                data = failure(reply, 1008)
                self.assertEqual((data["part"], data["code"]), ("configure", "cancelled"))
                self.assertNotIn("processed", data)
            else:
                self.assertState(success(reply), self.host.cwd / "next.sqlite", PROBE)
            success(await rpc.exchange(request(identity, store_path="reused.sqlite")))

    async def test_mismatched_and_invalid_cancellation_targets_are_silent(self):
        async with self.rpc() as rpc:
            for index, (token, identity) in enumerate(((b'"8"', 8), (b"8.0", 8), *INVALID_IDS)):
                with self.subTest(token=token):
                    target = (
                        b'{"jsonrpc":"2.0","method":"$/cancelRequest","params":{"id":' + token + b"}}\n"
                    )
                    path = f"still-active-{index}.sqlite"
                    await rpc.send(request(identity, store_path=path), target)
                    reply = await rpc.receive()
                    self.assertEqual(reply["id"], identity)
                    self.assertState(success(reply), self.host.cwd / path, {})

    async def test_duplicate_id_race_preserves_original(self):
        # There is no public barrier that holds configure active. Sequential
        # completion is legal. If a conflict occurs, only the new call can fail.
        first = request("same", connections={"first": {"url": "https://one.example"}})
        second = request("same", connections={"second": {"url": "https://two.example"}})
        async with self.rpc() as rpc:
            await rpc.send(first, second)
            replies = [await rpc.receive(), await rpc.receive()]
            expected = first["params"]["connections"]
            if any("error" in r for r in replies):
                indexed = by_id(replies, "same", None)
                failure(indexed[None], -32600)
                self.assertState(success(indexed["same"]), self.host.default, expected)
            else:
                self.assertEqual([r["id"] for r in replies], ["same", "same"])
                combined = expected | second["params"]["connections"]
                self.assertCountEqual([success(r)["connections"] for r in replies], [expected, combined])
                expected = combined
            self.assertState(await rpc.observe(), self.host.default, expected | PROBE)

    async def test_broken_output_does_not_hang_shutdown(self):
        reader, writer = os.pipe()
        os.close(reader)
        with os.fdopen(writer, "wb") as pipe:
            process = await asyncio.create_subprocess_exec(
                *self.command,
                cwd=self.host.cwd,
                env=self.host.env,
                stdin=asyncio.subprocess.PIPE,
                stdout=pipe,
                stderr=asyncio.subprocess.PIPE,
            )
        try:
            data = b"".join(encoded(request(i, store_path="end.sqlite")) for i in range(8))
            await asyncio.wait_for(process.communicate(data), TIMEOUT)
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()
