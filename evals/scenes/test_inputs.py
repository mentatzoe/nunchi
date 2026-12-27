"""Check the structure of the approved transcripts."""

import json
import unittest
from datetime import datetime
from pathlib import Path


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
            self.assertEqual(set(room), {"room_id", "purpose", "name"})
            self.assertTrue(room["name"])
            self.assertFalse(room["name"].startswith("#"))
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
