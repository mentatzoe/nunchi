"""Exercise the development runner with a local stand-in for the RPC service."""

import io
import json
import os
import unittest
from contextlib import nullcontext, redirect_stderr, redirect_stdout
from unittest.mock import patch

from evals import run


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.items = {item["case"]["case_id"]: item for item in run.read_cases()}

    def call(self, method, **params):
        self.calls.append((method, params))
        if method == "record_events":
            self.events = params["events"]
            return {"statuses": [{"status": "recorded"} for _ in self.events]}
        if method == "fetch_excerpt":
            self.assertEqual(params["event_id"], self.events[-1]["event_id"])
            return {"events": self.events[-params["window"] :]}
        if method == "request_reading":
            return {
                "excerpt": self.events[-params["window"] :],
                "recognition": {},
                "addressees": {"e11": {"status": "completed", "participant_ids": ["Codex"]}},
                "classifications": {
                    "targets": {
                        "answered_by": {"status": "completed", "category": "Claude-Code"},
                        "offer": {"status": "failed"},
                    }
                },
                "summary": {"status": "failed", "code": "timed_out"},
            }

    def test_default_is_offline_and_isolates_stores(self):
        output = io.StringIO()
        with patch.object(run, "rpc", return_value=nullcontext(self.call)), redirect_stdout(output):
            run.main([])
        rows = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual({row["case_id"] for row in rows}, set(self.items))
        self.assertTrue(all(row["covered"] == row["relevant"] for row in rows))
        self.assertEqual(len({p["store_path"] for m, p in self.calls if m == "configure"}), 42)
        self.assertEqual(
            {m for m, _ in self.calls},
            {
                "configure",
                "set_room",
                "set_participant",
                "record_events",
                "fetch_excerpt",
            },
        )
        self.assertNotIn('"question"', json.dumps(self.calls))
        self.assertNotIn('"expected"', json.dumps(self.calls))

    def test_windows_and_cutoff(self):
        rows = list(run.replay(self.call, self.items["25-offer"], "test.db", [1, 3]))
        self.assertEqual(len(self.events), 4)
        self.assertEqual(rows[0]["missing_relevant"], ["e2", "e3"])
        self.assertEqual(rows[1]["event_ids"], ["e2", "e3", "e4"])

    def test_bad_excerpt_stops_before_reading(self):
        def broken(method, **params):
            if method == "fetch_excerpt":
                return {"events": self.events[::-1]}
            return self.call(method, **params)

        with self.assertRaisesRegex(RuntimeError, "unexpected excerpt"):
            list(run.replay(broken, self.items["07-address"], "test.db", live=True))
        self.assertNotIn("request_reading", [m for m, _ in self.calls])

    def test_live_assessments_with_partial_results(self):
        def report(key):
            return next(run.replay(self.call, self.items[key], "test.db", live=True))

        row = report("07-address")
        self.assertEqual(row["checks"], {"addressees": "correct", "answered_by": "correct"})
        self.assertEqual(row["reading"]["summary"]["status"], "failed")
        self.assertEqual(report("25-offer")["checks"]["offer"], "missing")
        for name in ("teasing", "brevity"):
            self.assertNotIn("checks", report("24-" + name))
            self.assertEqual(self.calls[-1][1]["dimensions"], ["tone", name])
            self.assertEqual([t["event_id"] for t in self.calls[-1][1]["targets"]], ["e15"])
        self.assertNotIn('"expected"', json.dumps(self.calls))

    def test_reject_before_rpc(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(run, "rpc") as rpc:
            for args in (["--live"], ["--case", "34-interrupting"], ["--window", "0"]):
                with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                    run.main(args)
            rpc.assert_not_called()
