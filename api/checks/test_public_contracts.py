"""Cross-check public examples against their source records and method schemas."""

import json
import re
import tomllib
from copy import deepcopy
from pathlib import PurePosixPath

from contracts import API, METHODS, ROOT, ContractCase, example, load, variant

GUIDE = (API / "README.md").read_text(encoding="utf-8")


class Connections(ContractCase):
    def test_connections_and_default_provider_are_independent(self):
        setup = variant("connections")
        connections = setup["request"]["params"]["connections"]
        self.assertEqual(setup["response"]["result"]["connections"], connections)
        self.assertIsNone(setup["response"]["result"]["provider"])
        self.params("configure", {"connections": connections})
        self.params("configure", {"store_path": "new.sqlite"})
        provider = example("configure")["request"]["params"]["provider"]
        self.params("configure", {"provider": provider})
        self.params("configure", {"provider": {"endpoint": "work"}}, False)
        choices = variant("connections-by-judge")["request"]["params"]["set"]
        selected = {v["provider"]["endpoint"] for v in choices.values()}
        self.assertGreater(len(selected), 1)
        self.assertLessEqual(selected, connections.keys())
        self.assertNotIn("key_env", connections["local-chat"])
        self.assertIn("key_env", connections["work"])

    def test_file_and_api_use_the_same_definitions(self):
        snippet, = re.findall(r"\x60{3}toml\n(.*?)\n\x60{3}", GUIDE, re.S)
        cfg = tomllib.loads(snippet)
        self.params("configure", cfg)
        self.assertEqual(cfg["store_path"], example("configure")["response"]["result"]["store_path"])
        self.assertEqual(cfg["connections"], variant("connections")["request"]["params"]["connections"])
        self.assertEqual(cfg["provider"], example("configure")["request"]["params"]["provider"])
        self.assertIn(cfg["provider"]["endpoint"], cfg["connections"])

    def test_protocols_belong_to_connections(self):
        setup = variant("connection-protocols")
        params = setup["request"]["params"]
        connections = params["connections"]
        self.assertEqual(setup["response"]["result"]["connections"], connections)
        protocols = {"chat_completions", "responses", "anthropic_messages",
                     "gemini_interactions", "openrouter_decisions"}
        self.assertEqual({c["protocol"] for c in connections.values()}, protocols)
        entry = load(API / "types/settings.schema.json")["$defs"]["Connection"]
        protocol = entry["properties"]["protocol"]
        self.assertEqual(set(protocol["enum"]), protocols)
        self.assertEqual(protocol["default"], "chat_completions")
        local = variant("connections")["request"]["params"]["connections"]["local-chat"]
        self.assertNotIn("protocol", local)
        self.assertEqual(connections["chat"]["url"], connections["choices"]["url"])
        self.assertNotEqual(connections["chat"]["key_env"], connections["choices"]["key_env"])
        provider = params["provider"]
        self.assertEqual(connections[provider["endpoint"]]["protocol"], "chat_completions")
        self.params("configure", {"provider": dict(provider, protocol="responses")}, False)
        self.params("set_judge_settings", {"scope": {}, "set": {
            "addressees": {"provider": dict(provider, protocol="responses")}}}, False)

    def test_each_protocol_has_a_live_case_in_the_evaluation_index(self):
        # Coverage of the plan only. Execution evidence comes from live runs.
        index = (ROOT / "evals/README.md").read_text(encoding="utf-8")
        section = index.split("### Model compatibility\n", 1)[1].split("\n### ", 1)[0]
        cases = [line for line in section.splitlines() if line.startswith("| [")]
        entry = load(API / "types/settings.schema.json")["$defs"]["Connection"]
        for protocol in entry["properties"]["protocol"]["enum"]:
            with self.subTest(protocol=protocol):
                self.assertTrue(any(f"`{protocol}`" in row and
                                    any(f"`{op}`" in row for op in
                                        ("recognise", "classify", "request_reading"))
                                    for row in cases))

    def test_connection_protocol_and_schema_support_in_both_directions(self):
        result = variant("connection-protocols")["response"]["result"]
        url = "https://gateway.example/v1"

        def check(entry, valid):
            connections = {"gateway": entry}
            self.params("configure", {"connections": connections, "save": True}, valid)
            self.check("responses/configure#/$defs/result",
                       dict(result, provider=None, connections=connections), valid)

        check({"url": url, "schema_models": ["m"]}, True)
        for value in (None, 1, "", "auto", "Responses", ["responses"]):
            with self.subTest(protocol=value):
                check({"url": url, "protocol": value}, False)
        for entry in result["connections"].values():
            with self.subTest(protocol=entry["protocol"]):
                check(entry, True)
                for models in ([], ["m"]):
                    check(dict(entry, schema_models=models), entry["protocol"] != "openrouter_decisions")

    def test_room_can_select_decisions_for_each_classification_scope(self):
        connections = variant("connection-protocols")["response"]["result"]["connections"]
        pair = variant("classification-providers")
        settings = pair["request"]["params"]["set"]
        self.assertEqual(pair["response"]["result"]["settings"], settings)
        endpoint = settings["addressees"]["provider"]["endpoint"]
        self.assertEqual(connections[endpoint]["protocol"], "responses")
        jobs = settings["classifications"]
        self.assertEqual(set(jobs["tone"]), {"targets", "excerpt"})
        self.assertEqual(set(jobs["brevity"]), {"targets"})
        self.assertIn("brevity", settings["dimensions"])
        for scopes in jobs.values():
            for judge in scopes.values():
                provider = judge["provider"]
                self.assertEqual(set(provider), {"endpoint", "model"})
                self.assertEqual(connections[provider["endpoint"]]["protocol"], "openrouter_decisions")

    def test_store_paths_in_requests_and_effective_settings(self):
        folder = PurePosixPath("/home/alice/project")
        saved = variant("save-store")
        self.assertTrue(saved["request"]["params"]["save"])
        for pair in (saved, example("configure")):
            path = PurePosixPath(pair["request"]["params"]["store_path"])
            self.assertFalse(path.is_absolute())
            self.assertEqual(pair["response"]["result"]["store_path"], str(folder / path))
        result = saved["response"]["result"]
        for path in ("/data/chat.db", r"C:\data\chat.db", "D:/chat.db", r"\\host\share\chat.db"):
            with self.subTest(absolute=path):
                self.params("configure", {"store_path": path})
                self.check("responses/configure#/$defs/result", dict(result, store_path=path))
        for path in ("chat.db", "../chat.db", "C:chat.db", r"\chat.db"):
            with self.subTest(relative=path):
                self.check("responses/configure#/$defs/result", dict(result, store_path=path), False)

    def test_provider_must_be_a_pair_even_when_saving_other_changes(self):
        rejected = variant("incomplete-provider")
        self.assertEqual(rejected["response"]["error"]["code"], -32602)
        for partial in ({"endpoint": "work"}, {"model": "audience-model"}):
            self.params("configure", {"provider": partial, "store_path": "other.db", "save": True}, False)
        for name in ("save-store", "connections"):
            self.assertIsNone(variant(name)["response"]["result"]["provider"])

    def test_unavailable_default_preserves_independent_settings(self):
        expected = example("fetch_settings")["response"]["result"]
        actual = variant("settings-without-default")["response"]["result"]
        settings = expected["settings"]
        for judge in (settings["addressees"],
                      *settings["classifications"]["tone"].values()):
            self.assertEqual(judge.pop("provider")["source"], "configured")
        self.assertEqual(actual, expected)
        self.assertEqual(actual["settings"]["recognition"]["provider"]["source"], "room")
        for bad in (None, {"source": "configured", "value": {"endpoint": "local-chat"}}):
            invalid = deepcopy(actual)
            invalid["settings"]["addressees"]["provider"] = bad
            self.check("responses/fetch_settings#/$defs/result", invalid, False)

    def test_trusted_bindings_use_environment_names_only(self):
        name = "gateway"
        url = "https://gateway.example/team/v1"
        self.params("configure", {"connections": {}}, False)
        self.params("configure", {"connections": {"": {"url": url}}}, False)
        for bad in ({"key_env": "KEY"}, {"url": url, "key": "literal"},
                    {"url": url, "key_env": "invalid name"}, {"url": url + "?key=literal"},
                    {"url": "https://name:secret@gateway.example/v1"}, {"url": "relative/path"}):
            with self.subTest(entry=bad):
                self.params("configure", {"connections": {name: bad}}, False)
                result = example("configure")["response"]["result"]
                result["connections"] = {name: bad}
                self.check("responses/configure#/$defs/result", result, False)
        self.params("set_judge_settings", {"scope": {}, "set": {
            "addressees": {"provider": {"endpoint": name, "model": "m", "key_env": "KEY"}}}}, False)


class JudgeConfiguration(ContractCase):
    def test_saved_anchor_and_cross_room_thread(self):
        saved = variant("room-speaker-window")
        self.assertEqual(saved["response"]["result"]["window"],
                         variant("since-last-spoke")["request"]["params"]["window"])
        thread = variant("thread-excerpt")["response"]["result"]
        child = variant("child-room")["response"]["result"]
        reply, = thread["events"]
        self.assertEqual(reply["room_id"], child["room_id"])
        self.assertEqual(thread["outside"], [reply["links"][0]["target"]])
        self.assertEqual(thread["outside"][0]["room_id"], child["parent_id"])
        self.assertFalse(thread["missing"])

    def test_workspace_is_a_trusted_connection_field(self):
        setup = variant("connection-protocols")["request"]["params"]["connections"]
        entry, = (v for v in setup.values() if v["protocol"] == "anthropic_messages")
        schema = "types/settings#/$defs/Connection"
        self.assertIn("workspace_id", entry)
        self.check(schema, entry)
        self.check(schema, {k: v for k, v in entry.items() if k != "workspace_id"})
        self.check(schema, {k: v for k, v in entry.items() if k != "protocol"}, False)
        for other in setup.values():
            if other["protocol"] != entry["protocol"]:
                self.check(schema, dict(other, workspace_id=entry["workspace_id"]), False)
        for bad in (None, 1, "", "a b", "bad\n", "bad\r\nvalue"):
            self.check(schema, dict(entry, workspace_id=bad), False)
        for key in ("workspace_id", "anthropic-workspace-id"):
            self.check("types/settings#/$defs/ModelOptions", {key: "other"}, False)
        self.check("types/settings#/$defs/ModelOptions", {"max_tokens": 256})

    def test_method_and_score_kind_are_required_even_for_missing_scores(self):
        for name, value in (
            ("RecognitionValue", example("recognise")["response"]["result"]["assessment"]["value"]),
            ("Classification", example("classify")["response"]["result"]["classifications"][0]
             ["assessment"]["value"]),
        ):
            schema = "types/assessments#/$defs/" + name
            for field in ("method", "score_kind"):
                self.check(schema, {k: v for k, v in value.items() if k != field}, False)
                self.check(schema, value | {field: "unknown"}, False)
            self.check(schema, dict(value, score_kind=None), False)
            self.check(schema, dict(value, score=None), False)
            self.check(schema, dict(value, score=None, score_kind=None))
            for method, kind in (("rules", "rule"), ("model", "estimate"),
                                 ("decision", "probability"), ("hybrid", "estimate")):
                self.check(schema, dict(value, method=method, score=0, score_kind=kind))
            self.check(schema, dict(value, method="model", score_kind="probability"), False)
            self.check(schema, dict(value, method="decision", score_kind="estimate"), False)

    def test_same_tone_different_score_meanings(self):
        generated, typed = example("classify"), variant("decision-score")
        self.assertEqual(generated["request"]["params"], typed["request"]["params"])

        def answer(pair):
            return pair["response"]["result"]["classifications"][0]["assessment"]["value"]

        left, right = map(answer, (generated, typed))
        self.assertEqual((left["category"], left["score"]), (right["category"], right["score"]))
        self.assertEqual((left["method"], left["score_kind"]), ("model", "estimate"))
        self.assertEqual((right["method"], right["score_kind"]), ("decision", "probability"))

    def test_prompt_is_judge_guidance(self):
        pair = variant("addressee-prompt")
        change = pair["request"]["params"]
        self.assertEqual(change["set"], pair["response"]["result"]["settings"])
        self.assertEqual(set(change["set"]["addressees"]), {"prompt"})
        for name in ("addressees", "recognition"):
            self.params("set_judge_settings", {"scope": {}, "set": {name: {"prompt": "guidance"}}})
            self.params("set_judge_settings", {"scope": {}, "set": {name: {"prompt": ""}}}, False)
        self.check("types/settings#/$defs/ModelOptions", {"prompt": "guidance"}, False)

    def test_silent_member_and_ambiguous_audience(self):
        named = variant("named-viewpoint")["request"]["params"]
        other = variant("second-codex")["request"]["params"]
        self.assertEqual(named["names"], other["names"])
        ids = [named["participant_id"], other["participant_id"]]
        self.assertEqual(len(set(ids)), 2)
        question, = variant("record-question-only")["request"]["params"]["events"]
        self.assertNotIn("mentions", question)
        self.assertNotIn(question["author_id"], ids)
        self.assertTrue(question["content"].startswith(named["names"][0]))
        for name, known in (("silent-member", ids[:1]), ("ambiguous-addressee", ids),
                            ("unresolved-addressee", [])):
            data = variant(name)["response"]["result"]
            self.assertEqual(data["participant"], question["author_id"])
            self.assertEqual(data["excerpt"]["events"], [dict(question, room_id=data["room_id"])])
            row, = data["addressees"]
            self.assertEqual(row["assessment"]["status"], "completed")
            value = row["assessment"]["value"]
            audience = value["audience"]
            refs = {r["participant_id"] for r in data["records_used"] if r["kind"] == "participant"}
            self.assertEqual(refs, {question["author_id"], *known})
            if len(known) == 1:
                self.assertEqual(audience, {"kind": "participants", "participant_ids": known})
            else:
                self.assertEqual(audience["kind"], "unknown")
                self.assertCountEqual(audience["alternatives"],
                                      [{"kind": "participants", "participant_ids": [p]} for p in known])

    def test_classification_without_individual_citations(self):
        value = {"category": "unclear", "method": "decision", "score": 0.5,
                 "score_kind": "probability", "confidence": None, "records_used": []}
        schema = "types/assessments#/$defs/Classification"
        self.check(schema, value)
        for field in ("score", "confidence"):
            for number in (0, 1, None, -0.1, 1.1, "0.5"):
                with self.subTest(field=field, value=number):
                    updated = value | {field: number}
                    if field == "score" and number is None:
                        updated["score_kind"] = None
                    self.check(schema, updated, number in (0, 1, None))
        self.check(schema, dict(value, choice="unclear"), False)

    def test_same_participant_key_before_profile_creation(self):
        saved = variant("settings-before-profile")
        scope = saved["request"]["params"]["scope"]
        participant = scope["participant_id"]
        self.assertEqual(saved["response"]["result"]["scope"], scope)
        changes = saved["request"]["params"]["set"]
        self.assertEqual(saved["response"]["result"]["settings"], changes)
        inspection = variant("inspect-before-profile")
        self.assertEqual(inspection["request"]["params"]["participant_id"], participant)
        expected = example("fetch_settings")["response"]["result"]
        for field, value in changes["recognition"].items():
            expected["settings"]["recognition"][field] = dict(source="participant", value=value)
        self.assertEqual(inspection["response"]["result"], expected)
        reading = variant("missing-profile")
        ref = dict(kind="participant", participant_id=participant)
        self.assertIn(ref, reading["response"]["result"]["excerpt"]["missing"])
        self.assertEqual(reading["request"]["params"]["participant"], participant)
        params = example("recognise")["request"]["params"]
        self.assertEqual(params["settings_for"], participant)
        self.assertEqual(params["event"], reading["request"]["params"]["targets"][0])
        self.params("recognise", dict(params, settings_for=ref))
        self.params("fetch_settings", dict(room_id="Trivia", participant=ref))

    def test_model_capabilities_belong_to_the_connection(self):
        pair = variant("connections")
        work = pair["request"]["params"]["connections"]["work"]
        judge = variant("connections-by-judge")["request"]["params"]["set"]["addressees"]
        self.assertIn(judge["provider"]["model"], work["schema_models"])
        self.assertNotIn("schema_models", judge["provider"])
        for models in ([], ["first", "second"], ["first", "first"], [""], [1], "all"):
            with self.subTest(models=models):
                self.params("configure", {"connections": {"work": dict(work, schema_models=models)}},
                            models in ([], ["first", "second"]))
        self.params("configure", {"provider": dict(judge["provider"], schema_models=[])}, False)

    def test_judge_options_have_one_contract_for_saved_and_effective_values(self):
        # Shared settings outlive any one process's protocol selection.
        cases = [({}, True), ({"temperature": 0.2, "vendor_flag": True}, True),
                 ({"truncation": "auto"}, True), ({"state": "example"}, True),
                 (None, False), ([], False), ({"": 0}, False)]
        cases.extend(({key: "reserved"}, False) for key in (
            "messages", "model", "protocol", "instructions", "prompt", "stream", "tools",
            "endpoint", "key_env", "x-api-key", "x-goog-api-key", "api_key", "headers",
            "extra_body", "base_url", "timeout"))
        for options, ok in cases:
            with self.subTest(options=options):
                for name in ("Judge", "Recognition"):
                    self.check("types/settings#/$defs/Stored" + name, {"options": options}, ok)
                    effective = {"options": {"source": "room", "value": options}}
                    self.check("types/settings#/$defs/Effective" + name, effective, ok)
        error = variant("reserved-option")["response"]["error"]
        self.assertEqual(error["code"], -32602)
        failed = variant("provider-rejects-option")["response"]["result"]["assessment"]
        self.assertEqual(failed["status"], "failed")
        self.assertEqual(failed["error"]["code"], "provider_failed")


class AssessmentBoundaries(ContractCase):
    def test_options_are_resolved_independently_of_the_connection(self):
        connections = variant("connection-protocols")["response"]["result"]["connections"]
        saved = variant("addressee-options")
        self.assertEqual(saved["request"]["params"]["scope"], {})
        settings = saved["request"]["params"]["set"]
        self.assertEqual(saved["response"]["result"]["settings"], settings)
        self.assertNotIn("provider", settings["addressees"])
        room = variant("classification-providers")["request"]["params"]
        inspection = variant("inherited-addressee-options")
        self.assertEqual(inspection["request"]["params"]["room_id"], room["scope"]["room_id"])
        audience = inspection["response"]["result"]["settings"]["addressees"]
        self.assertEqual(audience["options"], {"source": "global",
                                              "value": settings["addressees"]["options"]})
        self.assertEqual(audience["provider"], {"source": "room", "resolution": "resolved",
                                               "value": room["set"]["addressees"]["provider"]})
        endpoint = audience["provider"]["value"]["endpoint"]
        self.assertEqual(connections[endpoint]["protocol"], "responses")
        self.assertEqual(audience["options"]["value"], {"truncation": "auto"})

    def test_incompatible_addressee_options_preserves_full_context_and_completed_parts(self):
        result = variant("addressee-option-conflict")["response"]["result"]
        reference = example("request_reading")["response"]["result"]
        for name in ("targets", "excerpt", "recognition", "records_used"):
            self.assertEqual(result[name], reference[name])
        self.assertFalse(result["excerpt"]["shortened"])
        self.assertEqual(result["addressees"][0]["assessment"]["status"], "failed")
        error = result["addressees"][0]["assessment"]["error"]
        self.assertEqual((error["code"], error["part"]), ("provider_failed", "addressees"))
        self.assertEqual(error["reason"], "option_conflict")
        self.assertIs(error["retryable"], False)
        self.assertEqual([c["assessment"]["status"] for c in result["classifications"]],
                         ["completed", "completed"])

    def test_refusal_applies_only_to_the_named_answer(self):
        result = variant("excerpt-tone-refusal")["response"]["result"]
        tone = {entry["scope"]: entry for entry in result["classifications"]}
        self.assertEqual(set(tone), {"targets", "excerpt"})
        self.assertEqual(tone["targets"]["events"], result["interpreted_events"])
        self.assertEqual([e["event_id"] for e in tone["excerpt"]["events"]],
                         ["offer", "reply", "question"])
        self.assertEqual(tone["targets"]["assessment"]["status"], "completed")
        self.assertEqual(tone["targets"]["assessment"]["value"]["records_used"], [])
        self.assertTrue(result["records_used"])
        self.assertEqual(result["addressees"][0]["assessment"]["status"], "completed")
        refused = tone["excerpt"]["assessment"]
        self.assertEqual(refused["status"], "failed")
        self.assertEqual(refused["error"]["code"], "invalid_result")
        self.assertEqual(refused["error"]["part"], "classifications.excerpt.tone")
        self.assertNotIn("value", refused)


class Evidence(ContractCase):
    def test_every_event_fetch_has_exactly_the_direct_references(self):
        count = 0
        for path in (API / "examples").rglob("*.json"):
            obj = load(path)
            req = obj.get("request")
            if not isinstance(req, dict) or req.get("method") != "fetch":
                continue
            result = obj["response"].get("result", {})
            if result.get("reference", {}).get("kind") != "event":
                continue
            count += 1
            record = result["record"]
            refs = [dict(kind="room", room_id=record["room_id"])]
            if "author_id" in record:
                refs.append(dict(kind="participant", participant_id=record["author_id"]))
            for link in record.get("links", []):
                if link["target"] not in refs:
                    refs.append(link["target"])
            self.assertCountEqual(result["related"], refs, str(path))
        self.assertGreater(count, 0)
        incoming = example("fetch_related_events")
        original = example("fetch")["response"]["result"]
        edit = variant("fetch-edit")["response"]["result"]
        self.assertIn(edit["record"], incoming["response"]["result"]["events"])
        self.assertNotIn(edit["reference"], original["related"])
        self.assertIn(original["reference"], edit["related"])

    def test_event_reference_types_and_cardinality(self):
        name = "responses/fetch#/$defs/result"
        result = variant("fetch-edit")["response"]["result"]
        for ref in result["related"]:
            self.check(name, dict(result, related=[r for r in result["related"] if r != ref]), False)
            self.check(name, dict(result, related=result["related"] + [ref]), False)
        record = result["record"]
        record.pop("author_id")
        self.check(name, result, False)
        result["related"] = [r for r in result["related"] if r["kind"] != "participant"]
        record["mentions"] = ["Codex"]
        record["links"].append(deepcopy(record["links"][0]))
        self.check(name, result)
        original = example("fetch")["response"]["result"]
        original["related"].append(result["reference"])
        self.check(name, original, False)

    def test_missing_profiles_use_the_returned_excerpt_and_viewpoint(self):
        excerpt = variant("excerpt-before-profiles")["response"]["result"]
        self.assertEqual(set(excerpt), {"window", "events", "history_start", "outside",
                                        "missing", "errors", "shortened"})
        for kind in ["excerpt", "reading", "classification"]:
            call = variant(kind + "-before-profiles")
            result = call["response"]["result"]
            actual = result.get("excerpt", result)
            self.assertEqual(actual["events"], excerpt["events"])
            people = set()
            for event in actual["events"]:
                if "author_id" in event:
                    people.add(event["author_id"])
                people.update(event.get("mentions", []))
            if "participant" in call["request"]["params"]:
                people.add(call["request"]["params"]["participant"])
            missing = [dict(kind="participant", participant_id=p) for p in people - {"Alice"}]
            self.assertCountEqual(actual["missing"], missing)
            for ref in missing:
                self.assertNotIn(ref, result.get("records_used", []))
        # Codex is both the author of the reply and the viewpoint in this case.
        overlap = variant("missing-profile")["response"]["result"]["excerpt"]
        self.assertEqual(overlap["missing"], [dict(kind="participant", participant_id="Codex")])

    def test_missing_is_distinct_from_absent_fields_and_read_failures(self):
        name = "types/records#/$defs/Excerpt"
        excerpt = variant("excerpt-before-profiles")["response"]["result"]
        ref = excerpt["missing"][0]
        for bad in ([ref, ref], [dict(kind="room", room_id="Review")], [None], ["Bob"]):
            self.check(name, dict(excerpt, missing=bad), False)
        self.check(name, dict(excerpt, profiles=[]), False)
        self.check(name, dict(excerpt, missing=[dict(kind="event", room_id="Review", event_id="late")]))
        self.check("types/records#/$defs/Participant", dict(participant_id="Alice", memberships=[]))
        failure = dict(reference=ref, error=dict(code="storage_unavailable", part="excerpt",
                                                message="Profile lookup failed."))
        self.check(name, dict(excerpt, missing=excerpt["missing"][1:], errors=[failure]))
        self.check(name, dict(excerpt, missing=[failure]), False)
        unknown = dict(excerpt["events"][0], content="Can Bob check this?")
        del unknown["author_id"], unknown["mentions"]
        self.check(name, dict(excerpt, events=[unknown], missing=[]))


class CommandOutput(ContractCase):
    def test_bare_results_for_every_operation(self):
        for method in METHODS:
            with self.subTest(method=method):
                response = example(method)["response"]
                schema = f"responses/{method}#/$defs/result"
                self.check(schema, response["result"])
                self.check(schema, response, False)
        for case in ("partial-write", "partial-reading", "recognition-failed"):
            exchange = variant(case)
            method = exchange["request"]["method"]
            self.check(f"responses/{method}#/$defs/result", exchange["response"]["result"])

    def test_cli_stdout_and_status_examples(self):
        table = GUIDE.split("| Example input | JSON stdout | Exit |")[1].strip().split("\n\n")[0]
        rows = table.splitlines()[1:]
        self.assertGreaterEqual(len(rows), 3)
        for row in rows:
            link, value, status = row.strip("| ").split(" | ")
            path = re.search(r"\((examples/.+?\.json)\)", link)[1]
            pair = load(API / path)
            method = pair["request"]["method"]
            self.assertEqual(link.split("]")[0], "[" + method)
            response = pair["response"]
            field = "error" if "error" in response else "result"
            self.assertEqual(status, "Non-zero" if field == "error" else "0")
            raw = json.loads(value.strip(chr(96)))
            self.assertEqual(raw, response[field])
            self.check("types/rpc#/$defs/ApplicationError" if field == "error" else
                       f"responses/{method}#/$defs/result", raw)
