"""Exercise every published contract, including protocol and domain failures."""

import json
import re
from urllib.parse import unquote, urldefrag, urljoin

from jsonschema import Draft202012Validator

from contracts import API, METHODS, ROOT, SCHEMAS, ContractCase, example, load, validator, variant


def references(node):
    if isinstance(node, dict):
        if "$ref" in node:
            yield node["$ref"]
        for child in node.values():
            yield from references(child)
    elif isinstance(node, list):
        for child in node:
            yield from references(child)


def anchors(path):
    headings = re.findall(r"^#{1,6} (.*)$", path.read_text(encoding="utf-8"), re.M)
    return {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings}


class Catalogue(ContractCase):
    def test_draft_and_local_references(self):
        self.assertTrue(SCHEMAS)
        for uri, schema in SCHEMAS.items():
            with self.subTest(schema=uri):
                self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
                Draft202012Validator.check_schema(schema)
                for ref in references(schema):
                    target, pointer = urldefrag(urljoin(uri, ref))
                    self.assertIn(target, SCHEMAS, ref)
                    node = SCHEMAS[target]
                    for part in unquote(pointer).split("/")[1:]:
                        key = part.replace("~1", "/").replace("~0", "~")
                        node = node[int(key) if isinstance(node, list) else key]
                    self.assertIsInstance(node, (dict, bool), ref)

    def test_every_operation_is_documented_and_has_both_contracts(self):
        design = (ROOT / "docs/Nunchi-Design.md").read_text(encoding="utf-8")
        self.assertCountEqual(METHODS, re.findall(r"^#### ([a-z_]+)$", design, re.M))
        for folder, suffix in [("requests", ".schema.json"), ("responses", ".schema.json"),
                               ("examples", ".json")]:
            self.assertCountEqual(
                [f"{name}{suffix}" for name in METHODS],
                [f.name for f in (API / folder).glob("*.json")],
            )

    def test_local_documentation_links_and_example_index(self):
        index = (API / "README.md").read_text(encoding="utf-8")
        for file in API.rglob("*.json"):
            self.assertIn(f"({file.relative_to(API).as_posix()})", index, str(file))
        for name in ("api/README.md", "docs/README.md", "docs/Nunchi-Overview.md",
                     "docs/Nunchi-Plan.md", "evals/README.md", "docs/Nunchi-Design.md",
                     "docs/Nunchi-Technical-Design.md"):
            doc = ROOT / name
            for link in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
                if link.startswith(("https:", "http:")):
                    continue
                with self.subTest(document=name, link=link):
                    file, _, fragment = link.partition("#")
                    target = doc.parent / file if file else doc
                    if target.is_dir():
                        target /= "README.md"
                    self.assertTrue(target.is_file())
                    if re.fullmatch(r"L[0-9]+", fragment):
                        rows = target.read_text(encoding="utf-8").splitlines()
                        self.assertIn(int(fragment[1:]), range(1, len(rows) + 1))
                    elif fragment:
                        self.assertIn(fragment, anchors(target))

    def test_inline_examples(self):
        index = (API / "README.md").read_text(encoding="utf-8")
        block = re.search(r"\x60{3}json\n(.*?)\n\x60{3}", index, re.S)
        self.assertEqual(json.loads(block[1]), variant("reading-by-name")["request"]["params"])
        samples = [load(p) for p in (API / "examples").rglob("*.json")]
        for name in ("Nunchi-Design", "Nunchi-Technical-Design"):
            doc = (ROOT / f"docs/{name}.md").read_text(encoding="utf-8")
            for raw in re.findall(r"\x60{3}(?:json|text)\n(.*?)\n\x60{3}", doc, re.S):
                if '"jsonrpc"' in raw:
                    obj = json.loads(raw)
                    self.assertTrue(any(obj in pair.values() for pair in samples), raw)


class Exchanges(ContractCase):
    def test_all_json_examples(self):
        for path in sorted((API / "examples").rglob("*.json")):
            with self.subTest(example=path.name):
                pair = load(path)
                if "request" not in pair:
                    self.assertEqual(pair["method"], "$/cancelRequest")
                    self.check("requests", pair)
                    continue
                req, res = pair["request"], pair["response"]
                valid = path.stem not in {
                    "invalid-connection-name", "invalid-connection-url",
                    "invalid-params", "unsavable-window", "incomplete-provider", "unsafe-provider",
                    "reserved-option", "nested-credential", "partial-provider-clear", "unsupported-scope"
                }
                self.check("requests", req, valid)
                self.check("responses", res)
                if isinstance(req, list):
                    self.assertIsInstance(res, list)
                    requests = [call for call in req if "id" in call]
                    replies = res
                else:
                    requests, replies = [req], [res]
                by_id = {reply["id"]: reply for reply in replies}
                self.assertEqual(len(by_id), len(replies), "Repeated reply ID")
                self.assertCountEqual([c["id"] for c in requests], list(by_id))
                for call in requests:
                    reply = by_id[call["id"]]
                    if path.parent == API / "examples":
                        self.assertIsInstance(call["id"], str)
                        self.assertEqual(call["method"], path.stem)
                        self.assertIn("result", reply)
                    self.check_pair(call, reply, valid, path.stem)

    def check_pair(self, call, reply, valid, case):
        method = call["method"]
        args = call.get("params", {})
        self.check(f"requests/{method}", call, valid)
        self.params(method, args, valid)
        self.check(f"responses/{method}", reply)
        if not valid:
            self.assertEqual(reply["error"]["code"], -32602)
        if "result" not in reply:
            return
        result = reply["result"]
        self.check(f"responses/{method}#/$defs/result", result)
        if method == "record_events":
            for index, (event, outcome) in enumerate(zip(args["events"], result, strict=True)):
                malformed = case == "partial-write" and index == 1
                self.check("types/records#/$defs/EventInput", event, not malformed)
                if malformed:
                    self.assertEqual(outcome["status"], "failed")
                    self.assertEqual(outcome["error"]["part"], f"events[{index}]")
        if method == "fetch_related_events":
            for event in result["events"]:
                self.check("requests/record_events#/$defs/event", event)
        if method in ("classify", "request_reading"):
            self.check_assessment(method, args, result, case)

    def check_assessment(self, method, args, result, case):
        settings = example("fetch_settings")["response"]["result"]["settings"]
        targets = result["targets"]
        if all(t.get("kind") == "event" for t in args["targets"]):
            self.assertEqual(targets, args["targets"])
        if isinstance(args.get("participant"), str):
            self.assertEqual(result["participant"], args["participant"])
        self.check("types/records#/$defs/Excerpt", result["excerpt"])
        if method == "classify":
            self.assertNotIn("recognition", result)
        else:
            for key in ("recognition", "addressees", "target_changes"):
                self.assertEqual([r["event"] for r in result[key]], targets)
            newer = result["newer_events"]
            self.assertEqual("count" in newer, "latest" in newer)
            if "count" in newer:
                self.assertEqual(newer["latest"]["room_id"], targets[-1]["room_id"])
                self.assertEqual(newer["count"] == 0, newer["latest"] == targets[-1])
            omitted = [row["event"] for row in result["omissions"]]
            self.assertCountEqual(result["interpreted_events"] + omitted, targets)
            for item in result["recognition"]:
                # These examples all use the illustrated default threshold.
                assessment = item["assessment"]
                value = assessment.get("value", {})
                minimum = settings["recognition"]["omission_min_confidence"]["value"]
                qualifies = (args.get("omit_non_conversational", True)
                             and assessment["status"] == "completed"
                             and value["category"] == "non_conversational"
                             and bool(value["evidence"])
                             and not value["contradictions"]
                             and value["confidence"] is not None
                             and value["confidence"] >= minimum)
                self.assertEqual(item["event"] in omitted, qualifies)
            parts = args.get("parts", ["addressees", "classifications"])
            self.assertNotIn("summary", result)
            for key in ("addressees", "classifications"):
                for row in result[key]:
                    self.assertEqual(row["assessment"]["status"] == "unrequested",
                                     key not in parts)

        # Per-judgement citations can be a strict subset of the supplied records.
        for assessment in [
            row["assessment"] for row in result.get("addressees", []) + result["classifications"]
        ]:
            if assessment.get("status") == "completed":
                for record in assessment["value"]["records_used"]:
                    self.assertIn(record, result["records_used"])

        dims = settings["dimensions"]
        if case == "unsupported-scope-reading":
            for name, definition in variant("custom-dimension")["request"]["params"]["set"]["dimensions"].items():
                dims[name] = {"value": definition, "source": "room"}
        seen = set()
        for row in result["classifications"]:
            key = (row["scope"], row["dimension"])
            self.assertNotIn(key, seen)
            seen.add(key)
            expected = result.get("interpreted_events", targets)
            if row["scope"] == "excerpt":
                expected = [dict(kind="event", room_id=e["room_id"], event_id=e["event_id"])
                            for e in result["excerpt"]["events"]]
            self.assertEqual(row["events"], expected)
            if row["assessment"]["status"] == "completed":
                answer = row["assessment"]["value"]
                self.assertIn(answer["category"], dims[row["dimension"]]["value"]["categories"])

    def test_only_structured_reading_parts_are_selectable(self):
        pair = example("request_reading")
        params = pair["request"]["params"]
        schema = load(API / "requests/request_reading.schema.json")
        parts = schema["$defs"]["params"]["properties"]["parts"]
        self.assertCountEqual(parts["default"], ["addressees", "classifications"])
        self.assertCountEqual(parts["items"]["enum"], parts["default"])
        for selection in ([], ["addressees"], ["classifications"], parts["default"]):
            self.params("request_reading", dict(params, parts=selection))
        self.params("request_reading", dict(params, parts=["summary"]), False)
        result = pair["response"]["result"]
        self.check("types/assessments#/$defs/Reading",
                   dict(result, summary={"status": "unrequested"}), False)
        self.params("set_judge_settings", {"scope": {}, "set": {
            "summary": {"prompt": "test"}}}, False)
        self.params("set_judge_settings", {"scope": {}, "clear": [["summary"]]}, False)
        settings = example("fetch_settings")["response"]["result"]
        judges = settings["settings"]
        self.check("responses/fetch_settings#/$defs/result",
                   dict(settings, settings=dict(judges, summary=judges["addressees"])), False)

    def test_target_tone_and_conversation_tone_keep_distinct_subjects(self):
        single = example("request_reading")["response"]["result"]
        multiple = variant("two-messages")["response"]["result"]
        self.assertEqual(single["excerpt"], multiple["excerpt"])
        for reading, selected in ((single, ["question"]), (multiple, ["offer", "question"])):
            events = reading["excerpt"]["events"]
            self.assertEqual(events[1]["author_id"], reading["participant"])
            self.assertEqual([e["event_id"] for e in events], ["offer", "reply", "question"])
            tone = {c["scope"]: c for c in reading["classifications"] if c["dimension"] == "tone"}
            self.assertEqual([r["event_id"] for r in tone["targets"]["events"]], selected)
            self.assertEqual([r["event_id"] for r in tone["excerpt"]["events"]],
                             ["offer", "reply", "question"])
            for scope in ("targets", "excerpt"):
                self.assertEqual(tone[scope]["assessment"]["status"], "completed")

    def test_tool_arguments_match_the_public_contract(self):
        tool = example("tool_definitions")["response"]["result"][0]
        schema = tool["input_schema"]
        Draft202012Validator.check_schema(schema)
        self.assertFalse(list(references(schema)))
        contract = validator("requests/list_rooms#/$defs/params")
        for params in [{}, {"parent_id": "r"}, {"parent": {"kind": "room", "room_id": "r"}},
                       {"parent": {"platform": "discord", "name": "memes"}}, {"parent": {}},
                       {"parent_id": "r", "parent": "r"}, {"other": True}]:
            self.assertEqual(Draft202012Validator(schema).is_valid(params),
                             contract.is_valid(params), params)

    def test_archived_input_shapes(self):
        # No expected social judgements are attached to these scenes.
        scenes = ROOT / "evals/scenes/inputs.jsonl"
        for line, raw in enumerate(scenes.read_text(encoding="utf-8").splitlines(), 1):
            with self.subTest(line=line):
                scene = json.loads(raw)
                self.params("set_room", scene["room"])
                for profile in scene["participants"]:
                    self.params("set_participant", profile)
                for event in scene["events"]:
                    self.check("requests/record_events#/$defs/event", event)
                    self.check("requests/record_events#/$defs/event",
                               dict(event, room_id=scene["room"]["room_id"]))

    def test_trivia_records_agree(self):
        reading = example("request_reading")["response"]["result"]
        record = example("fetch")["response"]["result"]["record"]
        self.check("requests/record_events#/$defs/event", record)
        self.assertEqual(record, reading["excerpt"]["events"][-1])
        self.assertEqual(reading["recognition"][0], example("recognise")["response"]["result"])
        self.assertEqual(reading["excerpt"], example("fetch_excerpt")["response"]["result"])

    def test_trigger_controls_change_one_field(self):
        baseline = variant("record-trigger-missing")["request"]["params"]["events"][0]
        for case in ("pipeline", "lookup", "trigger-missing"):
            row = variant(f"record-{case}")["request"]["params"]["events"][0]
            self.assertEqual(row["event_id"], variant(case)["request"]["params"]["event"]["event_id"])
            self.assertEqual({k: v for k, v in row.items() if k != "trigger"}, baseline)


class Protocol(ContractCase):
    def test_rpc_id_tokens(self):
        # Decode the original number spelling. Re-encoding a rounded value first
        # could turn the very input under test into a different request.
        tokens = ('2', '-3', '0', '"2"', '"2.0"', '9007199254740992', '9007199254740993')
        invalid = ('2.0', '2e0', '2E+1', '1.0000000000000001', '9007199254740993.0',
                   '1e-400', '1.5', 'true', 'false', 'null')
        for token in tokens + invalid:
            with self.subTest(token=token):
                valid = token in tokens
                call = json.loads('{"jsonrpc":"2.0","method":"configure","id":' + token +
                                  ',"params":{"store_path":"test.sqlite","save":true}}')
                cancel = json.loads('{"jsonrpc":"2.0","method":"$/cancelRequest","params":{"id":' +
                                    token + '}}')
                self.check("requests", call, valid)
                self.check("requests", cancel, valid)
                self.check("requests", [example("list_rooms")["request"], call], valid)
                reply = example("configure")["response"] | {"id": call["id"]}
                self.check("responses/configure", reply, valid)
                error = dict(jsonrpc="2.0", id=call["id"], error=dict(code=-32600, message="Invalid ID"))
                self.check("responses", error, valid or token == "null")

    def test_operation_id_types(self):
        for method in METHODS:
            pair = example(method)
            for value in (2, "2", "2.0", "日本語 🌱", 9007199254740992, 9007199254740993, 2.0):
                with self.subTest(method=method, value=value):
                    valid = type(value) is not float
                    self.check(f"requests/{method}", pair["request"] | {"id": value}, valid)
                    self.check(f"responses/{method}", pair["response"] | {"id": value}, valid)

    def test_mixed_batch_matches_by_id(self):
        pair = variant("batch")
        calls = pair["request"]
        self.assertEqual([call["id"] for call in calls], ["7", 7])
        self.assertEqual([reply["id"] for reply in pair["response"]], [7, "7"])
        for call, reply in zip(calls, reversed(pair["response"]), strict=True):
            self.assertEqual(reply, example(call["method"])["response"] | {"id": call["id"]})

    def test_cancel_reading_by_string_id(self):
        reading = example("request_reading")["request"]
        cancel = variant("cancel-notification")
        self.assertEqual(cancel["params"]["id"], reading["id"])
        self.assertEqual(variant("cancelled")["request"], reading)
        self.assertNotIn("id", cancel)

    def test_invalid_envelopes_and_arguments(self):
        for method in METHODS:
            with self.subTest(method=method):
                sample = example(method)
                req, res = sample["request"], sample["response"]
                for change in [{"method": "unknown"}, {"id": None},
                               {"params": dict(req["params"], nonexistent=True)}]:
                    self.check(f"requests/{method}", req | change, False)
                self.check(f"responses/{method}",
                           {k: v for k, v in res.items() if k != "result"}, False)
                self.check(f"responses/{method}", dict(res, result=11), False)
                failure = {"code": -32602, "message": "Invalid parameters"}
                self.check(f"responses/{method}", dict(res, error=failure), False)
                self.check(f"requests/{method}", dict(jsonrpc="2.0", id="x", method=method),
                           method in {"list_rooms", "fetch_settings", "tool_definitions"})
        self.check("requests", [], False)
        self.check("responses", [], False)
        self.check("requests", dict(jsonrpc="2.0", method="$/cancelRequest", id=1,
                                    params={"id": 2}), False)

    def test_error_codes_and_operation_names(self):
        errors = {1001: "invalid_input", 1002: "not_found", 1003: "limit_exceeded",
                  1004: "storage_unavailable", 1005: "provider_failed",
                  1006: "invalid_result", 1007: "timed_out", 1008: "cancelled"}
        lookup_paths = {
            "set_room": "/params/parent_id", "set_participant": "/params/memberships/1/room_id",
            "delete_room": "/params/room_id", "correct_event": "/params/expected",
            "erase_event": "/params/event",
            "fetch": "/params/reference", "list_rooms": "/params/parent",
            "list_participants": "/params/room", "search_events": "/params/room",
            "fetch_excerpt": "/params/anchor", "fetch_related_events": "/params/event",
            "recognise": "/params/event", "classify": "/params/targets/0",
            "request_reading": "/params/targets/0", "fetch_settings": "/params/participant",
        }
        for method in METHODS:
            schema = f"responses/{method}"
            for code, name in errors.items():
                with self.subTest(method=method, error=name):
                    data = {"part": method, "code": name}
                    if code == 1001:
                        data.update(reason="domain_rule", path="/params")
                    if code == 1001 and method in {"configure", "set_excerpt_window", "set_judge_settings"}:
                        data["settings_changed"] = False
                    if code == 1002:
                        if method not in lookup_paths:
                            # Only operations that require a record can fail a call-level lookup.
                            continue
                        data["path"] = lookup_paths[method]
                    if code == 1008 and method == "record_events":
                        data["processed"] = []
                    if code == 1005:
                        data.update(reason="cause_unknown", retryable=None)
                    if code == 1007:
                        data["phase"] = "queue"
                    err = {"code": code, "message": "Test failure", "data": data}
                    response = dict(jsonrpc="2.0", id=1, error=err)
                    self.check(schema, response)
                    other = 1001 if code != 1001 else 1002
                    self.check(schema, dict(response, error=dict(err, code=other)), False)
                    data["part"] = "fetch" if method != "fetch" else "configure"
                    self.check(schema, response, False)
            for code in (-32700, -32600, -32601, -32602, -32603):
                error = dict(code=code, message="Invalid request")
                if code == -32602:
                    error["data"] = dict(reason="invalid_parameter", path="/params")
                request_id = None if code in (-32700, -32600) else "1"
                self.check(schema, dict(jsonrpc="2.0", id=request_id, error=error))

    def test_timestamps_and_windows(self):
        stamp = "types/records#/$defs/Timestamp"
        for value in ("2026-02-30T10:00:00Z", "2026-01-01T12:15:12",
                      "2026-01-01T12:15:12.1234567Z"):
            self.check(stamp, value, False)
        for value in ("2026-11-12T12:11:22.120012+02:00", "2026-12-27T09:10:00Z"):
            self.check(stamp, value)
        ref = example("fetch")["request"]["params"]["reference"]
        window = "types/records#/$defs/Window"
        self.check(window, 0, False)
        for rule in [dict(rule="all"), dict(rule="through", endpoint=ref),
                     dict(rule="duration", duration_ms=1000),
                     dict(rule="since_last_spoke", participant_id="Alice")]:
            self.check(window, rule)
        self.params("configure", {"provider": {"model": "new"}}, False)
        self.params("set_excerpt_window", {"clear": True, "window": 3}, False)

    def test_event_and_assessment_boundaries(self):
        edit = dict(event_id="e", timestamp="2026-01-01T12:15:12Z", type="edit", content="abc")
        self.check("types/records#/$defs/EventInput", edit, False)
        value = example("recognise")["response"]["result"]["assessment"]["value"]
        for key in ("score", "confidence"):
            for number in (0, 1, None, -1, 2, "0.3"):
                updated = value | {key: number}
                if key == "score" and number is None:
                    updated["score_kind"] = None
                self.check("types/assessments#/$defs/RecognitionValue", updated,
                           number in (0, 1, None))
