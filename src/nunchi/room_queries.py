"""Ordered ranges for searches, excerpts and reading snapshots."""

import base64
import hmac
import json
from datetime import datetime, timedelta

import apsw
from pydantic import ValidationError

from . import room_events as events
from . import room_records as records
from .common import Fault
from .room_schema import Selection

BUILT_IN_WINDOW = 3
_COLUMNS = "stamp, unordered, ordinal, event_id"
_DESC = "stamp DESC, unordered DESC, ordinal DESC, event_id DESC"


class _Range:
    """A timestamp constrains only the instant. An event constrains the full ordering key."""

    def __init__(self, room_id):
        self.conditions = ["room_id=?"]
        self.values = [room_id]

    def where(self, sql, *values):
        self.conditions.append(sql)
        self.values.extend(values)

    def bound(self, operator, bound):
        if isinstance(bound, str):
            self.where(f"stamp {operator} ?", bound)
        elif bound is not None:
            self.where(f"({_COLUMNS}) {operator} (?,?,?,?)", *bound)

    def rows(self, db, columns, *, reverse=False, limit=None):
        ordering = _DESC if reverse else _COLUMNS
        sql = f"SELECT {columns} FROM events WHERE {' AND '.join(self.conditions)} ORDER BY {ordering}"
        if limit is not None:
            return db.execute(sql + " LIMIT ?", (*self.values, limit))
        return db.execute(sql, self.values)

    def select(self, db, *, reverse=False, limit=None):
        rows = self.rows(db, "payload", reverse=reverse, limit=limit)
        selected = [json.loads(row[0]) for row in rows]
        if reverse:
            selected.reverse()
        return selected


def _last_spoke(db, room_id, participant_id, upper, end=None):
    scan = _Range(room_id)
    scan.where("author_id=? AND type='message'", participant_id)
    scan.bound("<", upper)
    scan.bound("<", end)
    return scan.rows(db, _COLUMNS, reverse=True, limit=1).fetchone()


def _cursor_key(db, generation, filters):
    # Authenticate the frozen bounds and bind them to this store and exact search.
    key = db.execute("SELECT cursor_key FROM store").fetchone()[0]
    context = json.dumps([generation, filters], sort_keys=True).encode()
    return hmac.digest(key, context, "sha256")


def _encode(secret, state):
    data = json.dumps(state, separators=(",", ":")).encode()
    tag = hmac.digest(secret, data, "sha256")
    return base64.urlsafe_b64encode(tag + data).decode("ascii")


def _resume(secret, token):
    try:
        raw = base64.b64decode(token, altchars=b"-_", validate=True)
        tag, data = raw[:32], raw[32:]
        if base64.urlsafe_b64encode(raw).decode() == token and hmac.compare_digest(
            tag, hmac.digest(secret, data, "sha256")
        ):
            return json.loads(data)
    except ValueError:
        pass
    raise Fault("invalid_input", "Cursor does not match this search")


def search_events(
    db,
    room_id,
    start=None,
    end=None,
    after=None,
    before=None,
    author_id=None,
    text=None,
    since_last_spoke=None,
    limit=100,
    cursor=None,
):
    generation = records.generation(db, room_id)
    start = events.stamp(start) if start is not None else None
    end = events.stamp(end) if end is not None else None
    filters = [room_id, start, end, after, before, author_id, text, since_last_spoke, limit]
    secret = _cursor_key(db, generation, filters)
    if cursor:
        ceiling, lower, upper, last = _resume(secret, cursor)
    else:
        last = None
        ceiling = db.execute(
            "SELECT coalesce(max(seq),0) FROM events WHERE room_id=?", (room_id,)
        ).fetchone()[0]
        upper = events.key(events.lookup(db, room_id, before)) if before else None
        lower = events.key(events.lookup(db, room_id, after)) if after else None
        if since_last_spoke:
            spoke = _last_spoke(db, room_id, since_last_spoke, upper, end)
            if spoke and (lower is None or lower < spoke):
                lower = spoke

    scan = _Range(room_id)
    scan.where("seq<=?", ceiling)
    scan.bound(">=", start)
    scan.bound("<=", end)
    # A continuation can seek straight to its final key instead of scanning past prior pages.
    scan.bound(">", last if last is not None else lower)
    scan.bound("<", upper)
    if author_id is not None:
        scan.where("author_id=?", author_id)
    if text is not None:
        scan.where("instr(content,?)>0", text)
    page = scan.select(db, limit=limit + 1)
    result = {"events": page[:limit]}
    if len(page) > limit:
        result["cursor"] = _encode(secret, [ceiling, lower, upper, events.key(page[limit - 1])])
    return result


def _selection(window):
    rule = {"count": window} if type(window) is int else window
    try:
        selection = Selection.model_validate(rule)
    except ValidationError as exc:
        raise Fault("invalid_input", "Invalid excerpt window") from exc
    fields = selection.model_dump(exclude_none=True, exclude={"limit"})
    if len(fields) != 1 or ("all" in fields and rule["all"] is not True):
        raise Fault("invalid_input", "Specify exactly one window rule")
    if selection.timestamp is not None:
        events.stamp(selection.timestamp)
    return selection


def _window(db, room_id, window=None):
    if window is not None:
        return {"window": window, "source": "request"}
    for scope, source in ((room_id, "room"), (None, "global")):
        if scope is None and source == "room":
            continue
        row = db.execute("SELECT rule FROM windows WHERE scope=?", (json.dumps(scope),)).fetchone()
        if row:
            return {"window": json.loads(row[0]), "source": source}
    return {"window": BUILT_IN_WINDOW, "source": "built_in"}


def set_excerpt_window(db, window, room_id=None):
    if room_id is not None:
        records.generation(db, room_id)
    scope = json.dumps(room_id)
    if window is None:
        db.execute("DELETE FROM windows WHERE scope=?", (scope,))
    else:
        _selection(window)
        db.execute(
            "INSERT OR REPLACE INTO windows VALUES(?,?,?)", (scope, room_id, json.dumps(window))
        )
    return _window(db, room_id)


def settings_snapshot(db, room_id, participant_id):
    return {"settings": records.get_settings(db, room_id, participant_id), **_window(db, room_id)}


def _excerpt(db, room_id, anchor, window, backward):
    selected = _selection(window)
    scan = _Range(room_id)
    scan.bound("<=" if backward else ">", anchor)
    endpoint = None
    limit = selected.limit
    if selected.count:
        limit = min(limit or selected.count, selected.count)
    elif selected.since_last_spoke:
        if not backward:
            raise Fault("invalid_input", "Since last spoke only applies backwards")
        scan.bound(">", _last_spoke(db, room_id, selected.since_last_spoke, anchor))
    elif selected.seconds:
        instant = anchor if isinstance(anchor, str) else anchor[0]
        try:
            delta = timedelta(seconds=selected.seconds * (-1 if backward else 1))
            endpoint = (datetime.fromisoformat(instant) + delta).isoformat(timespec="microseconds")
        except OverflowError:
            # The endpoint lies beyond the entire representable history.
            pass
    elif selected.timestamp:
        endpoint = events.stamp(selected.timestamp)
    elif selected.event_id:
        endpoint = events.key(events.lookup(db, room_id, selected.event_id))
    scan.bound(">=" if backward else "<=", endpoint)
    return scan.select(db, reverse=backward, limit=limit)


def _start(db, room_id):
    first = _Range(room_id).rows(db, "event_id,stamp", limit=1).fetchone()
    if not first:
        return None
    return {"reference": events.ref(room_id, first[0]), "timestamp": first[1]}


def fetch_excerpt(
    db,
    reference=None,
    room_id=None,
    event_id=None,
    timestamp=None,
    direction="backward",
    window=None,
):
    if reference is not None:
        if any(item is not None for item in (room_id, event_id, timestamp)):
            raise Fault("invalid_input", "Supply only one excerpt anchor")
        room_id, event_id = reference["room_id"], reference["event_id"]
    if room_id is None or (event_id is None) == (timestamp is None):
        raise Fault("invalid_input", "Supply a room and either an event ID or a timestamp")
    records.generation(db, room_id)
    anchor = (
        events.key(events.lookup(db, room_id, event_id)) if event_id else events.stamp(timestamp)
    )
    rule = _window(db, room_id, window)
    excerpt = _excerpt(db, room_id, anchor, rule["window"], direction == "backward")
    return {
        "events": excerpt,
        "history_start": _start(db, room_id),
        **rule,
        **events.link_info(db, excerpt),
    }


def snapshot(db, room_id, targets, participant_id, window):
    if not targets:
        raise Fault("invalid_input", "At least one target is required")
    generation = records.generation(db, room_id)
    ordered = [events.lookup(db, room_id, event_id) for event_id in dict.fromkeys(targets)]
    ordered.sort(key=events.key)
    # Preserve recognition inputs even if a separate read of context fails.
    snapshot = {
        "generation": generation,
        "targets": ordered,
        "settings": records.get_settings(db, room_id, participant_id),
        "room": {"room_id": room_id},
        "participants": [],
        "window": window,
        "excerpt": [],
    }
    try:
        snapshot.update(_window(db, room_id, window))
        snapshot["room"] = records.room(db, room_id)
        excerpt = _excerpt(db, room_id, events.key(ordered[-1]), snapshot["window"], True)
        snapshot["excerpt"] = excerpt
        snapshot.update(events.link_info(db, excerpt, originals=True))
        snapshot["history_start"] = _start(db, room_id)
        identities = events.authors([*ordered, *excerpt])
        if participant_id:
            identities.add(participant_id)
        for pid in sorted(identities):
            snapshot["participants"].append(records.participant(db, pid, room_id))
    except apsw.Error, json.JSONDecodeError:
        problem = Fault("storage_unavailable", "Could not read context", part="context")
        snapshot["context_error"] = problem.as_dict()
    return snapshot


def newer(db, room_id, generation, event):
    if records.generation(db, room_id) != generation:
        raise Fault("not_found", "Original room no longer exists")
    scan = _Range(room_id)
    scan.bound(">", events.key(event))
    count = scan.rows(db, "count(*)").fetchone()[0]
    latest = _Range(room_id).rows(db, "event_id", reverse=True, limit=1).fetchone()
    return {"count": count, "latest": events.ref(room_id, latest[0]) if latest else None}


def recognition_snapshot(db, room_id, event_id, participant_id):
    """Standalone recognition reads only the supplied event and judge overrides."""
    return {
        "targets": [events.lookup(db, room_id, event_id)],
        "settings": records.get_settings(db, room_id, participant_id),
    }
