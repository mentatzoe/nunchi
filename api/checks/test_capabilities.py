"""Caller-visible rules from the business capability model, checked without a runtime."""

import re

from contracts import API, ROOT, ContractCase, example, variant

ITEM = "requests/record_events#/$defs/event"
STORED = "types/records#/$defs/Event"
EVENT = {"kind": "event", "room_id": "r", "event_id": "e"}
WHEN = "2026-12-01T18:00:00Z"
SEEN = "2026-12-02T09:00:00Z"


class Capabilities(ContractCase):
    def test_contract_index_covers_the_model(self):
        model = (ROOT / "docs/Nunchi-Capability-Model.md").read_text(encoding="utf-8")
        guide = (API / "README.md").read_text(encoding="utf-8")
        section = guide.split("## Capability contracts\n")[1].split("\n## ")[0]
        capabilities = re.findall(r"^### (.+)$", model, re.M)
        table = next(t for t in section.split("\n\n") if t.startswith("| Capability |"))
        rows = re.findall(r"^\| (.+?) \| (.+) \|$", table, re.M)[2:]
        self.assertTrue(capabilities)
        self.assertCountEqual(capabilities, [name for name, _ in rows])
        for _, detail in rows:
            self.assertIn("(examples/", detail)

    def test_record_ids_do_not_require_profiles_or_judgements(self):
        self.params("set_room", {"room_id": "r"})
        self.params("set_participant", {"participant_id": "p"})
        self.params("set_participant", {"participant_id": "p", "memberships": [{"room_id": "r"}]})
        self.params("record_events", {"room_id": "r", "events": [{"event_id": "e"}]})
        self.params("record_events", {"events": [{"event_id": "e"}]}, False)
        for supplied in [{}, {"content": "Did it work?"}, {"content": ""}, {"author_id": "p"},
                         {"trigger": {"actor_id": "p"}}, {"trigger": {"kind": "lookup_requested"}},
                         {"source": "preview"}, {"type": "custom"}, {"mentions": ["p"]},
                         {"links": [{"relation": "reacts_to", "target": EVENT}]}]:
            with self.subTest(supplied=supplied):
                event = dict(event_id="other", **supplied)
                self.check(ITEM, event)
                self.check(STORED, dict(event, room_id="r", registered_at=SEEN))
        for bad in [{}, {"event_id": ""}, {"event_id": "e", "type": ""},
                    {"event_id": "e", "type": None}, {"event_id": "e", "trigger": {}},
                    {"event_id": "e", "content": None}]:
            self.check(ITEM, bad, False)

    def test_revision_link_is_required_even_when_text_is_unknown(self):
        for kind, relation in [("edit", "edits"), ("deletion", "deletes")]:
            args = {"event_id": "new", "original": EVENT}
            self.params("record_" + kind, args)
            self.params("record_" + kind, {"event_id": "new"}, False)
            event = {"event_id": "new", "type": kind}
            for schema, base in [(ITEM, event), (STORED, dict(event, room_id="r", registered_at=SEEN))]:
                self.check(schema, base, False)
                self.check(schema, dict(base, links=[dict(relation="quotes", target=EVENT)]), False)
                self.check(schema, dict(base, links=[dict(relation=relation, target=EVENT)]))

    def test_time_provenance_on_import_fetch_and_ambiguity(self):
        for times in [{}, {"timestamp": WHEN}, {"registered_at": SEEN},
                      {"timestamp": WHEN, "registered_at": SEEN}, {"registered_at": "15:53"}]:
            with self.subTest(times=times):
                valid = times.get("registered_at") != "15:53"
                self.check(ITEM, dict(event_id="e", **times), valid)
                for method in ("record_edit", "record_deletion"):
                    self.params(method, dict(event_id="new", original=EVENT, **times), valid)
                self.check(STORED, dict(room_id="r", event_id="e", **times), valid and bool(times))
                self.check("types/rpc#/$defs/EventCandidate", dict(reference=EVENT, **times),
                           valid and bool(times))

    def test_undated_example_is_consistent_across_calls(self):
        def result(name):
            return variant(name + "-without-type")["response"]["result"]

        original = variant("import-without-type")["request"]["params"]
        self.assertEqual(variant("replay-without-type")["request"]["params"], original)
        self.assertEqual([x["status"] for x in result("replay")], ["already_present"] * 2)
        events = original["events"]
        self.assertEqual([e["order"] for e in events], [1, 2])
        for event in events:
            self.assertFalse({"type", "timestamp", "registered_at"} & event.keys())
        stored = [dict(e, room_id=original["room_id"], registered_at=SEEN) for e in events]
        self.assertEqual(result("excerpt")["events"], stored)
        self.assertEqual(result("fetch")["record"], stored[-1])
        self.assertEqual(result("recognise")["event"], result("fetch")["reference"])
        self.assertEqual(result("author")["events"], stored[-1:])
        self.assertEqual(result("filter")["events"], [])

    def test_untyped_records_in_all_event_responses(self):
        for method in ("fetch", "fetch_excerpt", "search_events", "fetch_related_events",
                       "classify", "request_reading"):
            with self.subTest(method=method):
                response = example(method)["response"]
                result = response["result"]
                records = ([result["record"]] if method == "fetch"
                           else result.get("excerpt", result)["events"])
                self.assertTrue(records)
                for record in records:
                    record.pop("type", None)
                    record.pop("timestamp", None)
                    record["registered_at"] = SEEN
                self.check("responses/" + method, response)

    def test_records_given_to_judges_are_distinct_from_the_excerpt_and_citations(self):
        for name in ("window-too-small", "all-omitted", "recognition-only"):
            with self.subTest(case=name):
                result = variant(name)["response"]["result"]
                self.assertCountEqual(result["records_used"], result["targets"])

        # These fixtures have profiles and memberships for the listed people.
        # The missing-profile fixture has neither for Codex.
        for name, people in [("mixed-targets", ["CI", "Alice", "Codex"]),
                             ("later-message", ["Alice", "Codex"]),
                             ("missing-profile", ["Alice"]),
                             ("shortened", ["Alice", "Codex"])]:
            with self.subTest(case=name):
                result = variant(name)["response"]["result"]
                room = result["room_id"]
                expected = [dict(kind="room", room_id=room)]
                for person in people:
                    expected.append(dict(kind="participant", participant_id=person))
                    expected.append(dict(kind="membership", room_id=room, participant_id=person))
                expected.extend(dict(kind="event", room_id=room, event_id=e["event_id"])
                                for e in result["excerpt"]["events"])
                self.assertCountEqual(result["records_used"], expected)

        mixed = variant("mixed-targets")["response"]["result"]
        for tone in mixed["classifications"]:
            self.assertCountEqual(tone["assessment"]["value"]["records_used"], mixed["targets"])
        small = variant("window-too-small")["response"]["result"]
        self.assertIn("reply", [e["event_id"] for e in small["excerpt"]["events"]])
        self.assertNotIn("reply", [e["event_id"] for e in small["records_used"]])

    def test_room_fetch_returns_the_immediate_hierarchy_and_current_members(self):
        result = variant("fetch-room-hierarchy")["response"]["result"]
        parent = dict(kind="room", room_id=result["record"]["parent_id"])
        expected = [parent, dict(kind="room", room_id="Trivia"), dict(kind="room", room_id="Chess"),
                    dict(kind="participant", participant_id="Alice"),
                    dict(kind="participant", participant_id="Codex")]
        self.assertCountEqual(result["related"], expected)
        schema = "responses/fetch#/$defs/result"
        self.check(schema, dict(result, related=expected + [dict(EVENT, room_id="Games")]), False)
        self.check(schema, dict(result, related=expected[-2:]), False)
        leaf = variant("fetch-named-room")["response"]["result"]
        members = variant("list-by-room")["response"]["result"]
        self.assertCountEqual(leaf["related"], [dict(kind="participant",
                              participant_id=m["participant"]["participant_id"]) for m in members])
        self.assertEqual(variant("list-by-parent")["response"]["result"], [])

    def test_participant_fetch_returns_current_rooms_only(self):
        schema = "responses/fetch#/$defs/result"
        member = variant("fetch-named-participant")["response"]["result"]
        left = variant("fetch-after-leaving")["response"]["result"]
        self.assertEqual(left["record"], variant("remove-membership")["response"]["result"])
        for result in (member, left):
            rooms = [dict(kind="room", room_id=m["room_id"])
                     for m in result["record"]["memberships"]]
            self.assertCountEqual(result["related"], rooms)
            for extra in (result["reference"], EVENT):
                self.check(schema, dict(result, related=rooms + [extra]), False)
        self.check(schema, dict(member, related=[]), False)
        self.check(schema, dict(member, related=member["related"] * 2), False)
        self.check(schema, dict(left, related=member["related"]), False)

    def test_fixed_boundaries_are_valid_only_for_individual_reads(self):
        boundary = variant("unsavable-window")["request"]["params"]["window"]["endpoint"]
        settings = example("fetch_settings")["response"]["result"]
        for endpoint in (boundary, dict(room_id="Trivia", timestamp=WHEN)):
            window = dict(rule="through", endpoint=endpoint)
            for method in ("fetch_excerpt", "request_reading", "classify"):
                with self.subTest(endpoint=endpoint, method=method):
                    pair = example(method)
                    self.params(method, dict(pair["request"]["params"], window=window))
                    result = pair["response"]["result"]
                    result.get("excerpt", result)["window"] = window
                    self.check(f"responses/{method}#/$defs/result", result)
            for scope in ({}, {"room_id": "Trivia"}):
                with self.subTest(endpoint=endpoint, scope=scope):
                    self.params("set_excerpt_window", dict(scope, window=window), False)
                    default = dict(window=window, source="room" if scope else "global")
                    self.check("responses/set_excerpt_window#/$defs/result", default, False)
                    self.check("responses/fetch_settings#/$defs/result",
                               dict(settings, excerpt_window=default), False)

    def test_reusable_windows_can_be_saved_and_returned(self):
        for window in (3, dict(rule="all"), dict(rule="duration", duration_ms=60000),
                       dict(rule="since_last_spoke", participant_id="Codex")):
            for scope in ({}, {"room_id": "Trivia"}):
                with self.subTest(window=window, scope=scope):
                    self.params("set_excerpt_window", dict(scope, window=window))
                    default = dict(window=window, source="room" if scope else "global")
                    self.check("responses/set_excerpt_window#/$defs/result", default)
                    self.check("types/records#/$defs/Window", window)

    def test_event_content_is_optional_text(self):
        for obj in ({"event_id": "e"}, {"event_id": "e", "content": ""},
                    {"event_id": "e", "content": "👍", "type": "platform-specific",
                     "source": "custom", "trigger": {"kind": "custom"},
                     "links": [{"relation": "custom", "target": EVENT}]}):
            self.check(ITEM, obj)
            self.check(STORED, dict(obj, room_id="r", timestamp=WHEN))
        for value in ({"text": "hello"}, ["hello"], 0, False, None):
            self.check(ITEM, dict(event_id="e", content=value), False)
            self.params("record_edit", dict(event_id="new", original=EVENT, content=value), False)

    def test_missing_viewpoint_profile_retains_the_id_and_reports_the_gap(self):
        call = variant("missing-profile")
        participant = call["request"]["params"]["participant"]
        result = call["response"]["result"]
        self.assertEqual(result["participant"], participant)
        ref = dict(kind="participant", participant_id=participant)
        self.assertIn(ref, result["excerpt"]["missing"])
        self.assertNotIn(ref, result["records_used"])

    def test_clear_paths_and_membership_removal_are_explicit(self):
        for method, key in [("set_room", "room_id"), ("set_participant", "participant_id")]:
            identity = {key: "id"}
            self.params(method, identity)
            self.params(method, dict(identity, metadata={"topic": None}))
            self.params(method, dict(identity, clear=[["metadata", "topic"]]))
            for bad in (None, [], [[]], ["metadata.topic"]):
                self.params(method, dict(identity, clear=bad), False)
        self.params("set_participant", {"participant_id": "p", "remove_memberships": ["r"]})
        self.params("set_participant", {"participant_id": "p", "remove_memberships": []}, False)

    def test_search_continuation_preserves_filters_and_limit(self):
        first = example("search_events")
        second = variant("next-page")
        params = first["request"]["params"]
        page = first["response"]["result"]
        self.assertEqual(second["request"]["params"], dict(params, cursor=page["cursor"]))
        self.assertNotIn("cursor", second["response"]["result"])
        for call in (first, second):
            self.assertLessEqual(len(call["response"]["result"]["events"]), params["limit"])
        self.params("search_events", {"room_id": "r", "cursor": "opaque"})
        self.params("search_events", {"room_id": "r", "limit": 0}, False)

    def test_explicit_selection_and_failed_assessment(self):
        request = variant("recognition-only")["request"]["params"]
        self.assertEqual(request["parts"], [])
        for method in ("request_reading", "classify"):
            params = {"targets": request["targets"], "participant": request["participant"]}
            self.params(method, params)
            self.params(method, dict(params, dimensions=["tone"]))
            self.params(method, dict(params, dimensions=[]), False)
        failed = variant("recognition-failed")
        result = failed["response"]["result"]
        self.assertEqual(result["event"], failed["request"]["params"]["event"])
        self.assertEqual(result["assessment"]["status"], "failed")
        self.assertIn("error", result["assessment"])

    def test_zero_count_still_returns_room_latest(self):
        schema = "types/assessments#/$defs/NewerEvents"
        failure = variant("room-replaced")["response"]["result"]["newer_events"]
        self.check(schema, failure)
        for count in (0, 1):
            self.check(schema, dict(count=count, latest=EVENT))
            self.check(schema, dict(count=count), False)
            self.check(schema, dict(failure, count=count, latest=EVENT), False)
        self.check(schema, dict(count=-1, latest=EVENT), False)

    def test_each_judge_accepts_partial_overrides_at_each_scope(self):
        for scope in ({}, {"participant_id": "p"}, {"room_id": "r"},
                      {"room_id": "r", "participant_id": "p"}):
            for judge in ("recognition", "addressees", "classifications"):
                limits = {"execution_timeout_ms": 750, "queue_timeout_ms": 100,
                          "input_limit_bytes": 4096}
                values = ({"tone": {"targets": limits, "excerpt": {"queue_timeout_ms": 200}}}
                          if judge == "classifications" else limits)
                self.params("set_judge_settings", {"scope": scope, "set": {judge: values}})
