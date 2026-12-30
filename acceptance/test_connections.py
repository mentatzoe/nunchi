"""Offline connection-resolution sequences from the evaluation guide."""

import asyncio
import json

from harness import PROBE, RpcCase, example, request, success


def params(name):
    return example("variants/" + name)["request"]["params"]


CHAT = params("temporary-connection")["connections"]
NAMED = params("select-name")["provider"]
BY_URL = params("select-url")["provider"]
MOVE = params("default-loses-connection")["connections"]
SECOND = {"other": {"url": BY_URL["endpoint"], "protocol": "responses"}}
OTHER = {"backup": {"url": "https://backup.example/v1"}}
BACKUP = {"endpoint": "backup", "model": "fallback-model"}


class ConnectionResolution(RpcCase):
    async def assertRestart(self, host, definitions, provider=None, **env):
        async with self.rpc(host, **env) as fresh:
            self.assertState(await fresh.observe(), host.default, definitions | PROBE, provider)

    def assertSaved(self, host, definitions, provider):
        saved = host.saved()
        self.assertEqual(saved["provider"], provider)
        self.assertEqual(saved.get("connections", {}), definitions)
        self.assertNotIn("store_path", saved)

    async def test_unknown_name_and_url_with_and_without_default(self):
        missing = params("unknown-connection")["provider"]
        for selector in (missing["endpoint"], "https://unregistered.example/v1"):
            for working in (False, True):
                with self.subTest(endpoint=selector, working=working):
                    host = self.new_host()
                    definitions, pair = (CHAT, NAMED) if working else ({}, None)
                    async with self.rpc(host) as rpc:
                        if working:
                            await rpc.configure(**params("persist-connection"))
                            self.assertSaved(host, CHAT, NAMED)
                        active = await rpc.configure(store_path="temporary")
                        self.assertState(active, host.cwd / "temporary", definitions, pair)
                        await self.assertConnectionRejected(
                            host,
                            rpc,
                            active,
                            "unknown_connection",
                            provider=missing | {"endpoint": selector},
                            save=True,
                        )
                        if not working:
                            self.assertFalse(host.config.exists())
                        await self.assertRestart(host, definitions, pair)
                        retry = await rpc.configure(**params("persist-connection"))
                        self.assertState(retry, host.cwd / "temporary", CHAT | PROBE, NAMED)
                    self.assertSaved(host, CHAT, NAMED)

    async def test_shared_gateway_requires_name_and_preserves_protocols(self):
        host = self.host
        gateway = params("connection-protocols")
        definitions = gateway["connections"]
        # Keep another working selection so that a guessed protocol is visible.
        previous = NAMED | {"endpoint": "analysis"}
        async with self.rpc() as rpc:
            await rpc.configure(connections=definitions, provider=previous, save=True)
            self.assertSaved(host, definitions, previous)
            active = await rpc.configure(store_path="temporary")
            self.assertState(active, host.cwd / "temporary", definitions, previous)
            await self.assertConnectionRejected(
                host, rpc, active, "ambiguous_connection", **params("ambiguous-connection")
            )
            await self.assertRestart(host, definitions, previous)
            retry = await rpc.configure(**params("select-name"), save=True)
            self.assertState(retry, host.cwd / "temporary", definitions | PROBE, NAMED)
        self.assertSaved(host, definitions, NAMED)
        await self.assertRestart(host, definitions, NAMED)

    async def test_url_default_requires_exactly_one_match_after_replacement(self):
        for change, reason in ((MOVE, "unknown_connection"), (SECOND, "ambiguous_connection")):
            for save in (False, True):
                with self.subTest(reason=reason, save=save):
                    host = self.new_host()
                    async with self.rpc(host) as rpc:
                        selected = await rpc.configure(connections=CHAT, provider=BY_URL, save=True)
                        self.assertState(selected, host.default, CHAT, BY_URL)
                        self.assertSaved(host, CHAT, BY_URL)
                        active = await rpc.configure(store_path="temporary")
                        self.assertState(active, host.cwd / "temporary", CHAT, BY_URL)
                        await self.assertConnectionRejected(
                            host, rpc, active, reason, connections=change, save=save
                        )
                        await self.assertRestart(host, CHAT, BY_URL)
                        retry = await rpc.configure(connections=change, provider=NAMED, save=True)
                        self.assertState(retry, host.cwd / "temporary", CHAT | change | PROBE, NAMED)
                    self.assertSaved(host, CHAT | change, NAMED)
                    await self.assertRestart(host, CHAT | change, NAMED)

    async def test_named_default_follows_replacement(self):
        host = self.host
        async with self.rpc() as rpc:
            self.assertState(await rpc.configure(**params("persist-connection")), host.default, CHAT, NAMED)
            self.assertState(await rpc.configure(connections=MOVE, save=True), host.default, MOVE, NAMED)
        self.assertSaved(host, MOVE, NAMED)
        await self.assertRestart(host, MOVE, NAMED)

    async def test_saving_selection_cannot_rely_on_a_temporary_definition(self):
        for existing in (False, True):
            with self.subTest(existing=existing):
                host = self.new_host()
                definitions, pair = (OTHER, BACKUP) if existing else ({}, None)
                env = {}
                if existing:
                    # A higher-priority default must not hide an invalid saved selection.
                    env = {"NUNCHI_ENDPOINT": "backup", "NUNCHI_MODEL": BACKUP["model"]}
                    async with self.rpc(host) as setup:
                        await setup.configure(connections=OTHER, provider=BACKUP, save=True)
                    self.assertSaved(host, OTHER, BACKUP)
                async with self.rpc(host, **env) as rpc:
                    await rpc.configure(**params("temporary-connection"))
                    active = await rpc.configure(store_path="temporary")
                    self.assertState(active, host.cwd / "temporary", definitions | CHAT, pair)
                    await self.assertConnectionRejected(
                        host, rpc, active, "session_only_connection", **params("session-only-connection")
                    )
                    if not existing:
                        self.assertFalse(host.config.exists())
                    await self.assertRestart(host, definitions, pair, **env)
                    retry = await rpc.configure(**params("persist-connection"))
                    self.assertState(retry, host.cwd / "temporary", definitions | CHAT | PROBE, NAMED)
                self.assertSaved(host, definitions | CHAT, NAMED)
                await self.assertRestart(host, definitions | CHAT, NAMED)
                if existing:
                    await self.assertRestart(host, definitions | CHAT, BACKUP, **env)

    async def test_environment_definition_can_support_saved_selection_without_copying(self):
        host = self.host
        env = {"NUNCHI_CONNECTIONS": json.dumps(CHAT)}
        async with self.rpc(**env) as rpc:
            result = await rpc.configure(**params("session-only-connection"))
            self.assertState(result, host.default, CHAT, NAMED)
        self.assertSaved(host, {}, NAMED)
        await self.assertRestart(host, CHAT, NAMED, **env)

    async def test_environment_default_cannot_mask_loss_of_saved_binding(self):
        env = {"NUNCHI_ENDPOINT": "backup", "NUNCHI_MODEL": BACKUP["model"]}
        for change, reason in ((MOVE, "unknown_connection"), (SECOND, "ambiguous_connection")):
            with self.subTest(reason=reason):
                host = self.new_host()
                async with self.rpc(host) as setup:
                    await setup.configure(connections=CHAT | OTHER, provider=BY_URL, save=True)
                self.assertSaved(host, CHAT | OTHER, BY_URL)
                async with self.rpc(host, **env) as rpc:
                    active = await rpc.configure(store_path="temporary")
                    self.assertState(active, host.cwd / "temporary", CHAT | OTHER, BACKUP)
                    await self.assertConnectionRejected(
                        host, rpc, active, reason, connections=change, save=True
                    )
                    await self.assertRestart(host, CHAT | OTHER, BACKUP, **env)
                await self.assertRestart(host, CHAT | OTHER, BY_URL)

    async def test_save_rechecks_the_file_after_another_process_changes_it(self):
        host = self.host
        async with self.rpc() as first:
            await first.configure(**params("persist-connection"))
            active = await first.configure(store_path="temporary")
            self.assertState(active, host.cwd / "temporary", CHAT, NAMED)
            async with self.rpc() as second:
                await second.configure(provider=BY_URL, save=True)
            self.assertSaved(host, CHAT, BY_URL)
            # Moving chat is legal for the first process's named default but
            # would invalidate the URL just saved by the second process.
            await self.assertConnectionRejected(
                host, first, active, "unknown_connection", connections=MOVE, save=True
            )
        await self.assertRestart(host, CHAT, BY_URL)

    async def test_concurrent_saves_cannot_create_an_ambiguous_default(self):
        # Each patch is valid against the starting file. Whichever is committed
        # first makes the other invalid. Ordering is deliberately unconstrained.
        host = self.host
        async with self.rpc() as setup:
            await setup.configure(**params("persist-connection"))
        async with self.rpc() as a, self.rpc() as b:
            for rpc in (a, b):
                self.assertState(
                    await rpc.configure(store_path="temporary"), host.cwd / "temporary", CHAT, NAMED
                )
            select = request("select", provider=BY_URL, save=True)
            add = request("add", connections=SECOND, save=True)
            selected, added = await asyncio.gather(a.exchange(select), b.exchange(add))
            if "result" in selected:
                definitions, pair = CHAT, BY_URL
                winner, loser, rejected, losing_call = selected, b, added, add
            else:
                definitions, pair = CHAT | SECOND, NAMED
                winner, loser, rejected, losing_call = added, a, selected, select
            self.assertState(success(winner), host.cwd / "temporary", definitions, pair)
            self.assertConnectionError(rejected, "ambiguous_connection", losing_call["params"])
            self.assertState(await loser.observe(), host.cwd / "temporary", CHAT | PROBE, NAMED)
        self.assertSaved(host, definitions, pair)
        await self.assertRestart(host, definitions, pair)
