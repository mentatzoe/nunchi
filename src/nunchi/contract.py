"""Strict request and result types for the public operations.

The JSON Schemas under ``api/`` are the published contract. Pydantic cannot derive every
rule in them, so some types here pair a check with the schema fragment it implements.
``tests/test_schemas.py`` compares both with the published schemas.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit

from pydantic import (
    MISSING,
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    PlainValidator,
    TypeAdapter,
    ValidationError,
    ValidationInfo,
    WithJsonSchema,
    field_validator,
    model_validator,
)
from pydantic_core import PydanticCustomError

INVALID_PARAMETER = "invalid_parameter"
INVALID_ENDPOINT = "invalid_endpoint"
INCOMPLETE_PROVIDER = "incomplete_provider"
_BAD_NAME = "connection_name"

BASE_URL_PATTERN = r"^[Hh][Tt][Tt][Pp][Ss]?://[^/?#@\s]+(?:/[^?#\s]*)?$"
URL_LIKE_PATTERN = r"^\s*(?:[A-Za-z][A-Za-z0-9+.-]*:)?//"
STORE_PATH_PATTERN = r"^[^\u0000]+$"
ABSOLUTE_PATH_PATTERN = r"^(?![\s\S]*\u0000)(?:/|[A-Za-z]:[\\/]|\\\\[^\\/]+[\\/][^\\/]+)"
VARIABLE_PATTERN = r"^[A-Za-z_][A-Za-z0-9_]*$"
WORKSPACE_PATTERN = r"^[A-Za-z0-9_-]+$"

BASE_URL_SCHEMA = {"type": "string", "format": "uri", "pattern": BASE_URL_PATTERN}
CONNECTION_NAME_SCHEMA = {
    "type": "string",
    "minLength": 1,
    "not": {"pattern": URL_LIKE_PATTERN},
}

# RFC 3986 syntax for the parts a base URL may have, with a host that is not empty. The
# published pattern excludes user information, queries and fragments. It leaves the characters
# to its "uri" format, which the contract checks do not enforce.
_URI_CHARACTER = r"[A-Za-z0-9._~!$&'()*+,;=-]|%[0-9A-Fa-f]{2}"
_BASE_URL = re.compile(
    rf"[Hh][Tt][Tt][Pp][Ss]?://(?:\[[0-9A-Fa-f:.]+\]|(?:{_URI_CHARACTER})+)(?::[0-9]*)?"
    rf"(?:/(?:{_URI_CHARACTER}|[:@/])*)?"
)

# JSON Schema follows ECMA 262, where white space includes a byte order mark.
_URL_LIKE = re.compile(URL_LIKE_PATTERN.replace(r"\s", r"[\s\ufeff]"))


def _is_text(value: object) -> bool:
    """Whether a value is a string that UTF-8 can represent, unlike a lone surrogate."""
    if not isinstance(value, str):
        return False
    try:
        value.encode()
    except UnicodeEncodeError:
        return False
    return True


def _is_connection_name(value: object) -> bool:
    return isinstance(value, str) and _is_text(value) and value != "" and not _URL_LIKE.match(value)


def _is_base_url(value: object) -> bool:
    if not isinstance(value, str) or not _BASE_URL.fullmatch(value):
        return False
    try:
        _ = urlsplit(value).port  # Raises for a port out of range or a bad IPv6 address.
    except ValueError:
        return False
    return True


def _check[T](test: Callable[[T], bool], message: str, reason: str) -> Callable[[T], T]:
    """Raise a stable reason and a message that never repeats the value."""

    def check(value: T) -> T:
        if not test(value):
            raise PydanticCustomError(reason, message)
        return value

    return check


type BaseURL = Annotated[
    str,
    PlainValidator(
        _check(
            _is_base_url,
            "Use an HTTP(S) base URL without user information, query or fragment.",
            INVALID_ENDPOINT,
        )
    ),
    WithJsonSchema(BASE_URL_SCHEMA),
]
type Endpoint = Annotated[
    str,
    PlainValidator(
        _check(
            lambda value: _is_connection_name(value) or _is_base_url(value),
            "Use a connection name or an HTTP(S) base URL without user information, "
            "query or fragment.",
            INVALID_ENDPOINT,
        )
    ),
    WithJsonSchema({"oneOf": [CONNECTION_NAME_SCHEMA, BASE_URL_SCHEMA]}),
]
type ConnectionName = Annotated[
    str,
    PlainValidator(
        _check(
            _is_connection_name,
            "Use a non-empty connection name that does not look like a URL.",
            _BAD_NAME,
        )
    ),
    WithJsonSchema(CONNECTION_NAME_SCHEMA),
]
type StorePath = Annotated[
    str,
    AfterValidator(
        _check(
            lambda value: value != "" and "\0" not in value,
            "Supply a non-empty path without NUL characters.",
            INVALID_PARAMETER,
        )
    ),
    WithJsonSchema({"type": "string", "minLength": 1, "pattern": STORE_PATH_PATTERN}),
]
type AbsolutePath = Annotated[
    str,
    AfterValidator(
        _check(
            lambda value: re.search(ABSOLUTE_PATH_PATTERN, value) is not None,
            "Expected an absolute path.",
            INVALID_PARAMETER,
        )
    ),
    WithJsonSchema({"type": "string", "minLength": 1, "pattern": ABSOLUTE_PATH_PATTERN}),
]
type VariableName = Annotated[
    str,
    AfterValidator(
        _check(
            lambda value: re.fullmatch(VARIABLE_PATTERN, value) is not None,
            "Supply the name of an environment variable, never its value.",
            INVALID_PARAMETER,
        )
    ),
    WithJsonSchema({"type": "string", "pattern": VARIABLE_PATTERN}),
]
type NonEmpty = Annotated[str, Field(min_length=1)]
type Protocol = Literal[
    "chat_completions",
    "responses",
    "anthropic_messages",
    "gemini_interactions",
    "openrouter_decisions",
]


class Contract(BaseModel):
    """Immutable. Rejects coercion, null in place of an omitted field and unknown fields."""

    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)


class Provider(Contract):
    """An endpoint and model, always selected together."""

    endpoint: Endpoint
    model: NonEmpty

    @model_validator(mode="before")
    @classmethod
    def _complete(cls, value: Any) -> Any:
        if isinstance(value, dict):
            missing = [name for name in ("endpoint", "model") if name not in value]
            if missing == ["endpoint", "model"]:
                advice = "Supply the endpoint and model together."
            elif missing:
                supplied = "model" if missing == ["endpoint"] else "endpoint"
                advice = f"Supply the {missing[0]} alongside the {supplied}."
            if missing:
                raise PydanticCustomError(INCOMPLETE_PROVIDER, f"{advice} No settings changed.")
        return value


class Connection(Contract):
    """A destination the host has authorised. ``key_env`` names a variable, not its value."""

    model_config = ConfigDict(
        json_schema_extra={
            "if": {
                "properties": {"protocol": {"const": "openrouter_decisions"}},
                "required": ["protocol"],
            },
            "then": {"properties": {"schema_models": False}},
            "dependentSchemas": {
                "workspace_id": {
                    "required": ["protocol"],
                    "properties": {"protocol": {"const": "anthropic_messages"}},
                }
            },
        }
    )

    url: BaseURL
    # The two fields below depend on the protocol, so it is validated first.
    protocol: Protocol | MISSING = MISSING
    key_env: VariableName | MISSING = MISSING
    schema_models: (
        Annotated[
            tuple[NonEmpty, ...], Field(strict=False, json_schema_extra={"uniqueItems": True})
        ]
        | MISSING
    ) = MISSING
    workspace_id: Annotated[str, Field(pattern=WORKSPACE_PATTERN)] | MISSING = MISSING

    @field_validator("schema_models")
    @classmethod
    def _generative_only(cls, value: tuple[str, ...], info: ValidationInfo) -> tuple[str, ...]:
        if info.data.get("protocol") == "openrouter_decisions":
            raise PydanticCustomError(
                INVALID_PARAMETER, "Omit schema_models for openrouter_decisions."
            )
        if len(set(value)) != len(value):
            raise PydanticCustomError(INVALID_PARAMETER, "List each model once.")
        return value

    @field_validator("workspace_id")
    @classmethod
    def _anthropic_only(cls, value: str, info: ValidationInfo) -> str:
        if info.data.get("protocol") != "anthropic_messages":
            raise PydanticCustomError(
                INVALID_PARAMETER, "Use workspace_id only with the anthropic_messages protocol."
            )
        return value


type Connections = dict[ConnectionName, Connection]
CONNECTIONS: TypeAdapter[dict[str, Connection]] = TypeAdapter(Connections)


class ConfigureParams(Contract):
    """The changes to apply. ``save`` alone changes nothing, so it needs a companion."""

    model_config = ConfigDict(
        json_schema_extra={
            "anyOf": [
                {"required": ["store_path"]},
                {"required": ["provider"]},
                {"required": ["connections"]},
            ]
        }
    )

    store_path: StorePath | MISSING = MISSING
    provider: Provider | MISSING = MISSING
    connections: Annotated[Connections, Field(min_length=1)] | MISSING = MISSING
    save: bool = False

    @model_validator(mode="after")
    def _some_change(self) -> ConfigureParams:
        if not self.model_fields_set & {"store_path", "provider", "connections"}:
            raise PydanticCustomError(
                INVALID_PARAMETER, "Supply a store_path, provider or connections to change."
            )
        return self


class ConfigureResult(Contract):
    """The effective configuration. A null provider means no complete default pair."""

    store_path: AbsolutePath
    provider: Provider | None
    connections: Connections


@dataclass(frozen=True)
class Problem:
    """The first rule an input breaks, described without repeating the input."""

    reason: str
    location: tuple[str | int, ...]
    message: str


_REASONS = {INVALID_PARAMETER, INVALID_ENDPOINT, INCOMPLETE_PROVIDER}
_MESSAGES = {
    "extra_forbidden": "Remove this field. It is not recognised here.",
    "model_type": "Supply an object.",
    "dict_type": "Supply an object.",
    "tuple_type": "Supply an array.",
}


def first_problem(error: ValidationError) -> Problem:
    """Describe a validation failure with a stable reason and the closest supplied field."""
    detail = error.errors(include_url=False, include_input=False)[0]
    kind, location, message = detail["type"], detail["loc"], detail["msg"]
    if kind == "missing":
        return Problem(INVALID_PARAMETER, location[:-1], f"Supply {location[-1]}.")
    if kind == _BAD_NAME:
        # Pydantic ends the location with the name and "[key]". A diagnostic must not repeat
        # the name, so point at its container.
        location = location[:-2]
    return Problem(
        kind if kind in _REASONS else INVALID_PARAMETER,
        location,
        _MESSAGES.get(kind, message),
    )
