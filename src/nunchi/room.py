"""Async entry points to room operations. No database transaction spans a model call."""

from functools import partial

from . import room_events as events
from . import room_queries as queries
from . import room_records as records
from .common import Fault
from .room_schema import ROOM_METHODS
from .room_sql import Pool

__all__ = ["ROOM_METHODS", "Store"]

_READS = {
    "fetch": events.fetch,
    "list_rooms": records.list_rooms,
    "list_participants": records.list_participants,
    "search_events": queries.search_events,
    "fetch_excerpt": queries.fetch_excerpt,
    "fetch_related_events": events.fetch_related_events,
}

_WRITES = {
    "set_room": records.set_room,
    "delete_room": records.delete_room,
    "set_participant": records.set_participant,
    "delete_participant": records.delete_participant,
    "set_excerpt_window": queries.set_excerpt_window,
}


class Store:
    def __init__(self, path: str):
        self._pool = Pool(path)

    async def close(self):
        await self._pool.close()

    async def call(self, method: str, params: dict) -> dict:
        """Dispatch validated, unset-excluding parameters from the operation registry."""
        if method == "record_events":
            statuses = []
            for index, raw in enumerate(params["events"]):
                # Each await is a cancellation point. Prior commits remain replayable.
                status = await self._record(params["room_id"], raw, f"events[{index}]")
                statuses.append(status)
            return {"statuses": statuses}
        if method in ("record_edit", "record_deletion"):
            original = params["original"]
            edit = method == "record_edit"
            event = {
                "event_id": params["event_id"],
                "timestamp": params["timestamp"],
                "type": "edit" if edit else "deletion",
                "author_id": params.get("actor_id"),
                "links": [{"relation": "edits" if edit else "deletes", "target": original}],
            }
            if edit:
                event["content"] = params["content"]
            return await self._record(original["room_id"], event, method)
        write = method in _WRITES
        action = _WRITES[method] if write else _READS[method]
        return await self._pool.run(partial(action, **params), write=write)

    async def _record(self, room_id, raw, part):
        try:
            return await self._pool.run(events.record, room_id, raw, write=True)
        except Fault as exc:
            event_id = raw.get("event_id") if isinstance(raw, dict) else None
            return {
                "event_id": event_id if isinstance(event_id, str) else None,
                "status": "failed",
                "error": {"part": part, **exc.as_dict()},
            }

    async def snapshot(self, room_id, targets, participant_id, window) -> dict:
        return await self._pool.run(queries.snapshot, room_id, targets, participant_id, window)

    async def newer(self, room_id, generation, event_dict) -> dict:
        try:
            return await self._pool.run(queries.newer, room_id, generation, event_dict)
        except Fault as exc:
            return {"count": None, "latest": None, "error": {"part": "newer", **exc.as_dict()}}

    async def put_settings(self, room_id, participant_id, changes: dict) -> dict:
        return await self._pool.run(
            records.put_settings, room_id, participant_id, changes, write=True
        )

    async def get_settings(self, room_id, participant_id) -> list[dict]:
        return await self._pool.run(records.get_settings, room_id, participant_id)

    async def settings_snapshot(self, room_id, participant_id) -> dict:
        return await self._pool.run(queries.settings_snapshot, room_id, participant_id)

    async def recognition_snapshot(self, room_id, event_id, participant_id=None) -> dict:
        return await self._pool.run(queries.recognition_snapshot, room_id, event_id, participant_id)
