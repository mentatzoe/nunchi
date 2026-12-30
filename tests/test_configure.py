"""The configure operation through the installed command, against the published examples."""

import json
import sys
import tomllib
import unittest

from support import Case, call, example, variant

LOCAL = {"url": "http://localhost:11434/v1"}
PAIR = {"endpoint": "local-chat", "model": "example-model"}
SECRET = "EXAMPLE_ONLY"
UNSAFE_URLS = (
    f"https://user:{SECRET}@gateway.example/v1",
    f"https://{SECRET}@gateway.example",
    f"https://gateway.example/v1?key={SECRET}",
    f"https://gateway.example/v1#{SECRET}",
    f"ftp://gateway.example/{SECRET}",
    f"//gateway.example/{SECRET}",
    f"\ufeffhttps://user:{SECRET}@gateway.example/v1",
    f" \ufeff\t//{SECRET}@gateway.example",
)


class Configure(Case):
    def published(self, document):
        """Return a published response as this host would send it."""
        text = json.dumps(document["response"])
        store = json.dumps(str(self.host.work / "trivia.sqlite"))
        return json.loads(text.replace('"/home/alice/project/trivia.sqlite"', store))

    def saved(self):
        return tomllib.loads(self.host.config.read_text(encoding="utf-8"))

    def test_published_examples(self):
        for name, document in {
            "configure": example("configure"),
            **{name: variant(name) for name in (
                "connections", "connection-protocols", "save-store", "incomplete-provider",
                "unsafe-provider", "invalid-connection-name", "invalid-connection-url")},
        }.items():
            with self.subTest(name):
                self.host = self.new_host()
                store = str(self.host.work / "trivia.sqlite")
                outcome = self.host.run(document["request"], NUNCHI_STORE=store)
                self.assertEqual((outcome.status, outcome.stderr), (0, ""))
                self.assertEqual(outcome.replies, [self.published(document)])
                saves = document["request"]["params"].get("save") and "result" in outcome.replies[0]
                self.assertEqual(self.host.config.exists(), bool(saves))

    def test_changes_apply_to_the_session_and_combine(self):
        with self.host.start() as nunchi:
            first = self.result(nunchi.ask(call(1, connections={"local-chat": LOCAL})))
            self.assertEqual(first, {
                "store_path": str(self.host.default_store), "provider": None,
                "connections": {"local-chat": LOCAL}})
            second = self.result(nunchi.ask(call(2, provider=PAIR)))
            self.assertEqual(second, first | {"provider": PAIR})
            third = self.result(nunchi.ask(call(3, store_path="sub/../b.sqlite")))
            self.assertEqual(third, second | {"store_path": str(self.host.work / "b.sqlite")})
            other = {"url": "https://gateway.example/v1"}
            fourth = self.result(nunchi.ask(call(4, connections={"other": other})))
            self.assertEqual(fourth["connections"], {"local-chat": LOCAL, "other": other})
        # Nothing was saved and no store was created.
        self.assertEqual(self.host.files(), set())

    def test_a_replacement_drops_every_omitted_field(self):
        full = {"url": "https://a.example", "protocol": "anthropic_messages", "key_env": "KEY",
                "workspace_id": "w", "schema_models": ["m"]}
        with self.host.start() as nunchi:
            result = self.result(nunchi.ask(call(1, connections={"a": full, "b": full}, save=True)))
            self.assertEqual(result["connections"], {"a": full, "b": full})
            bare = {"url": "https://b.example"}
            result = self.result(nunchi.ask(call(2, connections={"a": bare}, save=True)))
            self.assertEqual(result["connections"], {"a": bare, "b": full})
        self.assertEqual(self.saved(), {"connections": {"a": bare, "b": full}})
        self.assertEqual(self.started()[0]["connections"], {"a": bare, "b": full})

    def test_definitions_return_as_supplied(self):
        definition = {"url": "HTTPS://Gateway.Example:443/V1/", "schema_models": []}
        names = {name: definition for name in ("caf\u00e9 \U0001f44d", "a.b", "a/b", '"', " ", "#")}
        outcome = self.host.run(call(1, connections=names, save=True))
        self.assertEqual(self.result(outcome.replies[0])["connections"], names)
        self.assertEqual(self.started()[0]["connections"], names)

    def test_a_pair_may_name_a_connection_that_is_not_defined_yet(self):
        outcome = self.host.run(call(1, provider=PAIR), call(2, connections={"local-chat": LOCAL}))
        results = {reply["id"]: self.result(reply) for reply in outcome.replies}
        self.assertEqual(results[1]["provider"], PAIR)
        self.assertEqual(results[2]["provider"], PAIR)

    def test_rejections_name_the_rule_and_field(self):
        connection = {"url": "http://localhost"}
        cases = [
            ({}, "invalid_parameter", "/params"),
            ({"save": True}, "invalid_parameter", "/params"),
            ({"store_path": "a", "save": 1}, "invalid_parameter", "/params/save"),
            ({"store_path": "a", "save": None}, "invalid_parameter", "/params/save"),
            ({"store_path": ""}, "invalid_parameter", "/params/store_path"),
            ({"store_path": "a\0b"}, "invalid_parameter", "/params/store_path"),
            ({"store_path": None}, "invalid_parameter", "/params/store_path"),
            ({"store_path": "\ud800"}, "invalid_parameter", "/params/store_path"),
            ({"store_path": "a\ud800/../b"}, "invalid_parameter", "/params/store_path"),
            ({"store": "a"}, "invalid_parameter", "/params/store"),
            ({"store_path": "a", "[key]": 1}, "invalid_parameter", "/params/[key]"),
            ({"provider": None}, "invalid_parameter", "/params/provider"),
            ({"provider": {}}, "incomplete_provider", "/params/provider"),
            ({"provider": {"endpoint": "a"}}, "incomplete_provider", "/params/provider"),
            ({"provider": {"model": "a"}}, "incomplete_provider", "/params/provider"),
            ({"provider": PAIR | {"model": ""}}, "invalid_parameter", "/params/provider/model"),
            ({"provider": PAIR | {"model": None}}, "invalid_parameter", "/params/provider/model"),
            ({"provider": PAIR | {"endpoint": ""}}, "invalid_endpoint",
             "/params/provider/endpoint"),
            ({"provider": PAIR | {"key": "a"}}, "invalid_parameter", "/params/provider/key"),
            ({"connections": {}}, "invalid_parameter", "/params/connections"),
            ({"connections": []}, "invalid_parameter", "/params/connections"),
            ({"connections": {"": connection}}, "invalid_parameter", "/params/connections"),
            ({"connections": {"a": None}}, "invalid_parameter", "/params/connections/a"),
            ({"connections": {"a": {}}}, "invalid_parameter", "/params/connections/a"),
            ({"connections": {"[key]": 5}}, "invalid_parameter", "/params/connections/[key]"),
            ({"connections": {"a": connection | {"[key]": 5}}}, "invalid_parameter",
             "/params/connections/a/[key]"),
            ({"connections": {"a/b~c": connection | {"protocol": "other"}}},
             "invalid_parameter", "/params/connections/a~1b~0c/protocol"),
            ({"connections": {"a": connection | {"key_env": "not-a-name"}}},
             "invalid_parameter", "/params/connections/a/key_env"),
            ({"connections": {"a": connection | {"schema_models": ["m", "m"]}}},
             "invalid_parameter", "/params/connections/a/schema_models"),
            ({"connections": {"a": connection | {"schema_models": ["m", ""]}}},
             "invalid_parameter", "/params/connections/a/schema_models/1"),
            ({"connections": {"a": connection | {"protocol": "openrouter_decisions",
                                                 "schema_models": []}}},
             "invalid_parameter", "/params/connections/a/schema_models"),
            ({"connections": {"a": connection | {"workspace_id": "w"}}},
             "invalid_parameter", "/params/connections/a/workspace_id"),
        ]
        self.host.write_config('store_path = "saved.sqlite"\n')
        before = self.host.config.read_bytes()
        with self.host.start() as nunchi:
            probe = call(0, connections={"probe": LOCAL})
            active = self.result(nunchi.ask(probe))
            for params, reason, path in cases:
                with self.subTest(params=params):
                    error = self.rejected(nunchi.ask(call(1, **params)), reason, path)
                    self.assertTrue(error["message"])
                    # Valid changes beside the invalid one must not take effect either.
                    mixed = {"store_path": "no", "provider": PAIR, "save": True,
                             "connections": {"no": LOCAL}} | params
                    if params and params != {"save": True}:
                        self.rejected(nunchi.ask(call(2, **mixed)), reason, path)
            self.assertEqual(self.result(nunchi.ask(probe)), active)
        self.assertEqual(self.host.config.read_bytes(), before)
        self.assertEqual(self.host.files(), {self.host.config.relative_to(
            self.host.root).as_posix()})

    def test_unsafe_urls_are_rejected_without_repeating_them(self):
        with self.host.start() as nunchi:
            self.result(nunchi.ask(call(0, provider=PAIR, save=True)))
            replies = []
            for url in UNSAFE_URLS:
                with self.subTest(url=url):
                    provider = {"endpoint": url, "model": "m"}
                    replies.append(nunchi.ask(call(1, provider=provider, save=True)))
                    self.rejected(replies[-1], "invalid_endpoint", "/params/provider/endpoint")
                    replies.append(nunchi.ask(call(2, connections={"a": {"url": url}}, save=True)))
                    self.rejected(replies[-1], "invalid_endpoint", "/params/connections/a/url")
                    # A URL mistaken for a name is as sensitive as one in its own field.
                    replies.append(nunchi.ask(call(3, connections={url: LOCAL}, save=True)))
                    self.rejected(replies[-1], "invalid_parameter", "/params/connections")
            replies.append(nunchi.ask([call(4, provider={"endpoint": UNSAFE_URLS[0], "model": "m"}),
                                       call(5, connections={"ok": LOCAL})]))
            self.rejected(replies[-1][0], "invalid_endpoint", "/params/provider/endpoint")
            self.assertEqual(self.result(replies[-1][1])["provider"], PAIR)
            status, diagnostics = nunchi.finish()
        self.assertEqual((status, diagnostics), (0, ""))
        self.assertNotIn(SECRET, json.dumps(replies))
        self.assertNotIn(SECRET, self.host.config.read_text(encoding="utf-8"))
        self.assertEqual(self.saved(), {"provider": PAIR})

    def test_other_rejected_values_are_not_repeated(self):
        connection = {"url": "http://localhost"}
        with self.host.start() as nunchi:
            for params in (
                {"connections": {"a": connection | {"key_env": f"sk-{SECRET}"}}},
                {"connections": {"a": connection | {"protocol": SECRET}}},
                {"connections": {"a": connection | {"workspace_id": SECRET}}},
                {"connections": {"a": connection | {"key": SECRET}}},
                {"store_path": f"{SECRET}\0"},
                {"provider": {"endpoint": "a", "model": [SECRET]}},
                {"save": SECRET, "store_path": "a"},
            ):
                with self.subTest(params=params):
                    self.assertNotIn(SECRET, json.dumps(nunchi.ask(call(1, **params))))
            self.assertEqual(nunchi.finish(), (0, ""))

    def test_a_complete_pair_restores_the_default_after_an_incomplete_start(self):
        with self.host.start(NUNCHI_ENDPOINT="local-chat") as nunchi:
            incomplete = variant("incomplete-provider")
            self.assertEqual(nunchi.ask(incomplete["request"]), incomplete["response"])
            self.assertIsNone(self.result(nunchi.ask(call(1, store_path="a")))["provider"])
            self.assertEqual(self.result(nunchi.ask(call(2, provider=PAIR)))["provider"], PAIR)
            self.assertEqual(nunchi.ask(incomplete["request"]), incomplete["response"])
            self.assertEqual(self.result(nunchi.ask(call(3, store_path="b")))["provider"], PAIR)

    @unittest.skipUnless(sys.platform == "win32", "Only Windows has network paths")
    def test_an_incomplete_network_path_is_rejected_before_any_change(self):
        with self.host.start() as nunchi:
            for path in ("\\\\server", "//server", "\\\\server\\", "\\\\"):
                reply = nunchi.ask(call(1, store_path=path, save=True))
                self.rejected(reply, "invalid_parameter", "/params/store_path")
            share = "\\\\server\\share\\a.sqlite"
            self.assertEqual(self.result(nunchi.ask(call(2, store_path=share)))["store_path"],
                             share)
        self.assertEqual(self.host.files(), set())

    def test_a_store_path_resolves_without_opening_it(self):
        blocker = self.host.work / "file"
        blocker.write_text("not a directory")
        for path in ("file/store.sqlite", "missing/deep/store.sqlite", "file"):
            with self.subTest(path=path):
                outcome = self.host.run(call(1, store_path=path))
                self.assertEqual(self.result(outcome.replies[0])["store_path"],
                                 str(self.host.work / path))
        absolute = str(self.host.home / "elsewhere.sqlite")
        outcome = self.host.run(call(1, store_path=absolute), call(2, store_path="~/a.sqlite"))
        self.assertEqual(self.result(outcome.replies[0])["store_path"], absolute)
        # A shell expands "~". Here it is an ordinary directory name.
        self.assertEqual(self.result(outcome.replies[1])["store_path"],
                         str(self.host.work / "~" / "a.sqlite"))
        self.assertEqual(self.host.files(), {"work/file"})
        self.assertEqual(blocker.read_text(), "not a directory")


if __name__ == "__main__":
    unittest.main()
