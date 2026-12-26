"""Public room contracts over fresh SQLite stores."""

import asyncio

import pytest
from pydantic import ValidationError

from nunchi.common import Fault
from nunchi.room import ROOM_METHODS, Store


def ref(event_id, room_id="Trivia"):
    return {"kind": "event", "room_id": room_id, "event_id": event_id}


def event(event_id, seconds=1, **fields):
    return {
        "event_id": event_id,
        "type": "message",
        "timestamp": f"2026-07-01T16:00:{seconds:02}Z",
        **fields,
    }


def link(relation, event_id, room_id="Trivia"):
    return {"relation": relation, "target": ref(event_id, room_id)}


def ids(result):
    return [e["event_id"] for e in result["events"]]


async def call(store, method, **kwargs):
    request = ROOM_METHODS[method].model_validate(kwargs)
    return await store.call(method, request.model_dump(mode="json", exclude_unset=True))


async def record(store, *items, room_id="Trivia"):
    result = await call(store, "record_events", room_id=room_id, events=list(items))
    return result["statuses"]


@pytest.fixture
async def store(tmp_path):
    db = Store(str(tmp_path / "test.sqlite"))
    try:
        await call(db, "set_room", room_id="Trivia")
        yield db
    finally:
        await db.close()


async def test_import_validation_statuses_and_replay(store):
    input_schema = ROOM_METHODS["record_events"].model_json_schema()
    assert input_schema["properties"]["events"]["minItems"] == 1
    original = event(
        "q",
        author_id="Alice",
        content="Question?",
        order=1,
        source="body",
        trigger={"kind": "lookup_requested", "actor_id": "Bob"},
        mentions=["B", "A"],
        links=[link("replies_to", "r"), link("unfamiliar", "s")],
    )
    for invalid in [[], "bad", {"events": [original]}]:
        with pytest.raises(ValidationError):
            await call(store, "record_events", room_id="Trivia", events=invalid)
    batch = await record(store, original, {"type": "message"}, event("next"), None, True)
    assert [s["status"] for s in batch] == ["recorded", "failed", "recorded", "failed", "failed"]
    for index in (1, 3, 4):
        assert batch[index]["error"]["code"] == "invalid_input"
        assert batch[index]["error"]["part"] == f"events[{index}]"
        assert batch[index]["error"]["message"]
    same = {
        **original,
        "timestamp": "2026-07-01T17:00:01.000000+01:00",
        "trigger": {"actor_id": "Bob", "kind": "lookup_requested"},
    }
    assert (await record(store, same))[0]["status"] == "already_present"
    changes = [
        {"trigger": {"kind": "something_else"}},
        {"source": "preview"},
        {"mentions": ["A", "B"]},
        {"links": original["links"][::-1]},
        {"order": None},
        {"type": "other"},
        {"author_id": "Bob"},
        {"content": "Question? "},
        {"timestamp": "2026-07-01T16:00:01.000001Z"},
    ]
    statuses = await record(store, *({**original, **change} for change in changes))
    assert {s["status"] for s in statuses} == {"id_conflict"}
    empty = event("next", mentions=[], links=[])
    assert (await record(store, empty))[0]["status"] == "already_present"
    assert (await call(store, "fetch", reference=ref("q")))["record"]["timestamp"] == original[
        "timestamp"
    ]
    bad_times = [
        "2026-07-01T16:00:01.1234567Z",
        "2026-07-01T16:00:01",
        "2026-13-01T16:00:01Z",
        "2026-07-01T16:00:01+24:00",
        "2026-07-01T16:00:01+00:72",
    ]
    bad = await record(store, *(event(str(i), timestamp=t) for i, t in enumerate(bad_times)))
    assert all(s["error"]["code"] == "invalid_input" for s in bad)


async def test_edits_deletion_first_and_cross_room_links(store):
    original = ref("o")
    deletion = {
        "original": original,
        "event_id": "d",
        "actor_id": "Moderator",
        "timestamp": "2026-07-01T16:00:03Z",
    }
    assert (await call(store, "record_deletion", **deletion))["status"] == "recorded"
    pending = await call(store, "fetch_related_events", reference=ref("d"))
    assert pending == {"events": [], "missing": [original], "failures": []}
    await call(
        store,
        "record_edit",
        original=original,
        event_id="e",
        timestamp="2026-07-01T16:00:02Z",
        content="Revised",
    )
    await record(store, event("o", author_id="Alice", content="Original"))
    await call(store, "set_room", room_id="Other")
    await record(store, event("o", links=[link("quotes", "o")]), room_id="Other")
    related = await call(store, "fetch_related_events", reference=original)
    assert {(e["room_id"], e["event_id"]) for e in related["events"]} == {
        ("Trivia", "e"),
        ("Trivia", "d"),
        ("Other", "o"),
    }
    assert ids(await call(store, "fetch_related_events", reference=original, relation="edits")) == [
        "e"
    ]
    assert (await call(store, "record_deletion", **deletion))["status"] == "already_present"
    replay = await record(store, event("o", author_id="Alice", content="Original"))
    assert replay[0]["status"] == "already_present"
    all_events = await call(store, "search_events", room_id="Trivia")
    assert [e.get("content") for e in all_events["events"]] == ["Original", "Revised", None]
    assert all_events["events"][-1]["author_id"] == "Moderator"
    before = await call(store, "fetch", reference=original)
    assert ref("o", "Other") in before["references"]
    assert {"kind": "participant", "participant_id": "Alice"} in before["references"]
    await call(store, "delete_room", room_id="Trivia", delete_history=True)
    dangling = await call(store, "fetch_related_events", reference=ref("o", "Other"))
    assert dangling["missing"] == [original]


async def test_hierarchy_roles_and_atomic_deletion(store):
    await call(store, "set_room", room_id="Thread", parent_id="Trivia")
    await call(store, "set_room", room_id="Branch", parent_id="Thread")
    with pytest.raises(Fault, match="cycle"):
        await call(store, "set_room", room_id="Trivia", parent_id="Branch")
    assert len((await call(store, "list_rooms", parent_id="Trivia"))["rooms"]) == 1
    await call(
        store,
        "set_participant",
        participant_id="Codex",
        names=["Codex"],
        kind="agent",
        memberships={
            "Trivia": {"roles": ["guest"], "metadata": {"silent": False}},
            "Thread": {"roles": ["host"]},
        },
    )
    updated = await call(
        store,
        "set_participant",
        participant_id="Codex",
        memberships={"Trivia": {"roles": ["member"]}},
    )
    assert updated["memberships"]["Trivia"] == {"roles": ["member"], "metadata": {"silent": False}}
    assert updated["memberships"]["Thread"]["roles"] == ["host"]
    thread = await call(store, "list_participants", room_id="Thread")
    assert list(thread["participants"][0]["memberships"]) == ["Thread"]
    with pytest.raises(Fault):
        await call(
            store,
            "set_participant",
            participant_id="Codex",
            names=["Lost"],
            memberships={"Trivia": None, "Missing": {}},
        )
    await record(store, event("q", type="departure", author_id="Codex"))
    await record(store, event("q", author_id="Codex"), room_id="Thread")
    await store.put_settings("Trivia", "Codex", {"summary": {"timeout": 3}})
    await call(store, "set_excerpt_window", room_id="Trivia", window=10)
    with pytest.raises(Fault) as exc:
        await call(store, "delete_room", room_id="Trivia")
    assert exc.value.code == "invalid_input"
    assert (await call(store, "list_participants", room_id="Trivia"))["participants"][0][
        "names"
    ] == ["Codex"]
    assert (await store.settings_snapshot("Trivia", "Codex"))["window"] == 10
    assert len((await call(store, "list_rooms", parent_id="Trivia"))["rooms"]) == 1
    assert await call(store, "delete_room", room_id="Trivia", delete_history=True) == {}
    assert (await call(store, "fetch", reference={"kind": "room", "room_id": "Thread"}))["record"][
        "parent_id"
    ] is None
    await call(store, "set_room", room_id="Trivia")
    restored = await store.settings_snapshot("Trivia", "Codex")
    assert restored["settings"] == [] and restored["source"] == "built_in"
    assert not (await call(store, "list_participants", room_id="Trivia"))["participants"]
    await store.put_settings(None, "Codex", {"summary": {"timeout": 5}})
    await call(store, "delete_participant", participant_id="Codex")
    assert await store.get_settings("Thread", "Codex") == []
    assert not (await call(store, "list_participants", room_id="Thread"))["participants"]
    assert (await call(store, "fetch", reference=ref("q", "Thread")))["record"][
        "author_id"
    ] == "Codex"
    snap = await store.snapshot("Thread", ["q"], None, 1)
    assert snap["participants"][0]["missing"] is True


async def test_all_window_rules_and_link_resolution(store):
    await record(
        store,
        event("a", 1, author_id="Codex"),
        event("b", 2, type="reaction", author_id="Codex"),
        event("c", 3, type="notice"),
        event("d", 4, author_id="Codex"),
        event("e", 5, links=[link("replies_to", "a"), link("quotes", "lost")]),
    )

    async def excerpt(anchor, window=None, direction="backward"):
        return await call(
            store, "fetch_excerpt", reference=ref(anchor), window=window, direction=direction
        )

    assert ids(await excerpt("d", 3)) == ["b", "c", "d"]
    assert ids(await excerpt("d", {"since_last_spoke": "Codex"})) == ["b", "c", "d"]
    assert ids(await excerpt("e", {"since_last_spoke": "Codex"})) == ["e"]
    assert ids(await excerpt("d", {"since_last_spoke": "Missing", "limit": 2})) == ["c", "d"]
    assert ids(await excerpt("d", {"all": True})) == ["a", "b", "c", "d"]
    assert ids(await excerpt("b", {"all": True, "limit": 2}, "forward")) == ["c", "d"]
    assert ids(await excerpt("d", {"event_id": "b"})) == ["b", "c", "d"]
    assert ids(await excerpt("b", {"event_id": "d"}, "forward")) == ["c", "d"]
    assert ids(await excerpt("b", {"seconds": 1}, "forward")) == ["c"]
    assert ids(await excerpt("d", {"seconds": 1})) == ["c", "d"]
    assert ids(await excerpt("d", {"timestamp": "2026-07-01T16:00:03Z"})) == ["c", "d"]
    assert ids(await excerpt("d", {"count": 3, "limit": 2})) == ["c", "d"]
    time_anchor = await call(
        store,
        "fetch_excerpt",
        room_id="Trivia",
        timestamp="2026-07-01T16:00:03Z",
        direction="forward",
        window=2,
    )
    assert ids(time_anchor) == ["d", "e"]
    one = await excerpt("e", 1)
    assert one["missing"] == [ref("lost")] and one["outside"] == [ref("a")]
    assert one["failures"] == [] and one["history_start"]["reference"] == ref("a")
    assert not (await excerpt("e", {"all": True}))["outside"]
    snap = await store.snapshot("Trivia", ["e"], "Bob", 1)
    assert snap["reply_originals"][0]["author_id"] == "Codex"
    assert (await excerpt("e", 1, "forward"))["events"] == []
    for invalid in [
        {},
        {"count": 1, "seconds": 1},
        {"seconds": -1},
        {"all": False},
        {"count": True},
    ]:
        with pytest.raises(Fault):
            await excerpt("d", invalid)
    with pytest.raises(Fault):
        await excerpt("a", {"since_last_spoke": "Alice"}, "forward")


async def test_window_and_settings_precedence(store):
    await call(store, "set_participant", participant_id="Codex")
    await call(store, "set_excerpt_window", window=12)
    await call(store, "set_excerpt_window", room_id="Trivia", window={"count": 4})
    await record(store, event("x"))
    assert (await store.snapshot("Trivia", ["x"], None, None))["window"] == {"count": 4}
    assert (await store.snapshot("Trivia", ["x"], None, 8))["window"] == 8
    inherited = await call(store, "set_excerpt_window", room_id="Trivia", window=None)
    assert inherited == {"source": "global", "window": 12}
    assert (await call(store, "set_excerpt_window", window=None))["source"] == "built_in"
    for room, participant, seconds in [
        (None, None, 8),
        ("Trivia", None, 5),
        (None, "Codex", 3),
        ("Trivia", "Codex", 1),
    ]:
        await store.put_settings(room, participant, {"recognition": {"timeout": seconds}})
    snap = await store.settings_snapshot("Trivia", "Codex")
    assert [scope["settings"]["recognition"]["timeout"] for scope in snap["settings"]] == [
        8,
        5,
        3,
        1,
    ]
    stored = await store.put_settings("Trivia", "Codex", {"recognition": {"timeout": None}})
    assert stored == {}
    assert len(await store.get_settings("Trivia", "Codex")) == 3


async def test_paged_search_freezes_both_ends_and_late_imports(store):
    await record(
        store,
        event("start", 0, author_id="Codex"),
        event("b"),
        event("100", order=100),
        event("a"),
        event("99", order=99),
        event("end", 2, author_id="Codex"),
    )
    query = {"room_id": "Trivia", "since_last_spoke": "Codex", "before": "end", "limit": 1}
    page = await call(store, "search_events", **query)
    assert ids(page) == ["99"]
    token = page["cursor"]
    await record(store, event("90", order=90, author_id="Codex"), event("aa"))
    for changes in (
        {"author_id": "Codex"},
        {"before": None},
        {"cursor": token + "x"},
        {"cursor": "🦛"},
    ):
        with pytest.raises(Fault) as exc:
            await call(store, "search_events", **{**query, "cursor": token, **changes})
        assert exc.value.code == "invalid_input"
    seen = ids(page)
    while "cursor" in page:
        page = await call(store, "search_events", **query, cursor=page["cursor"])
        seen.extend(ids(page))
    assert seen == ["99", "100", "a", "b"]
    fresh = await call(store, "search_events", **{**query, "limit": 10})
    assert ids(fresh) == ["99", "100", "a", "aa", "b"]
    between = await call(store, "search_events", room_id="Trivia", after="100", before="b")
    assert ids(between) == ["a", "aa"]
    await call(store, "delete_room", room_id="Trivia", delete_history=True)
    await call(store, "set_room", room_id="Trivia")
    with pytest.raises(Fault) as exc:
        await call(store, "search_events", **query, cursor=token)
    assert exc.value.code == "invalid_input"


async def test_combined_search_filters_and_binary_order(store):
    await record(
        store,
        event("Ω", content="Why%_?", author_id="Alice"),
        event("A", content="Why not?", author_id="Alice"),
        event("w", content="Why%_?", author_id="Bob"),
        event("Z", content="Why%_?", author_id="Alice"),
        event("later", 2, content="Why%_?", author_id="Alice"),
    )
    result = await call(
        store,
        "search_events",
        room_id="Trivia",
        author_id="Alice",
        text="%_",
        start="2026-07-01T16:00:01Z",
        end="2026-07-01T17:00:01+01:00",
    )
    assert ids(result) == ["Z", "Ω"]
    empty = await call(store, "search_events", room_id="Trivia", text="no such text")
    assert empty == {"events": []}


async def test_snapshot_and_fresh_count_during_import(store):
    await record(store, event("first", 1), event("last", 3))
    snap = await store.snapshot("Trivia", ["last", "first", "last"], "Codex", 2)
    assert [t["event_id"] for t in snap["targets"]] == ["first", "last"]
    target = snap["targets"][-1]
    await record(store, event("late", 2))
    assert await store.newer("Trivia", snap["generation"], target) == {
        "count": 0,
        "latest": ref("last"),
    }
    await record(store, event("extra", 4, type="deletion"))
    assert [e["event_id"] for e in snap["excerpt"]] == ["first", "last"]
    assert await store.newer("Trivia", snap["generation"], target) == {
        "count": 1,
        "latest": ref("extra"),
    }
    await call(store, "delete_room", room_id="Trivia", delete_history=True)
    await call(store, "set_room", room_id="Trivia")
    expired = await store.newer("Trivia", snap["generation"], target)
    assert expired["count"] is None and expired["error"]["code"] == "not_found"


async def test_restart_and_parallel_writers(tmp_path):
    path = str(tmp_path / "nested" / "db.sqlite")
    first, second = Store(path), Store(path)
    try:
        await asyncio.gather(
            call(first, "set_room", room_id="Trivia", metadata={"nested": {"a": 1}}),
            call(second, "set_room", room_id="Trivia", metadata={"nested": {"b": 2}}),
        )
        results = await asyncio.gather(*(record(db, event("q")) for db in (first, second)))
        assert {batch[0]["status"] for batch in results} == {"already_present", "recorded"}
        await record(first, event("r", 2))
        cursor = (await call(second, "search_events", room_id="Trivia", limit=1))["cursor"]
    finally:
        await asyncio.gather(first.close(), second.close())
    restarted = Store(path)
    try:
        room = await call(restarted, "fetch", reference={"kind": "room", "room_id": "Trivia"})
        assert room["record"]["metadata"] == {"nested": {"a": 1, "b": 2}}
        page = await call(restarted, "search_events", room_id="Trivia", limit=1, cursor=cursor)
        assert ids(page) == ["r"]
    finally:
        await restarted.close()
