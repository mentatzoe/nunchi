"""Checks that require only the approved revision and test tooling."""

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import yaml
from jsonschema import ValidationError

from cases import rejected_calls
from harness import (
    API,
    KEY,
    REJECTED,
    Host,
    by_id,
    decode,
    encoded,
    example,
    parameter_error,
    request,
    schema,
    session,
    success,
)
from isolated import ROOT
from test_actions import check_commands, live_binding, offline_jobs
from test_package import evaluation_files


class Baseline(unittest.TestCase):
    def test_export_build_lookup_without_endpoint(self):
        fixture = ROOT / "evals/recognition/events.jsonl"
        (case,) = (
            row
            for row in map(json.loads, fixture.read_bytes().splitlines())
            if row["case_id"] == "build-lookup"
        )
        self.assertFalse(any(key.startswith("NUNCHI_") for key in os.environ))
        output = subprocess.check_output(
            [sys.executable, "evals/export.py", "build-lookup"], cwd=ROOT, timeout=30
        )
        calls = list(map(json.loads, output.splitlines()))
        for call in calls:
            schema("requests").validate(call)
            self.assertIsInstance(call["id"], str)
        self.assertEqual(calls[0]["method"], "set_room")
        self.assertEqual(calls[0]["params"], case["room"])
        self.assertTrue(all(c["method"] == "set_participant" for c in calls[1:-2]))
        self.assertCountEqual([c["params"] for c in calls[1:-2]], case["participants"])
        record, recognise = calls[-2:]
        self.assertEqual(record["method"], "record_events")
        for event in record["params"]["events"]:
            schema("requests/record_events", "#/$defs/event").validate(event)
        room_id = case["room"]["room_id"]
        self.assertEqual(record["params"], {"room_id": room_id, "events": case["events"]})
        self.assertEqual(recognise["method"], "recognise")
        self.assertEqual(
            recognise["params"]["event"],
            {
                "kind": "event",
                "room_id": room_id,
                "event_id": case["events"][0]["event_id"],
            },
        )

    def test_rejection_inputs_are_invalid_and_pointers_resolve(self):
        for params, pointer, _ in rejected_calls():
            with self.subTest(params=params):
                call = request(3, **params)
                self.assertFalse(schema("requests/configure").is_valid(call))
                for path in (pointer,) if isinstance(pointer, str) else pointer:
                    field = call
                    for token in path[1:].split("/"):
                        key = token.replace("~1", "/").replace("~0", "~")
                        field = field[int(key) if isinstance(field, list) else key]

    def test_published_configure_exchanges(self):
        for path in (API / "examples").rglob("*.json"):
            case = json.loads(path.read_bytes())
            if not isinstance(case, dict) or not isinstance(case.get("request"), dict):
                continue
            call = case["request"]
            if call.get("method") == "configure":
                with self.subTest(example=path.name):
                    reply = decode(encoded(case["response"]))
                    self.assertEqual(call["id"], reply["id"])
                    self.assertEqual(
                        schema("requests/configure").is_valid(call),
                        reply.get("error", {}).get("code") != -32602,
                    )

    def test_bad_framing_shape_and_disclosure_are_detected(self):
        good = example("configure")["response"]
        for line in (
            encoded(good).rstrip(),
            b"trace\n",
            b"\xff\n",
            b"NaN\n",
            encoded([]),
            encoded(good | {"error": {}}),
            encoded(good | {"result": {"store_path": "relative"}}),
            encoded(good | {"id": KEY}),
            encoded(good | {"id": REJECTED}),
        ):
            with self.subTest(line=line), self.assertRaises((ValueError, AssertionError, ValidationError)):
                decode(line)
        replies = [good | {"id": 1}, good | {"id": "1"}]
        self.assertEqual(by_id(replies, "1", 1)["1"], replies[1])
        with self.assertRaises(AssertionError):
            by_id([replies[0], replies[0]], 1, 2)
        with self.assertRaises(AssertionError):
            parameter_error(example("variants/unsafe-provider")["response"], "/params")

    def test_number_token_rule_applies_only_to_ids(self):
        # Preserve the published fractional score and confidence. No assessment
        # or store operation is run by the foundation suite.
        schema("responses").validate(example("recognise")["response"])
        batch = example("variants/batch")
        schema("responses").validate(batch["response"])
        replies = by_id(batch["response"], *(call["id"] for call in batch["request"]))
        for call in batch["request"]:
            schema("responses/" + call["method"]).validate(replies[call["id"]])

        error = {"code": -32600, "message": "Invalid request", "data": {"fraction": 0.25}}
        valid = {"jsonrpc": "2.0", "id": None, "error": error}
        self.assertEqual(decode(encoded(valid)), valid)
        for item in (example("configure")["response"], valid):
            for token in (b"1.0", b"1e0", b"1.0000000000000001", b"1e-400"):
                raw = encoded(item | {"id": "TOKEN"}).replace(b'"TOKEN"', token)
                for line in (raw, b"[" + encoded(valid).rstrip() + b"," + raw.rstrip() + b"]\n"):
                    with self.subTest(line=line), self.assertRaises(ValidationError):
                        decode(line)

    def test_evaluation_file_detection(self):
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as wheel:
            wheel.writestr("package/normal", b"unrelated")
            wheel.writestr("nested/evals/data", b"example")
            wheel.writestr("renamed.py", (ROOT / "evals/export.py").read_bytes())
        self.assertCountEqual(evaluation_files(archive), ["nested/evals/data", "renamed.py"])

    def test_workflow_checks(self):
        workflow = yaml.load(
            """
on:
  push:
  pull_request:
jobs:
  offline:
    steps:
      - run: python -m unittest discover -s api/checks -v
      - run: python -m pytest
  live:
    if: github.event_name == 'workflow_dispatch'
    environment: {name: live-evals}
""",
            Loader=yaml.BaseLoader,
        )
        for event in ("push", "pull_request"):
            self.assertEqual([name for name, _ in offline_jobs(workflow, event)], ["offline"])
        self.assertFalse(list(offline_jobs(workflow, "schedule")))
        self.assertTrue(live_binding(workflow, workflow["jobs"]["live"]))
        self.assertTrue(live_binding(workflow, {"env": {"KEY": "secrets.NUNCHI_EVAL_API_KEY"}}))
        self.assertFalse(live_binding(workflow, workflow["jobs"]["offline"]))
        self.assertCountEqual(check_commands(workflow["jobs"]["offline"]), ["contracts", "implementation"])
        for step in (
            {"run": "echo pytest"},
            {"run": "python -m pip install pytest"},
            {"run": "python -m pytest || true"},
            {"run": "python -m pytest", "continue-on-error": "true"},
        ):
            self.assertFalse(list(check_commands({"steps": [step]})))


class PipeChecks(unittest.IsolatedAsyncioTestCase):
    def playback(self, output):
        # Fixed bytes only. This exercises pipes and teardown without a handler.
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        host = Host(Path(scratch.name))
        script = (
            "import sys; sys.stdin.buffer.readline(); "
            f"sys.stdout.buffer.write({output!r}); sys.stdout.flush()"
        )
        return session([sys.executable, "-I", "-c", script], host.cwd, host.env)

    async def test_published_reply_on_real_pipes(self):
        case = example("configure")
        async with self.playback(encoded(case["response"])) as rpc:
            self.assertEqual(success(await rpc.exchange(case["request"])), case["response"]["result"])

    async def test_decimal_reply_cannot_match_integer_call(self):
        case = example("configure")
        async with self.playback(encoded(case["response"] | {"id": 1.0})) as rpc:
            with self.assertRaises((AssertionError, ValidationError)):
                await rpc.exchange(case["request"] | {"id": 1})

    async def test_missing_extra_and_mismatched_responses_fail(self):
        case = example("configure")
        line = encoded(case["response"])
        for bad in (b"", line + line, encoded(case["response"] | {"id": 999})):
            with self.subTest(output=bad), self.assertRaises(AssertionError):
                async with self.playback(bad) as rpc:
                    await rpc.exchange(case["request"])
