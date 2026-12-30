"""Individual violations of the published configure and settings schemas."""

from harness import REJECTED


URL = "https://gateway.example/team/v1"
PAIR = {"endpoint": "work", "model": "model-1"}
WORK = {
    "url": URL,
    "protocol": "anthropic_messages",
    "workspace_id": "workspace_2",
    "schema_models": ["model-1"],
    "key_env": "WORK_KEY",
}
UNSAFE = [
    f"https://user:{REJECTED}@gateway.example/v1",
    f"https://gateway.example/v1?key={REJECTED}",
    f"https://gateway.example/v1#{REJECTED}",
    f"ftp://gateway.example/{REJECTED}",
    f"//gateway.example/{REJECTED}",
]


def bad_definitions():
    # Paths are relative to the named entry. A missing URL points at the object.
    yield {}, ""
    yield {"url": "bare-name"}, "/url"
    for url in UNSAFE:
        yield {"url": url}, "/url"
    for field, value in (
        ("protocol", REJECTED),
        ("protocol", None),
        ("key_env", "2BAD"),
        ("key_env", "TOKEN-NAME"),
        ("key_env", ""),
        ("schema_models", "model"),
        ("schema_models", None),
        ("api_key", REJECTED),
    ):
        yield {"url": URL, field: value}, "/" + field
    yield {"url": URL, "schema_models": [""]}, "/schema_models/0"
    # The contracts do not choose a side of a conflict. Limit alternatives
    # to the supplied fields involved, including containers of missing fields.
    yield (
        {"url": URL, "schema_models": ["m", "m"]},
        ("/schema_models", "/schema_models/0", "/schema_models/1"),
    )
    yield WORK | {"workspace_id": "wrong space"}, "/workspace_id"
    yield {"url": URL, "workspace_id": "team"}, ("", "/workspace_id")
    yield {"url": URL, "protocol": "responses", "workspace_id": "team"}, ("/protocol", "/workspace_id")
    for models in ([], ["m"]):
        yield (
            {"url": URL, "protocol": "openrouter_decisions", "schema_models": models},
            ("/protocol", "/schema_models"),
        )


def invalid_changes():
    """Return the supplied change, error pointer and any specified reason."""
    for path in ("", "before\0after", None, 10):
        yield {"store_path": path}, "/params/store_path", None
    for save in ("true", 1, None):
        yield {"store_path": "change.sqlite", "save": save}, "/params/save", None
    yield {"unexpected": REJECTED}, "/params/unexpected", None
    for provider in ({"model": "m"}, {"endpoint": "work"}):
        yield {"provider": provider}, "/params/provider", "incomplete_provider"
    for field, value in (
        ("model", ""),
        ("endpoint", ""),
        ("model", 1),
        ("protocol", "responses"),
        ("key", REJECTED),
    ):
        yield {"provider": PAIR | {field: value}}, "/params/provider/" + field, None
    for url in UNSAFE:
        yield {"provider": PAIR | {"endpoint": url}}, "/params/provider/endpoint", "invalid_endpoint"
    for connections in ({}, [], None):
        yield {"connections": connections}, "/params/connections", None
    for name in ("", "https://gateway.example", "//host"):
        pointer = name.replace("/", "~1")
        yield {"connections": {name: WORK}}, "/params/connections/" + pointer, None
    for definition, suffix in bad_definitions():
        suffixes = (suffix,) if isinstance(suffix, str) else suffix
        pointers = tuple("/params/connections/work" + end for end in suffixes)
        yield {"connections": {"other": {"url": URL}, "work": definition}}, pointers, None


def rejected_calls():
    # Include an independently valid change so partial application is visible.
    for changes, path, reason in invalid_changes():
        base = {"save": True, "store_path": "rejected.sqlite"}
        if "store_path" in changes:
            base["connections"] = {"additional": {"url": URL}}
        yield base | changes, path, reason
