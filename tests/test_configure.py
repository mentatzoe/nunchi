"""The configure operation through the installed command, against the published examples."""

import json
import sys
import tomllib
import unittest

from support import Case, call, example, variant

LOCAL = {"url": "http://localhost:11434/v1"}
PAIR = {"endpoint": "local-chat", "model": "example-model"}
CHAT = {"local-chat": LOCAL}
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
                "unsafe-provider", "invalid-connection-name", "invalid-connection-url",
                "unknown-connection", "select-url", "temporary-connection", "persist-connection")},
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
                             "connections": CHAT} | params
                    if params and params != {"save": True}:
                        self.rejected(nunchi.ask(call(2, **mixed)), reason, path)
            self.assertEqual(self.result(nunchi.ask(probe)), active)
        self.assertEqual(self.host.config.read_bytes(), before)
        self.assertEqual(self.host.files(), {self.host.config.relative_to(
            self.host.root).as_posix()})

    def test_unsafe_urls_are_rejected_without_repeating_them(self):
        with self.host.start() as nunchi:
            self.result(nunchi.ask(call(0, provider=PAIR, connections=CHAT, save=True)))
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
        self.assertEqual(self.saved(), {"provider": PAIR, "connections": CHAT})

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
            self.refused_selection(nunchi.ask(call(2, provider=PAIR)),
                                   "unknown_connection", "provider/endpoint")
            repair = call(2, provider=PAIR, connections=CHAT)
            self.assertEqual(self.result(nunchi.ask(repair))["provider"], PAIR)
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


class Defaults(Case):
    """Selecting a default provider, now and for the next start."""

    ENDPOINT = "provider/endpoint"
    URL = "https://gateway.example/v1"

    def state(self, nunchi):
        """Return the active settings, by way of a definition that no default uses."""
        return self.result(nunchi.ask(call("state", connections={"probe": {"url": "http://p"}})))

    def contents(self):
        return self.host.config.read_bytes() if self.host.config.exists() else None

    def refuse(self, nunchi, reason, field, **params):
        """Expect a refusal that leaves the session and the file as they were."""
        active, contents = self.state(nunchi), self.contents()
        # A valid change beside the refused one must not take effect either.
        reply = nunchi.ask(call("refused", **{"store_path": "refused.sqlite"} | params))
        message = self.refused_selection(reply, reason, field)
        self.assertEqual(self.state(nunchi), active)
        self.assertEqual(self.contents(), contents)
        return message

    def restarted(self, **env):
        """Return the default provider of a new process, which must have no complaint."""
        result, diagnostics = self.started(**env)
        self.assertEqual(diagnostics, "")
        return result["provider"]

    def exchange(self, nunchi, name):
        """Send a published request and expect its published response."""
        document = variant(name)
        reply = nunchi.ask(document["request"])
        text = json.dumps(document["response"])
        store = json.dumps(str(self.host.work / "trivia.sqlite"))
        self.assertEqual(reply, json.loads(
            text.replace('"/home/alice/project/trivia.sqlite"', store)))
        return document["request"]["params"]

    def test_an_unknown_selector_is_refused_with_and_without_a_working_default(self):
        with self.host.start() as nunchi:
            for default in ({}, {"provider": PAIR, "connections": CHAT, "save": True}):
                if default:
                    self.result(nunchi.ask(call(1, **default)))
                for endpoint in ("caht", "https://unregistered.example/v1", LOCAL["url"] + "/"):
                    for save in (False, True):
                        with self.subTest(endpoint=endpoint, default=bool(default), save=save):
                            message = self.refuse(
                                nunchi, "unknown_connection", self.ENDPOINT, save=save,
                                provider={"endpoint": endpoint, "model": "m"},
                                connections={"other": {"url": "http://other"}})
                            self.assertNotIn(endpoint, message)
            self.assertEqual(nunchi.finish(), (0, ""))
        self.assertEqual(self.restarted(), PAIR)

    def test_a_connection_can_be_defined_and_selected_together_without_its_key(self):
        definition = {"url": self.URL, "key_env": "ABSENT_KEY"}
        for endpoint in ("work", self.URL):
            with self.subTest(endpoint=endpoint):
                self.host = self.new_host()
                pair = {"endpoint": endpoint, "model": "m"}
                outcome = self.host.run(
                    call(1, provider=pair, connections={"work": definition}, save=True))
                self.assertEqual(self.result(outcome.replies[0])["provider"], pair)
                self.assertEqual(outcome.stderr, "")
                self.assertEqual(tomllib.loads(self.host.config.read_text(encoding="utf-8")),
                                 {"provider": pair, "connections": {"work": definition}})
                self.assertEqual(self.restarted(), pair)

    def test_a_shared_url_needs_a_name(self):
        with self.host.start(NUNCHI_STORE="trivia.sqlite") as nunchi:
            self.exchange(nunchi, "connection-protocols")
            self.exchange(nunchi, "ambiguous-connection")
            self.exchange(nunchi, "select-name")

    def test_a_url_default_keeps_exactly_one_match(self):
        with self.host.start(NUNCHI_STORE="trivia.sqlite") as nunchi:
            pair = self.exchange(nunchi, "select-url")["provider"]
            url = pair["endpoint"]
            self.exchange(nunchi, "default-loses-connection")
            moved = {"chat": {"url": "https://new.example/v1"}}
            self.refuse(nunchi, "unknown_connection", "connections", connections=moved)
            self.refuse(nunchi, "ambiguous_connection", "connections",
                        connections={"second": {"url": url}})
            self.assertEqual(self.contents(), None)
            # The same changes succeed with a selection that suits them.
            pair = {"endpoint": "https://new.example/v1", "model": "m"}
            result = self.result(nunchi.ask(call(1, provider=pair, connections=moved, save=True)))
            self.assertEqual(result["provider"], pair)
            named = {"endpoint": "second", "model": "m"}
            second = {"second": {"url": pair["endpoint"]}}
            result = self.result(nunchi.ask(call(2, provider=named, connections=second, save=True)))
            self.assertEqual(result["provider"], named)
        self.assertEqual(self.restarted(), named)

    def test_a_named_default_follows_its_connection(self):
        moved = {"local-chat": {"url": self.URL}}
        with self.host.start() as nunchi:
            self.result(nunchi.ask(call(1, provider=PAIR, connections=CHAT, save=True)))
            shared = {"second": {"url": self.URL}}
            result = self.result(nunchi.ask(call(2, connections=moved | shared, save=True)))
            self.assertEqual(result["provider"], PAIR)
        result, diagnostics = self.started()
        self.assertEqual((result["provider"], diagnostics), (PAIR, ""))
        self.assertEqual(result["connections"], moved | shared)

    def test_a_saved_default_cannot_depend_on_a_temporary_connection(self):
        with self.host.start(NUNCHI_STORE="trivia.sqlite") as nunchi:
            self.exchange(nunchi, "temporary-connection")
            pair = self.exchange(nunchi, "session-only-connection")["provider"]
            self.assertIsNone(self.contents())
            self.refuse(nunchi, "session_only_connection", self.ENDPOINT, save=True,
                        provider={"endpoint": "https://gateway.example/api/v1", "model": "m"})
            # The session itself may use it.
            self.assertEqual(self.result(nunchi.ask(call(1, provider=pair)))["provider"], pair)
        self.assertIsNone(self.restarted())
        with self.host.start(NUNCHI_STORE="trivia.sqlite") as nunchi:
            self.exchange(nunchi, "persist-connection")
        self.assertEqual(self.restarted(), pair)

    def test_a_temporary_replacement_does_not_count_as_saved(self):
        self.host.write_config(f'[connections.work]\nurl = "{self.URL}"\n')
        with self.host.start() as nunchi:
            self.result(nunchi.ask(call(1, connections={"work": LOCAL})))
            self.refuse(nunchi, "session_only_connection", self.ENDPOINT, save=True,
                        provider={"endpoint": LOCAL["url"], "model": "m"})
            self.refuse(nunchi, "unknown_connection", self.ENDPOINT, save=True,
                        provider={"endpoint": self.URL, "model": "m"})

    def test_an_environment_definition_supports_a_saved_default(self):
        env = {"NUNCHI_CONNECTIONS": json.dumps(CHAT)}
        for endpoint in ("local-chat", LOCAL["url"]):
            with self.subTest(endpoint=endpoint):
                self.host = self.new_host()
                pair = {"endpoint": endpoint, "model": "m"}
                self.result(self.host.run(call(1, provider=pair, save=True), **env).replies[0])
                self.assertEqual(tomllib.loads(self.host.config.read_text(encoding="utf-8")),
                                 {"provider": pair})
                self.assertEqual(self.restarted(**env), pair)
        # The saved URL stays protected while the session uses another default.
        with self.host.start(**env, NUNCHI_ENDPOINT="local-chat", NUNCHI_MODEL="m") as nunchi:
            message = self.refuse(nunchi, "ambiguous_connection", "connections",
                                  connections={"second": LOCAL}, save=True)
            self.assertIn("saved default", message)

    def test_the_environment_can_override_a_definition_in_the_same_save(self):
        env = {"NUNCHI_CONNECTIONS": json.dumps(CHAT)}
        moved = {"local-chat": {"url": self.URL}}
        pair = {"endpoint": self.URL, "model": "m"}
        with self.host.start(**env) as nunchi:
            message = self.refuse(nunchi, "session_only_connection", self.ENDPOINT,
                                  provider=pair, connections=moved, save=True)
            self.assertIn("NUNCHI_CONNECTIONS", message)
            # It works for this session alone.
            self.result(nunchi.ask(call(1, provider=pair, connections=moved)))
        self.assertIsNone(self.contents())

    def test_a_hidden_saved_default_keeps_its_match(self):
        self.host.write_config(
            f'[provider]\nendpoint = "{self.URL}"\nmodel = "saved"\n'
            f'[connections.work]\nurl = "{self.URL}"\n')
        env = {"NUNCHI_ENDPOINT": "local-chat", "NUNCHI_MODEL": "m",
               "NUNCHI_CONNECTIONS": json.dumps(CHAT)}
        moved = {"work": {"url": "https://new.example"}}
        with self.host.start(**env) as nunchi:
            message = self.refuse(nunchi, "unknown_connection", "connections",
                                  connections=moved, save=True)
            self.assertIn("saved default", message)
            self.refuse(nunchi, "ambiguous_connection", "connections",
                        connections={"second": {"url": self.URL}}, save=True)
            # The hidden default does not concern the session, and other changes still save.
            self.result(nunchi.ask(call(1, connections=moved)))
            self.result(nunchi.ask(call(2, connections={"more": LOCAL}, save=True)))
            # A selection is checked although the environment hides it at the next start.
            self.refuse(nunchi, "session_only_connection", self.ENDPOINT, save=True,
                        provider={"endpoint": "https://new.example", "model": "m"})
            replaced = {"endpoint": "work", "model": "m"}
            self.result(nunchi.ask(call(3, connections=moved, provider=replaced, save=True)))
        self.assertEqual(self.restarted(NUNCHI_CONNECTIONS=env["NUNCHI_CONNECTIONS"]), replaced)

    def test_an_unresolved_default_allows_other_changes_and_repairs(self):
        gateway = f'[connections.a]\nurl = "{self.URL}"\n[connections.b]\nurl = "{self.URL}"\n'
        for endpoint, reason, repair in (
            ("local-chat", "unknown_connection", CHAT),
            (self.URL, "ambiguous_connection", {"b": LOCAL}),
        ):
            with self.subTest(reason=reason):
                self.host = self.new_host()
                pair = {"endpoint": endpoint, "model": "m"}
                self.host.write_config(
                    f'[provider]\nendpoint = "{endpoint}"\nmodel = "m"\n{gateway}')
                with self.host.start() as nunchi:
                    self.assertEqual(self.state(nunchi)["provider"], pair)
                    for params in ({"store_path": "b"}, {"connections": {"more": {"url": "http://m"}}}):
                        reply = nunchi.ask(call(1, save=True, **params))
                        self.assertEqual(self.result(reply)["provider"], pair)
                    # Selecting it again needs a match, even though it is already selected.
                    self.refuse(nunchi, reason, self.ENDPOINT, provider=pair)
                    result = self.result(nunchi.ask(call(2, connections=repair, save=True)))
                    self.assertEqual(result["provider"], pair)
                    # Once repaired it is protected.
                    if endpoint == self.URL:
                        self.refuse(nunchi, reason, "connections",
                                    connections={"b": {"url": self.URL}})
                self.assertEqual(self.restarted(), pair)

    def test_the_file_is_checked_as_it_is_now(self):
        with self.host.start() as nunchi:
            self.result(nunchi.ask(call(1, connections=CHAT, save=True)))
            for text, reason in (
                ("", "session_only_connection"),
                ('[connections.local-chat]\nurl = "http://a b"\n', "session_only_connection"),
                (f'[connections.a]\nurl = "{LOCAL["url"]}"\n'
                 f'[connections.b]\nurl = "{LOCAL["url"]}"\n', "ambiguous_connection"),
            ):
                with self.subTest(text=text):
                    self.host.write_config(text)
                    self.refuse(nunchi, reason, self.ENDPOINT, save=True,
                                provider={"endpoint": LOCAL["url"], "model": "m"})
            self.host.write_config("")
            self.result(nunchi.ask(call(2, provider=PAIR, connections=CHAT, save=True)))
        self.assertEqual(self.restarted(), PAIR)


if __name__ == "__main__":
    unittest.main()
