"""One operation registry for JSON-RPC, one-shot commands and tool declarations."""

import asyncio
from contextlib import asynccontextmanager
from typing import Literal

import httpx

from . import settings as cfg
from .common import Fault, Id, Params, Window
from .reading import Reader
from .room import ROOM_METHODS, Store
from .room_schema import EventRef


class Recognise(Params):
    """Assess a single event using only the supplied evidence for that event."""

    reference: EventRef
    settings_for: Id | None = None


class Classify(Params):
    """Assess selected dimensions in context, bypassing recognition."""

    targets: list[EventRef]
    participant: Id | None = None
    window: Window | None = None
    dimensions: list[Id] | None = None


class Reading(Classify):
    """Interpret selected events for a participant. Return evidence and per-part results."""

    participant: Id
    parts: list[Literal["addressees", "classifications", "summary"]] | None = None


class Tools(Params):
    """Describe selected operations. Omit operations to get read-only tools."""

    operations: list[Id] | None = None


METHODS = {
    **ROOM_METHODS,
    "configure": cfg.Configure,
    "tool_definitions": Tools,
    "recognise": Recognise,
    "classify": Classify,
    "request_reading": Reading,
    "set_judge_settings": cfg.SetSettings,
    "fetch_settings": cfg.Scope,
}

DEFAULT_TOOLS = (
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
)


def definitions(operations):
    names = DEFAULT_TOOLS if operations is None else dict.fromkeys(operations)
    if any(name not in METHODS for name in names):
        raise Fault("invalid_input", "Unknown tool selection")
    return {
        "tools": [
            {
                "name": name,
                "description": METHODS[name].__doc__,
                "input_schema": METHODS[name].model_json_schema(),
            }
            for name in names
        ]
    }


class Library:
    """Per-process resources. An in-flight call holds its store until completion."""

    def __init__(self, *, transport=None):
        self.config, self.config_file, self.endpoints, limit = cfg.load()
        self.client = httpx.AsyncClient(
            transport=transport, trust_env=False, follow_redirects=False, timeout=None
        )
        self.reader = Reader(self.client, limit)
        self.stores = {}
        self.users = {}
        self.config_lock = asyncio.Lock()

    async def _retire(self, path):
        if path in self.stores and not self.users.get(path) and path != self.config.store_path:
            self.users.pop(path, None)
            await self.stores.pop(path).close()

    @asynccontextmanager
    async def _lease(self, path):
        if path not in self.stores:
            self.stores[path] = Store(path)
        self.users[path] = self.users.get(path, 0) + 1
        try:
            yield self.stores[path]
        finally:
            self.users[path] -= 1
            await self._retire(path)

    async def close(self):
        await asyncio.gather(self.client.aclose(), *(s.close() for s in self.stores.values()))
        self.stores.clear()

    async def configure(self, params):
        async with self.config_lock:
            patch = params.model_dump(exclude_none=True, exclude={"save"})
            if ("endpoint" in patch) != ("model" in patch):
                raise Fault("invalid_input", "Select an endpoint and model together")
            if "endpoint" in patch and patch["endpoint"] not in self.endpoints:
                raise Fault("invalid_input", "Endpoint not authorised by the host")
            old = self.config
            new = old.model_copy(update=patch)
            values = new.model_dump(exclude={"save"}, exclude_none=True)
            if params.save:
                cfg.save_config(self.config_file, values)
            self.config = new
            await self._retire(old.store_path)
            return values

    async def call(self, method, data):
        params = METHODS[method].model_validate(data)
        if method == "tool_definitions":
            return definitions(params.operations)
        if method == "configure":
            return await self.configure(params)
        config = self.config
        async with self._lease(config.store_path) as store:
            if method in ROOM_METHODS:
                return await store.call(method, params.model_dump(exclude_unset=True))
            if method == "set_judge_settings":
                room, participant = params.room_id, params.participant_id
                patch = params.settings.model_dump(exclude_unset=True)
                saved = await store.put_settings(room, participant, patch)
                return {"settings": saved, "room_id": room, "participant_id": participant}
            if method == "fetch_settings":
                view = await store.settings_snapshot(params.room_id, params.participant_id)
                values, sources = cfg.resolve(config, view["settings"])
                return {
                    "settings": values,
                    "sources": sources,
                    "window": view["window"],
                    "window_source": view["source"],
                }

            options = params.model_dump()
            if method == "recognise":
                event = params.reference
                snapshot = await store.recognition_snapshot(
                    event.room_id, event.event_id, params.settings_for
                )
            else:
                if not params.targets:
                    raise Fault("invalid_input", "Supply at least one target")
                room = params.targets[0].room_id
                if any(ref.room_id != room for ref in params.targets):
                    raise Fault("invalid_input", "Targets must belong to one room")
                options["participant_id"] = params.participant
                snapshot = await store.snapshot(
                    room,
                    [ref.event_id for ref in params.targets],
                    params.participant,
                    params.window,
                )
            values, _ = cfg.resolve(config, snapshot["settings"])
            result = await self.reader.run(method, options, snapshot, values, self.endpoints)
            if method == "request_reading":
                result["newer"] = await store.newer(
                    room, snapshot["generation"], snapshot["targets"][-1]
                )
            return result
