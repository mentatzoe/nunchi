"""Exercise the development adapter, omission checks and offline replay."""

import json
import shutil
from unittest.mock import patch

import pytest

from evals.recognition import run


def test_event_only_maps_supported_fields():
    data = {
        "text": "An update.",
        "relationship": "reply",
        "author_kind": "bot",
        "case_id": "secret-case",
        "reference": "N",
        "judgements": ["NH"],
    }
    bare = run.event(data)
    assert set(bare) == {"event_id", "type", "timestamp", "content"}
    assert bare["type"] == "unknown"
    assert "secret-case" not in json.dumps(bare)
    explicit = run.event(
        {
            **data,
            "field": "status.custom",
            "producer_event": "ci.done",
            "event_type": "posted",
            "reply_to_id": "m1",
        }
    )
    assert explicit["type"] == "posted"
    assert explicit["source"] == "status.custom"
    assert explicit["trigger"] == {"kind": "ci.done"}
    assert explicit["links"][0]["target"]["event_id"] == "m1"


@pytest.mark.parametrize("wrong", [None, "recognition", "omission"])
def test_compare_and_exclude_experiment_labels(wrong):
    calls = []
    decision = {"status": "completed", "category": "non_conversational", "confidence": 1}

    def call(method, **args):
        calls.append((method, args))
        if method == "record_events":
            return {"statuses": [{"status": "recorded"}]}
        if method == "set_judge_settings":
            decision["method"] = args["settings"]["recognition"]["method"]
        if method == "recognise":
            decision["evidence_ids"] = [args["reference"]["event_id"]]
            return decision.copy()
        if method == "request_reading":
            key = args["targets"][0]["event_id"]
            assert not args["parts"] and not args["dimensions"] and args["window"] == 1
            return {
                "recognition": {key: {} if wrong == "recognition" else decision},
                "omissions": {} if wrong == "omission" else {key: "notice"},
                "interpreted_events": [],
            }

    predictions = run.assess(call, [(("private-case", "private-view"), {"input": {"text": "OK"}})])
    if wrong:
        with pytest.raises(RuntimeError, match="mismatch"):
            list(predictions)
    else:
        assert all(omitted for *_, omitted in predictions)
    assert "private-" not in json.dumps(calls)


def test_counts_separate_ambiguous_inputs_failures_and_abstentions():
    rows = [
        ("C", {"status": "completed", "category": "conversational", "confidence": 1}),
        ("?", {"status": "completed", "category": "indeterminate", "confidence": None}),
        ("N", {"status": "failed"}),
    ]
    predictions = [(m, key, decision, False) for m in run.METHODS for key, decision in rows]
    for totals in run.counts(predictions, {k: k for k, _ in rows}).values():
        assert totals["correct"] == 1 and totals["incorrect"] == 0
        assert totals["ambiguous"] == totals["abstained"] == totals["failed"] == 1
        assert totals["labelled_abstentions"] == 0
        assert totals["notices_retained"] == 1


@pytest.mark.skipif(not shutil.which("nunchi"), reason="Install nunchi to exercise its RPC process")
def test_installed_rpc_over_all_development_views():
    with patch.dict("os.environ", {"NUNCHI_ENDPOINTS": "invalid host configuration"}):
        totals = run.run()
    assert set(totals) == set(run.MODES)
    for mode in run.MODES:
        for method in run.METHODS:
            result = totals[mode][method]
            assert result["views"] == 192
            assert result["ambiguous"] == 30
            assert result["conversations"] == 78 and result["notices"] == 84
            assert result["correct"] + result["incorrect"] + result["labelled_abstentions"] == 162
            assert result["failed"] == 0


@pytest.mark.parametrize(
    ("producer", "source", "kind", "field"),
    [
        ("ci.pipeline.completed", "availability.status", "pipeline_completed", "availability"),
        ("build.lookup", "pin_notice.pinned_message_preview", "lookup_requested", "preview"),
        ("sync.completed", "service.health.status", "sync.completed", "service.health.status"),
    ],
)
def test_normalisation_uses_only_declared_evidence(producer, source, kind, field):
    data = {"producer_event": producer, "field": source, "text": "OK"}
    literal = run.event(data)
    normalised = run.event(data, "normalised")
    assert literal["trigger"]["kind"] == producer and literal["source"] == source
    assert normalised["trigger"]["kind"] == kind and normalised["source"] == field
    assert set(literal) == set(normalised)
