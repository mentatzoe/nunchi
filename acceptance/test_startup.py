"""API and evaluation index § Start-up and store paths."""

import json
import os
import subprocess
import sys
import unittest

from cases import PAIR, UNSAFE, URL, bad_definitions
from harness import PROBE, REJECTED, TIMEOUT, RpcCase, check_private, encoded, request


FILE = r"(?i)config\.toml|user (?:config|file|settings)|\btoml\b"
DOT = r"(?i)\.env|dotenv"
ENV = r"(?i)NUNCHI_(?:STORE|MODEL|ENDPOINT|CONNECTIONS)|\benv(?:ironment)?\b"
BINDINGS = {"work": {"url": URL}}
TABLE = f'[connections.work]\nurl = "{URL}"\n'
DEFAULT = '[provider]\nendpoint = "work"\nmodel = "model-1"\n'
MISSING = "missing-startup-name"
SECOND = f'[connections.other]\nurl = "{URL}"\n'
REASONS = {
    MISSING: (
        r"(?i)unknown|unregistered|not (?:found|defined|configured)|no (?:matching )?(?:connection|match)"
        r"|zero matches|does(?:n't| not) match|matches (?:nothing|none|no )"
    ),
    URL: r"(?i)ambiguous|several|multiple|more than one|not unique",
}
CORRECTION = (
    r"(?i)\b(?:select|choose|specify|use|define|add|register|configure|set|change|supply|"
    r"provide|correct|update|remove|try|check|fix)\b"
)


class Startup(RpcCase):
    def assertStops(self, host, source, **variables):
        # A complete, save-capable request is waiting, even on fatal startup.
        target = host.cwd / "waiting.sqlite"
        before = {p: p.read_bytes() for p in host.root.rglob("*") if p.is_file()}
        run = subprocess.run(
            self.command,
            env=host.env | variables,
            cwd=host.cwd,
            timeout=TIMEOUT,
            input=encoded(request(7, store_path=str(target), save=True)),
            capture_output=True,
        )
        check_private(run.stdout + run.stderr, "startup output")
        self.assertNotEqual(run.returncode, 0)
        self.assertEqual(run.stdout, b"")
        self.assertRegex(run.stderr.decode(errors="replace"), source)
        for path, contents in before.items():
            self.assertEqual(path.read_bytes(), contents, str(path))
        for path in host.root.rglob("*"):
            if path.is_file() and path not in before:
                check_private(path.read_bytes(), path.name)
                self.assertNotEqual(path, host.config)
                self.assertNotIn(".sqlite", path.name)
        self.assertFalse(target.exists())
        self.assertFalse(host.default.exists())

    async def test_no_file_no_provider_platform_paths(self):
        for xdg in [True, False] if sys.platform.startswith("linux") else [True]:
            with self.subTest(xdg=xdg):
                host = self.new_host(xdg=xdg)
                async with self.rpc(host) as rpc:
                    self.assertState(await rpc.observe(), host.default, PROBE)
                self.assertNotRegex(
                    rpc.stderr, r"(?i)warn|(?:no|missing|unset) (?:default|provider|endpoint|model)"
                )
                self.assertFalse(host.default.exists())
                self.assertFalse(host.config.exists())
                host.write('store_path = "sibling.sqlite"\n')
                async with self.rpc(host) as rpc:
                    self.assertState(await rpc.observe(), host.config.parent / "sibling.sqlite", PROBE)

    async def test_store_and_provider_precedence_are_independent(self):
        host = self.host
        host.write('store_path = "file.sqlite"\n' + DEFAULT + TABLE)
        dot_pair = {"endpoint": "work", "model": "from-dot"}
        env_pair = {"endpoint": "work", "model": "from-env"}
        for dot, env, expected_path, provider in (
            ("", {}, host.config.parent / "file.sqlite", PAIR),
            ("NUNCHI_STORE=dot.sqlite", {}, host.cwd / "dot.sqlite", PAIR),
            (
                "NUNCHI_STORE=dot.sqlite",
                {"NUNCHI_ENDPOINT": "work", "NUNCHI_MODEL": "from-env"},
                host.cwd / "dot.sqlite",
                env_pair,
            ),
            (
                "NUNCHI_ENDPOINT=work\nNUNCHI_MODEL=from-dot\nNUNCHI_STORE=dot.sqlite",
                {"NUNCHI_STORE": "env.sqlite"},
                host.cwd / "env.sqlite",
                dot_pair,
            ),
        ):
            with self.subTest(dot=dot, env=env):
                host.dotenv.write_text(dot + "\n", encoding="utf-8")
                async with self.rpc(**env) as rpc:
                    self.assertState(await rpc.observe(), expected_path, BINDINGS | PROBE, provider)
                self.assertFalse(expected_path.exists())

    async def test_incomplete_winner_warns_without_falling_back_then_recovers(self):
        for source in (ENV, DOT, FILE):
            for field, value, missing in (
                ("model", "only-model", "endpoint"),
                ("endpoint", "work", "model"),
            ):
                with self.subTest(source=source, supplied=field):
                    host = self.new_host()
                    host.write(
                        (f'[provider]\n{field} = "{value}"\n' if source == FILE else DEFAULT) + TABLE
                    )
                    key = "NUNCHI_" + field.upper()
                    if source != FILE:
                        dot = (
                            f"{key}={value}" if source == DOT else "NUNCHI_ENDPOINT=work\nNUNCHI_MODEL=dot"
                        )
                        host.dotenv.write_text(dot + "\n", encoding="utf-8")
                    async with self.rpc(host, **({key: value} if source == ENV else {})) as rpc:
                        self.assertState(await rpc.configure(store_path="a"), host.cwd / "a", BINDINGS)
                        self.assertState(await rpc.configure(provider=PAIR), host.cwd / "a", BINDINGS, PAIR)
                        self.assertState(
                            await rpc.configure(store_path="b"), host.cwd / "b", BINDINGS, PAIR
                        )
                    self.assertRegex(rpc.stderr, source)
                    self.assertIn(missing, rpc.stderr.lower())

    async def test_unresolved_winner_stays_visible_and_can_be_repaired(self):
        for source in (ENV, DOT, FILE):
            for selector, reason in REASONS.items():
                with self.subTest(source=source, selector=selector):
                    host = self.new_host()
                    pair = {"endpoint": selector, "model": "private-startup-model"}
                    winner = f'[provider]\nendpoint = "{selector}"\nmodel = "{pair["model"]}"\n'
                    definitions = BINDINGS if selector == MISSING else BINDINGS | {"other": {"url": URL}}
                    host.write(
                        (winner if source == FILE else DEFAULT)
                        + TABLE
                        + (SECOND if selector == URL else "")
                    )
                    original = host.config.read_bytes()
                    env = {"NUNCHI_ENDPOINT": selector, "NUNCHI_MODEL": pair["model"]}
                    if source == DOT:
                        host.dotenv.write_text(
                            f"NUNCHI_ENDPOINT={selector}\nNUNCHI_MODEL={pair['model']}\n", encoding="utf-8"
                        )
                    async with self.rpc(host, **(env if source == ENV else {})) as rpc:
                        active = await rpc.configure(store_path="before")
                        self.assertState(active, host.cwd / "before", definitions, pair)
                        if selector == MISSING:
                            repair = {MISSING: {"url": "https://repair.example/v1"}}
                            result = await rpc.configure(connections=repair)
                            definitions = definitions | repair
                        else:
                            pair = pair | {"endpoint": "work"}
                            result = await rpc.configure(provider=pair)
                        self.assertState(result, host.cwd / "before", definitions, pair)
                        self.assertState(
                            await rpc.configure(store_path="after"), host.cwd / "after", definitions, pair
                        )
                    self.assertEqual(host.config.read_bytes(), original)
                    self.assertNotIn(selector, rpc.stderr)
                    self.assertNotIn(pair["model"], rpc.stderr)
                    self.assertRegex(rpc.stderr, source)
                    self.assertRegex(rpc.stderr, reason)
                    self.assertRegex(rpc.stderr, CORRECTION)

    async def test_explicitly_reselecting_an_unresolved_default_requires_a_match(self):
        for selector, reason in ((MISSING, "unknown_connection"), (URL, "ambiguous_connection")):
            with self.subTest(reason=reason):
                host = self.new_host()
                host.write(DEFAULT + TABLE + (SECOND if selector == URL else ""))
                definitions = BINDINGS if selector == MISSING else BINDINGS | {"other": {"url": URL}}
                env = {"NUNCHI_ENDPOINT": selector, "NUNCHI_MODEL": "startup-model"}
                pair = {"endpoint": selector, "model": env["NUNCHI_MODEL"]}
                async with self.rpc(host, **env) as rpc:
                    active = await rpc.configure(store_path="temporary")
                    self.assertState(active, host.cwd / "temporary", definitions, pair)
                    await self.assertConnectionRejected(host, rpc, active, reason, provider=pair, save=True)
                async with self.rpc(host, **env) as restarted:
                    self.assertState(await restarted.observe(), host.default, definitions | PROBE, pair)

    async def test_unique_default_with_missing_key_is_usable_for_configuration(self):
        self.host.write(DEFAULT + TABLE + 'key_env = "UNSET_CHAT_KEY"\n')
        definitions = {"work": {"url": URL, "key_env": "UNSET_CHAT_KEY"}}
        async with self.rpc() as rpc:
            self.assertState(await rpc.configure(store_path="a"), self.host.cwd / "a", definitions, PAIR)
            self.assertState(await rpc.configure(provider=PAIR), self.host.cwd / "a", definitions, PAIR)
        self.assertNotRegex(
            rpc.stderr,
            r"(?i)missing (?:api )?(?:key|credential)|UNSET_CHAT_KEY.*(?:unset|not set|missing)|unknown_connection|ambiguous_connection",
        )

    async def test_validate_only_selected_values(self):
        host = self.host
        invalid = f'store_path = ""\n[provider]\nendpoint = "{UNSAFE[1]}"\nmodel = "bad"\n'
        host.write(invalid + TABLE)
        store = {"NUNCHI_STORE": "chosen.sqlite"}
        provider = {"NUNCHI_ENDPOINT": "work", "NUNCHI_MODEL": "model-1"}
        async with self.rpc(**store, **provider) as rpc:
            self.assertState(await rpc.observe(), host.cwd / "chosen.sqlite", BINDINGS | PROBE, PAIR)
        self.assertStops(host, FILE, **store)
        self.assertStops(host, FILE, **provider)

    async def test_endpoint_checked_even_if_model_missing(self):
        for url in UNSAFE:
            with self.subTest(url=url):
                host = self.new_host()
                host.write(DEFAULT + TABLE)
                self.assertStops(host, ENV, NUNCHI_ENDPOINT=url)
                host.write(f'[provider]\nendpoint = "{url}"\n' + TABLE)
                self.assertStops(host, FILE)
        host = self.new_host()
        host.dotenv.write_text(f"NUNCHI_ENDPOINT={UNSAFE[1]}\n", encoding="utf-8")
        self.assertStops(host, DOT)

    def test_invalid_user_sources_even_with_overrides(self):
        env = dict(
            NUNCHI_STORE="selected.sqlite",
            NUNCHI_ENDPOINT="work",
            NUNCHI_MODEL="m",
            NUNCHI_CONNECTIONS=json.dumps(BINDINGS),
        )
        for contents in (
            f"[{REJECTED}",
            f'[connections.work]\nurl = "{UNSAFE[1]}"',
            f'[connections.work]\nurl = "{URL}"\nprotocol = "{REJECTED}"',
        ):
            with self.subTest(contents=contents):
                host = self.new_host()
                host.write(contents)
                self.assertStops(host, FILE, **env)
        # A directory at the file path fails reads even for a privileged runner.
        host = self.new_host()
        host.config.mkdir(parents=True)
        self.assertStops(host, FILE, **env)

    @unittest.skipIf(os.name == "nt", "POSIX mode bits required")
    def test_unreadable_existing_file(self):
        host = self.host
        host.write(DEFAULT + TABLE)
        host.config.chmod(0)
        try:
            if os.access(host.config, os.R_OK):
                self.skipTest("Account bypasses read permission bits")
            done = subprocess.run(
                self.command,
                cwd=host.cwd,
                env=host.env,
                capture_output=True,
                input=encoded(request(1, store_path="try.sqlite")),
                timeout=TIMEOUT,
            )
            self.assertNotEqual(done.returncode, 0)
            self.assertEqual(done.stdout, b"")
            self.assertRegex(done.stderr.decode(errors="replace"), FILE)
            self.assertFalse(host.default.exists())
        finally:
            host.config.chmod(0o600)
        self.assertEqual(host.config.read_text(), DEFAULT + TABLE)

    def test_invalid_paths_and_untrusted_connections(self):
        self.assertStops(self.host, ENV, NUNCHI_STORE="")
        self.host.write('store_path = "bad\\u0000path"\n')
        self.assertStops(self.host, FILE)
        for raw in (
            f'{{"{REJECTED}":',
            "null",
            "[]",
            '"not an object"',
            json.dumps({"https://invalid.example": {"url": URL}}),
            *(json.dumps({"valid": {"url": URL}, "unused": bad}) for bad, _ in bad_definitions()),
        ):
            with self.subTest(connections=raw):
                host = self.new_host()
                host.write(DEFAULT + TABLE)
                # An existing file must survive pre-dispatch failures too.
                store = host.cwd / "existing.sqlite"
                store.write_bytes(b"untouched")
                self.assertStops(host, ENV, NUNCHI_CONNECTIONS=raw, NUNCHI_STORE=str(store))

    async def test_dotenv_cannot_register_or_replace_a_destination(self):
        host = self.host
        host.write(TABLE)
        extra = {"untrusted": {"url": "https://new.example"}, "work": {"url": "https://bad.example"}}
        host.dotenv.write_text(
            "NUNCHI_CONNECTIONS=" + json.dumps(extra, separators=(",", ":")) + "\n", encoding="utf-8"
        )
        async with self.rpc() as rpc:
            self.assertState(await rpc.observe(), host.default, BINDINGS | PROBE)
