"""Check the public examples and their recovery paths without running an application."""

from copy import deepcopy
from datetime import datetime

from contracts import ContractCase, example, variant
from test_identification import locate


class ConnectionChecks(ContractCase):
    def test_failed_selection_preserves_settings_and_points_to_the_patch(self):
        for name, reason, field in (
            ("unknown-connection", "unknown_connection", "provider/endpoint"),
            ("ambiguous-connection", "ambiguous_connection", "provider/endpoint"),
            ("default-loses-connection", "unknown_connection", "connections"),
            ("session-only-connection", "session_only_connection", "provider/endpoint"),
        ):
            with self.subTest(case=name):
                case = variant(name)
                self.params("configure", case["request"]["params"])
                response = case["response"]
                self.assertEqual(response["error"]["code"], 1001)
                data = response["error"]["data"]
                self.assertEqual(data, dict(code="invalid_input", part="configure", reason=reason,
                                            path="/params/" + field, settings_changed=False))
                for key in ("reason", "path", "settings_changed"):
                    bad = deepcopy(response)
                    del bad["error"]["data"][key]
                    self.check("responses/configure", bad, False)
                for key, value in (("settings_changed", True), ("path", "/params/model")):
                    bad = deepcopy(response)
                    bad["error"]["data"][key] = value
                    self.check("responses/configure", bad, False)

    def test_same_gateway_different_protocols(self):
        setup = variant("connection-protocols")["response"]["result"]
        connections = setup["connections"]
        bad = variant("ambiguous-connection")["request"]["params"]["provider"]
        choices = {k: v["protocol"] for k, v in connections.items() if v["url"] == bad["endpoint"]}
        self.assertEqual(len(choices), 2)
        self.assertEqual(len(set(choices.values())), 2)
        retry = variant("select-name")
        pair = retry["request"]["params"]["provider"]
        self.assertIn(pair["endpoint"], choices)
        self.assertEqual(pair["model"], bad["model"])
        self.assertEqual(retry["response"]["result"], setup | {"provider": pair})
        self.assertNotIn(variant("unknown-connection")["request"]["params"]["provider"]["endpoint"],
                         connections)

    def test_configuration_preserves_the_caller_selector(self):
        for name in ("select-name", "select-url", "persist-connection"):
            with self.subTest(case=name):
                case = variant(name)
                self.assertEqual(case["request"]["params"]["provider"],
                                 case["response"]["result"]["provider"])

    def test_definition_only_patch_can_invalidate_the_default(self):
        setup = variant("select-url")["response"]["result"]
        url = setup["provider"]["endpoint"]
        change = variant("default-loses-connection")["request"]["params"]
        self.assertNotIn("provider", change)
        original = setup["connections"]
        self.assertEqual([c["url"] for c in original.values()], [url])
        self.assertNotIn(url, [c["url"] for c in (original | change["connections"]).values()])

    def test_save_needs_the_temporary_definition(self):
        first = variant("temporary-connection")["request"]["params"]
        rejected = variant("session-only-connection")["request"]["params"]
        retry = variant("persist-connection")
        self.assertFalse(first["save"])
        self.assertTrue(rejected["save"])
        self.assertNotIn("connections", rejected)
        self.assertIn(rejected["provider"]["endpoint"], first["connections"])
        self.assertEqual(retry["request"]["params"], first | rejected)
        for field in ("provider", "connections"):
            self.assertEqual(retry["response"]["result"][field], retry["request"]["params"][field])

    def test_inspection_preserves_pair_and_distinguishes_missing_default(self):
        resolved = variant("settings-without-default")["response"]["result"]["settings"]
        self.assertNotIn("provider", resolved["addressees"])
        for case, state in (("settings-without-default", "resolved"),
                            ("inspect-unknown-connection", "unknown_connection"),
                            ("inspect-ambiguous-connection", "ambiguous_connection")):
            reply = variant(case)["response"]
            pair = reply["result"]["settings"]["recognition"]["provider"]
            self.assertEqual(pair["resolution"], state)
            self.assertEqual(pair["source"], "room")
            if state == "ambiguous_connection":
                selector = variant("ambiguous-connection")["request"]["params"]["provider"]
                self.assertEqual(pair["value"]["endpoint"], selector["endpoint"])
            else:
                self.assertEqual(pair["value"], resolved["recognition"]["provider"]["value"])
            self.check("types/settings#/$defs/Provider", pair["value"] | {"resolution": state}, False)
            pair["resolution"] = "online"
            self.check("responses/fetch_settings", reply, False)
            del pair["resolution"]
            self.check("responses/fetch_settings", reply, False)


class ErrorLocations(ContractCase):
    def test_missing_write_references(self):
        for case in ("missing-parent", "missing-membership-room", "correction-after-erasure"):
            pair = variant(case)
            method = pair["request"]["method"]
            data = pair["response"]["error"]["data"]
            self.assertEqual(data["code"], "not_found")
            locate(pair["request"], data.pop("path"))
            self.check("responses/" + method, pair["response"], False)
            self.check("responses", pair["response"], False)
        response = variant("import-room-missing")["response"]
        for item in response["result"]:
            self.assertEqual(item["error"].pop("path"), "/params/room_id")
        self.check("responses/record_events", response, False)
        self.check("responses/request_reading", variant("room-replaced")["response"])

    def test_self_revision_preserves_independent_items(self):
        for case in ("self-edit", "self-deletion"):
            pair = variant(case)
            params = pair["request"]["params"]
            self.assertEqual(params["event_id"], params["original"]["event_id"])
            item = pair["response"]["result"]
            self.assertEqual(item["status"], "failed")
            self.assertEqual(item["error"]["reason"], "self_revision")
            self.assertEqual(item["error"]["path"], "/params/event_id")
        batch = variant("self-linked-import")
        result = batch["response"]["result"]
        self.assertEqual([i["status"] for i in result], ["recorded", "failed", "recorded"])
        correction = variant("self-linked-correction")
        for pair, record, error in (
            (batch, batch["request"]["params"]["events"][1], result[1]["error"]),
            (correction, correction["request"]["params"]["replacement"],
             correction["response"]["error"]["data"]),
        ):
            self.assertEqual(error["reason"], "self_revision")
            parent, key = locate(pair["request"], error["path"])
            self.assertIn(parent["relation"], ("edits", "deletes"))
            self.assertEqual(parent[key]["event_id"], record["event_id"])
            room = record.get("room_id", pair["request"]["params"].get("room_id"))
            self.assertEqual(parent[key]["room_id"], room)

    def test_incompatible_window_points_to_supplied_argument(self):
        for source, field in (("request", "window/rule"), ("room", "direction")):
            case = variant("forward-" + source + "-window")
            request = case["request"]
            self.assertEqual(request["params"]["direction"], "forward")
            self.assertEqual("window" in request["params"], source == "request")
            response = case["response"]
            data = response["error"]["data"]
            self.assertEqual(data["reason"], "incompatible_window")
            self.assertEqual(data["window_source"], source)
            self.assertEqual(data["path"], "/params/" + field)
            locate(request, data["path"])
            data["window_source"] = "global"
            self.check("responses/fetch_excerpt", response, source == "room")
            del data["window_source"]
            self.check("responses/fetch_excerpt", response, False)
        retry = variant("future-events")["request"]["params"]
        inherited = variant("forward-room-window")["request"]["params"]
        self.assertEqual(retry, inherited | {"window": 1})

    def test_reversed_ranges(self):
        events = example("record_events")["request"]["params"]["events"]
        positions = [event["event_id"] for event in events]
        for name, upper in (("reversed-event-range", "before"), ("reversed-time-range", "to_time")):
            pair = variant(name)
            args = pair["request"]["params"]
            if upper == "before":
                self.assertGreater(positions.index(args["after"]["event_id"]),
                                   positions.index(args["before"]["event_id"]))
            else:
                self.assertGreater(datetime.fromisoformat(args["from_time"]),
                                   datetime.fromisoformat(args["to_time"]))
            data = pair["response"]["error"]["data"]
            self.assertEqual(data["reason"], "reversed_range")
            self.assertEqual(data["path"], "/params/" + upper)
