"""Request validation, cancellation, storage pinning and configuration boundaries."""

import asyncio
import json
import os

import httpx
import pytest

from nunchi.api import METHODS, Library
from nunchi.common import Fault
from nunchi.protocol import Session, encode
from nunchi.settings import load

ROOM = {"room_id": "Trivia"}
REF = {"kind": "event", **ROOM, "event_id": "e"}
EVENT = {"event_id": "e", "type": "message", "timestamp": "2026-12-01T11:00:00Z", "content": "Hi"}
READING = {"participant": "Codex", "targets": [REF], "parts": []}


@pytest.fixture(autouse=True)
def environment(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    for name in list(os.environ):
        if name.startswith("NUNCHI_"):
            monkeypatch.delenv(name)
    monkeypatch.setenv("NUNCHI_CONFIG", str(tmp_path / "config.json"))
    monkeypatch.setenv("NUNCHI_STORE_PATH", str(tmp_path / "old.db"))
    monkeypatch.setenv(
        "NUNCHI_ENDPOINTS",
        json.dumps(
            {
                "safe": {"base_url": "https://safe.test/v1", "api_key": "example-only"},
                "other": {"base_url": "https://other.test/v2"},
            }
        ),
    )


@pytest.fixture
async def session():
    async def reject(_):
        pytest.fail("Unexpected HTTP request")

    lib = Library(transport=httpx.MockTransport(reject))
    try:
        yield Session(lib)
    finally:
        await lib.close()


def request(key, method, **params):
    return encode(dict(id=key, jsonrpc="2.0", method=method, params=params))


async def complete(session, raw):
    pending = session.accept(raw)
    result = await session.finish(pending)
    session.release(pending)
    return result


@pytest.mark.parametrize(
    ("raw", "code"),
    [
        (b"{", -32700),
        (b"\xff", -32700),
        (b'{"k":1,"k":2}', -32700),
        (b'{"k":1e999}', -32700),
        (b'{"k":"\\ud800"}', -32700),
        (b"[]", -32600),
        (b"null", -32600),
        (b"{}", -32600),
        (request(True, "list_rooms"), -32600),
        (request(1, "speak"), -32601),
        (request(1, "record_events", **ROOM, events=[]), -32602),
        (request(1, "record_events", **ROOM, events=[EVENT], unexpected=True), -32602),
        (request(1, "set_room", room_id=45), -32602),
        (request(1, "classify", targets=[]), 1001),
        (request(1, "classify", targets=[REF, {**REF, "room_id": "elsewhere"}]), 1001),
        (request(1, "fetch", reference=REF), 1002),
    ],
)
async def test_rejected_calls_leave_next_request_readable(session, raw, code):
    assert (await complete(session, raw))["error"]["code"] == code
    assert (await complete(session, request(1, "list_rooms")))["result"] == {"rooms": []}


async def test_tool_selection(session):
    defaults = await session.library.call("tool_definitions", {})
    assert {t["name"] for t in defaults["tools"]} == {
        "fetch",
        "list_rooms",
        "list_participants",
        "search_events",
        "fetch_related_events",
        "fetch_excerpt",
        "fetch_settings",
        "recognise",
        "classify",
        "request_reading",
    }
    assert len(METHODS) == 21
    assert await session.library.call("tool_definitions", {"operations": []}) == {"tools": []}
    assert (await complete(session, request("a", "tool_definitions", operations=["bad"])))["error"][
        "code"
    ] == 1001


async def test_scoped_settings_and_clear(session):
    call = session.library.call
    who = {"participant_id": "Codex"}
    both = ROOM | who
    await call("set_room", ROOM)
    await call("set_participant", who)
    for scope, seconds in [({}, 7), (ROOM, 5), (who, 3), (both, 1)]:
        await call("set_judge_settings", {**scope, "settings": {"summary": {"timeout": seconds}}})
    await call(
        "set_judge_settings",
        {**who, "settings": {"summary": {"model": "example", "endpoint": "safe"}}},
    )
    for scope, seconds, source in [
        (None, 1, "participant_in_room"),
        (both, 3, "participant"),
        (who, 5, "room"),
        (ROOM, 7, "global"),
    ]:
        if scope:
            await call("set_judge_settings", {**scope, "settings": {"summary": {"timeout": None}}})
        resolved = await call("fetch_settings", both)
        assert resolved["settings"]["summary"]["timeout"] == seconds
        assert resolved["sources"]["summary.timeout"] == source
        assert resolved["settings"]["summary"]["model"] == "example"
        assert resolved["sources"]["summary.model"] == "participant"
        assert "example-only" not in json.dumps(resolved)


async def test_save_is_atomic_and_credential_free(session, monkeypatch, tmp_path):
    call = session.library.call
    await call("configure", {"model": "test", "endpoint": "safe"})
    config = tmp_path / "config.json"
    assert not config.exists()
    saved = await call("configure", {"save": True})
    assert json.loads(config.read_bytes()) == saved
    assert b"example-only" not in config.read_bytes()
    assert load()[0].model == "test"
    with pytest.raises(Fault):
        await call("configure", {"model": "test", "endpoint": "unknown", "save": True})
    session.library.config_file = config / "unwritable"
    with pytest.raises(Fault):
        await call("configure", {"store_path": "other.db", "save": True})
    assert await call("configure", {}) == saved
    local = tmp_path / ".env"
    local.write_text("NUNCHI_MODEL=fromfile\nNUNCHI_ENDPOINT=other\nNUNCHI_ENDPOINTS={}\n")
    assert load()[0].model == "fromfile" and "safe" in load()[2]
    monkeypatch.setenv("NUNCHI_MODEL", "fromenv")
    monkeypatch.setenv("NUNCHI_ENDPOINT", "safe")
    assert load()[0].model == "fromenv"


async def test_reading_cancellation_and_store_pinning(tmp_path):
    waiting, resume = asyncio.Event(), asyncio.Event()
    urls = []

    async def stalled(req):
        urls.append(str(req.url))
        waiting.set()
        await resume.wait()
        return httpx.Response(503)

    lib = Library(transport=httpx.MockTransport(stalled))
    session = Session(lib)
    try:
        await lib.call("configure", {"endpoint": "safe", "model": "fixed"})
        await lib.call("set_room", ROOM)
        await lib.call("record_events", {**ROOM, "events": [EVENT]})
        first = session.accept(request(1, "request_reading", **READING))
        await asyncio.wait_for(waiting.wait(), timeout=3)
        other = session.accept(request(2, "request_reading", **READING))
        await asyncio.sleep(0)
        conflict = await complete(session, request(1, "list_rooms"))
        assert conflict["id"] is None and conflict["error"]["code"] == -32600
        later = dict(EVENT, event_id="later", timestamp="2026-12-02T11:00:00Z")
        await lib.call("record_events", {**ROOM, "events": [later]})
        await lib.call(
            "configure",
            {"store_path": str(tmp_path / "new.db"), "endpoint": "other", "model": "new"},
        )
        assert await lib.call("list_rooms", {}) == {"rooms": []}
        stop = encode({"jsonrpc": "2.0", "method": "$/cancelRequest", "params": {"id": 1}})
        assert await complete(session, stop) is None
        cancelled = await session.finish(first)
        assert cancelled["error"]["code"] == 1008 and cancelled["id"] == 1
        session.release(first)
        resume.set()
        result = (await asyncio.wait_for(session.finish(other), timeout=3))["result"]
        session.release(other)
        assert result["newer"]["count"] == 1
        assert [e["event_id"] for e in result["excerpt"]] == ["e"]
        assert result["recognition"]["e"]["error"]["code"] == "provider_failed"
        assert result["interpreted_events"] == ["e"]
        assert urls == ["https://safe.test/v1/chat/completions"] * 2
        assert not session.active
        assert await complete(session, stop) is None
        assert (await complete(session, request(1, "list_rooms")))["result"]["rooms"] == []
    finally:
        resume.set()
        await lib.close()
