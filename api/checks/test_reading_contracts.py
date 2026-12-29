"""Cross-check the published reading and recovery contracts without invoking models."""


from contracts import ContractCase, example, variant


def result(name):
    return variant(name)["response"]["result"]


class ReadingContracts(ContractCase):
    def test_explicit_audience_with_two_viewpoints(self):
        base = example("request_reading")
        other = variant("alice-viewpoint")
        self.assertEqual(other["request"]["params"],
                         dict(base["request"]["params"], participant="Alice"))
        self.assertEqual(other["response"]["result"],
                         dict(base["response"]["result"], participant="Alice"))
        value = result("alice-viewpoint")["addressees"][0]["assessment"]["value"]
        self.assertEqual(value["audience"]["participant_ids"], ["Codex"])

    def test_partial_window_preserves_subjects(self):
        full = result("two-messages")
        cut = result("partial-window")
        self.assertEqual(cut["targets"], full["targets"])
        self.assertEqual(cut["recognition"], full["recognition"])
        self.assertEqual([a["assessment"]["status"] for a in cut["recognition"]],
                         ["completed", "completed"])
        self.assertEqual(cut["excerpt"], result("window-too-small")["excerpt"])
        first, last = cut["addressees"]
        self.assertEqual(last, full["addressees"][1])
        self.assertEqual(last["assessment"]["status"], "completed")
        tone = {r["scope"]: r for r in cut["classifications"]}
        self.assertEqual(tone["targets"]["events"], full["targets"])
        self.assertEqual([e["event_id"] for e in tone["excerpt"]["events"]], ["reply", "question"])
        self.assertEqual(tone["excerpt"]["assessment"]["status"], "completed")
        for row in (first, tone["targets"]):
            self.assertEqual(row["assessment"]["error"]["code"], "limit_exceeded")
        self.assertNotIn(full["targets"][0],
                         tone["excerpt"]["assessment"]["value"]["records_used"])

    def test_omission_control_is_independent_of_recognition(self):
        before = result("all-omitted")
        after = result("omission-disabled")
        flag = "omit_non_conversational"
        self.assertIs(variant("omission-disabled")["request"]["params"][flag], False)
        self.assertEqual(before["recognition"], after["recognition"])
        self.assertEqual(before["excerpt"], after["excerpt"])
        self.assertEqual(after["recognition"][0]["assessment"]["value"]["confidence"], 1)
        self.assertFalse(before["interpreted_events"])
        self.assertEqual(after["interpreted_events"], after["targets"])
        self.assertEqual(after["omissions"], [])
        for a in after["addressees"] + after["classifications"]:
            self.assertEqual(a["assessment"]["status"], "completed")
        saved = variant("save-omission-policy")
        self.assertEqual(saved["request"]["params"]["set"], saved["response"]["result"]["settings"])
        settings = example("fetch_settings")["response"]["result"]["settings"]["recognition"]
        self.assertEqual(settings[flag], {"value": True, "source": "configured"})
        for scope in ({}, {"participant_id": "p"}, {"room_id": "r"},
                      {"participant_id": "p", "room_id": "r"}):
            self.params("set_judge_settings", {"scope": scope, "clear": [["recognition", flag]]})
            for value in (False, True, 0, 1, "false", None):
                valid = isinstance(value, bool)
                self.params("set_judge_settings", {"scope": scope, "set": {
                    "recognition": {flag: value, "omission_min_confidence": 1}}}, valid)
                self.params("request_reading", dict(variant("all-omitted")["request"]["params"],
                                                    **{flag: value}), valid)
        self.params("classify", dict(example("classify")["request"]["params"], **{flag: False}), False)

    def test_change_check_is_separate_from_evidence(self):
        original = example("request_reading")["response"]["result"]
        changed = result("changed-target")
        for k in original.keys() - {"newer_events", "target_changes"}:
            self.assertEqual(original[k], changed[k], k)
        row, = changed["target_changes"]
        self.assertEqual(changed["newer_events"]["count"], 2)
        for key, operation in (("edits", "record_edit"), ("deletions", "record_deletion")):
            event, = row[key]
            params = example(operation)["request"]["params"]
            self.assertEqual(params["original"], row["event"])
            self.assertEqual(event, dict(row["event"], event_id=params["event_id"]))
            self.assertNotIn(event, changed["records_used"])
        first, last = result("changed-first-target")["target_changes"]
        self.assertEqual(first["error"]["code"], "not_found")
        self.assertEqual((last["edits"], last["deletions"]), ([], []))
        self.assertEqual(result("changed-first-target")["newer_events"], original["newer_events"])
        for name in ("room-replaced", "anchor-removed"):
            error, = result(name)["target_changes"]
            self.assertEqual(error["error"]["part"], "target_changes")
        schema = "types/assessments#/$defs/TargetChange"
        self.check(schema, dict(first, edits=[], deletions=[]), False)
        self.check(schema, dict(row, edits=row["edits"] * 2), False)
        self.check(schema, dict(first, error=dict(first["error"], code="storage_unavailable")))
        self.check(schema, dict(first, error=dict(first["error"], code="provider_failed")), False)
        self.check("types/assessments#/$defs/Reading", dict(changed, target_changes=[]), False)

    def test_name_candidate_does_not_rewrite_content(self):
        event, = variant("record-lowercase-name")["request"]["params"]["events"]
        reply = result("lowercase-audience")
        self.assertEqual(reply["excerpt"]["events"], [dict(event, room_id=reply["room_id"])])
        self.assertTrue(event["content"].startswith("@codex,"))
        self.assertEqual(reply["addressees"][0]["assessment"]["value"]["audience"],
                         result("silent-member")["addressees"][0]["assessment"]["value"]["audience"])


class FailureContracts(ContractCase):
    def test_provider_reasons_and_retry_advice_agree(self):
        for name, reason, retry in (
                ("recognition-failed", "service_unavailable", True),
                ("missing-credential", "credential_error", False),
                ("provider-rejects-option", "option_rejected", False),
                ("provider-unknown", "cause_unknown", None)):
            error = result(name)["assessment"]["error"]
            self.assertEqual(error["reason"], reason)
            self.assertIs(error["retryable"], retry)
        for schema in ("PartError", "ErrorData"):
            path = "types/rpc#/$defs/" + schema
            base = {"part": "recognise", "code": "provider_failed"}
            if schema == "PartError":
                base["message"] = "Controlled failure"
            self.check(path, base, False)
            self.check(path, dict(base, reason="rate_limited"), False)
            self.check(path, dict(base, retryable=False), False)
            self.check(path, dict(base, code="cancelled", retryable=False), False)
            for reason, retry in (("rate_limited", True), ("service_unavailable", True),
                                  ("credential_error", False), ("configuration_error", False),
                                  ("unsupported_task", False), ("option_conflict", False),
                                  ("option_rejected", False), ("cause_unknown", None)):
                for value in (False, True, None, 1, "true"):
                    self.check(path, dict(base, reason=reason, retryable=value), value is retry)

    def test_credential_option_names_at_any_depth(self):
        for key in ("API_KEY", "apiKey", "x-API-KEY", "Authorization", "token",
                    "AccessToken", "client_secret", "Refresh-Token", "X-Goog-Api-Key"):
            for value in ({key: "placeholder"}, {"vendor": [{"nested": {key: "placeholder"}}]}):
                with self.subTest(key=key):
                    for name in ("Recognition", "Judge"):
                        self.check("types/settings#/$defs/Stored" + name, {"options": value}, False)
                        self.check("types/settings#/$defs/Effective" + name, {
                            "options": {"source": "global", "value": value}}, False)
        good = {"max_tokens": 512, "vendor": [{"token_budget": 4, "mode": "fast"}]}
        self.check("types/settings#/$defs/ModelOptions", good)
        self.params("set_judge_settings", {"scope": {}, "set": {"recognition": {"options": good}}})
        error = variant("nested-credential")["response"]["error"]
        self.assertEqual(error["data"]["path"], "/params/set/recognition/options/vendor/0/Authorization")
        self.assertIs(error["data"]["settings_changed"], False)
        self.assertNotIn("placeholder", str(error))
