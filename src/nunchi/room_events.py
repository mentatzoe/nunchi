"""Event identity, replay and explicit links."""

import json
import re
from datetime import UTC, datetime

import apsw
from pydantic import ValidationError

from . import room_records as records
from .common import Fault
from .room_schema import Event

# Text in UTC with a fixed six-digit fraction sorts by instant.
_INSTANT = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt][0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?(?:[Zz]|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)


def stamp(value):
    if _INSTANT.fullmatch(value):
        try:
            dt = datetime.fromisoformat(value.upper()).astimezone(UTC)
            return dt.isoformat(timespec="microseconds")
        except ValueError, OverflowError:
            pass
    raise Fault("invalid_input", "Expected an RFC 3339 timestamp with up to six fractional digits")


def key(event):
    order = event.get("order")
    return stamp(event["timestamp"]), int(order is None), order or 0, event["event_id"]


def ref(room_id, event_id):
    return {"kind": "event", "room_id": room_id, "event_id": event_id}


def lookup(db, room_id, event_id):
    row = db.execute(
        "SELECT payload FROM events WHERE room_id=? AND event_id=?", (room_id, event_id)
    ).fetchone()
    if not row:
        raise Fault("not_found", "Event not found")
    return json.loads(row[0])


def record(db, room_id, raw):
    records.generation(db, room_id)
    try:
        event = Event.model_validate(raw).model_dump(exclude_none=True)
    except ValidationError as exc:
        raise Fault("invalid_input", "Invalid event record") from exc
    event["room_id"] = room_id
    timestamp, unordered, ordinal, event_id = key(event)
    prior = db.execute(
        "SELECT payload FROM events WHERE room_id=? AND event_id=?", (room_id, event_id)
    ).fetchone()
    if prior:
        previous = json.loads(prior[0])
        if stamp(previous["timestamp"]) == timestamp:
            previous["timestamp"] = event["timestamp"]
        status = "already_present" if previous == event else "id_conflict"
        return {"event_id": event_id, "status": status}

    db.execute(
        """
        INSERT INTO events(room_id,event_id,stamp,unordered,ordinal,author_id,type,content,payload)
        VALUES(?,?,?,?,?,?,?,?,?)
        """,
        (
            room_id,
            event_id,
            timestamp,
            unordered,
            ordinal,
            event.get("author_id"),
            event["type"],
            event.get("content"),
            json.dumps(event, ensure_ascii=False),
        ),
    )
    for index, link in enumerate(event["links"]):
        target = link["target"]
        db.execute(
            "INSERT INTO links VALUES(?,?,?,?,?,?)",
            (room_id, event_id, index, link["relation"], target["room_id"], target["event_id"]),
        )
    return {"event_id": event_id, "status": "recorded"}


def related_keys(db, room_id, event_id, relation=None):
    rows = db.execute(
        """
        SELECT target_room,target_event FROM links
        WHERE room_id=? AND event_id=? AND (? IS NULL OR relation=?)
        UNION
        SELECT room_id,event_id FROM links
        WHERE target_room=? AND target_event=? AND (? IS NULL OR relation=?)
        """,
        (room_id, event_id, relation, relation) * 2,
    )
    return list(rows)


def authors(events):
    """Collect identities that are part of the evidence, including unresolved profiles."""
    names = set()
    for event in events:
        if author := event.get("author_id"):
            names.add(author)
        if requester := event.get("trigger", {}).get("actor_id"):
            names.add(requester)
        names.update(event["mentions"])
    return names


def fetch(db, reference):
    room_id = reference.get("room_id")
    kind = reference["kind"]
    references = []
    if kind == "event":
        event_id = reference["event_id"]
        record = lookup(db, room_id, event_id)
        references.append({"kind": "room", "room_id": room_id})
        references.extend(
            {"kind": "participant", "participant_id": pid} for pid in sorted(authors([record]))
        )
        references.extend(ref(*pair) for pair in related_keys(db, room_id, event_id))
    elif kind == "participant":
        record = records.participant(db, reference["participant_id"])
        references.extend({"kind": "room", "room_id": rid} for rid in record["memberships"])
    else:
        record = records.room(db, room_id)
        if parent := record["parent_id"]:
            references.append({"kind": "room", "room_id": parent})
        children = db.execute(
            "SELECT room_id FROM rooms WHERE parent_id=? ORDER BY room_id", (room_id,)
        )
        members = db.execute(
            "SELECT participant_id FROM memberships WHERE room_id=? ORDER BY participant_id",
            (room_id,),
        )
        references.extend({"kind": "room", "room_id": rid} for (rid,) in children)
        references.extend({"kind": "participant", "participant_id": pid} for (pid,) in members)
    return {"record": record, "references": references}


def _resolve(db, keys):
    resolved, missing, failures = [], [], []
    for pair in keys:
        try:
            resolved.append(lookup(db, *pair))
        except Fault as exc:
            if exc.code != "not_found":
                raise
            missing.append(ref(*pair))
        except apsw.Error, json.JSONDecodeError:
            error = Fault("storage_unavailable", "Linked event lookup failed", part="link")
            failures.append({"reference": ref(*pair), "error": error.as_dict()})
    return resolved, missing, failures


def fetch_related_events(db, reference, relation=None):
    room_id, event_id = reference["room_id"], reference["event_id"]
    lookup(db, room_id, event_id)
    related, missing, failures = _resolve(db, related_keys(db, room_id, event_id, relation))
    related.sort(key=lambda event: (event["room_id"], key(event)))
    return {"events": related, "missing": missing, "failures": failures}


def link_info(db, events, *, originals=False):
    inside = {(event["room_id"], event["event_id"]) for event in events}
    links, replies = {}, {}
    for event in events:
        for link in event["links"]:
            target = link["target"]
            pair = target["room_id"], target["event_id"]
            if pair not in inside:
                links[pair] = target
                if link["relation"] == "replies_to" and pair[0] == event["room_id"]:
                    # A malformed forward link must not leak future messages.
                    replies[pair] = key(event)
    outside, missing, failures = _resolve(db, links)
    result = {
        "missing": missing,
        "outside": [ref(event["room_id"], event["event_id"]) for event in outside],
        "failures": failures,
    }
    if originals:
        result["reply_originals"] = []
        for event in outside:
            reply = replies.get((event["room_id"], event["event_id"]))
            if reply is not None and key(event) < reply:
                result["reply_originals"].append(event)
    return result
