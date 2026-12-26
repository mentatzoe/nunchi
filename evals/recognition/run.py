"""Compare two local recognition methods on development views over nunchi rpc."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from evals.run import rpc

from .report import read

ROOM = "development"
METHODS = ("rules", "probabilistic")
MODES = ("literal", "normalised")
SOURCE_NAMES = {
    "availability.customStatus": "availability",
    "availability.status": "availability",
    "diagnostic.lastQueryPreview": "preview",
    "pin_notice.pinned_message_preview": "preview",
    "deletion_notice.deleted_text_preview": "preview",
}
THRESHOLD = 1.0


def event(data, mode="literal"):
    """Copy supplied evidence into an event. Never infer a label from the experiment."""
    row = {
        "event_id": uuid4().hex,
        "timestamp": "2000-01-01T00:00:00Z",
        "type": data.get("type", data.get("event_type", "unknown")),
        "content": data["text"],
    }
    if "field" in data:
        row["source"] = data["field"]
    if "producer_event" in data:
        row["trigger"] = {"kind": data["producer_event"]}
    if "reply_to_id" in data:
        row["links"] = [
            {
                "relation": "replies_to",
                "target": {"kind": "event", "room_id": ROOM, "event_id": data["reply_to_id"]},
            }
        ]
    if mode == "normalised":
        if data.get("field") in SOURCE_NAMES:
            row["source"] = SOURCE_NAMES[data["field"]]
        producer = data.get("producer_event", "")
        if producer == "ci.pipeline.completed":
            row["trigger"]["kind"] = "pipeline_completed"
        elif producer.endswith(".lookup"):
            row["trigger"]["kind"] = "lookup_requested"
    return row


def views(name):
    for case in read(name):
        for variant in case["variants"]:
            yield (case["case_id"], variant["view"]), variant


def assess(call, inputs, mode="literal"):
    """Only the input variant reaches the adapter. Keep experiment identifiers outside RPC."""
    events = [(key, event(variant["input"], mode)) for key, variant in inputs]
    call("set_room", room_id=ROOM)
    statuses = call("record_events", room_id=ROOM, events=[row for _, row in events])["statuses"]
    if len(statuses) != len(events) or any(s["status"] != "recorded" for s in statuses):
        raise RuntimeError("Could not record all recognition inputs")
    for method in METHODS:
        call(
            "set_judge_settings",
            settings={"recognition": {"method": method, "minimum_confidence": THRESHOLD}},
        )
        for key, row in events:
            target = row["event_id"]
            ref = {"kind": "event", "room_id": ROOM, "event_id": target}
            decision = call("recognise", reference=ref)
            reading = call(
                "request_reading",
                participant="Codex",
                targets=[ref],
                window=1,
                parts=[],
                dimensions=[],
            )
            if decision.get("method") != method or decision != reading["recognition"][target]:
                raise RuntimeError(f"Recognition mismatch for {method} at {key}")
            omitted = target in reading["omissions"]
            expected = (
                decision["status"] == "completed"
                and decision["category"] == "non_conversational"
                and decision["confidence"] is not None
                and decision["confidence"] >= THRESHOLD
                and target in decision["evidence_ids"]
            )
            if (
                omitted != expected
                or (omitted and not reading["omissions"][target])
                or omitted == (target in reading["interpreted_events"])
            ):
                raise RuntimeError(f"Omission mismatch for {method} at {key}")
            yield method, key, decision, omitted


def counts(predictions, references):
    results = {}
    for method in METHODS:
        labels = dict(references)
        totals = {
            "views": 0,
            "conversations": 0,
            "notices": 0,
            "ambiguous": 0,
            "unresolved": 0,
            "correct": 0,
            "incorrect": 0,
            "abstained": 0,
            "labelled_abstentions": 0,
            "failed": 0,
            "missing_confidence": 0,
            "conversations_omitted": 0,
            "notices_retained": 0,
            "omitted": 0,
        }
        for candidate, key, decision, omitted in predictions:
            if candidate != method:
                continue
            label = labels.pop(key)
            totals["views"] += 1
            totals[
                {"C": "conversations", "N": "notices", "?": "ambiguous", "X": "unresolved"}[label]
            ] += 1
            totals["conversations_omitted"] += label == "C" and omitted
            totals["notices_retained"] += label == "N" and not omitted
            totals["omitted"] += omitted
            if decision["status"] == "failed":
                totals["failed"] += 1
                continue
            totals["missing_confidence"] += decision["confidence"] is None
            if decision["category"] == "indeterminate":
                totals["abstained"] += 1
                totals["labelled_abstentions"] += label in ("C", "N")
            elif label in ("C", "N"):
                expected = "conversational" if label == "C" else "non_conversational"
                totals["correct" if decision["category"] == expected else "incorrect"] += 1
        if labels:
            raise ValueError("Missing development predictions")
        results[method] = totals
    return results


def run():
    with TemporaryDirectory() as tmp:
        offline = {
            "NUNCHI_CONFIG": str(Path(tmp) / "config.json"),
            "NUNCHI_ENDPOINTS": "{}",
            "NUNCHI_ENDPOINT": "offline",
            "NUNCHI_MODEL": "offline",
        }
        with patch.dict(os.environ, offline), rpc(Path(tmp)) as call:
            predictions = {mode: list(assess(call, views("inputs"), mode)) for mode in MODES}
    references = {key: variant["reference"] for key, variant in views("observations")}
    return {mode: counts(rows, references) for mode, rows in predictions.items()}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
