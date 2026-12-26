"""Contract checks only. No judge runs against a development or reserved scene."""

import json
import unittest
from datetime import datetime
from pathlib import Path

from evals.scenes.load import read_cases


class SceneTests(unittest.TestCase):
    def test_approved_inputs(self):
        path = Path(__file__).with_name("inputs.jsonl")
        scenes = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(scenes), 42)
        self.assertEqual(len({scene["scene_id"] for scene in scenes}), len(scenes))
        self.assertEqual(sum(len(scene["events"]) for scene in scenes), 393)
        for scene in scenes:
            self.assertEqual(set(scene), {"scene_id", "room", "participants", "events"})
            room = scene["room"]
            self.assertEqual(set(room), {"room_id", "purpose", "metadata"})
            self.assertEqual(set(room["metadata"]), {"channel"})
            self.assertEqual(room["room_id"], "scene-" + scene["scene_id"])
            cast = set()
            for profile in scene["participants"]:
                self.assertEqual(set(profile), {"participant_id", "kind", "names"})
                cast.add(profile["participant_id"])
            self.assertEqual(len(cast), len(scene["participants"]))
            seen = set()
            previous = None
            for event in scene["events"]:
                fields = {"event_id", "type", "timestamp", "author_id", "content"}
                self.assertIn(event["author_id"], cast)
                self.assertEqual(event["event_id"], f"e{len(seen) + 1}")
                self.assertIn(event["type"], {"message", "reaction"})
                if event["type"] == "reaction":
                    fields.add("links")
                    (link,) = event["links"]
                    self.assertEqual(link["relation"], "reacts_to")
                    self.assertEqual(link["target"]["room_id"], room["room_id"])
                    self.assertIn(link["target"]["event_id"], seen)
                self.assertEqual(set(event), fields)
                time = datetime.fromisoformat(event["timestamp"])
                self.assertIsNotNone(time.tzinfo)
                if previous:
                    self.assertGreater(time, previous)
                previous = time
                seen.add(event["event_id"])

    def test_isolation(self):
        development = list(read_cases())
        reserved = list(read_cases("reserved"))
        self.assertEqual((len(development), len(reserved)), (42, 9))
        dev_ids = {item["case"]["scene_id"] for item in development}
        held_ids = {item["case"]["scene_id"] for item in reserved}
        self.assertFalse(dev_ids & held_ids)
        self.assertEqual(len(dev_ids | held_ids), 42)
        cases = {}
        for item in development + reserved:
            case, inputs = item["case"], item["input"]
            self.assertNotIn(case["case_id"], cases)
            cases[case["case_id"]] = item
            self.assertEqual(set(inputs), {"room", "participants", "events"})
            self.assertIn(
                case["participant_id"], {p["participant_id"] for p in inputs["participants"]}
            )
            available = [e["event_id"] for e in inputs["events"]]
            self.assertEqual(available[-1], case["targets"][-1])
            self.assertTrue(
                set(case["targets"]) <= set(case["relevant_event_ids"]) <= set(available)
            )
            self.assertEqual(item["expected"] is None, case["kind"] == "survey")
        self.assertEqual({k for k, v in cases.items() if v["expected"]}, {"07-address", "25-offer"})

        early = cases["25-offer"]["input"]["events"]
        later = cases["25-hosting"]["input"]["events"]
        self.assertEqual(early, later[:4])
        self.assertEqual(len(later), 8)
        self.assertEqual(early[-1]["content"], "Trivia night sounds great!")
        early[-1]["content"] = "changed"
        self.assertEqual(later[3]["content"], "Trivia night sounds great!")

    def test_bad_split(self):
        with self.assertRaises(ValueError):
            list(read_cases("all"))
