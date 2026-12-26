"""Recovery, upgrade and transaction isolation checks using independent connections."""

import asyncio
import threading

import apsw
import pytest

from nunchi import room_events, room_queries, room_records, room_sql
from nunchi.common import Fault
from nunchi.room import Store

ROOM = {"room_id": "r"}
ORIGINAL = {"event_id": "a", "timestamp": "2026-01-31T00:00:00Z", "type": "message"}
REF = {"kind": "event", "room_id": "r", "event_id": "a"}
REPLY = {
    "event_id": "b",
    "timestamp": "2026-01-31T00:00:01Z",
    "type": "message",
    "links": [{"relation": "replies_to", "target": REF}],
}


async def test_migration_rollback_then_upgrade(tmp_path, monkeypatch):
    path = str(tmp_path / "v1")
    prior = apsw.Connection(path)
    with prior:
        prior.execute(room_sql.MIGRATIONS[0])
        prior.pragma("user_version", 1)
        prior.pragma("application_id", room_sql.APPLICATION_ID)
        room_records.set_room(prior, "r")
        room_records.set_participant(prior, "p", memberships={"r": {"roles": ["member"]}})
        room_records.put_settings(prior, "r", "p", {"summary": {"timeout": 3}})
        room_queries.set_excerpt_window(prior, 9, room_id="r")
        room_events.record(prior, "r", ORIGINAL)
        room_events.record(prior, "r", REPLY)
    prior.close()

    store = Store(path)
    try:
        with monkeypatch.context() as context:
            original, indexes = room_sql.MIGRATIONS
            context.setattr(
                room_sql,
                "MIGRATIONS",
                (original, indexes + " INSERT INTO no_such_table VALUES(1);"),
            )
            with pytest.raises(Fault) as exc:
                await store.call("list_rooms", {})
            assert exc.value.code == "storage_unavailable"
        check = apsw.Connection(path)
        assert check.pragma("user_version") == 1
        assert not check.execute(
            "SELECT name FROM sqlite_schema WHERE name='chronology'"
        ).fetchone()
        assert check.execute("SELECT count(*) FROM events").fetchone()[0] == 2
        check.close()

        snapshot = await store.snapshot("r", ["b"], "p", None)
        assert [e["event_id"] for e in snapshot["excerpt"]] == ["a", "b"]
        assert snapshot["window"] == 9
        assert snapshot["participants"][0]["memberships"]["r"]["roles"] == ["member"]
        assert snapshot["settings"][0]["settings"]["summary"]["timeout"] == 3
        assert (await store.call("fetch_related_events", {"reference": REF}))["events"][0][
            "event_id"
        ] == "b"
        upgraded = apsw.Connection(path)
        assert upgraded.pragma("user_version") == room_sql.VERSION
        assert upgraded.pragma("journal_mode") == "wal"
        upgraded.close()
    finally:
        await store.close()


async def test_reject_newer_version_in_existing_readers_writer_and_on_open(tmp_path):
    path = str(tmp_path / "newer")
    store, fresh = Store(path), Store(path)
    try:
        await store.call("set_room", ROOM)
        await store.call("record_events", {**ROOM, "events": [ORIGINAL]})
        snap = await store.snapshot("r", ["a"], None, 1)
        await store.call("list_rooms", {})
        external = apsw.Connection(path)
        external.pragma("user_version", room_sql.VERSION + 1)
        for instance, method, params in [
            (store, "list_rooms", {}),
            (store, "delete_room", {**ROOM, "delete_history": True}),
            (fresh, "list_rooms", {}),
        ]:
            with pytest.raises(Fault) as exc:
                await instance.call(method, params)
            assert exc.value.code == "storage_unavailable"
            assert exc.value.details["version"] == room_sql.VERSION + 1
        current = await store.newer("r", snap["generation"], ORIGINAL)
        assert current["count"] is None and current["error"]["code"] == "storage_unavailable"
        assert external.execute("SELECT count(*) FROM events").fetchone()[0] == 1
        assert external.pragma("user_version") == room_sql.VERSION + 1
        external.close()
    finally:
        await asyncio.gather(store.close(), fresh.close())


async def test_foreign_file_and_unsupported_sqlite_are_untouched(tmp_path, monkeypatch):
    path = str(tmp_path / "foreign")
    foreign = apsw.Connection(path)
    foreign.execute("CREATE TABLE external(value)")
    foreign.close()
    store = Store(path)
    try:
        with pytest.raises(Fault) as exc:
            await store.call("list_rooms", {})
        assert exc.value.code == "storage_unavailable"
        check = apsw.Connection(path)
        assert check.pragma("user_version") == 0
        assert check.pragma("journal_mode") != "wal"
        assert list(check.execute("SELECT name FROM sqlite_schema")) == [("external",)]
        check.close()
    finally:
        await store.close()

    monkeypatch.setattr(apsw, "sqlitelibversion", lambda: "3.51.2")
    old = Store(str(tmp_path / "unsupported"))
    try:
        with pytest.raises(Fault, match="SQLite"):
            await old.call("set_room", ROOM)
        assert not (tmp_path / "unsupported").exists()
    finally:
        await old.close()


async def test_cancellation_stops_before_next_event_and_replay_recovers(tmp_path, monkeypatch):
    store = Store(str(tmp_path / "cancel"))
    original = room_events.record
    started = threading.Event()
    release = threading.Event()

    def paused(*args):
        status = original(*args)
        started.set()
        assert release.wait(5)
        return status

    batch = {**ROOM, "events": [ORIGINAL, REPLY]}
    try:
        await store.call("set_room", ROOM)
        with monkeypatch.context() as context:
            context.setattr(room_events, "record", paused)
            task = asyncio.create_task(store.call("record_events", batch))
            assert await asyncio.to_thread(started.wait, 5)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
            release.set()
        replay = await store.call("record_events", batch)
        assert [s["status"] for s in replay["statuses"]] == ["already_present", "recorded"]
    finally:
        release.set()
        await store.close()


async def test_delete_races_first_write(tmp_path):
    path = str(tmp_path / "race")
    writer, deleter = Store(path), Store(path)
    try:
        for index in range(8):
            room = {"room_id": str(index)}
            await writer.call("set_room", room)
            result, deleted = await asyncio.gather(
                writer.call("record_events", {**room, "events": [ORIGINAL]}),
                deleter.call("delete_room", room),
                return_exceptions=True,
            )
            item = result["statuses"][0]
            if item["status"] == "recorded":
                assert isinstance(deleted, Fault) and deleted.code == "invalid_input"
                assert len((await writer.call("search_events", room))["events"]) == 1
            else:
                assert item["error"]["code"] == "not_found" and deleted == {}
    finally:
        await asyncio.gather(writer.close(), deleter.close())


async def test_forward_link_does_not_add_future_reply_content(monkeypatch):
    store = Store(":memory:")
    try:
        await store.call("set_room", ROOM)
        forward = {
            **ORIGINAL,
            "links": [{"relation": "replies_to", "target": {**REF, "event_id": "b"}}],
        }
        await store.call("record_events", {**ROOM, "events": [forward, REPLY]})
        snap = await store.snapshot("r", ["a"], None, 1)
        assert snap["outside"] == [{**REF, "event_id": "b"}]
        assert snap["reply_originals"] == []

        def forbidden(*args, **kwargs):
            pytest.fail("Standalone recognition attempted a link lookup")

        monkeypatch.setattr(room_events, "link_info", forbidden)
        single = await store.recognition_snapshot("r", "a")
        assert single["targets"][0]["links"] == forward["links"]
        assert set(single) == {"targets", "settings"}
    finally:
        await store.close()


async def test_context_read_failure_preserves_targets_and_link_failures_stay_distinct(tmp_path):
    path = str(tmp_path / "damaged")
    store = Store(path)
    try:
        await store.call("set_room", ROOM)
        await store.call("set_participant", {"participant_id": "Alice"})
        await store.call("record_events", {**ROOM, "events": [ORIGINAL, REPLY]})
        external = apsw.Connection(path)
        external.execute("UPDATE participants SET fields='broken' WHERE participant_id='Alice'")
        external.execute("UPDATE events SET payload='broken' WHERE event_id='a'")
        external.close()

        snapshot = await store.snapshot("r", ["b"], "Alice", 1)
        assert snapshot["context_error"]["code"] == "storage_unavailable"
        assert snapshot["targets"][0]["event_id"] == "b"
        assert snapshot["excerpt"] == snapshot["targets"]
        assert snapshot["missing"] == []
        assert snapshot["failures"][0]["reference"] == REF
        assert snapshot["failures"][0]["error"]["code"] == "storage_unavailable"
        with pytest.raises(Fault) as exc:
            await store.call("fetch", {"reference": REF})
        assert exc.value.code == "storage_unavailable"
    finally:
        await store.close()
