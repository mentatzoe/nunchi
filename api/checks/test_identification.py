"""A name can select a record for a read. Stored references retain their IDs."""

from copy import deepcopy

from contracts import METHODS, ContractCase, example, variant

READS = {
    "list_rooms", "fetch", "list_participants", "recognise", "classify",
    "request_reading", "fetch_related_events", "fetch_excerpt", "search_events",
    "fetch_settings",
}


def locate(request, path):
    """Return the parent and key for a selector path in the original request."""
    keys = [k.replace("~1", "/").replace("~0", "~") for k in path.split("/")[1:]]
    obj = request
    for key in keys[:-1]:
        obj = obj[int(key) if isinstance(obj, list) else key]
    return obj, int(keys[-1]) if isinstance(obj, list) else keys[-1]


class Identification(ContractCase):
    def test_stable_references(self):
        schema = "types/records#/$defs/Reference"
        for ref in [dict(kind="event", room_id="Trivia", event_id="q"),
                    dict(kind="participant", participant_id="A"),
                    dict(kind="room", room_id="T")]:
            self.check(schema, ref)
        self.check(schema, dict(kind="event", event_id="q"), False)

    def test_retries_accept_each_candidate_at_the_reported_path(self):
        for case in ("room", "author", "viewpoint", "event"):
            with self.subTest(case=case):
                original = variant("ambiguous-" + case)
                retry = variant("retry-" + case)
                data = original["response"]["error"]["data"]
                path = data["path"]
                candidates = data["candidates"]
                parent, key = locate(retry["request"], path)
                selected = parent[key]
                self.assertIn(selected, [c["reference"] for c in candidates])
                for candidate in candidates:
                    request = deepcopy(original["request"])
                    parent, key = locate(request, path)
                    self.assertNotEqual(parent[key], selected)
                    parent[key] = candidate["reference"]
                    self.check("requests/request_reading", request)
                result = retry["response"]["result"]
                self.assertEqual(result["newer_events"]["count"], int(case == "event"))
                if case == "event":
                    self.assertEqual(result["targets"], [selected])
                    self.assertEqual(result["newer_events"]["latest"], candidates[1]["reference"])
        error = variant("multiple-targets-ambiguous")["response"]["error"]
        self.assertEqual(error["data"]["path"], "/params/targets/1")

    def test_not_found_points_to_the_first_unresolved_input(self):
        for name, expected in [("missing-event", "/params/reference"),
                               ("selector-not-found", "/params/targets/0"),
                               ("multiple-targets-missing", "/params/targets/1")]:
            with self.subTest(case=name):
                sample = variant(name)
                request = sample["request"]
                data = sample["response"]["error"]["data"]
                self.assertEqual((data["code"], data["path"]), ("not_found", expected))
                parent, key = locate(request, data["path"])
                self.assertEqual(parent[key], request["params"]["reference"] if name == "missing-event"
                                 else variant("selector-not-found")["request"]["params"]["targets"][0])
                self.assertNotIn("candidates", data)
                self.assertNotIn("more", data)

    def test_missing_path_fails_for_every_read(self):
        for method in READS:
            with self.subTest(method=method):
                response = variant("missing-event")["response"]
                data = response["error"]["data"]
                data["part"] = method
                del data["path"]
                self.check("responses/" + method, response, False)
                self.check("responses", response, False)
        # A room disappearing after resolution is a part failure, not a bad selector.
        self.check("responses/request_reading", variant("room-replaced")["response"])

    def test_ambiguity_requires_a_path_and_distinct_candidates_of_one_kind(self):
        for case in ("room", "author", "viewpoint", "event"):
            with self.subTest(case=case):
                response = variant("ambiguous-" + case)["response"]
                for missing in ("path", "candidates", "more"):
                    malformed = deepcopy(response)
                    del malformed["error"]["data"][missing]
                    self.check("responses/request_reading", malformed, False)
                candidates = response["error"]["data"]["candidates"]
                candidates[1] = candidates[0]
                self.check("responses/request_reading", response, False)
                other = "author" if case == "room" else "room"
                candidates[1] = variant("ambiguous-" + other)["response"]["error"]["data"]["candidates"][0]
                self.check("responses/request_reading", response, False)

    def test_only_reads_allow_ambiguous_match(self):
        for method in METHODS:
            with self.subTest(method=method):
                response = variant("ambiguous-room")["response"]
                response["error"]["data"]["part"] = method
                self.check(f"responses/{method}", response, method in READS)

    def test_equivalent_lookups_and_returned_entities(self):
        reading = variant("reading-by-id")["response"]["result"]
        for name in ("reading-by-name", "reading-by-account", "reading-by-range",
                     "reading-within", "reading-latest"):
            self.assertEqual(variant(name)["response"]["result"], reading, name)
        room = variant("named-room")["response"]["result"]
        imported = variant("record-for-lookup")
        for event, outcome, stored in zip(imported["request"]["params"]["events"],
                                          imported["response"]["result"],
                                          reading["excerpt"]["events"], strict=True):
            self.assertEqual(dict(event, room_id=room["room_id"]), stored)
            self.assertEqual(outcome["event"], dict(kind="event", room_id=room["room_id"],
                                                   event_id=event["event_id"]))
        self.assertEqual(room, variant("fetch-named-room")["response"]["result"]["record"])
        self.assertIn(room, variant("rooms-by-platform")["response"]["result"])
        self.assertEqual(room["room_id"], reading["room_id"])
        self.assertEqual(variant("named-viewpoint")["response"]["result"]["participant_id"],
                         reading["participant"])
        self.assertEqual(variant("named-participant")["response"]["result"],
                         variant("fetch-named-participant")["response"]["result"]["record"])
        self.assertEqual(variant("excerpt-by-text")["response"]["result"], reading["excerpt"])
        self.assertEqual(variant("recognise-by-name")["response"]["result"], reading["recognition"][0])
        for name in ("fetch-local-event", "fetch-matching-event"):
            fetched = variant(name)["response"]["result"]
            self.assertEqual(fetched["record"], reading["excerpt"]["events"][-1])
            self.assertEqual(fetched["reference"], reading["targets"][0])

    def test_invalid_combinations(self):
        params = variant("reading-by-name")["request"]["params"]
        author = params["targets"][0]["author"]
        for room in ({}, "", {"name": ""}, {"name": "memes", "room_id": "r"}, {"server_name": ""}):
            self.params("request_reading", dict(params, room=room), False)
        for participant in ({}, "", {"name": "Alice", "participant_id": "p_17"},
                            {"account": {"channel": "discord"}}):
            self.params("request_reading", dict(params, participant=participant), False)
        within = {"duration_ms": 27}
        for target in [
            {}, {"room_id": "r"}, dict(author=author, author_id="a"), dict(text=""),
            dict(event_id="e", text="text"), dict(position="first"), dict(within={"duration_ms": 0}),
            dict(within=within, from_time="2020-10-10T00:00:00Z"),
            dict(within=within, to_time="2020-10-10T00:00:00Z"),
        ]:
            self.params("request_reading", dict(params, targets=[target]), False)
        for method, field in [("list_rooms", "parent"), ("list_participants", "room"),
                              ("fetch_settings", "participant"), ("fetch_settings", "room"),
                              ("search_events", "room")]:
            value = author if field == "participant" else params["room"]
            self.params(method, {field: value, field + "_id": "x"}, False)

    def test_event_lookup_requires_room_scope(self):
        for case in ("fetch-local-event", "fetch-matching-event", "excerpt-by-speaker",
                     "excerpt-by-time", "excerpt-by-text", "related-by-text", "recognise-by-name",
                     "classify-by-name", "reading-by-name", "reading-by-account", "reading-by-range",
                     "reading-within", "reading-latest", "ambiguous-room", "ambiguous-event",
                     "ambiguous-author", "ambiguous-viewpoint", "selector-not-found",
                     "retry-room", "retry-author", "retry-viewpoint"):
            with self.subTest(case=case):
                req = variant(case)["request"]
                del req["params"]["room"]
                self.params(req["method"], req["params"], False)
        for kind in ("room", "participant", "event"):
            self.params("fetch", dict(room="r", reference={"kind": kind}), False)

    def test_mutations_and_persisted_windows_require_ids(self):
        params = variant("reading-by-name")["request"]["params"]
        target = params["targets"][0]
        for method, field in [
            ("record_edit", "original"), ("record_deletion", "original"),
            ("set_room", "room_id"), ("delete_room", "room_id"),
            ("set_participant", "participant_id"), ("delete_participant", "participant_id"),
            ("record_events", "room_id"), ("set_excerpt_window", "room_id"),
            ("set_judge_settings", "scope"),
        ]:
            args = example(method)["request"]["params"]
            args[field] = {"room": params["room"]} if field == "scope" else target["author"]
            self.params(method, args, False)
        for window in [dict(rule="since_last_spoke", participant=target["author"]),
                       dict(rule="through", endpoint=target)]:
            self.params("set_excerpt_window", {"window": window}, False)
            self.params("request_reading", dict(params, window=window))
        event = example("record_events")["request"]["params"]["events"][0]
        event["links"] = [{"relation": "reply", "target": target}]
        self.check("requests/record_events#/$defs/event", event, False)
