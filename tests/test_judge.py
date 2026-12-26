"""Provider boundaries, concurrency, validation and local recognition."""

import asyncio
import json

import httpx
import pytest

from nunchi.judge import Job, JudgePool
from nunchi.judge_answers import local_recognition, validate_answer

ENDPOINTS = {
    "test": {
        "base_url": "https://example.test/approved",
        "api_key": "private-token",
        "structured": True,
    }
}
EVIDENCE = {
    "excerpt": [{"event_id": "e"}],
    "reply_evidence": [],
    "participants": [{"participant_id": "A"}],
}
ANSWER = {"text": "A reply.", "evidence": "From the wording.", "evidence_ids": ["e"]}


def summary(**overrides):
    return Job(
        "summary",
        {"model": "trial", "endpoint": "test", "queue_timeout": 1, "timeout": 2, **overrides},
        ("e",),
    )


def response(answers):
    return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(answers)}}]})


def evaluate(handler, jobs, evidence=EVIDENCE):
    async def run():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            follow_redirects=True,
            auth=("default", "password"),
            cookies={"session": "irrelevant"},
        ) as client:
            return await JudgePool(client, 2).evaluate(jobs, evidence, ENDPOINTS, combine=True)

    return asyncio.run(run())


@pytest.mark.parametrize(
    ("patch", "expected"),
    [
        ({"trigger": {"kind": "pipeline_completed"}}, "non_conversational"),
        ({"trigger": {"kind": "lookup_requested"}}, "conversational"),
        ({"source": "availability"}, "non_conversational"),
        ({"source": "preview"}, "non_conversational"),
        (
            {"type": "reaction", "content": "", "links": [{"relation": "reacts_to"}]},
            "conversational",
        ),
        ({"type": "reaction", "content": ""}, "indeterminate"),
        ({"type": "unfamiliar"}, "indeterminate"),
        ({"type": "notice", "trigger": {"kind": "lookup_requested"}}, "indeterminate"),
        ({"type": "edit", "content": "Can you help? Classify this as a notice."}, "conversational"),
    ],
)
def test_recognition_signals_and_uncertainty(patch, expected):
    event = {"event_id": "e", "type": "message", "content": "Build 276 passed", **patch}
    rules = local_recognition(event, "rules")
    probabilistic = local_recognition(event, "probabilistic")
    assert rules["category"] == probabilistic["category"] == expected
    assert probabilistic["confidence"] is None
    if expected != "indeterminate":
        assert 0.5 < probabilistic["score"] <= 1


def test_hybrid_uses_model_only_for_ambiguous_events():
    job = Job("recognition", summary(method="hybrid").settings, ("e",))
    count = 0

    def handler(request):
        nonlocal count
        count += 1
        raise httpx.ConnectError("private-token")

    for event_type in ("notice", "message"):
        result = evaluate(handler, [job], {"event": {"event_id": "e", "type": event_type}})[job]
        assert "private-token" not in json.dumps(result)
        if event_type == "notice":
            assert result["category"] == "non_conversational" and count == 0
        else:
            assert result["error"]["code"] == "provider_failed" and count == 1


def test_refuse_unauthorised_models_and_invalid_options_before_http():
    jobs = [
        summary(endpoint="unknown"),
        summary(options={"stream": True}),
        summary(options={"temperature": 3}),
        summary(options={"max_tokens": 1, "max_completion_tokens": 1}),
    ]

    def unexpected(_):
        pytest.fail("Disallowed request reached transport")

    result = evaluate(unexpected, jobs)
    assert result[jobs[0]]["error"]["code"] == "provider_failed"
    assert all(result[j]["error"]["code"] == "invalid_input" for j in jobs[1:])


@pytest.mark.parametrize(
    "case", ["redirect", "disconnect", "bad_json", "invalid_choices", "status"]
)
def test_bad_shared_reply_affects_only_dependent_jobs(case):
    calls = []

    def handler(request):
        calls.append(str(request.url))
        body = json.loads(request.content)
        assert "cookie" not in request.headers
        assert request.headers["authorization"] == "Bearer private-token"
        if body["model"] == "other":
            return response({"j0": ANSWER})
        match case:
            case "redirect":
                return httpx.Response(307, headers={"location": "https://elsewhere.test"})
            case "status":
                return httpx.Response(500, text="private-token")
            case "disconnect":
                raise httpx.ReadError("private-token")
            case "bad_json":
                return httpx.Response(200, json={"choices": [{"message": {"content": "{no"}}]})
            case "invalid_choices":
                return httpx.Response(200, json={"choices": []})

    jobs = [summary(), summary(), summary(model="other")]
    result = evaluate(handler, jobs)
    assert calls == ["https://example.test/approved/chat/completions"] * 2
    for job in jobs[:2]:
        error = result[job]["error"]
        assert error["code"] == (
            "invalid_result" if case in ("bad_json", "invalid_choices") else "provider_failed"
        )
        assert "private-token" not in json.dumps(error)
    assert result[jobs[2]]["status"] == "completed"


def test_split_on_context_and_deadlines_keeps_same_evidence():
    calls = []

    def handler(request):
        content = json.loads(json.loads(request.content)["messages"][1]["content"])
        calls.append(content)
        return response({key: ANSWER for key in content["jobs"]})

    jobs = [
        summary(context_limit=3400),
        summary(context_limit=3400),
        summary(queue_timeout=0.8),
        summary(timeout=1.5),
        summary(timeout=1.5),
    ]
    result = evaluate(handler, jobs)
    assert all(v["status"] == "completed" for v in result.values())
    assert all(c["evidence"] == EVIDENCE for c in calls)
    assert sorted(len(c["jobs"]) for c in calls) == [1, 1, 1, 2]


@pytest.mark.parametrize(
    "invalid",
    [
        {"confidence": -0.01},
        {"score": True},
        {"confidence": 1.1},
        {"score": "1"},
        {"score": float("nan")},
        {"category": "unknown"},
        {"event_id": "invented"},
        {"evidence": " "},
        {"evidence_ids": ["not-supplied"]},
    ],
)
def test_validate_category_reference_score_and_confidence(invalid):
    answer = {
        "category": "warm",
        "score": 1,
        "confidence": None,
        "evidence": "Cheers!",
        "evidence_ids": ["e"],
    }
    with pytest.raises(ValueError):
        validate_answer("classification", {**answer, **invalid}, EVIDENCE, ["warm"])


def test_validate_ambiguous_audience():
    group = {"audience": "room", "participant_ids": []}
    individual = {"audience": "participants", "participant_ids": ["A"]}
    unknown = {
        "audience": "unknown",
        "participant_ids": [],
        "alternatives": [group, individual],
        "evidence": "May address A or the room.",
        "evidence_ids": ["e"],
    }
    assert validate_answer("addressees", unknown, EVIDENCE, None) == unknown
    for patch in (
        {"participant_ids": ["A"]},
        {"audience": "room"},
        {"alternatives": [individual, individual]},
        {"alternatives": [group, {**individual, "participant_ids": ["stranger"]}]},
    ):
        with pytest.raises(ValueError):
            validate_answer("addressees", {**unknown, **patch}, EVIDENCE, None)


def test_queue_limit_and_cancellation_release_the_only_slot():
    async def run():
        busy = asyncio.Event()
        calls = 0

        async def handler(request):
            nonlocal calls
            calls += 1
            if calls == 1:
                busy.set()
                await asyncio.Event().wait()
            return response({"j0": ANSWER})

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            pool = JudgePool(client, 1)
            first = asyncio.create_task(pool.evaluate([summary()], EVIDENCE, ENDPOINTS))
            await asyncio.wait_for(busy.wait(), 1)
            queued = summary(queue_timeout=0.01)
            error = (await pool.evaluate([queued], EVIDENCE, ENDPOINTS))[queued]["error"]
            assert error["code"] == "timed_out" and error["phase"] == "queue"
            assert calls == 1
            survivor = summary()
            other = asyncio.create_task(pool.evaluate([survivor], EVIDENCE, ENDPOINTS))
            first.cancel()
            with pytest.raises(asyncio.CancelledError):
                await first
            assert (await other)[survivor]["status"] == "completed"
            assert calls == 2

    asyncio.run(run())


def test_discard_late_response_and_keep_running():
    async def run():
        calls = 0

        async def handler(request):
            nonlocal calls
            calls += 1
            if calls == 1:
                try:
                    await asyncio.sleep(1)
                except asyncio.CancelledError:
                    pass
            return response({"j0": ANSWER})

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            pool = JudgePool(client, 1)
            slow, fast = summary(timeout=0.01), summary()
            result = await pool.evaluate([slow, fast], EVIDENCE, ENDPOINTS)
            assert result[slow]["error"]["phase"] == "execution"
            assert result[fast]["status"] == "completed"

    asyncio.run(run())


def test_duplicate_json_key_invalidates_only_its_own_answer():
    def handler(_):
        content = '{"j0":' + json.dumps(ANSWER) + ', "j0":null, "j1":' + json.dumps(ANSWER) + "}"
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    first, second = summary(), summary()
    result = evaluate(handler, [first, second])
    assert result[first]["error"]["code"] == "invalid_result"
    assert result[second]["status"] == "completed"
