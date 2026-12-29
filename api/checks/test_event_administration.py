"""Check the published event repairs and erasures without a store or model."""

from contracts import API, METHODS, ContractCase, example, load, variant


class EventAdministration(ContractCase):
    def test_explicit_operations_and_no_default_write_tools(self):
        methods = ["correct_event", "erase_event"]
        tools = load(API / "requests/tool_definitions.schema.json")
        defaults = tools["$defs"]["params"]["properties"]["operations"]["default"]
        self.assertTrue(set(methods) <= set(METHODS))
        self.assertTrue(set(methods).isdisjoint(defaults))
        self.params("tool_definitions", {"operations": methods})
        pairs = [example(method) for method in methods]
        self.check("requests", [pair["request"] for pair in pairs])
        self.check("responses", [pair["response"] for pair in pairs])

    def test_complete_records_and_exact_references(self):
        change = example("correct_event")["request"]["params"]
        remove = example("erase_event")["request"]["params"]
        selector = variant("reading-by-name")["request"]["params"]["targets"][0]
        for field in ("expected", "replacement"):
            self.params("correct_event", {field: change[field]}, False)
            for key in ("room_id", "event_id", "timestamp"):
                partial = {k: v for k, v in change[field].items() if k != key}
                self.params("correct_event", change | {field: partial}, False)
            self.params("correct_event", change | {field: selector}, False)
        self.params("erase_event", {"event": remove["event"]}, False)
        self.params("erase_event", dict(remove, event=selector), False)
        self.params("erase_event", dict(remove, revisions=[selector]), False)
        self.params("erase_event", dict(remove, revisions=remove["revisions"] * 2), False)
        self.params("erase_event", dict(remove, revisions=[]))
        for method, params in (("correct_event", change), ("erase_event", remove)):
            self.params(method, dict(params, force=True), False)

    def test_correction_and_replay_use_the_same_identity(self):
        fetched = example("fetch")["response"]["result"]
        repair = example("correct_event")
        args = repair["request"]["params"]
        old = args["expected"]
        new = args["replacement"]
        self.assertEqual(old, fetched["record"])
        self.assertEqual(new, dict(old, timestamp="2026-12-01T18:00:09Z"))
        retry = variant("retry-correction")
        self.assertEqual(args, retry["request"]["params"])
        for pair, status in ((repair, "corrected"), (retry, "already_current")):
            self.assertEqual(pair["response"]["result"],
                             {"event": fetched["reference"], "status": status})
        replay = variant("replay-after-correction")
        params = replay["request"]["params"]
        self.assertEqual([dict(e, room_id=params["room_id"]) for e in params["events"]], [old, new])
        self.assertEqual([r["status"] for r in replay["response"]["result"]],
                         ["id_conflict", "already_present"])
        stale = variant("stale-correction")["request"]["params"]
        self.assertEqual(stale["expected"], old)
        self.assertNotIn(new, stale.values())

    def test_confirmation_covers_only_the_question_and_its_edit(self):
        erase = example("erase_event")
        args = erase["request"]["params"]
        edit = example("record_edit")
        notice = example("record_deletion")
        self.assertEqual(args["event"], edit["request"]["params"]["original"])
        self.assertEqual(args["event"], notice["request"]["params"]["original"])
        self.assertEqual(args["revisions"], [edit["response"]["result"]["event"]])
        unconfirmed = variant("unconfirmed-revision")["request"]["params"]
        self.assertEqual(unconfirmed, dict(args, revisions=[]))
        self.assertEqual(variant("erase-single-event")["request"]["params"], unconfirmed)
        retry = variant("retry-erasure")
        self.assertEqual(args, retry["request"]["params"])
        for pair, status in ((erase, "erased"), (retry, "already_erased")):
            self.assertEqual(pair["response"]["result"], {"event": args["event"], "status": status})
        links = variant("links-after-erasure")
        self.assertEqual(links["request"]["params"]["event"], notice["response"]["result"]["event"])
        self.assertEqual(links["response"]["result"]["missing"], [args["event"]])
        self.assertEqual(variant("fetch-after-erasure")["request"]["params"]["reference"], args["event"])

    def test_failed_write_or_continuation_identifies_recovery(self):
        for name, reason, field in [
            ("stale-correction", "event_changed", "expected"),
            ("correction-key-mismatch", "event_key_mismatch", "replacement/event_id"),
            ("unconfirmed-revision", "revision_set_mismatch", "revisions"),
            ("cursor-after-repair", "history_changed", "cursor"),
        ]:
            error = variant(name)["response"]["error"]
            self.assertEqual(error["code"], 1001)
            self.assertEqual(error["data"]["reason"], reason)
            self.assertEqual(error["data"]["path"], "/params/" + field)
        for name in ("correction-after-erasure", "fetch-after-erasure"):
            self.assertEqual(variant(name)["response"]["error"]["code"], 1002)
        latest = variant("anchor-removed")["response"]["result"]["newer_events"]
        self.assertEqual(set(latest), {"error"})
        self.assertEqual(latest["error"]["code"], "not_found")

    def test_changed_history_rejects_an_otherwise_valid_continuation(self):
        args = variant("cursor-after-repair")["request"]["params"]
        first = example("search_events")
        self.assertEqual(args, dict(first["request"]["params"],
                                    cursor=first["response"]["result"]["cursor"]))
        self.assertEqual(args, variant("next-page")["request"]["params"])
        self.assertNotEqual(args, variant("cursor-mismatch")["request"]["params"])

    def test_replay_guard_preserves_unrelated_items(self):
        ref = example("erase_event")["request"]["params"]["event"]
        failed, kept = variant("replay-after-erasure")["response"]["result"]
        self.assertEqual(failed["event"], ref)
        self.assertEqual(kept["status"], "already_present")
        self.assertNotEqual(kept["event"], ref)
        late = variant("edit-after-erasure")
        self.assertEqual(late["request"]["params"]["original"], ref)
        for row in (failed, late["response"]["result"]):
            self.assertEqual(row["status"], "failed")
            self.assertEqual(row["error"]["reason"], "event_erased")
            self.assertEqual(row["error"]["code"], "invalid_input")

    def test_success_statuses_cannot_cross_operations_or_expose_removed_text(self):
        for method, status in (("erase_event", "corrected"), ("correct_event", "erased")):
            result = example(method)["response"]["result"]
            schema = f"responses/{method}#/$defs/result"
            self.check(schema, dict(result, status=status), False)
            self.check(schema, dict(result, content="old text"), False)
