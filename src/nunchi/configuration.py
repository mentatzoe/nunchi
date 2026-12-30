"""Where a process keeps its store and which model endpoints it may use."""

import asyncio
import codecs
import io
import json
import os
import re
import sys
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType
from typing import Any

from dotenv.parser import parse_stream
from pydantic import MISSING, TypeAdapter, ValidationError

from nunchi import userfile
from nunchi.contract import (
    CONNECTIONS,
    AbsolutePath,
    ConfigureParams,
    Connection,
    Provider,
    StorePath,
    first_problem,
)

VARIABLES = {
    "store_path": "NUNCHI_STORE",
    "endpoint": "NUNCHI_ENDPOINT",
    "model": "NUNCHI_MODEL",
}
CONNECTIONS_VARIABLE = "NUNCHI_CONNECTIONS"
_DOTENV_SETTING = re.compile(r"^[^\S\n]*(export\s+)?'?NUNCHI_", re.MULTILINE)
_STORE_PATH: TypeAdapter[str] = TypeAdapter(StorePath)
_ABSOLUTE_PATH: TypeAdapter[str] = TypeAdapter(AbsolutePath)


@dataclass(frozen=True)
class Configuration:
    """One immutable set of settings. Each accepted call keeps the one it started with."""

    store_path: str
    provider: Provider | None
    connections: Mapping[str, Connection]


class StartupError(Exception):
    """A configuration source prevents start-up. The text never quotes its contents."""


class InvalidPathError(ValueError):
    """A store path that this host or the JSON contract cannot represent."""


class Settings:
    """The active configuration and the only way to change it."""

    def __init__(self, configuration: Configuration, directory: Path, user_file: Path) -> None:
        self.current = configuration
        self._directory = directory
        self._user_file = user_file
        self._changing = asyncio.Lock()

    async def change(self, params: ConfigureParams) -> Configuration:
        """Apply every supplied change or none, saving first if asked.

        Raises InvalidPathError for an unusable store path and userfile.SaveError if the
        user file cannot be updated.
        """
        updates: dict[str, Any] = {}
        saved = params.model_dump(mode="json", exclude={"save"})
        if params.store_path is not MISSING:
            updates["store_path"] = absolute_path(params.store_path, self._directory)
            saved["store_path"] = updates["store_path"]
        if params.provider is not MISSING:
            updates["provider"] = params.provider
        async with self._changing:
            if params.connections is not MISSING:
                updates["connections"] = MappingProxyType(
                    {**self.current.connections, **params.connections}
                )
            changed = replace(self.current, **updates)
            if params.save:
                await userfile.save(self._user_file, saved)
            self.current = changed
            return changed


def absolute_path(value: str, base: Path) -> str:
    """Resolve a store path once, without opening it or following a link at its end."""
    try:
        value.encode()  # First, because resolving ".." can remove the part at fault.
        path = Path(base, value)
        if not path.is_absolute():
            path = Path(os.path.abspath(path))  # Relative to another Windows drive.
        if ".." in path.parts:
            # A link can change what ".." means, so ask the filesystem.
            path = Path(os.path.realpath(path.parent), path.name)
        text = str(path)
        text.encode()
    except UnicodeEncodeError:
        raise InvalidPathError("Supply a path that resolves to valid Unicode text.") from None
    try:
        return _ABSOLUTE_PATH.validate_python(text)
    except ValidationError:
        # Python calls any path that starts with two backslashes absolute.
        raise InvalidPathError("Supply both the server and the share of a network path.") from None


def user_file_path(environ: Mapping[str, str]) -> Path:
    if sys.platform == "darwin":
        root = _home() / "Library" / "Application Support"
    elif sys.platform == "win32":
        root = _directory(environ, "APPDATA", "AppData", "Roaming")
    else:
        root = _directory(environ, "XDG_CONFIG_HOME", ".config")
    return root / "nunchi" / "config.toml"


def default_store_path(environ: Mapping[str, str]) -> Path:
    if sys.platform == "darwin":
        root = _home() / "Library" / "Application Support"
    elif sys.platform == "win32":
        root = _directory(environ, "LOCALAPPDATA", "AppData", "Local")
    else:
        root = _directory(environ, "XDG_DATA_HOME", ".local", "share")
    return root / "nunchi" / "nunchi.sqlite"


def _directory(environ: Mapping[str, str], variable: str, *default: str) -> Path:
    # The XDG specification says to ignore a relative path in these variables.
    configured = Path(environ.get(variable, ""))
    return configured if configured.is_absolute() else _home().joinpath(*default)


def _home() -> Path:
    try:
        return Path.home()
    except RuntimeError:
        raise StartupError("The home directory cannot be determined.") from None


@dataclass(frozen=True)
class _Source:
    """One place that can supply a store path or default provider."""

    place: str
    directory: Path
    names: Mapping[str, str]
    values: Mapping[str, Any]

    def label(self, field: str) -> str:
        return f"{self.names.get(field, field)} in {self.place}"


def load(
    environ: Mapping[str, str], directory: Path, user_file: Path
) -> tuple[Configuration, list[str]]:
    """Combine the configuration sources and return any warnings with the result.

    Every connection definition must be valid, even one replaced by name. The store path
    and default provider are checked only in the source that precedence selects.
    """
    warnings: list[str] = []
    file = _read_user_file(user_file)
    unknown = file.keys() - {"store_path", "provider", "connections"}
    if unknown:
        warnings.append(f"{user_file}: ignoring {len(unknown)} unrecognised top-level setting(s).")
    connections = {
        **_connections(file.get("connections", {}), f"connections in {user_file}"),
        **_environment_connections(environ),
    }
    sources = [
        _Source("the process environment", directory, VARIABLES, _from_variables(environ)),
        _read_dotenv(directory / ".env", warnings),
        _Source(
            str(user_file),
            user_file.parent,
            {"endpoint": "provider.endpoint", "model": "provider.model"},
            {name: value for name, value in file.items() if (name, value) != ("provider", {})},
        ),
    ]
    configuration = Configuration(
        _select_store_path(sources, environ),
        _select_provider(sources, warnings),
        MappingProxyType(connections),
    )
    return configuration, warnings


def _read_user_file(path: Path) -> dict[str, Any]:
    try:
        return userfile.read(path) or {}
    except tomllib.TOMLDecodeError as error:
        raise StartupError(
            f"{path}: invalid TOML at line {error.lineno}, column {error.colno}."
        ) from None
    except ValueError:
        raise StartupError(f"{path}: the file is not valid UTF-8.") from None
    except RecursionError:
        raise StartupError(f"{path}: the TOML is nested too deeply.") from None
    except OSError as error:
        raise StartupError(f"{path}: the file cannot be read ({_cause(error)}).") from None


def _read_dotenv(path: Path, warnings: list[str]) -> _Source:
    values: dict[str, str] = {}
    for binding in parse_stream(io.StringIO(_dotenv_text(path, warnings), newline=None)):
        if binding.error:
            # The file usually belongs to the project, so other lines are none of our concern.
            # An unclosed quote can swallow one of ours, though.
            setting = _DOTENV_SETTING.search(binding.original.string)
            if setting:
                line = binding.original.line + setting.string.count("\n", 0, setting.start())
                raise StartupError(f"{path}: the NUNCHI setting at line {line} cannot be parsed.")
        elif binding.key is not None and binding.value is not None:
            values[binding.key] = binding.value
    if CONNECTIONS_VARIABLE in values:
        warnings.append(
            f"{path}: ignoring {CONNECTIONS_VARIABLE}. A .env file cannot authorise connections."
        )
    return _Source(str(path), path.parent, VARIABLES, _from_variables(values))


def _dotenv_text(path: Path, warnings: list[str]) -> str:
    if path.is_dir():
        return ""  # Some projects keep a virtual environment under this name.
    try:
        data = userfile.read_bytes(path) or b""
    except OSError as error:
        if not os.path.lexists(path):
            # A service can start in a directory that is private to somebody else.
            warnings.append(f"{path}: continuing without this file ({_cause(error)}).")
            return ""
        raise StartupError(f"{path}: the file cannot be read ({_cause(error)}).") from None
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        raise StartupError(f"{path}: the file is UTF-16. Save it as UTF-8.")
    return data.decode("utf-8-sig", "surrogateescape")


def _from_variables(variables: Mapping[str, str]) -> dict[str, Any]:
    values: dict[str, Any] = {}
    if VARIABLES["store_path"] in variables:
        values["store_path"] = variables[VARIABLES["store_path"]]
    provider = {
        name: variables[VARIABLES[name]]
        for name in ("endpoint", "model")
        if VARIABLES[name] in variables
    }
    if provider:
        values["provider"] = provider
    return values


def _environment_connections(environ: Mapping[str, str]) -> dict[str, Connection]:
    if CONNECTIONS_VARIABLE not in environ:
        return {}
    label = f"{CONNECTIONS_VARIABLE} in the process environment"
    try:
        value = json.loads(environ[CONNECTIONS_VARIABLE])
    except ValueError, RecursionError:
        raise StartupError(f"{label}: the value is not valid JSON.") from None
    return _connections(value, label)


def _connections(value: object, label: str) -> dict[str, Connection]:
    try:
        return CONNECTIONS.validate_python(value)
    except ValidationError as error:
        problem = first_problem(error)
    where = ""
    if isinstance(value, dict) and problem.location:
        # Say which entry and field without printing the name that the user chose.
        name, *fields = problem.location
        where = f" entry {list(value).index(name) + 1}"
        if fields and fields[0] in Connection.model_fields:
            where += f", {fields[0]}"
    raise StartupError(f"{label}:{where and f'{where}:'} {problem.message}")


def _select_store_path(sources: list[_Source], environ: Mapping[str, str]) -> str:
    source = next((source for source in sources if "store_path" in source.values), None)
    if source is None:
        label = "The default store path"
        value, directory = str(default_store_path(environ)), Path()
    else:
        label = source.label("store_path")
        value, directory = source.values["store_path"], source.directory
    try:
        return absolute_path(_STORE_PATH.validate_python(value, strict=True), directory)
    except ValidationError as error:
        message = first_problem(error).message
    except InvalidPathError as error:
        message = str(error)
    raise StartupError(f"{label}: {message}")


def _select_provider(sources: list[_Source], warnings: list[str]) -> Provider | None:
    source = next((source for source in sources if "provider" in source.values), None)
    if source is None:
        return None
    value = source.values["provider"]
    supplied = value.keys() if isinstance(value, dict) else set()
    try:
        # A stand-in for a missing half lets the supplied half fail on its own account.
        checked = Provider.model_validate(
            {"endpoint": "-", "model": "-", **value} if isinstance(value, dict) else value
        )
    except ValidationError as error:
        problem = first_problem(error)
        known = problem.location and problem.location[0] in Provider.model_fields
        field = str(problem.location[0]) if known else "provider"
        raise StartupError(f"{source.label(field)}: {problem.message}") from None
    missing = [name for name in ("endpoint", "model") if name not in supplied]
    if missing:
        names = " and ".join(source.names.get(name, name) for name in missing)
        warnings.append(
            f"The default provider in {source.place} is incomplete: {names} is missing. "
            "Continuing without a default provider."
        )
        return None
    return checked


def _cause(error: OSError) -> str:
    return error.strerror or type(error).__name__
