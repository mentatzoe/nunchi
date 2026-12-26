"""Room request contracts. Import records are intentionally validated one at a time."""

from typing import Annotated, Literal

from pydantic import Field, JsonValue

from .common import Id, Params, Ref, Window

Metadata = dict[str, JsonValue]
Positive = Annotated[int, Field(gt=0, le=2**63 - 2)]


class RoomKey(Params):
    room_id: Id


class SetRoom(RoomKey):
    """Create a room or patch its supplied fields. Null clears a field."""

    parent_id: Id | None = None
    type: str | None = None
    purpose: str | None = None
    norms: str | list[str] | None = None
    metadata: Metadata | None = None


class DeleteRoom(RoomKey):
    """Delete a room and detach its children. Removing history requires explicit permission."""

    delete_history: bool = False


class Membership(Params):
    roles: list[Id] | None = None
    metadata: Metadata | None = None


class DeleteParticipant(Params):
    """Delete a participant profile and memberships while retaining event authorship."""

    participant_id: Id


class SetParticipant(DeleteParticipant):
    """Patch a participant. Map room IDs to membership patches or null to leave a room."""

    kind: Literal["person", "agent", "bot"] | None = None
    names: list[str] | None = None
    channel_accounts: dict[str, str | None] | None = None
    metadata: Metadata | None = None
    memberships: dict[Id, Membership | None] | None = None


class EventRef(Params):
    kind: Literal["event"]
    room_id: Id
    event_id: Id


class Link(Params):
    relation: Id
    target: EventRef


class Trigger(Params):
    kind: Id
    actor_id: Id | None = None


class Event(Params):
    event_id: Id
    timestamp: str
    type: Id
    author_id: Id | None = None
    order: Annotated[int, Field(ge=-(2**63), le=2**63 - 1)] | None = None
    content: str | None = None
    source: str | None = None
    mentions: list[Id] = Field(default_factory=list)
    trigger: Trigger | None = None
    links: list[Link] = Field(default_factory=list)


class RecordEvents(RoomKey):
    """Import independently. Each event needs event_id, type and an RFC 3339 timestamp."""

    events: list[JsonValue] = Field(
        min_length=1,
        description=(
            "Each record is validated separately. Optional fields include author_id, content, "
            "order, source, mentions (IDs), trigger (kind and optional actor_id) and links "
            "(relation and target event reference)."
        ),
        examples=[
            [
                {
                    "event_id": "q",
                    "timestamp": "2026-07-01T16:00:01Z",
                    "type": "message",
                    "author_id": "Alice",
                    "content": "What time?",
                    "links": [
                        {
                            "relation": "replies_to",
                            "target": {"kind": "event", "room_id": "Trivia", "event_id": "offer"},
                        }
                    ],
                }
            ]
        ],
    )


class RecordDeletion(Params):
    """Record a deletion linked to the original, preserving its content."""

    original: EventRef
    event_id: Id
    timestamp: str
    actor_id: Id | None = None


class RecordEdit(RecordDeletion):
    """Record a distinct revision linked to the original event."""

    content: str


class Fetch(Params):
    """Look up one record and references to related records."""

    reference: Ref


class ListRooms(Params):
    """List all rooms or the direct children of a parent."""

    parent_id: Id | None = None


class ListParticipants(RoomKey):
    """List participants with memberships and roles for this room."""


class SearchEvents(RoomKey):
    """Search chronologically. Use inclusive time bounds and exclusive event IDs."""

    start: str | None = None
    end: str | None = None
    after: Id | None = None
    before: Id | None = None
    author_id: Id | None = None
    text: str | None = None
    since_last_spoke: Id | None = None
    limit: Positive = 100
    cursor: Id | None = None


class FetchRelatedEvents(Params):
    """Follow direct event links in both directions, optionally filtering by relation."""

    reference: EventRef
    relation: Id | None = None


class Selection(Params):
    """Use a count or an object with exactly one of count, seconds, event_id, timestamp,
    all (true) or since_last_spoke (a participant ID, backwards only). Optionally add limit.
    """

    count: Positive | None = None
    seconds: Annotated[float, Field(gt=0)] | None = None
    event_id: Id | None = None
    timestamp: str | None = None
    all: Literal[True] | None = None
    since_last_spoke: Id | None = None
    limit: Positive | None = None


class FetchExcerpt(Params):
    """Anchor at a reference or give room_id with either event_id or timestamp."""

    reference: EventRef | None = None
    room_id: Id | None = None
    event_id: Id | None = None
    timestamp: str | None = None
    direction: Literal["backward", "forward"] = "backward"
    window: Window | None = Field(default=None, description=Selection.__doc__)


class SetExcerptWindow(Params):
    """Set the room or global window. Supply null to restore inheritance."""

    room_id: Id | None = None
    window: Window | None = Field(description=Selection.__doc__)


ROOM_METHODS: dict[str, type[Params]] = {
    "set_room": SetRoom,
    "delete_room": DeleteRoom,
    "set_participant": SetParticipant,
    "delete_participant": DeleteParticipant,
    "record_events": RecordEvents,
    "record_edit": RecordEdit,
    "record_deletion": RecordDeletion,
    "fetch": Fetch,
    "list_rooms": ListRooms,
    "list_participants": ListParticipants,
    "search_events": SearchEvents,
    "fetch_related_events": FetchRelatedEvents,
    "fetch_excerpt": FetchExcerpt,
    "set_excerpt_window": SetExcerptWindow,
}
