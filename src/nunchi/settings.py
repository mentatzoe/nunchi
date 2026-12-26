"""Trusted process configuration and per-field, scoped judge preferences."""

import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Annotated, Literal

import httpx
from pydantic import Field, TypeAdapter, ValidationError, model_validator

from .common import Fault, Id, Params

Seconds = Annotated[float, Field(gt=0)]
Positive = Annotated[int, Field(gt=0)]


class Endpoint(Params):
    base_url: str
    api_key: str | None = None
    structured: bool = False

    @model_validator(mode="after")
    def validate_base(self):
        url = httpx.URL(self.base_url)
        loopback = url.host in {"localhost", "127.0.0.1", "::1"}
        if (
            not url.host
            or url.userinfo
            or url.query
            or url.fragment
            or (url.scheme != "https" and not (url.scheme == "http" and loopback))
        ):
            raise ValueError("Use an HTTPS base URL or local HTTP address")
        return self


class Configure(Params):
    """Select a local store and/or a trusted endpoint and model. Save defaults explicitly."""

    store_path: Id | None = None
    endpoint: Id | None = None
    model: Id | None = None
    save: bool = False


class Scope(Params):
    """Inspect effective judge settings, excerpt window and their sources."""

    room_id: Id | None = None
    participant_id: Id | None = None


class Dimension(Params):
    question: Id
    categories: list[Id] = Field(min_length=1)

    @model_validator(mode="after")
    def unique(self):
        if len(set(self.categories)) != len(self.categories):
            raise ValueError("Categories must be unique")
        return self


class Options(Params):
    temperature: float | None = None
    top_p: float | None = None
    seed: int | None = None
    max_tokens: Positive | None = None
    max_completion_tokens: Positive | None = None
    presence_penalty: float | None = None
    frequency_penalty: float | None = None
    reasoning_effort: Id | None = None


class Judge(Params):
    prompt: str | None = None
    endpoint: Id | None = None
    model: Id | None = None
    options: Options | None = None
    timeout: Seconds | None = None
    queue_timeout: Seconds | None = None
    input_limit: Positive | None = None
    context_limit: Positive | None = None

    @model_validator(mode="after")
    def endpoint_pair(self):
        if ("endpoint" in self.model_fields_set) != ("model" in self.model_fields_set) or (
            (self.endpoint is None) != (self.model is None)
        ):
            raise ValueError("Set or clear the endpoint and model together")
        return self


class Recognition(Judge):
    method: Literal["rules", "probabilistic", "model", "hybrid"] | None = None
    minimum_confidence: Annotated[float, Field(ge=0, le=1)] | None = None


class Changes(Params):
    recognition: Recognition | None = None
    classification: Judge | None = None
    addressees: Judge | None = None
    summary: Judge | None = None
    dimensions: dict[Id, Dimension | None] | None = None
    default_dimensions: list[Id] | None = None
    combine: bool | None = None
    reply_evidence: Literal["link", "author", "text"] | None = None


class SetSettings(Scope):
    """Patch settings at one scope. Omit to leave a value untouched and use null to clear it."""

    settings: Changes


def defaults(config):
    # Development values only. Selection on held-out data is a release check.
    job = dict(
        endpoint=config.endpoint,
        model=config.model,
        prompt="",
        options={},
        timeout=30.0,
        queue_timeout=30.0,
        input_limit=65536,
    )
    return {
        "recognition": dict(job, method="model", minimum_confidence=1.0),
        "classification": dict(job),
        "addressees": dict(job),
        "summary": dict(job),
        "dimensions": {
            "tone": {
                "question": "How does the wording come across in this conversation?",
                "categories": [
                    "matter_of_fact",
                    "warm",
                    "enthusiastic",
                    "playful",
                    "tense",
                    "hostile",
                    "mixed",
                    "unclear",
                ],
            }
        },
        "default_dimensions": ["tone"],
        "reply_evidence": "link",
        "combine": False,
    }


def resolve(config, rows):
    values, sources = {}, {}

    def overlay(dest, patch, scope, prefix=""):
        for key, value in patch.items():
            field = prefix + key
            if isinstance(value, dict) and prefix != "dimensions.":
                overlay(dest.setdefault(key, {}), value, scope, field + ".")
            elif value is not None or scope == "default":
                dest[key] = value
                sources[field] = scope

    overlay(values, defaults(config), "default")
    scopes = ("global", "room", "participant", "participant_in_room")
    for row in rows:
        rank = int(row["room_id"] is not None) + 2 * int(row["participant_id"] is not None)
        overlay(values, row["settings"], scopes[rank])
    return values, sources


def locations():
    home = Path.home()
    if sys.platform == "win32":
        data = cfg = Path(os.environ.get("LOCALAPPDATA", home / "AppData/Local"))
    elif sys.platform == "darwin":
        data = cfg = home / "Library/Application Support"
    else:
        cfg = Path(os.environ.get("XDG_CONFIG_HOME", home / ".config"))
        data = Path(os.environ.get("XDG_DATA_HOME", home / ".local/share"))
    config = Path(os.environ.get("NUNCHI_CONFIG", cfg / "nunchi/config.json"))
    return config, data / "nunchi/history.sqlite3"


def load():
    file, store = locations()
    try:
        # Authorisation and the credential binding come only from the trusted host.
        endpoints = TypeAdapter(dict[Id, Endpoint]).validate_json(
            os.environ.get("NUNCHI_ENDPOINTS", "{}"), strict=True
        )
        limit = int(os.environ.get("NUNCHI_CONCURRENCY", "1"))
        if limit < 1:
            raise ValueError
        config = Configure.model_validate_json(file.read_bytes()) if file.is_file() else Configure()
        params = config.model_dump()
        params["store_path"] = config.store_path or str(store)
        local = {}
        if Path(".env").is_file():
            for line in Path(".env").read_text(encoding="utf-8").splitlines():
                name, _, value = line.partition("=")
                local[name.strip()] = value.strip().strip("\"'")
        for layer in (local, os.environ):
            if "NUNCHI_STORE_PATH" in layer:
                params["store_path"] = layer["NUNCHI_STORE_PATH"]
            if "NUNCHI_ENDPOINT" in layer or "NUNCHI_MODEL" in layer:
                params.update(
                    endpoint=layer.get("NUNCHI_ENDPOINT"), model=layer.get("NUNCHI_MODEL")
                )
        cfg = Configure.model_validate(params)
        if (cfg.endpoint is None) != (cfg.model is None):
            raise ValueError
        return cfg, file, {k: v.model_dump() for k, v in endpoints.items()}, limit
    except (OSError, ValidationError, ValueError, httpx.InvalidURL) as exc:
        raise Fault("invalid_input", "Invalid local Nunchi configuration") from exc


def save_config(file, values):
    temp = None
    try:
        file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w", dir=file.parent, delete=False, encoding="utf-8"
        ) as f:
            temp = Path(f.name)
            json.dump(values, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, file)
    except OSError as exc:
        raise Fault("storage_unavailable", "Cannot save configuration") from exc
    finally:
        if temp:
            temp.unlink(missing_ok=True)
