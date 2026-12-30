"""Configuration sources, their precedence and the conditions that prevent start-up."""

import json
import os
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Thread
from unittest import mock

from support import Case, call

from nunchi import cli
from nunchi.configuration import StartupError, load

LOCAL = {"url": "http://localhost:11434/v1"}
GATEWAY = {"url": "https://gateway.example/v1", "key_env": "GATEWAY_KEY"}
PAIR = {"endpoint": "a", "model": "m"}
SECRET = "EXAMPLE_ONLY"
UNSAFE = f"https://user:{SECRET}@gateway.example/v1"
BOTH = {"NUNCHI_ENDPOINT": "a", "NUNCHI_MODEL": "m"}
DEFINED = {"NUNCHI_CONNECTIONS": json.dumps({"a": LOCAL})}


class Startup(Case):
    WAITING = call(1, store_path="store.sqlite", save=True)

    def refused(self, *named, **env):
        """Start with a request waiting. Expect no reply, no change and a named source."""
        before = self.host.files()
        outcome = self.host.run(self.WAITING, **env)
        self.check_refused(outcome, named)
        self.assertEqual(self.host.files(), before)
        return outcome.stderr

    def check_refused(self, outcome, named):
        self.assertEqual((outcome.status, outcome.stdout), (2, b""))
        for text in named:
            self.assertIn(text, outcome.stderr)
        self.assertNotIn(SECRET, outcome.stderr)
        self.assertNotIn("Traceback", outcome.stderr)

    def started(self, **env):
        result, diagnostics = super().started(**env)
        self.assertNotIn(SECRET, diagnostics)
        return result, diagnostics


class Defaults(Startup):
    def test_no_sources(self):
        result, diagnostics = self.started()
        self.assertEqual(result, {"store_path": str(self.host.default_store), "provider": None,
                                  "connections": {}})
        self.assertEqual(diagnostics, "")
        self.assertEqual(self.host.files(), set())

    @unittest.skipIf(sys.platform in ("darwin", "win32"), "Only Linux uses the XDG directories")
    def test_xdg_directories(self):
        data, config = self.host.root / "data", self.host.root / "config"
        self.assertEqual(self.started(XDG_DATA_HOME=str(data))[0]["store_path"],
                         str(data / "nunchi" / "nunchi.sqlite"))
        (config / "nunchi").mkdir(parents=True)
        (config / "nunchi" / "config.toml").write_text('store_path = "/a.sqlite"')
        self.assertEqual(self.started(XDG_CONFIG_HOME=str(config))[0]["store_path"], "/a.sqlite")
        # The XDG specification says to ignore relative and empty values.
        for value in ("relative", ""):
            self.assertEqual(self.started(XDG_DATA_HOME=value, XDG_CONFIG_HOME=value)[0],
                             self.started()[0])

    @unittest.skipUnless(sys.platform == "win32", "Only Windows uses these variables")
    def test_windows_directories(self):
        data = self.host.root / "data"
        self.assertEqual(self.started(LOCALAPPDATA=str(data))[0]["store_path"],
                         str(data / "nunchi" / "nunchi.sqlite"))
        config = self.host.root / "config" / "nunchi" / "config.toml"
        config.parent.mkdir(parents=True)
        config.write_text('store_path = "a.sqlite"')
        self.assertEqual(self.started(APPDATA=str(config.parents[1]))[0]["store_path"],
                         str(config.parent / "a.sqlite"))


class Precedence(Startup):
    def test_store_and_pair_resolve_independently(self):
        self.host.write_config(
            'store_path = "file.sqlite"\n[provider]\nendpoint = "file"\nmodel = "file"\n')
        file_store = str(self.host.config.parent / "file.sqlite")
        file_pair = {"endpoint": "file", "model": "file"}
        result, _ = self.started()
        self.assertEqual((result["store_path"], result["provider"]), (file_store, file_pair))

        self.host.write_dotenv("NUNCHI_STORE=dotenv.sqlite\n")
        result, _ = self.started()
        dotenv_store = str(self.host.work / "dotenv.sqlite")
        self.assertEqual((result["store_path"], result["provider"]), (dotenv_store, file_pair))

        self.host.write_dotenv(
            "NUNCHI_STORE=dotenv.sqlite\nNUNCHI_ENDPOINT=dotenv\nNUNCHI_MODEL=dotenv\n")
        result, _ = self.started(NUNCHI_STORE="env.sqlite")
        self.assertEqual(result["store_path"], str(self.host.work / "env.sqlite"))
        self.assertEqual(result["provider"], {"endpoint": "dotenv", "model": "dotenv"})

        result, diagnostics = self.started(**BOTH, **DEFINED)
        self.assertEqual((result["store_path"], result["provider"]), (dotenv_store, PAIR))
        self.assertEqual(diagnostics, "")

    def test_process_connections_replace_whole_file_entries(self):
        self.host.write_config(
            '[connections.a]\nurl = "https://file.example"\nprotocol = "responses"\n'
            'key_env = "FILE_KEY"\n[connections.b]\nurl = "https://b.example"\n')
        result, diagnostics = self.started(
            NUNCHI_CONNECTIONS=json.dumps({"a": LOCAL, "c": GATEWAY}))
        self.assertEqual(result["connections"],
                         {"a": LOCAL, "b": {"url": "https://b.example"}, "c": GATEWAY})
        self.assertEqual(diagnostics, "")

    def test_relative_paths_follow_their_source(self):
        self.host.write_config('store_path = "sub/file.sqlite"\n')
        self.assertEqual(self.started()[0]["store_path"],
                         str(self.host.config.parent / "sub" / "file.sqlite"))
        self.host.write_dotenv("NUNCHI_STORE=sub/dotenv.sqlite\n")
        self.assertEqual(self.started()[0]["store_path"],
                         str(self.host.work / "sub" / "dotenv.sqlite"))
        self.assertEqual(self.started(NUNCHI_STORE="../env.sqlite")[0]["store_path"],
                         str(self.host.root / "env.sqlite"))

    def test_the_published_user_file(self):
        self.host.write_config("""\
[provider]
endpoint = "local-chat"
model = "example-model"

[connections.local-chat]
url = "http://localhost:11434/v1"

[connections.personal]
url = "https://gateway.example/v1"
key_env = "PERSONAL_CHAT_KEY"

[connections.work]
url = "https://proxy.example/team/v1"
protocol = "responses"
key_env = "WORK_CHAT_KEY"
schema_models = ["audience-model"]
""")
        # The credentials are absent, which affects only execution.
        result, diagnostics = self.started()
        self.assertEqual(result["provider"], {"endpoint": "local-chat", "model": "example-model"})
        self.assertEqual(result["connections"], {
            "local-chat": LOCAL,
            "personal": {"url": "https://gateway.example/v1", "key_env": "PERSONAL_CHAT_KEY"},
            "work": {"url": "https://proxy.example/team/v1", "protocol": "responses",
                     "key_env": "WORK_CHAT_KEY", "schema_models": ["audience-model"]}})
        self.assertEqual(diagnostics, "")

    def test_a_saved_store_survives_a_restart_elsewhere(self):
        saved = str(self.host.work / "trivia.sqlite")
        reply, = self.host.run(call(1, store_path="trivia.sqlite", save=True)).replies
        self.assertEqual(self.result(reply)["store_path"], saved)
        elsewhere = self.host.root / "elsewhere"
        elsewhere.mkdir()
        probe = call(1, connections={"a": LOCAL})
        reply, = self.host.run(probe, cwd=elsewhere).replies
        self.assertEqual(self.result(reply)["store_path"], saved)
        before = self.host.config.read_bytes()
        # An override wins without changing the saved path, even while something else is saved.
        reply, = self.host.run(probe, cwd=elsewhere, NUNCHI_STORE="b.sqlite").replies
        self.assertEqual(self.result(reply)["store_path"], str(elsewhere / "b.sqlite"))
        self.assertEqual(self.host.config.read_bytes(), before)
        self.host.run(call(1, connections={"a": LOCAL}, save=True), cwd=elsewhere,
                      NUNCHI_STORE="b.sqlite")
        reply, = self.host.run(probe, cwd=elsewhere).replies
        self.assertEqual(self.result(reply)["store_path"], saved)
        self.assertEqual(list(elsewhere.iterdir()), [])


class IncompleteDefault(Startup):
    LOWER = '[provider]\nendpoint = "lower"\nmodel = "lower"\n'

    def test_half_a_pair_hides_a_complete_lower_one(self):
        for half, missing in (("ENDPOINT", "NUNCHI_MODEL"), ("MODEL", "NUNCHI_ENDPOINT")):
            with self.subTest(half):
                self.host = self.new_host()
                store = str(self.host.default_store)
                self.host.write_config(self.LOWER)
                result, diagnostics = self.started(**{f"NUNCHI_{half}": "upper"})
                self.assertEqual(result, {"store_path": store, "provider": None, "connections": {}})
                self.assertIn(f"{missing} is missing", diagnostics)
                self.assertIn("process environment", diagnostics)
                self.assertNotIn("upper", diagnostics)

                self.host.write_dotenv(f"NUNCHI_{half}=upper\n")
                result, diagnostics = self.started()
                self.assertIsNone(result["provider"])
                self.assertIn(f"{missing} is missing", diagnostics)
                self.assertIn(str(self.host.work / ".env"), diagnostics)

    def test_half_a_pair_in_the_user_file(self):
        for half, missing in (("endpoint", "provider.model"), ("model", "provider.endpoint")):
            with self.subTest(half):
                self.host.write_config(f'[provider]\n{half} = "a"\n')
                result, diagnostics = self.started()
                self.assertIsNone(result["provider"])
                self.assertIn(f"{missing} is missing", diagnostics)
                self.assertIn(str(self.host.config), diagnostics)
        self.host.write_config("[provider]\n")
        result, diagnostics = self.started()
        self.assertEqual((result["provider"], diagnostics), (None, ""))

    def test_an_invalid_endpoint_stops_start_up_without_its_model(self):
        self.refused("NUNCHI_ENDPOINT", "process environment", NUNCHI_ENDPOINT=UNSAFE)


class UnresolvedDefault(Startup):
    """A complete default that does not identify one connection."""

    SHARED = "https://shared.example/v1"
    FILE = ('store_path = "/a.sqlite"\n[provider]\nendpoint = "lower"\nmodel = "lower"\n'
            f'[connections.lower]\nurl = "{SHARED}"\n[connections.other]\nurl = "{SHARED}"\n')

    def test_it_stays_selected_with_a_warning_that_names_the_source(self):
        dotenv = str(self.host.work / ".env")
        for endpoint, reason in (("upper", "unknown_connection"),
                                 ("https://unregistered.example/v1", "unknown_connection"),
                                 (self.SHARED, "ambiguous_connection")):
            pair = {"endpoint": endpoint, "model": "private-model"}
            variables = {"NUNCHI_ENDPOINT": endpoint, "NUNCHI_MODEL": "private-model"}
            lines = "".join(f"{name}={value}\n" for name, value in variables.items())
            in_file = self.FILE.replace('"lower"\nmodel = "lower"',
                                        f'"{endpoint}"\nmodel = "private-model"')
            for text, project, env, source in (
                (self.FILE, "", variables, "NUNCHI_ENDPOINT in the process environment"),
                (self.FILE, lines, {}, f"NUNCHI_ENDPOINT in {dotenv}"),
                (in_file, "", {}, f"provider.endpoint in {self.host.config}"),
            ):
                with self.subTest(source=source, endpoint=endpoint):
                    self.host.write_config(text)
                    self.host.write_dotenv(project)
                    result, diagnostics = self.started(**env)
                    # The complete pair below it is not a fallback.
                    self.assertEqual(result["provider"], pair)
                    self.assertEqual(len(diagnostics.splitlines()), 1)
                    for part in (source, reason, "Define" if "unknown" in reason else "by name"):
                        self.assertIn(part, diagnostics)
                    for value in (endpoint, "private-model", "lower"):
                        self.assertNotIn(value, diagnostics)

    def test_no_warning_for_one_match_without_its_key(self):
        connections = json.dumps({"a": GATEWAY})
        for endpoint in ("a", GATEWAY["url"]):
            result, diagnostics = self.started(
                NUNCHI_ENDPOINT=endpoint, NUNCHI_MODEL="m", NUNCHI_CONNECTIONS=connections)
            self.assertEqual(result["provider"], {"endpoint": endpoint, "model": "m"})
            self.assertEqual(diagnostics, "")


class Refusals(Startup):
    def test_unreadable_or_invalid_user_file(self):
        path = str(self.host.config)
        self.host.config.mkdir(parents=True)
        self.refused(path, **BOTH, NUNCHI_STORE="a.sqlite")
        self.host.config.rmdir()
        for text in (f'token = "{SECRET}', f"[a]\n[a]\nx = '{SECRET}'\n", f"{SECRET}\n"):
            with self.subTest(text=text):
                self.host.write_config(text)
                self.refused(path, "line", **BOTH, NUNCHI_STORE="a.sqlite")
        self.host.config.write_bytes(b'store_path = "\xff"\n')
        self.refused(path, "UTF-8")
        self.host.write_config("a = " + "[" * 100_000)
        self.refused(path, "nested")

    @unittest.skipIf(sys.platform == "win32", "Windows needs privileges to create links")
    def test_a_dangling_link_is_not_an_absent_file(self):
        self.host.config.parent.mkdir(parents=True)
        self.host.config.symlink_to(self.host.root / "missing.toml")
        self.refused(str(self.host.config))
        self.host.config.unlink()
        dotenv = self.host.work / ".env"
        for target in (self.host.root / "missing.env", dotenv):
            dotenv.symlink_to(target)
            self.refused(str(dotenv))
            dotenv.unlink()

    def test_a_missing_starting_directory(self):
        with (mock.patch.object(Path, "cwd", side_effect=FileNotFoundError),
              self.assertRaisesRegex(StartupError, "starting directory")):
            cli._start()

    @unittest.skipIf(sys.platform == "win32" or os.geteuid() == 0, "Modes do not bind this user")
    def test_a_file_without_read_permission(self):
        self.host.write_config("")
        self.host.config.chmod(0)
        self.refused(str(self.host.config))
        self.host.config.chmod(0o600)
        self.host.write_dotenv("")
        (self.host.work / ".env").chmod(0)
        self.refused(str(self.host.work / ".env"))
        # A service can start where it cannot even look for the file.
        self.host.work.chmod(0)
        self.addCleanup(self.host.work.chmod, 0o700)
        _, warnings = load({}, self.host.work, self.host.config)
        self.assertIn(str(self.host.work / ".env"), warnings[0])

    def test_invalid_connections_variable(self):
        cases = ("", "{", "[]", "null", "1", '"a"', "[" * 30_000, f'{{"a": "{SECRET}"}}',
                 '{"a": {}}', '{"a": {"url": "http://localhost", "more": 1}}',
                 '{"": {"url": "http://localhost"}}', '{"//name": {"url": "http://localhost"}}',
                 '{"a": {"url": "http://localhost", "protocol": "other"}}',
                 json.dumps({"a": {"url": UNSAFE}}), json.dumps({UNSAFE: LOCAL}),
                 json.dumps({"a": LOCAL, SECRET: {"url": UNSAFE}}))
        with ThreadPoolExecutor(4) as pool:
            outcomes = pool.map(
                lambda text: self.host.run(self.WAITING, NUNCHI_CONNECTIONS=text), cases)
            for text, outcome in zip(cases, outcomes, strict=True):
                with self.subTest(text=text[:60]):
                    self.check_refused(outcome, ("NUNCHI_CONNECTIONS", "process environment"))
        self.assertEqual(self.host.files(), set())

    def test_connection_diagnostics_locate_the_fault_without_the_name(self):
        text = self.refused(NUNCHI_CONNECTIONS=json.dumps(
            {"a": LOCAL, SECRET: LOCAL | {"key_env": f"sk-{SECRET}"}}))
        self.assertIn("entry 2, key_env", text)

    def test_file_connections_must_be_valid_even_when_replaced(self):
        for definition in (f'url = "{UNSAFE}"', "", 'url = "http://localhost"\nmore = 1',
                           'url = "http://localhost"\nprotocol = "openrouter_decisions"\n'
                           'schema_models = ["m"]'):
            with self.subTest(definition=definition):
                self.host.write_config(f"[connections.a]\n{definition}\n")
                self.refused(str(self.host.config), "connections",
                             NUNCHI_CONNECTIONS=json.dumps({"a": LOCAL}))
        self.host.write_config("connections = 1\n")
        self.refused(str(self.host.config), "connections")

    def test_overridden_values_matter_once_selected(self):
        self.host.write_config(
            f'store_path = ""\n[provider]\nendpoint = "{UNSAFE}"\nmodel = "m"\n')
        path = str(self.host.config)
        result, diagnostics = self.started(**BOTH, **DEFINED, NUNCHI_STORE="a.sqlite")
        self.assertEqual((result["provider"], diagnostics), (PAIR, ""))
        self.refused("store_path", path, **BOTH)
        self.refused("provider.endpoint", path, NUNCHI_STORE="a.sqlite")
        # A project's .env overrides them in the same way.
        self.host.write_dotenv("NUNCHI_STORE=b\nNUNCHI_ENDPOINT=a\nNUNCHI_MODEL=m\n")
        self.assertEqual(self.started()[0]["provider"], PAIR)
        self.host.write_dotenv(f"NUNCHI_STORE=\nNUNCHI_ENDPOINT={UNSAFE}\nNUNCHI_MODEL=m\n")
        self.assertEqual(self.started(**BOTH, NUNCHI_STORE="a.sqlite")[0]["provider"], PAIR)
        dotenv = str(self.host.work / ".env")
        self.refused("NUNCHI_STORE", dotenv, **BOTH)
        self.refused("NUNCHI_ENDPOINT", dotenv, NUNCHI_STORE="a.sqlite")

    def test_empty_variables_are_not_absent(self):
        self.host.write_config(f'store_path = "a"\n{IncompleteDefault.LOWER}')
        self.refused("NUNCHI_STORE", NUNCHI_STORE="")
        self.refused("NUNCHI_ENDPOINT", NUNCHI_ENDPOINT="", NUNCHI_MODEL="m")
        self.refused("NUNCHI_MODEL", NUNCHI_ENDPOINT="a", NUNCHI_MODEL="")

    def test_wrong_types_in_the_user_file(self):
        for text, field in (("store_path = 1", "store_path"), ("store_path = {}", "store_path"),
                            ("provider = 1", "provider"), ('provider = "a"', "provider"),
                            ('provider = { endpoint = 1, model = "m" }', "provider.endpoint"),
                            ('provider = { endpoint = "a", model = [] }', "provider.model"),
                            (f'provider = {{ endpoint = "a", model = "m", {SECRET} = 1 }}',
                             "provider")):
            with self.subTest(text=text):
                self.host.write_config(text)
                self.refused(field, str(self.host.config))


class DotEnv(Startup):
    def test_syntax_and_unrelated_lines(self):
        self.host.write_dotenv(
            "\ufeff# comment\nexport NUNCHI_ENDPOINT='a'\nNUNCHI_MODEL=\"m\" # comment\n"
            "DATABASE_URL=${NUNCHI_MODEL}\nthis is not a setting\nNUNCHI_STORE='${HOME}.sqlite'\n")
        result, diagnostics = self.started(**DEFINED)
        self.assertEqual(result["provider"], PAIR)
        # Values are literal, so nothing expands.
        self.assertEqual(result["store_path"], str(self.host.work / "${HOME}.sqlite"))
        self.assertEqual(diagnostics, "")

    def test_it_cannot_authorise_connections_or_reach_the_environment(self):
        self.host.write_dotenv(f"NUNCHI_CONNECTIONS={json.dumps({'a': {'url': UNSAFE}})}\n")
        result, diagnostics = self.started()
        self.assertEqual(result["connections"], {})
        self.assertIn("NUNCHI_CONNECTIONS", diagnostics)
        self.assertIn(str(self.host.work / ".env"), diagnostics)

    def test_a_broken_nunchi_line_stops_start_up(self):
        for text, line in (
            (f"OTHER=1\nNUNCHI_ENDPOINT='{SECRET}\n", 2),
            (f"OTHER=1\r\n\r\n# note\r\n\r\n  export NUNCHI_MODEL='{SECRET}\r\n", 5),
            (f"'NUNCHI_MODEL'='{SECRET}\n", 1),
            # An unclosed quote above it swallows the setting.
            (f"PASSWORD='{SECRET}\nNUNCHI_STORE=a.sqlite\nOTHER='x'\n", 2),
        ):
            with self.subTest(text=text):
                (self.host.work / ".env").write_bytes(text.encode())
                self.refused(str(self.host.work / ".env"), f"line {line} ")
        self.host.write_dotenv("PASSWORD='open\nOTHER='x'\n")
        self.assertEqual(self.started()[1], "")

    def test_utf_16_is_refused_rather_than_ignored(self):
        (self.host.work / ".env").write_bytes("NUNCHI_STORE=a.sqlite\n".encode("utf-16"))
        self.refused(str(self.host.work / ".env"), "UTF-8")

    @unittest.skipIf(sys.platform == "win32", "Windows has no named pipes in directories")
    def test_a_named_pipe_supplies_settings(self):
        path = self.host.work / ".env"
        os.mkfifo(path)
        # The writer waits for a reader. As a daemon it cannot hang the tests if none comes.
        Thread(target=path.write_text, args=("NUNCHI_STORE=a.sqlite\n",), daemon=True).start()
        self.assertEqual(self.started()[0]["store_path"], str(self.host.work / "a.sqlite"))

    def test_only_the_starting_directory_counts(self):
        self.host.write_dotenv("NUNCHI_STORE=parent.sqlite\n")
        child = self.host.work / "child"
        child.mkdir()
        reply, = self.host.run(call(1, connections={"a": LOCAL}), cwd=child).replies
        self.assertEqual(self.result(reply)["store_path"], str(self.host.default_store))
        # A directory of that name holds no settings.
        (child / ".env").mkdir()
        self.assertEqual(self.host.run(cwd=child).status, 0)


class UnknownSettings(Startup):
    def test_a_later_version_of_the_file_still_starts(self):
        self.host.write_config(f'future = "{SECRET}"\nstore_path = "a.sqlite"\n')
        result, diagnostics = self.started()
        self.assertEqual(result["store_path"], str(self.host.config.parent / "a.sqlite"))
        self.assertIn("1 unrecognised", diagnostics)


if __name__ == "__main__":
    unittest.main()
