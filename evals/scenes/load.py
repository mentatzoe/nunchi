"""Load scene fixtures without exposing later events or evaluation notes to the caller."""

import json
from collections.abc import Iterator
from copy import deepcopy
from pathlib import Path


def _rows(filename: str) -> Iterator[dict]:
    with Path(__file__).with_name(filename).open(encoding="utf-8") as source:
        for line in source:
            yield json.loads(line)


def read_cases(split: str = "development") -> Iterator[dict]:
    """Yield independent case, input and expected objects. Only input is room data."""
    if split not in {"development", "reserved"}:
        raise ValueError("Choose 'development' or 'reserved'")
    scenes = {row["scene_id"]: row for row in _rows("inputs.jsonl")}
    answers = {row["case_id"]: row["expected"] for row in _rows("expectations.jsonl")}

    for case in _rows("cases.jsonl"):
        if case["split"] != split:
            continue
        scene = scenes[case["scene_id"]]
        event_ids = [event["event_id"] for event in scene["events"]]
        targets = [event_ids.index(target) for target in case["targets"]]
        if not targets or targets != sorted(set(targets)):
            raise ValueError(f"Missing, repeated or unordered targets in {case['case_id']}")
        stop = targets[-1] + 1
        if not set(case["relevant_event_ids"]).issubset(event_ids[:stop]):
            raise ValueError(f"Unavailable evidence in {case['case_id']}")
        expected = answers.get(case["case_id"])
        if case["kind"] != ("survey" if expected is None else "labelled"):
            raise ValueError(f"Inconsistent expectation in {case['case_id']}")
        yield {
            "case": case,
            "input": deepcopy(
                {
                    "room": scene["room"],
                    "participants": scene["participants"],
                    "events": scene["events"][:stop],
                }
            ),
            "expected": expected,
        }
