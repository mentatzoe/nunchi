"""Check wire contracts and example recovery sequences without a running library."""

from copy import deepcopy

from contracts import API, METHODS, ContractCase, example, load, variant
from test_identification import locate


class Recovery(ContractCase):
    def test_invalid_arguments_identify_the_field_across_all_operations(self):
        for method in METHODS:
            with self.subTest(method=method):
                self.params(method, dict(example(method)["request"]["params"], unexpected=True), False)
                schema = "responses/" + method
                for code in (-32602, 1001):
                    data = dict(reason="invalid_parameter", path="/params/unexpected")
                    if code == 1001:
                        data.update(part=method, code="invalid_input", reason="domain_rule")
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
        for prefix in (["recognition"], ["addressees"], ["summary"],
                       ["classifications", "tone", "excerpt"],
                       ["classifications", "brevity", "targets"]):
            for field, nested in (("provider", "model"), ("provider", "endpoint"),
                                  ("options", "temperature")):
                self.check_clear(prefix + [field], nested)
        self.check_clear(["dimensions", "brevity"], "categories")
        self.check_clear(["default_dimensions"], "0")
        for invalid in ([], ["room_id"], ["summary", "omission_min_confidence"],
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
        self.assertEqual(result["summary"]["status"], "completed")
        failed["assessment"] = jobs["brevity", "targets"]["assessment"]
        self.check("types/assessments#/$defs/ReadingClassification", failed, False)

    def test_recovery_keeps_existing_results_and_references(self):
        reading = variant("room-replaced")["response"]["result"]
        self.assertEqual(set(reading["newer_events"]), {"error"})
        self.assertEqual(reading["summary"]["status"], "completed")
        deleted = variant("delete-without-profile")
        setup = variant("settings-before-profile")["request"]["params"]
        self.assertEqual(deleted["request"]["params"], setup["scope"])
        self.assertIsNone(deleted["response"]["result"])
        page = variant("next-page")["request"]["params"]
        changed = variant("cursor-mismatch")
        self.assertEqual(dict(page, author_id="Codex"), changed["request"]["params"])
        self.assertEqual(changed["response"]["error"]["data"]["path"], "/params/cursor")
