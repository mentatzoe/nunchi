"""Wire types and safe failures common to all operations."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

Id = Annotated[str, Field(min_length=1)]
Window = Annotated[int, Field(gt=0)] | dict[str, JsonValue]

CODES = {
    "invalid_input": 1001,
    "not_found": 1002,
    "limit_exceeded": 1003,
    "storage_unavailable": 1004,
    "provider_failed": 1005,
    "invalid_result": 1006,
    "timed_out": 1007,
    "cancelled": 1008,
}


class Fault(Exception):
    """Only pass messages and details safe to expose to a caller."""

    def __init__(self, code: str, message: str, **details):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details

    def as_dict(self) -> dict:
        return {"code": self.code, "message": self.message, **self.details}


class Params(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)


class Ref(Params):
    kind: Literal["room", "participant", "event"]
    room_id: Id | None = None
    participant_id: Id | None = None
    event_id: Id | None = None

    @model_validator(mode="after")
    def check_reference(self):
        expected = {
            "event": {"room_id", "event_id"},
            "room": {"room_id"},
            "participant": {"participant_id"},
        }[self.kind]
        if {k for k, v in self.model_dump().items() if k != "kind" and v is not None} != expected:
            raise ValueError("Reference does not match record kind")
        return self
