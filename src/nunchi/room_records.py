"""Room hierarchy, participant profiles, memberships and scoped judge overrides."""

import json
from uuid import uuid4

from .common import Fault


def patch(fields, changes, *, judge=False):
    """Patch the value read under the write lock. Null explicitly clears a field."""
    for name, value in changes.items():
        if value is None:
            fields.pop(name, None)
        elif isinstance(value, dict):
            prior = fields.get(name, {})
            if not isinstance(prior, dict):
                prior = {}
            if judge and name == "dimensions":
                # A definition is an atomic question with its own answer vocabulary.
                for dimension, definition in value.items():
                    if definition is None:
                        prior.pop(dimension, None)
                    else:
                        prior[dimension] = definition
            else:
                patch(prior, value, judge=judge)
            if judge and not prior:
                fields.pop(name, None)
            else:
                fields[name] = prior
        else:
            fields[name] = value
    return fields


def generation(db, room_id):
    row = db.execute("SELECT generation FROM rooms WHERE room_id=?", (room_id,)).fetchone()
    if not row:
        raise Fault("not_found", "Room not found")
    return row[0]


def room(db, room_id):
    row = db.execute("SELECT parent_id, fields FROM rooms WHERE room_id=?", (room_id,)).fetchone()
    if not row:
        raise Fault("not_found", "Room not found")
    return {"room_id": room_id, "parent_id": row[0], **json.loads(row[1])}


def set_room(db, room_id, **changes):
    if (parent := changes.get("parent_id")) is not None:
        if room_id == parent:
            raise Fault("invalid_input", "A room cannot contain itself")
        generation(db, parent)
        cyclic = db.execute(
            """
            WITH RECURSIVE ancestors(id) AS (
                SELECT ?
                UNION
                SELECT parent_id FROM rooms JOIN ancestors ON room_id=id
            ) SELECT 1 FROM ancestors WHERE id=?
            """,
            (parent, room_id),
        ).fetchone()
        if cyclic:
            raise Fault("invalid_input", "Room containment would form a cycle")
    row = db.execute("SELECT parent_id, fields FROM rooms WHERE room_id=?", (room_id,)).fetchone()
    parent = changes.pop("parent_id", row[0] if row else None)
    fields = patch(json.loads(row[1]) if row else {}, changes)
    db.execute(
        """
        INSERT INTO rooms(room_id,generation,parent_id,fields) VALUES(?,?,?,?)
        ON CONFLICT(room_id) DO UPDATE SET parent_id=excluded.parent_id, fields=excluded.fields
        """,
        (room_id, uuid4().hex, parent, json.dumps(fields)),
    )
    return room(db, room_id)


def delete_room(db, room_id, delete_history=False):
    generation(db, room_id)
    if (
        not delete_history
        and db.execute("SELECT 1 FROM events WHERE room_id=? LIMIT 1", (room_id,)).fetchone()
    ):
        raise Fault("invalid_input", "Set delete_history to true to delete a room with history")
    # Foreign keys detach children and remove only data owned by this room.
    db.execute("DELETE FROM rooms WHERE room_id=?", (room_id,))
    return {}


def list_rooms(db, parent_id=None):
    if parent_id is None:
        rows = db.execute("SELECT room_id FROM rooms ORDER BY room_id")
    else:
        generation(db, parent_id)
        rows = db.execute(
            "SELECT room_id FROM rooms WHERE parent_id=? ORDER BY room_id", (parent_id,)
        )
    return {"rooms": [room(db, key) for (key,) in rows]}


def participant(db, participant_id, room_id=None):
    row = db.execute(
        "SELECT fields FROM participants WHERE participant_id=?", (participant_id,)
    ).fetchone()
    if not row:
        if room_id is not None:
            return {"participant_id": participant_id, "missing": True, "memberships": {}}
        raise Fault("not_found", "Participant not found")
    memberships = db.execute(
        """
        SELECT room_id,fields FROM memberships
        WHERE participant_id=? AND (? IS NULL OR room_id=?) ORDER BY room_id
        """,
        (participant_id, room_id, room_id),
    )
    return {
        "participant_id": participant_id,
        **json.loads(row[0]),
        "memberships": {rid: json.loads(fields) for rid, fields in memberships},
    }


def set_participant(db, participant_id, **changes):
    memberships = changes.pop("memberships", {})
    row = db.execute(
        "SELECT fields FROM participants WHERE participant_id=?", (participant_id,)
    ).fetchone()
    fields = patch(json.loads(row[0]) if row else {}, changes)
    db.execute(
        """
        INSERT INTO participants VALUES(?,?)
        ON CONFLICT(participant_id) DO UPDATE SET fields=excluded.fields
        """,
        (participant_id, json.dumps(fields)),
    )
    if memberships is None:
        db.execute("DELETE FROM memberships WHERE participant_id=?", (participant_id,))
    for room_id, membership in (memberships or {}).items():
        generation(db, room_id)
        key = room_id, participant_id
        if membership is None:
            db.execute("DELETE FROM memberships WHERE room_id=? AND participant_id=?", key)
            continue
        row = db.execute(
            "SELECT fields FROM memberships WHERE room_id=? AND participant_id=?", key
        ).fetchone()
        updated = patch(json.loads(row[0]) if row else {}, membership)
        db.execute("INSERT OR REPLACE INTO memberships VALUES(?,?,?)", (*key, json.dumps(updated)))
    return participant(db, participant_id)


def delete_participant(db, participant_id):
    db.execute("DELETE FROM participants WHERE participant_id=?", (participant_id,))
    if not db.changes():
        raise Fault("not_found", "Participant not found")
    return {}


def list_participants(db, room_id):
    generation(db, room_id)
    rows = db.execute(
        "SELECT participant_id FROM memberships WHERE room_id=? ORDER BY participant_id",
        (room_id,),
    )
    return {"participants": [participant(db, pid, room_id) for (pid,) in rows]}


def put_settings(db, room_id, participant_id, changes):
    if room_id is not None:
        generation(db, room_id)
    if participant_id is not None:
        participant(db, participant_id)
    scope = json.dumps([room_id, participant_id])
    row = db.execute("SELECT fields FROM settings WHERE scope=?", (scope,)).fetchone()
    fields = patch(json.loads(row[0]) if row else {}, changes, judge=True)
    if fields:
        db.execute(
            "INSERT OR REPLACE INTO settings VALUES(?,?,?,?)",
            (scope, room_id, participant_id, json.dumps(fields)),
        )
    else:
        db.execute("DELETE FROM settings WHERE scope=?", (scope,))
    return fields


def get_settings(db, room_id, participant_id):
    """Read in increasing precedence for an overlay from global to participant in room."""
    rows = db.execute(
        """
        SELECT room_id,participant_id,fields FROM settings
        WHERE (room_id IS NULL OR room_id=?) AND (participant_id IS NULL OR participant_id=?)
        ORDER BY participant_id IS NOT NULL, room_id IS NOT NULL
        """,
        (room_id, participant_id),
    )
    return [
        {"room_id": rid, "participant_id": pid, "settings": json.loads(fields)}
        for rid, pid, fields in rows
    ]
