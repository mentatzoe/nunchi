"""Check the configuration, record update and fetch examples. These checks never open a store."""

from copy import deepcopy

from contracts import ContractCase, example, variant
from test_identification import locate


class FetchRetries(ContractCase):
    def test_three_successive_choices_use_only_fetch(self):
        rooms = [variant(k)["response"]["result"] for k in ("named-room", "same-room-name")]
        authors = [variant(k)["response"]["result"] for k in ("named-participant", "second-alice")]
        events = [variant(k)["request"]["params"]["events"][-1]
                  for k in ("record-for-lookup", "repeat-question")]
        cases = [
            ("room", "/params/room", "room_id", rooms),
            ("author", "/params/reference/author", "participant_id", authors),
            ("event", "/params/reference", "event_id", events),
        ]
        calls = [variant("fetch-ambiguous-" + kind) for kind, *_ in cases]
        calls.append(variant("fetch-resolved-event"))
        self.assertEqual(len({call["request"]["id"] for call in calls}), len(calls))
        for call in calls:
            self.assertEqual(call["request"]["method"], "fetch")
        for (kind, path, key, records), original, retry in zip(cases, calls[:-1], calls[1:], strict=True):
            with self.subTest(choice=kind):
                err = original["response"]["error"]
                data = err["data"]
                self.assertEqual((err["code"], data["code"], data["part"], data["path"]),
                                 (1009, "ambiguous_match", "fetch", path))
                self.assertFalse(data["more"])
                candidates = data["candidates"]
                self.assertCountEqual([row["reference"][key] for row in candidates],
                                      [row[key] for row in records])
                parent, field = locate(retry["request"], path)
                self.assertEqual(parent[field][key], records[0][key])
                for choice in candidates:
                    proposed = deepcopy(original["request"])
                    container, field = locate(proposed, path)
                    container[field] = choice["reference"]
                    self.check("requests/fetch", proposed)
                    if choice["reference"][key] == records[0][key]:
                        self.assertEqual(proposed["params"], retry["request"]["params"])

        self.assertEqual({room["name"] for room in rooms}, {"memes"})
        self.assertEqual(len({room["server_id"] for room in rooms}), 2)
        for author in authors:
            self.assertIn("Alice", author["names"])
            self.assertIn(rooms[0]["room_id"], [m["room_id"] for m in author["memberships"]])
        for form, _, label, rows in cases:
            candidates = variant("fetch-ambiguous-" + form)["response"]["error"]["data"]["candidates"]
            by_id = {row[label]: row for row in rows}
            for candidate in candidates:
                record = by_id[candidate["reference"][label]]
                if form == "author":
                    self.assertIn(candidate["account"], record["accounts"])
                    self.assertIn(candidate["name"], record["names"])
                elif form == "event":
                    self.assertEqual(candidate["timestamp"], record["timestamp"])
                    self.assertEqual(candidate["author_id"], record["author_id"])
                    self.assertIn(candidate["preview"], record["content"])
                else:
                    for name in ("name", "platform", "server_name", "server_id", "channel_id"):
                        self.assertEqual(candidate[name], record[name])
        self.assertEqual(events[0]["content"], events[1]["content"])
        self.assertLess(events[0]["timestamp"], events[1]["timestamp"])
        for event in events:
            self.assertEqual(event["author_id"], authors[0]["participant_id"])
        result = calls[-1]["response"]["result"]
        self.assertEqual(result["reference"], calls[-1]["request"]["params"]["reference"])
        self.assertEqual(result, variant("fetch-matching-event")["response"]["result"])

    def test_non_member_profile_by_account_and_by_name(self):
        by_account, by_name = (variant("fetch-" + k + "-outside-room") for k in ("account", "name"))
        query = by_account["request"]["params"]
        other = by_name["request"]["params"]
        profile = by_account["response"]["result"]["record"]
        self.assertEqual(query["room"], other["room"])
        self.assertNotIn(query["room"], [m["room_id"] for m in profile["memberships"]])
        self.assertIn(query["reference"]["account"], profile["accounts"])
        self.assertIn(other["reference"]["name"], profile["names"])
        self.assertEqual(by_account["response"]["result"], variant("fetch-named-participant")["response"]["result"])
        error = by_name["response"]["error"]
        self.assertEqual((error["code"], error["data"]["path"]), (1002, "/params/reference"))
        self.params("fetch", dict(query, reference=by_account["response"]["result"]["reference"]))


class RecordChanges(ContractCase):
    def test_detach_and_patch_preserves_identity_and_siblings(self):
        original = variant("child-room")["response"]["result"]
        patch = variant("detach-room")
        params = patch["request"]["params"]
        result = patch["response"]["result"]
        self.assertEqual(original["room_id"], params["room_id"])
        self.assertCountEqual(params["clear"], [["parent_id"], ["server_id"], ["channel_id"],
                                                ["metadata", "topic", "owner"]])
        self.assertTrue({"parent_id", "server_id", "channel_id"} <= original.keys())
        self.assertIn("owner", original["metadata"]["topic"])
        self.assertEqual(result, {"room_id": original["room_id"], "name": original["name"],
                                 "platform": original["platform"],
                                 "metadata": {"topic": params["metadata"]["topic"],
                                              "language": original["metadata"]["language"]}})

    def test_well_formed_patches_can_fail_domain_checks(self):
        for name in ("protected-room-key", "overlapping-patch", "clear-through-scalar"):
            case = variant(name)
            self.params("set_room", case["request"]["params"])
            self.assertEqual(case["response"]["error"]["code"], 1001)
        self.assertNotIsInstance(variant("child-room")["response"]["result"]["metadata"]["language"], dict)
        for name in ("missing-parent", "missing-membership-room"):
            case = variant(name)
            error = case["response"]["error"]
            self.assertEqual(error["code"], 1002)
            parent, field = locate(case["request"], error["data"]["path"])
            self.assertEqual(parent[field], "Unknown")
        rejected = variant("missing-membership-room")["request"]["params"]
        original = example("set_participant")["response"]["result"]
        self.assertEqual(rejected["participant_id"], original["participant_id"])
        self.assertNotEqual(rejected["names"], original["names"])
        self.assertEqual(rejected["memberships"][0]["room_id"], original["memberships"][0]["room_id"])
        self.assertNotEqual(rejected["memberships"][0]["roles"], original["memberships"][0]["roles"])

    def test_import_failure_boundary(self):
        success = example("record_events")
        before = variant("store-unavailable")
        absent = variant("import-room-missing")
        during = variant("import-storage-failure")
        for pair in (before, absent, during):
            self.assertEqual(pair["request"]["params"], success["request"]["params"])
        self.assertEqual(before["response"]["error"]["code"], 1004)
        good = success["response"]["result"]
        items = during["response"]["result"]
        self.assertEqual([items[0], items[2]], [good[0], good[2]])
        self.assertEqual(items[1]["error"]["code"], "storage_unavailable")
        for row in absent["response"]["result"]:
            self.assertEqual(row["error"]["code"], "not_found")
        for pair in (during, absent):
            for i, row in enumerate(pair["response"]["result"]):
                self.assertEqual(row["event"], good[i]["event"])
                if "error" in row:
                    self.assertEqual(row["error"]["part"], f"events[{i}]")


class Configuration(ContractCase):
    def test_provider_urls_have_one_contract_across_inputs_and_outputs(self):
        bad = variant("unsafe-provider")
        self.assertEqual(bad["response"]["error"]["code"], -32602)
        self.assertNotIn("EXAMPLE_ONLY", str(bad["response"]))
        for url in (bad["request"]["params"]["provider"]["endpoint"],
                    "https://host.example/v1?key=secret", "https://host.example/v1#fragment",
                    "HTTPS://user@host.example", " https://user@host.example", "//user@host.example"):
            with self.subTest(selector=url):
                provider = {"endpoint": url, "model": "m"}
                self.params("configure", {"provider": provider, "save": True}, False)
                self.params("configure", {"connections": {"work": {"url": url}}}, False)
                self.params("set_judge_settings", {"scope": {}, "set": {"addressees": {"provider": provider}}}, False)
                result = example("configure")["response"]["result"]
                self.check("responses/configure#/$defs/result", dict(result, provider=provider), False)
        for name in ("local-chat", "team-gateway", "https://host.example/team/v1", "http://localhost:8000"):
            self.params("configure", {"provider": {"endpoint": name, "model": "m"}})

    def test_store_path_validation_and_failed_save(self):
        for path in ("", "data\x00.db"):
            self.params("configure", {"store_path": path}, False)
        failed = variant("save-failed")
        self.assertTrue(failed["request"]["params"]["save"])
        self.assertEqual(failed["response"]["error"]["code"], 1004)
