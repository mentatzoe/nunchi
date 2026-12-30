"""Check the exact public calls for the evaluation fixtures. No judge is invoked."""

import json
import subprocess
import sys

from contracts import ROOT, ContractCase, example, unique_keys, variant

EVALS = ROOT / "evals"


def indexed(path, key="case_id"):
    result = {}
    for line in (EVALS / path).read_text(encoding="utf-8").splitlines():
        row = json.loads(line, object_pairs_hook=unique_keys)
        if row[key] in result:
            raise ValueError(f"Repeated {key} in {path}: {row[key]}")
        result[row[key]] = row
    return result


class EvaluationContracts(ContractCase):
    def calls(self, case_id, *options):
        output = subprocess.check_output(
            [sys.executable, EVALS / "export.py", case_id, *options], text=True
        )
        calls = [json.loads(line, object_pairs_hook=unique_keys) for line in output.splitlines()]
        self.assertEqual(len({call["id"] for call in calls}), len(calls))
        for call in calls:
            self.assertIsInstance(call["id"], str)
            self.check("requests", call)
            self.check("requests/" + call["method"], call)
            self.params(call["method"], call["params"])
            if call["method"] == "record_events":
                # The batch envelope deliberately allows malformed items.
                for event in call["params"]["events"]:
                    self.check("requests/record_events#/$defs/event", event)
            self.assertNotRegex(json.dumps(call), r'"(case_id|expected|judgements|summary_review)":')
        return calls

    def check_setup(self, calls, data, available):
        participants = data["participants"]
        self.assertEqual([c["method"] for c in calls], [
            "set_room", *(["set_participant"] * len(participants)), "record_events"
        ])
        self.assertEqual(calls[0]["params"], data["room"])
        self.assertEqual([c["params"] for c in calls[1:-1]], participants)
        self.assertEqual(calls[-1]["params"], {
            "room_id": data["room"]["room_id"], "events": available
        })

    def test_fresh_store_setup_has_all_required_rooms(self):
        # Each fixture registers one room before any memberships or events.
        for path in ("recognition/events.jsonl", "scenes/inputs.jsonl"):
            for index, line in enumerate((EVALS / path).read_text(encoding="utf-8").splitlines(), 1):
                with self.subTest(fixture=path, line=index):
                    fixture = json.loads(line, object_pairs_hook=unique_keys)
                    room = fixture["room"]
                    self.assertNotIn("parent_id", room)
                    for person in fixture["participants"]:
                        memberships = [m["room_id"] for m in person.get("memberships", [])]
                        self.assertLessEqual(set(memberships), {room["room_id"]})
                        self.assertEqual(len(memberships), len(set(memberships)))

    def test_isolated_events_and_labels(self):
        events = indexed("recognition/events.jsonl")
        expected = indexed("recognition/expectations.jsonl")
        open_cases = {"build-unspecified", "question-unspecified", "reaction-unspecified",
                      "reaction-no-target", "reaction-type-only", "reaction-untyped",
                      "reaction-symbol-only"}
        self.assertSetEqual(events.keys() - expected.keys(), open_cases)
        self.assertFalse(expected.keys() - events.keys())
        self.assertFalse(events.keys() & indexed("scenes/cases.jsonl").keys())
        for key, case in events.items():
            with self.subTest(case=key):
                calls = self.calls(key)
                self.check_setup(calls[:-1], case, case["events"])
                event, = case["events"]
                self.assertEqual(calls[-1]["method"], "recognise")
                ref = dict(kind="event", room_id=case["room"]["room_id"], event_id=event["event_id"])
                params = {"event": ref}
                # Both author_id and a settings ID can precede profile creation.
                if "settings_for" in case:
                    params["settings_for"] = case["settings_for"]
                self.assertEqual(calls[-1]["params"], params)
                if key in expected:
                    category = expected[key]["category"]
                    self.assertIn(category, {"conversational", "non_conversational"})
                    self.check("types/assessments#/$defs/RecognitionValue/properties/category",
                               category)

    def test_recognition_setup_can_omit_profiles(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("eval_export", EVALS / "export.py")
        exporter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(exporter)
        case = indexed("recognition/events.jsonl")["reply-self"]
        full = list(exporter.recognition(case))
        without = list(exporter.recognition(dict(case, participants=[])))
        self.assertEqual(without, [call for call in full if call[0] != "set_participant"])
        self.assertEqual(without[-1][1]["settings_for"], case["events"][0]["author_id"])
        for method, params in without:
            self.params(method, params)

    def test_index_points_to_the_correct_cases_and_keys(self):
        index = (EVALS / "README.md").read_text(encoding="utf-8")
        labels = indexed("recognition/expectations.jsonl")
        for path in ("recognition/events.jsonl", "scenes/cases.jsonl"):
            for line, key in enumerate(indexed(path), 1):
                link = f"[{key}]({path}#L{line})"
                with self.subTest(case=key):
                    matches = [row for row in index.splitlines() if row.startswith("| " + link)]
                    self.assertEqual(len(matches), 1)
                    if path.startswith("recognition"):
                        actual = matches[0].strip("| ").split(" | ")[-1].strip(chr(96))
                        self.assertEqual(actual, labels.get(key, {}).get("category", "Open"))
                    elif key not in indexed("scenes/expectations.jsonl"):
                        self.assertIn("Open survey", matches[0])

    def test_controls_change_one_signal(self):
        cases = indexed("recognition/events.jsonl")
        pairs = [
            ("build-pipeline", "build-lookup", "trigger"),
            ("build-pipeline", "build-unspecified", "trigger"),
            ("question-body", "question-preview", "source"),
            ("question-body", "question-unspecified", "source"),
            ("status-body", "status-availability", "source"),
            ("reaction-like", "reaction-unspecified", "content"),
            ("reaction-unspecified", "reaction-type-only", "links"),
            ("reaction-no-target", "reaction-type-only", "content"),
            ("reaction-like", "reaction-untyped", "type"),
            ("reaction-no-target", "reaction-symbol-only", "type"),
            ("reaction-untyped", "reaction-symbol-only", "links"),
            ("reaction-like", "reaction-no-target", "links"),
            ("help", "embedded-instruction", "content"),
            ("text-busy", "text-greeting", "content"),
            ("reply-person", "reply-bot", "author_id"),
            ("reply-person", "reply-self", "author_id"),
        ]
        for left, right, field in pairs:
            with self.subTest(left=left, right=right):
                a, b = cases[left], cases[right]
                for key in ("participants", "room", "settings_for"):
                    self.assertEqual(a.get(key), b.get(key))
                x, y = a["events"][0], b["events"][0]
                self.assertEqual({k for k in x.keys() | y.keys() if x.get(k) != y.get(k)}, {field})
        self.assertEqual(cases["reply-self"]["events"][0]["author_id"],
                         cases["reply-self"]["settings_for"])
        self.assertEqual(cases["build-pipeline"]["events"][0]["links"][0]["relation"], "replies_to")
        for case, name in [("build-pipeline", "record-pipeline"), ("build-lookup", "record-lookup"),
                           ("build-unspecified", "record-trigger-missing")]:
            control = variant(name)["request"]["params"]["events"][0]
            event = cases[case]["events"][0]
            for field in ("type", "content", "trigger"):
                self.assertEqual(event.get(field), control.get(field))
        reaction = cases["reaction-like"]["events"][0]
        self.assertEqual(reaction["type"], "reaction")
        self.assertEqual(reaction["content"], "👍")
        self.assertEqual(reaction["links"][0]["relation"], "reacts_to")
        self.assertEqual(cases["reaction-symbol-only"]["events"][0],
                         {"event_id": reaction["event_id"], "content": "👍"})
        self.assertEqual(cases["reaction-type-only"]["events"][0],
                         {"event_id": reaction["event_id"], "type": "reaction"})
        for key, case in cases.items():
            if key.startswith("reaction-"):
                self.assertNotIn("trigger", case["events"][0])
        self.assertEqual(cases["question-unspecified"]["events"][0],
                         {"event_id": "m2", "content": "Did it work?"})

    def test_text_controls_hold_all_metadata_fixed_and_change_the_key(self):
        cases = indexed("recognition/events.jsonl")
        keys = indexed("recognition/expectations.jsonl")
        for case, original in (("text-busy", "busy"), ("text-greeting", "greeting")):
            event, = cases[case]["events"]
            self.assertEqual(set(event), {"event_id", "content"})
            self.assertEqual(event["content"], cases[original]["events"][0]["content"])
            self.assertEqual(keys[case]["category"], keys[original]["category"])
        self.assertNotEqual(keys["text-busy"]["category"], keys["text-greeting"]["category"])

    def test_unsupported_notice_never_omits_interpretation(self):
        for name, condition in (("notice-without-evidence", "empty"),
                                ("notice-with-conflict", "conflict")):
            result = variant(name)["response"]["result"]
            value = result["recognition"][0]["assessment"]["value"]
            self.assertEqual(value["category"], "non_conversational")
            self.assertEqual(value["confidence"], 1)
            setup = "record-pipeline" if condition == "empty" else "record-conflicting-notice"
            params = variant(setup)["request"]["params"]
            event, = params["events"]
            self.assertEqual(result["excerpt"]["events"], [dict(event, room_id=params["room_id"])])
            self.assertEqual(bool(value["evidence"]), condition != "empty")
            self.assertEqual(bool(value["contradictions"]), condition == "conflict")
            self.assertFalse(result["omissions"])
            self.assertEqual(result["interpreted_events"], result["targets"])
            self.assertEqual([x["assessment"]["status"] for x in result["classifications"]],
                             ["completed", "completed"])
            self.check("types/assessments#/$defs/RecognitionValue",
                       dict(value, evidence=["  "]), False)

    def test_recognition_outcomes_are_distinct(self):
        labels = indexed("recognition/expectations.jsonl")
        for key, name in [("build-pipeline", "pipeline"), ("build-lookup", "lookup")]:
            result = variant(name)["response"]["result"]["assessment"]
            self.assertEqual(result["status"], "completed")
            self.assertEqual(result["value"]["category"], labels[key]["category"])
        uncertain = variant("trigger-missing")["response"]["result"]["assessment"]
        self.assertEqual(uncertain["status"], "completed")
        self.assertEqual(uncertain["value"]["category"], "indeterminate")
        self.assertNotIn("build-unspecified", labels)
        failed = variant("recognition-failed")["response"]["result"]["assessment"]
        self.assertEqual(failed["status"], "failed")
        self.assertNotIn("value", failed)
        self.assertEqual(failed["error"]["code"], "provider_failed")

    def test_transcript_integrity(self):
        # Keep the independent archive checks in the same validation command.
        result = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", EVALS / "scenes"],
            stderr=subprocess.PIPE, text=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_scene_calls_use_the_same_available_history(self):
        scenes = indexed("scenes/inputs.jsonl", "scene_id")
        cases = indexed("scenes/cases.jsonl")
        targets = {"07-address": ["e11", "e12"], "25-offer": ["e4"],
                   "25-follow-up": ["e8"], "24-directors-cut": ["e15"]}
        self.assertEqual(cases.keys(), targets.keys())
        for key, case in cases.items():
            with self.subTest(case=key):
                scene = scenes[case["scene_id"]]
                calls = self.calls(key)
                by_id = self.calls(key, "--ids")
                self.assertEqual(calls[:-2], by_id[:-2])
                ids = [e["event_id"] for e in scene["events"]]
                self.assertEqual(case["through"], targets[key][-1])
                visible = scene["events"][:ids.index(case["through"]) + 1]
                offset = 3 if "settings" in case else 2
                self.check_setup(calls[:-offset], scene, visible)
                for batch in (calls, by_id):
                    self.assertEqual([c["method"] for c in batch[-2:]], ["request_reading", "classify"])
                    self.assertEqual(batch[-1]["params"], batch[-2]["params"])
                params, control = calls[-1]["params"], by_id[-1]["params"]
                self.assertEqual(params, case["params"])
                self.assertEqual(params["room"], {"name": scene["room"]["name"]})
                self.assertEqual(params["window"], {"rule": "all"})
                self.assertEqual(params["targets"], [{"event_id": t} for t in targets[key]])
                authors = {e["author_id"] for e in visible}
                matches = [p["participant_id"] for p in scene["participants"]
                           if p["participant_id"] in authors and params["participant"]["name"] in p["names"]]
                self.assertEqual(matches, [control["participant"]])
                refs = [dict(kind="event", room_id=scene["room"]["room_id"], event_id=t)
                        for t in targets[key]]
                self.assertEqual(control, dict(participant=matches[0], targets=refs,
                                               window=params["window"], dimensions=params["dimensions"]))
                if key == "25-follow-up":
                    self.assertIn("e4", [e["event_id"] for e in visible])
                if key == "24-directors-cut":
                    setup = calls[-3]
                    self.assertEqual(setup["method"], "set_judge_settings")
                    self.assertEqual(setup["params"]["scope"], {"room_id": scene["room"]["room_id"]})
                    custom = setup["params"]["set"]["dimensions"]
                    self.assertEqual(set(custom), {"teasing", "brevity"})
                    self.assertCountEqual(custom, params["dimensions"])
                    self.assertNotEqual(custom["teasing"]["question"], custom["brevity"]["question"])
                    for dimension in custom.values():
                        self.assertIn("yes", dimension["categories"])
                else:
                    self.assertEqual(params["dimensions"], ["tone"])

    def test_expected_outputs_and_open_surveys(self):
        expected = indexed("scenes/expectations.jsonl")
        self.assertEqual(set(expected), {"07-address"})
        self.assertEqual(set(expected["07-address"]), {"case_id", "addressees"})
        surveys = set(indexed("scenes/cases.jsonl")) - set(expected)
        self.assertEqual(surveys, {"25-offer", "25-follow-up", "24-directors-cut"})
        request = self.calls("07-address", "--ids")[-2]["params"]
        check, = expected["07-address"]["addressees"]
        self.assertEqual(check["event"], request["targets"][0])
        self.assertEqual(check["audience"]["participant_ids"], [request["participant"]])
        self.check("types/assessments#/$defs/KnownAudience", check["audience"])
        # Ensure the assessed fields actually exist on successful wire responses.
        reading = example("request_reading")["response"]["result"]
        audience = reading["addressees"][0]["assessment"]["value"]["audience"]
        self.check("types/assessments#/$defs/KnownAudience", audience)
        self.assertNotIn("summary", reading)
        for result in (reading, example("classify")["response"]["result"]):
            for item in result["classifications"]:
                self.assertTrue({"dimension", "scope", "events", "assessment"} <= item.keys())
                self.assertTrue({"category", "score", "confidence"} <= item["assessment"]["value"].keys())

    def test_omission_keeps_context_and_failure_allows_interpretation(self):
        mixed = variant("mixed-targets")["response"]["result"]
        notice, reply = mixed["targets"]
        self.assertEqual(mixed["omissions"][0]["event"], notice)
        self.assertEqual(mixed["interpreted_events"], [reply])
        self.assertEqual([e["event_id"] for e in mixed["excerpt"]["events"]],
                         [notice["event_id"], reply["event_id"]])
        self.assertEqual({c["scope"]: c["events"] for c in mixed["classifications"]},
                         {"targets": [reply], "excerpt": [notice, reply]})
        failed = variant("reading-after-failure")["response"]["result"]
        self.assertEqual(failed["recognition"][0]["assessment"]["status"], "failed")
        self.assertEqual(failed["interpreted_events"], failed["targets"])
        omitted = variant("all-omitted")["response"]["result"]
        self.assertEqual(omitted["interpreted_events"], [])
        for part in ("addressees", "classifications"):
            for row in omitted[part]:
                self.assertEqual(row["assessment"]["status"], "omitted")

    def test_scene_directory_matches_the_machine_readable_keys(self):
        import re
        guide = (EVALS / "scenes/README.md").read_text(encoding="utf-8")
        keys = indexed("scenes/expectations.jsonl")
        links = re.findall(r"\[([^\]]+)\]\(expectations[.]jsonl#L([0-9]+)\)", guide)
        self.assertEqual(len(links), len(keys))
        for number, case in enumerate(keys, 1):
            label, = [title for title, line in links if line == str(number)]
            self.assertIn(case, label)
        self.assertNotIn("two expected results", guide.lower())

    def test_paired_reading_controls(self):
        cases = indexed("controls.jsonl")
        directory = (EVALS / "README.md").read_text(encoding="utf-8")
        approved = indexed("scenes/inputs.jsonl", "scene_id")["25"]["events"]
        for line, (name, case) in enumerate(cases.items(), 1):
            with self.subTest(case=name):
                self.assertIn(f"[{name}](controls.jsonl#L{line})", directory)
                calls = self.calls(name)
                reads = [c["params"] for c in calls if c["method"] == "request_reading"]
                events, = [c["params"]["events"] for c in calls if c["method"] == "record_events"]
                self.assertEqual(len(events), len({e["event_id"] for e in events}))
                if case["kind"] == "perspective":
                    first, second = reads
                    self.assertNotEqual(first["participant"], second["participant"])
                    self.assertEqual(dict(first, participant=second["participant"]), second)
                    self.assertEqual([c["params"] for c in calls if c["method"] == "classify"], reads)
                    self.assertEqual([e["author_id"] for e in events[:2]], ["p1", "p2"])
                elif case["kind"] == "name":
                    self.assertEqual(reads[0]["parts"], ["addressees"])
                    self.assertNotIn("mentions", events[0])
                    self.assertEqual([r["params"]["names"] for r in calls
                                      if r["method"] == "set_participant"][1:], case["names"])
                else:
                    self.assertEqual(case["kind"], "window")
                    self.assertEqual([e for e in events if e["event_id"].startswith("e")
                                      and not e["event_id"].startswith("extra-")], approved)
                    self.assertEqual(len(events), 8 + 6 * case["blocks"])
                    self.assertEqual([r["window"] for r in reads], [5, 8, 16, 32, 64, 80])
                    self.assertTrue(all(r["targets"] == reads[0]["targets"] for r in reads))
                    self.assertEqual(reads[0]["targets"][0]["event_id"], "e8")
                    self.assertEqual(events[-1], approved[-1])
                    self.assertEqual(events, sorted(events, key=lambda event: event["timestamp"]))
                    last = {e["event_id"] for e in events[-8:]}
                    self.assertEqual(last & {"e3", "e4"}, set() if case["blocks"] else {"e3", "e4"})
                    extra = [e["type"] for e in events if e["event_id"].startswith("extra-")]
                    burst = ["message", "reaction", "edit", "join", "notice", "departure"]
                    self.assertEqual(extra, burst * case["blocks"])
