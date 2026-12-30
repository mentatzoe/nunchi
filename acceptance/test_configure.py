"""Black-box configuration, persistence and recovery through nunchi rpc."""

import asyncio
import json
import os
import unittest
from contextlib import contextmanager

from cases import INVALID_NAMES, PAIR, URL, WORK, rejected_calls
from harness import (
    KEY,
    PROBE,
    RpcCase,
    by_id,
    example,
    failure,
    parameter_error,
    request,
    success,
)


BASE = {"work": WORK}
TOML = f"""store_path = "file.sqlite"
[provider]
endpoint = "work"
model = "model-1"
[connections.work]
url = "{URL}"
key_env = "WORK_KEY"
protocol = "anthropic_messages"
workspace_id = "workspace_2"
schema_models = ["model-1"]
"""


def correct_field(call, path, value):
    """Follow the returned JSON Pointer and replace an existing object field."""
    *parents, key = (part.replace("~1", "/").replace("~0", "~") for part in path.split("/")[1:])
    field = call
    for token in parents:
        field = field[token]
    if key not in field:
        raise AssertionError(f"Pointer does not resolve: {path}")
    field[key] = value


@contextmanager
def block_save(path):
    # Reversible obstruction inside the disposable host. Does not depend on UID.
    parked = path.with_name("original")
    path.rename(parked)
    try:
        path.mkdir()
        try:
            yield
        finally:
            path.rmdir()
    finally:
        parked.rename(path)


class Configure(RpcCase):
    async def test_published_exchange_and_process_only_changes(self):
        host = self.host
        case = example("configure")
        expected = case["response"]["result"] | {"store_path": str(host.cwd / "trivia.sqlite")}
        async with self.rpc() as rpc:
            self.assertEqual(success(await rpc.exchange(case["request"])), expected)
            self.assertEqual(await rpc.configure(store_path="trivia.sqlite"), expected)
            async with self.rpc(NUNCHI_STORE=expected["store_path"]) as other:
                self.assertState(await other.observe(), expected["store_path"], PROBE)
        self.assertFalse(host.config.exists())
        self.assertFalse((host.cwd / "trivia.sqlite").exists())
        async with self.rpc() as rpc:
            self.assertState(await rpc.observe(), host.default, PROBE)

    async def test_lazy_store_and_no_fallback(self):
        host = self.host
        blocker = host.cwd / "file"
        blocker.write_bytes(b"not a directory")
        blocked = blocker / "cannot-open.sqlite"
        async with self.rpc() as rpc:
            self.assertState(await rpc.configure(store_path=str(blocked)), blocked, {})
            self.assertState(await rpc.observe(), blocked, PROBE)
        self.assertEqual(blocker.read_bytes(), b"not a directory")
        self.assertFalse(host.default.exists())

    async def test_save_relative_restart_elsewhere_and_override(self):
        host = self.host
        path = host.cwd / "trivia.sqlite"
        other = host.root / "other"
        other.mkdir()
        async with self.rpc() as rpc:
            call = example("variants/save-store")["request"]
            self.assertState(success(await rpc.exchange(call)), path, {})
            self.assertEqual(host.saved()["store_path"], str(path))
            self.assertState(await rpc.configure(store_path="transient"), host.cwd / "transient", {})
        async with self.rpc(cwd=other) as rpc:
            self.assertState(await rpc.observe(), path, PROBE)
        async with self.rpc(cwd=other, NUNCHI_STORE="temporary.sqlite") as rpc:
            self.assertState(await rpc.observe(), other / "temporary.sqlite", PROBE)
        self.assertEqual(host.saved()["store_path"], str(path))
        self.assertFalse(path.exists())
        self.assertEqual(list(other.glob("*.sqlite*")), [])

    async def test_named_without_default_by_all_sources(self):
        host = self.host
        case = example("variants/connections")
        definitions = case["response"]["result"]["connections"]
        env = {"PERSONAL_CHAT_KEY": KEY, "WORK_CHAT_KEY": KEY + "_SECOND"}
        async with self.rpc(NUNCHI_STORE="trivia.sqlite", **env) as rpc:
            self.assertState(
                success(await rpc.exchange(case["request"])), host.cwd / "trivia.sqlite", definitions
            )
        self.assertEqual(host.saved().get("connections"), definitions)
        self.assertNotIn("store_path", host.saved())
        async with self.rpc() as rpc:
            self.assertState(await rpc.configure(store_path="s"), host.cwd / "s", definitions)
        clean = self.new_host()
        async with self.rpc(clean, NUNCHI_CONNECTIONS=json.dumps(definitions)) as rpc:
            self.assertState(await rpc.configure(store_path="s"), clean.cwd / "s", definitions)
        host.check_files()
        clean.check_files()

    async def test_protocols_and_selection_without_credentials(self):
        case = example("variants/connection-protocols")
        connections = case["response"]["result"]["connections"]
        async with self.rpc() as rpc:
            self.assertState(
                success(await rpc.exchange(case["request"])),
                self.host.default,
                connections,
                case["response"]["result"]["provider"],
            )
            # These include distinct names sharing a gateway. Missing credentials
            # only matter when a judge eventually uses the selected pair.
            for endpoint in (*connections, connections["analysis"]["url"]):
                with self.subTest(endpoint=endpoint):
                    pair = {"endpoint": endpoint, "model": "same-model"}
                    result = await rpc.configure(provider=pair)
                    self.assertState(result, self.host.default, connections, pair)
                    self.assertState(
                        await rpc.configure(connections=connections),
                        self.host.default,
                        connections,
                        pair,
                    )

    async def test_whole_entry_replacement_and_selective_persistence(self):
        host = self.host
        host.write(TOML + '\n[connections.sibling]\nurl = "https://sibling.example"\n')
        sibling = {"sibling": {"url": "https://sibling.example"}}
        overlay = {
            "work": {"url": "https://other.example/v2"},
            "temporary": {"url": "https://volatile.example", "schema_models": []},
        }
        active = {"endpoint": "temporary", "model": "volatile"}
        kept = {"keep": {"url": "https://save.example", "key_env": "OTHER_KEY"}}
        async with self.rpc(
            NUNCHI_STORE="env.sqlite",
            NUNCHI_CONNECTIONS=json.dumps(overlay),
            NUNCHI_ENDPOINT=active["endpoint"],
            NUNCHI_MODEL=active["model"],
            WORK_KEY=KEY,
            OTHER_KEY=KEY + "_OTHER",
        ) as rpc:
            path = host.cwd / "env.sqlite"
            self.assertState(
                await rpc.configure(connections=kept, save=True), path, sibling | overlay | kept, active
            )
            self.assertEqual(host.saved()["connections"], sibling | BASE | kept)
            self.assertEqual(host.saved()["provider"], PAIR)
            self.assertEqual(host.saved()["store_path"], "file.sqlite")
            self.assertState(
                await rpc.configure(connections=BASE), path, sibling | overlay | kept | BASE, active
            )
            replacement = {"work": {"url": "https://replacement.example/v1"}}
            final = sibling | overlay | kept | replacement
            self.assertState(await rpc.configure(connections=replacement, save=True), path, final, active)
            self.assertEqual(host.saved()["connections"], sibling | kept | replacement)
            pair = {"endpoint": "keep", "model": "changed"}
            self.assertState(await rpc.configure(provider=pair, save=True), path, final, pair)
            self.assertEqual(host.saved()["store_path"], "file.sqlite")
            self.assertEqual(host.saved()["provider"], pair)
            self.assertState(
                await rpc.configure(store_path="final.sqlite", save=True),
                host.cwd / "final.sqlite",
                final,
                pair,
            )
        async with self.rpc() as rpc:
            self.assertState(
                await rpc.observe(), host.cwd / "final.sqlite", sibling | kept | replacement | PROBE, pair
            )
        host.check_files()

    async def test_rejections_are_atomic_and_correctable(self):
        host = self.host
        host.write(TOML)
        previous = host.saved()
        original = host.config.read_bytes()
        async with self.rpc(WORK_KEY=KEY) as rpc:
            # Distinct in-memory values catch rollback to disk instead of to the active state.
            active = {"endpoint": "work", "model": "active"}
            await rpc.configure(store_path="live.sqlite", provider=active)
            for index, (params, pointer, reason) in enumerate(rejected_calls()):
                with self.subTest(case=index, pointer=pointer):
                    call = request(index, **params)
                    reply = await rpc.exchange(call)
                    parameter_error(reply, pointer, reason)
                    self.assertEqual(host.config.read_bytes(), original)
                    self.assertState(await rpc.observe(), host.cwd / "live.sqlite", BASE | PROBE, active)
            corrected = {"endpoint": "work", "model": "fixed"}
            self.assertState(
                await rpc.configure(provider=corrected, save=True),
                host.cwd / "live.sqlite",
                BASE | PROBE,
                corrected,
            )
        self.assertEqual(host.saved(), previous | {"provider": corrected})
        host.check_files()

    async def test_rejected_name_or_url_is_private_and_correctable(self):
        # A rejected name points to the container. A valid name must be
        # preserved and escaped when the rejected value is a field below it.
        good = {"work/eu~1": {"url": URL}}
        cases = [("name", None), ("url", None)] + [("name", name) for name in INVALID_NAMES]
        for variant, name in cases:
            with self.subTest(variant=variant, name=name):
                host = self.new_host()
                host.write(TOML)
                original = host.config.read_bytes()
                case = example(f"variants/invalid-connection-{variant}")
                call = case["request"]
                if name is not None:
                    call["params"]["connections"] = {name: WORK}
                rejected = tuple(call["params"]["connections"]) if variant == "name" else ()
                async with self.rpc(host) as rpc:
                    await rpc.configure(store_path="live.sqlite")
                    reply = await rpc.exchange(call)
                    self.assertEqual(failure(reply, -32602), case["response"]["error"]["data"])
                    self.assertEqual(host.config.read_bytes(), original)
                    self.assertState(await rpc.observe(), host.cwd / "live.sqlite", BASE | PROBE, PAIR)
                    async with self.rpc(host) as restarted:
                        self.assertState(
                            await restarted.observe(),
                            host.config.parent / "file.sqlite",
                            BASE | PROBE,
                            PAIR,
                        )
                    correct_field(call, reply["error"]["data"]["path"], URL if variant == "url" else good)
                    retry = success(await rpc.exchange(call))
                    self.assertState(retry, host.cwd / "live.sqlite", BASE | PROBE | good, PAIR)
                for key in rejected:
                    if key:
                        self.assertNotIn(key, json.dumps(reply))
                        self.assertNotIn(key, rpc.stderr)
                self.assertEqual(host.saved()["connections"], BASE | good)
                host.check_files(*rejected)

    async def test_published_failures_and_retry_at_escaped_pointer(self):
        host = self.host
        host.write(TOML)
        original = host.config.read_bytes()
        async with self.rpc() as rpc:
            await rpc.configure(store_path="live.sqlite")
            for name in ("unsafe-provider", "incomplete-provider"):
                case = example("variants/" + name)
                reply = await rpc.exchange(case["request"])
                expected = case["response"]["error"]
                self.assertEqual(failure(reply, expected["code"]), expected["data"])
                self.assertEqual(host.config.read_bytes(), original)
                self.assertState(await rpc.observe(), host.cwd / "live.sqlite", BASE | PROBE, PAIR)
            name = "a/b~c"
            params = {"connections": {name: {"url": URL, "key_env": "not-valid!"}}, "save": True}
            path = "/params/connections/a~1b~0c/key_env"
            reason = parameter_error(await rpc.exchange(request(1, **params)), path)
            await rpc.send([request(2, **params)])
            again = by_id(await rpc.receive(), 2)[2]
            parameter_error(again, path, reason)
            self.assertEqual(host.saved()["connections"], BASE)
            self.assertState(await rpc.observe(), host.cwd / "live.sqlite", BASE | PROBE, PAIR)
            corrected = request(3, **params)
            correct_field(corrected, path, "NOW_VALID")
            result = success(await rpc.exchange(corrected))
            self.assertEqual(result["connections"][name]["key_env"], "NOW_VALID")
        host.check_files()
        self.assertEqual(host.saved()["connections"], BASE | params["connections"])

    async def test_save_failure_preserves_active_and_saved_values(self):
        host = self.host
        host.write(TOML)
        saved = host.saved()
        async with self.rpc() as rpc:
            await rpc.configure(store_path="live.sqlite")
            with block_save(host.config):
                failed = await rpc.exchange(example("variants/save-failed")["request"])
                data = failure(failed, 1004)
                self.assertEqual((data["code"], data["part"]), ("storage_unavailable", "configure"))
            self.assertState(await rpc.observe(), host.cwd / "live.sqlite", BASE | PROBE, PAIR)
        self.assertEqual(host.saved(), saved)
        async with self.rpc() as rpc:
            self.assertState(await rpc.observe(), host.config.parent / "file.sqlite", BASE | PROBE, PAIR)

    @unittest.skipIf(os.name == "nt", "POSIX mode bits required")
    async def test_existing_read_only_file_cannot_be_partially_saved(self):
        host = self.host
        host.write(TOML)
        saved = host.saved()
        async with self.rpc() as rpc:
            await rpc.configure(store_path="live.sqlite")
            host.config.chmod(0o400)
            host.config.parent.chmod(0o500)
            try:
                if os.access(host.config.parent, os.W_OK) or os.access(host.config, os.W_OK):
                    self.skipTest("Account bypasses write permission bits")
                failure(
                    await rpc.exchange(
                        request(
                            4,
                            store_path="denied.sqlite",
                            connections=PROBE,
                            save=True,
                            provider={"endpoint": "observe", "model": "denied"},
                        )
                    ),
                    1004,
                )
            finally:
                host.config.parent.chmod(0o700)
                host.config.chmod(0o600)
            self.assertState(await rpc.configure(connections=BASE), host.cwd / "live.sqlite", BASE, PAIR)
        self.assertEqual(host.saved(), saved)
        async with self.rpc() as rpc:
            self.assertState(await rpc.observe(), host.config.parent / "file.sqlite", BASE | PROBE, PAIR)

    async def test_serialised_saves_preserve_both_independent_changes(self):
        host = self.host
        a, b = BASE, {"other": {"url": "https://other.example/v1"}}
        async with self.rpc() as rpc:
            await rpc.send(request(1, connections=a, save=True), request(2, connections=b, save=True))
            results = by_id([await rpc.receive(), await rpc.receive()], 1, 2)
            states = tuple(success(results[i])["connections"] for i in (1, 2))
            self.assertIn(states, [(a, a | b), (a | b, b)])
            self.assertState(await rpc.observe(), host.default, a | b | PROBE)
        self.assertEqual(host.saved()["connections"], a | b)
        async with self.rpc() as rpc:
            self.assertState(await rpc.observe(), host.default, a | b | PROBE)

    async def test_no_provider_contact_during_configuration(self):
        # A reachable local listener makes an unsolicited probe observable.
        contacted = asyncio.Event()

        def reject(reader, writer):
            contacted.set()
            writer.close()

        async with await asyncio.start_server(reject, "127.0.0.1", 0) as server:
            port = server.sockets[0].getsockname()[1]
            local = {"work": {"url": f"http://127.0.0.1:{port}/v1", "key_env": "WORK_KEY"}}
            async with self.rpc(WORK_KEY=KEY) as rpc:
                self.assertState(
                    await rpc.configure(connections=local, provider=PAIR, save=True),
                    self.host.default,
                    local,
                    PAIR,
                )
            async with self.rpc(WORK_KEY=KEY + "_2") as rpc:
                self.assertState(await rpc.observe(), self.host.default, local | PROBE, PAIR)
            self.assertFalse(contacted.is_set())
        self.host.check_files()
