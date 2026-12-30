"""Check wire contracts and example recovery sequences without a running library."""

from copy import deepcopy

from contracts import API, METHODS, ContractCase, example, load, variant
from test_identification import locate


class Recovery(ContractCase):
    def test_connection_error_paths(self):
        for case, reason, path in (
            ("invalid-connection-name", "invalid_parameter", "/params/connections"),
            ("invalid-connection-url", "invalid_endpoint", "/params/connections/work~1eu~01/url"),
        ):
            with self.subTest(case=case):
                pair = variant(case)
                error = pair["response"]["error"]
                self.assertEqual(error["code"], -32602)
                self.assertEqual(error["data"], dict(reason=reason, path=path, settings_changed=False))
                self.assertNotIn("EXAMPLE_ONLY", str(error))
                obj, key = locate(pair["request"], path)
                connections = pair["request"]["params"]["connections"]
                if case == "invalid-connection-name":
                    self.assertIs(obj[key], connections)
                    for name in ("", "//host", "https://gateway.example"):
                        self.params("configure", {"connections": {name: {"url": "https://ok.example"}}}, False)
                else:
                    self.assertEqual(obj[key], connections["work/eu~1"]["url"])

    def test_invalid_arguments_identify_the_field_across_all_operations(self):
        for method in METHODS:
            with self.subTest(method=method):
                self.params(method, dict(example(method)["request"]["params"], unexpected=True), False)
                schema = "responses/" + method
                for code in (-32602, 1001):
                    data = dict(reason="invalid_parameter", path="/params/unexpected")
                    if code == 1001:
                        data.update(part=method, code="invalid_input", reason="domain_rule")
                    if method in {"configure", "set_judge_settings", "set_excerpt_window"}:
                        data["settings_changed"] = False
                    err = dict(code=code, message="Correct the indicated field.", data=data)
                    response = dict(jsonrpc="2.0", id=1, error=err)
                    self.check(schema, response)
                    for field in ("reason", "path"):
                        invalid = deepcopy(response)
                        del invalid["error"]["data"][field]
                        self.check(schema, invalid, False)

    def test_every_example_pointer_locates_the_supplied_input(self):
        for file in (API / "examples").rglob("*.json"):
            pair = load(file)
            response = pair.get("response")
            if not isinstance(response, dict):
                continue
            data = response.get("error", {}).get("data", {})
            if "path" in data:
                with self.subTest(file=file):
                    parent, key = locate(pair["request"], data["path"])
                    self.assertIn(key, range(len(parent)) if isinstance(parent, list) else parent)
        item = variant("partial-write")
        error = item["response"]["result"][1]["error"]
        parent, key = locate(item["request"], error["path"])
        self.assertNotIn("event_id", parent[key])
        self.assertEqual((error["reason"], key), ("missing_field", 1))

    def test_partial_failures_and_corrections_retain_their_meaning(self):
        result = variant("partial-write")["response"]["result"]
        self.assertEqual([row["status"] for row in result], ["recorded", "failed", "recorded"])
        for field in ("reason", "path"):
            bad = deepcopy(result)
            del bad[1]["error"][field]
            self.check("responses/record_events#/$defs/result", bad, False)
        error = variant("provider-rejects-option")["response"]["result"]["assessment"]["error"]
        self.assertEqual(error["reason"], "option_rejected")
        self.check("types/rpc#/$defs/PartError", dict(error, code="invalid_result"), False)
        for case, key in (("unsupported-scope", "allowed_scopes"), ("reserved-option", "settings_changed")):
            response = variant(case)["response"]
            del response["error"]["data"][key]
            self.check("responses/set_judge_settings", response, False)

    def test_path_encoding(self):
        for pointer in ("", "/params", "/params/set/a~1b~0", "/params/clear/0"):
            self.check("types/rpc#/$defs/InputPath", pointer)
        for pointer in ("/result", "/params/a~2b", "params", "/params/~"):
            self.check("types/rpc#/$defs/InputPath", pointer, False)

    def test_clear_values_as_units(self):
        for prefix in (["recognition"], ["addressees"],
                       ["classifications", "tone", "excerpt"],
                       ["classifications", "brevity", "targets"]):
            for field, nested in (("provider", "model"), ("provider", "endpoint"),
                                  ("options", "temperature")):
                self.check_clear(prefix + [field], nested)
        self.check_clear(["dimensions", "brevity"], "categories")
        self.check_clear(["default_dimensions"], "0")
        for invalid in ([], ["room_id"], ["addressees", "omission_min_confidence"],
                        ["recognition", "unknown"], ["classifications", "tone", "invalid"]):
            self.params("set_judge_settings", dict(scope={}, clear=[invalid]), False)

    def check_clear(self, path, nested):
        self.params("set_judge_settings", dict(scope={}, clear=[path]))
        self.params("set_judge_settings", dict(scope={}, clear=[path + [nested]]), False)

    def test_suggested_correction_matches_retry(self):
        attempt = variant("partial-provider-clear")
        retry = variant("clear-provider")
        data = attempt["response"]["error"]["data"]
        params = deepcopy(attempt["request"]["params"])
        self.assertFalse(data["settings_changed"])
        self.assertEqual(data["suggested_clear"], params["clear"][0][:-1])
        params["clear"] = [data["suggested_clear"]]
        self.assertEqual(retry["request"]["params"], params)
        expected = example("set_judge_settings")["response"]["result"]
        del expected["settings"]["recognition"]["provider"]
        self.assertEqual(retry["response"]["result"], expected)
        del data["suggested_clear"]
        self.check("responses/set_judge_settings", attempt["response"], False)

    def test_dependency_and_combined_correction(self):
        saved = variant("custom-dimension")["response"]["result"]
        blocked = variant("dimension-in-use")["response"]
        data = blocked["error"]["data"]
        self.assertFalse(data["settings_changed"])
        affected, = data["affected_defaults"]
        self.assertEqual(affected["scope"], saved["scope"])
        name = affected["dimension"]
        saved["settings"]["default_dimensions"].remove(name)
        del saved["settings"]["dimensions"]
        retry = variant("remove-dimension")
        params = retry["request"]["params"]
        self.assertEqual(params["clear"], [["dimensions", name]])
        self.assertEqual(params["set"]["default_dimensions"], saved["settings"]["default_dimensions"])
        self.assertEqual(retry["response"]["result"], saved)
        data["affected_defaults"] = []
        self.check("responses/set_judge_settings", blocked, False)

    def test_allowed_scopes_match_stored_and_effective_settings(self):
        case = variant("unsupported-scope")
        self.assertEqual(case["response"]["error"]["data"]["allowed_scopes"], ["targets"])
        for scope in ("targets", "excerpt"):
            for dimension in ("tone", "brevity"):
                ok = dimension == "tone" or scope == "targets"
                values = {dimension: {scope: {"input_limit_bytes": 4096}}}
                self.params("set_judge_settings", dict(scope={}, set=dict(classifications=values)), ok)
                effective = example("fetch_settings")["response"]["result"]["settings"]
                values[dimension][scope]["input_limit_bytes"] = dict(source="room", value=4096)
                effective["classifications"] = values
                self.check("types/settings#/$defs/EffectiveSettings", effective, ok)

    def test_only_failure_can_report_an_unsupported_job(self):
        result = variant("unsupported-scope-reading")["response"]["result"]
        jobs = {(c["dimension"], c["scope"]): c for c in result["classifications"]}
        failed = jobs.pop(("brevity", "excerpt"))
        self.assertEqual(failed["assessment"]["error"]["reason"], "unsupported_scope")
        self.assertEqual(set(jobs), {("brevity", "targets"), ("tone", "targets"), ("tone", "excerpt")})
        for job in jobs.values():
            self.assertEqual(job["assessment"]["status"], "completed")
        self.assertEqual(result["addressees"][0]["assessment"]["status"], "completed")
        failed["assessment"] = jobs["brevity", "targets"]["assessment"]
        self.check("types/assessments#/$defs/ReadingClassification", failed, False)

    def test_recovery_keeps_existing_results_and_references(self):
        reading = variant("room-replaced")["response"]["result"]
        self.assertEqual(set(reading["newer_events"]), {"error"})
        self.assertEqual(reading["addressees"][0]["assessment"]["status"], "completed")
        deleted = variant("delete-without-profile")
        setup = variant("settings-before-profile")["request"]["params"]
        self.assertEqual(deleted["request"]["params"], setup["scope"])
        self.assertIsNone(deleted["response"]["result"])
        page = variant("next-page")["request"]["params"]
        changed = variant("cursor-mismatch")
        self.assertEqual(dict(page, author_id="Codex"), changed["request"]["params"])
        self.assertEqual(changed["response"]["error"]["data"]["path"], "/params/cursor")


class ClassificationRecovery(ContractCase):
    def test_unknown_name_preserves_every_independent_result(self):
        for method, name in (("classify", "mixed-dimensions"),
                             ("request_reading", "reading-mixed-dimensions")):
            with self.subTest(method=method):
                case = variant(name)
                request = case["request"]
                result = case["response"]["result"]
                failures = [r for r in result["classifications"] if r["assessment"]["status"] == "failed"]
                row, = failures
                error = row["assessment"]["error"]
                parent, key = locate(request, error["path"])
                self.assertIs(parent, request["params"]["dimensions"])
                self.assertEqual((key, parent[key]), (1, row["dimension"]))
                self.assertEqual((row["scope"], row["events"]), ("targets", result["targets"]))
                self.assertEqual(error["part"], "classifications.targets." + parent[key])
                self.assertEqual(error["reason"], "unknown_dimension")
                self.assertEqual(error["code"], "invalid_input")
                self.assertNotIn(parent[key], error["available_dimensions"])
                defined = example("fetch_settings")["response"]["result"]["settings"]["dimensions"]
                self.assertCountEqual(error["available_dimensions"], defined)
                result["classifications"].remove(row)
                self.assertEqual(result, example(method)["response"]["result"])

    def test_all_unknown_retains_context_without_judge_input(self):
        result = variant("unknown-dimension")["response"]["result"]
        self.assertTrue(result["excerpt"]["events"])
        self.assertEqual(result["records_used"], [])
        row, = result["classifications"]
        self.assertEqual(row["assessment"]["status"], "failed")
        self.assertEqual(row["assessment"]["error"]["path"], "/params/dimensions/0")
        other = deepcopy(row)
        other["dimension"] = "another"
        other["assessment"]["error"].update(path="/params/dimensions/1", part="classifications.targets.another")
        result["classifications"].append(other)
        self.check("types/assessments#/$defs/DirectResult", result)
        result["records_used"] = result["targets"]
        self.check("types/assessments#/$defs/DirectResult", result, False)

    def test_unknown_dimension_requires_actionable_details(self):
        row = variant("unknown-dimension")["response"]["result"]["classifications"][0]
        err = row["assessment"]["error"]
        err["available_dimensions"].append("brevity")
        for kind in ("DirectClassification", "ReadingClassification"):
            schema = "types/assessments#/$defs/" + kind
            self.check(schema, row)
            self.check(schema, dict(row, scope="excerpt"), False)
            self.check(schema, dict(row, dimension="tone"), False)
            for field in ("path", "available_dimensions", "reason"):
                bad = deepcopy(row)
                del bad["assessment"]["error"][field]
                self.check(schema, bad, False)
            for change in (dict(available_dimensions=[]), dict(available_dimensions=["tone", "tone"]),
                           dict(code="provider_failed"), dict(path="/params/targets/0"),
                           dict(part="addressees")):
                bad = deepcopy(row)
                bad["assessment"]["error"].update(change)
                self.check(schema, bad, False)
        old = dict(code=1001, message="Unknown dimension", data=dict(
            code="invalid_input", part="classify", reason="unknown_dimension", path=err["path"]))
        self.check("responses/classify", dict(jsonrpc="2.0", id=1, error=old), False)


class RoomSettings(ContractCase):
    def test_advance_settings_sources_agree_across_operations(self):
        room = variant("settings-before-room")
        joint = variant("settings-before-both")
        window = variant("window-before-room")
        inspect = variant("inspect-before-room")
        args = inspect["request"]["params"]
        room_id = args["room"]["room_id"]
        scope = dict(room_id=room_id, participant_id=args["participant_id"])
        self.assertEqual(room["request"]["params"]["scope"], dict(room_id=room_id))
        self.assertEqual(joint["request"]["params"]["scope"], scope)
        self.assertEqual(window["request"]["params"]["room_id"], room_id)
        expected = example("fetch_settings")["response"]["result"]
        for pair, source in ((room, "room"), (joint, "participant_in_room")):
            saved = pair["response"]["result"]
            self.assertEqual(saved["scope"], pair["request"]["params"]["scope"])
            self.assertEqual(saved["settings"], pair["request"]["params"]["set"])
            for field, value in saved["settings"]["recognition"].items():
                effective = dict(value=value, source=source)
                if field == "provider":
                    effective["resolution"] = "resolved"
                expected["settings"]["recognition"][field] = effective
        self.assertEqual(window["response"]["result"], expected["excerpt_window"])
        self.assertEqual(inspect["response"]["result"], expected)
        for params in (scope, args, dict(room=room_id, participant_id=args["participant_id"])):
            self.params("fetch_settings", params)
        self.params("fetch_settings", dict(args, room_id=room_id), False)
        self.params("set_excerpt_window", dict(room_id=room_id, clear=True))
        self.params("set_judge_settings", dict(scope=scope, clear=[["recognition"]]))
        by_name = variant("settings-before-room-by-name")
        self.assertEqual(by_name["request"]["params"]["room"]["name"], room_id)
        error = by_name["response"]["error"]
        self.assertEqual((error["code"], error["data"]["path"]), (1002, "/params/room"))


class ImportCancellation(ContractCase):
    def test_resume_after_processed_items_and_repair_failure(self):
        case = variant("cancelled-import")
        req = case["request"]
        cancel = variant("cancel-import-notification")
        self.assertNotIn("id", cancel)
        self.assertEqual(cancel["params"]["id"], req["id"])
        error = case["response"]["error"]
        self.assertEqual((error["code"], error["data"]["part"]), (1008, "record_events"))
        statuses = error["data"]["processed"]
        original = variant("partial-write")
        self.assertEqual(req["params"], original["request"]["params"])
        self.assertEqual(statuses, original["response"]["result"][:2])
        self.assertEqual([item["status"] for item in statuses], ["recorded", "failed"])
        resume = variant("resume-import")
        repair = variant("repair-import-item")
        events = req["params"]["events"]
        self.assertEqual(resume["request"]["params"], dict(req["params"], events=events[len(statuses):]))
        self.assertEqual(resume["response"]["result"], original["response"]["result"][len(statuses):])
        fixed, = repair["request"]["params"]["events"]
        self.assertEqual(fixed, dict(events[1], event_id="reply"))
        self.assertEqual(len({p["request"]["id"] for p in (case, resume, repair)}), 3)
        committed = [statuses[0]] + resume["response"]["result"] + repair["response"]["result"]
        self.assertCountEqual(committed, example("record_events")["response"]["result"])

    def test_only_cancelled_imports_have_processed_statuses(self):
        response = variant("cancelled-import")["response"]
        data = response["error"]["data"]
        del data["processed"]
        self.check("responses/record_events", response, False)
        for processed in ([], variant("replay")["response"]["result"]):
            data["processed"] = processed
            self.check("responses/record_events", response)
        for processed in (None, ["recorded"], [{"status": "recorded"}]):
            data["processed"] = processed
            self.check("responses/record_events", response, False)
        for case in ("cancelled", "store-unavailable"):
            other = variant(case)
            other["response"]["error"]["data"]["processed"] = []
            self.check("responses/" + other["request"]["method"], other["response"], False)
