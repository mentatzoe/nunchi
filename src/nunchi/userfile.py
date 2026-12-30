"""The user's ``config.toml``: reading it and saving changes to it."""

import asyncio
import os
import shutil
import sys
import tempfile
import time
import tomllib
from collections.abc import Callable, Iterator, MutableMapping
from contextlib import contextmanager, suppress
from pathlib import Path
from threading import Event
from typing import Any

import tomlkit

LOCK_TIMEOUT = 10.0
LOCK_INTERVAL = 0.02
SHARING_TIMEOUT = 1.0

if sys.platform == "win32":
    import msvcrt

    def _try_lock(handle: int) -> bool:
        os.lseek(handle, 0, os.SEEK_SET)
        try:
            msvcrt.locking(handle, msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
        return True

    def _unlock(handle: int) -> None:
        os.lseek(handle, 0, os.SEEK_SET)
        msvcrt.locking(handle, msvcrt.LK_UNLCK, 1)

else:
    import fcntl

    def _try_lock(handle: int) -> bool:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        return True

    def _unlock(handle: int) -> None:
        fcntl.flock(handle, fcntl.LOCK_UN)


type Check = Callable[[dict[str, Any], dict[str, Any]], None]
"""Raises to refuse a save, given the file's settings before and after it."""


class SaveError(Exception):
    """The file could not be updated and keeps its contents. The text gives a safe reason."""


def read(path: Path) -> dict[str, Any] | None:
    """Return the parsed file, or None if there is none.

    Raises OSError if a file exists but cannot be read and ValueError if it is not TOML.
    """
    data = read_bytes(path)
    return None if data is None else tomllib.loads(data.decode())


def read_bytes(path: Path) -> bytes | None:
    """Return the contents, or None if there is no such file."""
    try:
        return _while_shared(path.read_bytes)
    except FileNotFoundError, NotADirectoryError:
        if not os.path.lexists(path):
            return None
    # Either another process has just created it or it is a dangling link, which fails again.
    # The user expects a linked file to be read.
    return _while_shared(path.read_bytes)


async def save(path: Path, changes: dict[str, Any], check: Check) -> None:
    """Merge changes into the file atomically, or raise SaveError and leave it as it was.

    Each connection in ``changes`` replaces the whole entry of that name. Other entries,
    comments and formatting survive. ``check`` runs in another thread while no other process
    can save. A cancelled save stops only if it has yet to begin writing. Otherwise it
    finishes, so that the caller learns what is on disk.
    """
    abandoned = Event()
    saving = asyncio.create_task(asyncio.to_thread(_save, path, changes, check, abandoned))
    while not saving.done():
        try:
            await asyncio.wait({saving})
        except asyncio.CancelledError:
            abandoned.set()
    if not saving.result():
        raise asyncio.CancelledError


def _save(path: Path, changes: dict[str, Any], check: Check, abandoned: Event) -> bool:
    try:
        # Follow a link so that saving updates its target instead of replacing the link.
        target = Path(os.path.realpath(path))
        target.parent.mkdir(parents=True, exist_ok=True)
        with _exclusive(target.with_name(f"{target.name}.lock"), abandoned) as acquired:
            if acquired:
                _merge(target, changes, check)
            return acquired
    except OSError as error:
        raise SaveError(error.strerror or type(error).__name__) from error
    except (tomllib.TOMLDecodeError, UnicodeDecodeError, RecursionError) as error:
        raise SaveError("it no longer contains valid TOML") from error


@contextmanager
def _exclusive(path: Path, abandoned: Event) -> Iterator[bool]:
    """Take turns with other processes, so that no save discards another's changes."""
    deadline = time.monotonic() + LOCK_TIMEOUT
    with open(path, "ab") as stream:
        while not _try_lock(stream.fileno()):
            if abandoned.wait(LOCK_INTERVAL):
                yield False
                return
            if time.monotonic() > deadline:
                raise SaveError("another process is still saving it")
        try:
            yield not abandoned.is_set()
        finally:
            _unlock(stream.fileno())


def _merge(target: Path, changes: dict[str, Any], check: Check) -> None:
    data = read_bytes(target)
    if data is not None and not os.access(target, os.W_OK):
        # Replacing the file only needs a writable directory. Respect its own mode.
        raise SaveError("it is read-only")
    text = (data or b"").decode()
    before = tomllib.loads(text)
    entries = before.get("connections", {})
    if not isinstance(entries, dict):
        raise SaveError("connections is not a table")
    after = before | changes
    if "connections" in changes:
        after["connections"] = entries | changes["connections"]
    check(before, after)
    _replace(target, _edited(text, changes, after).encode())


def _edited(before: str, changes: dict[str, Any], expected: dict[str, Any]) -> str:
    """Write the changes into the text so that it parses to the expected settings."""
    # tomlkit mishandles some layouts, such as a new table below a parent written with dotted
    # keys, where an inline table works. Use only a result that holds the intended settings.
    for new_table in (tomlkit.table, tomlkit.inline_table):
        with suppress(Exception):
            document = tomlkit.parse(before)
            for name in changes:
                _set(document, name, expected[name], new_table)
            after = tomlkit.dumps(document)
            if tomllib.loads(after) == expected:
                return after
    raise SaveError("its layout prevents this change")


def _set(
    table: MutableMapping[str, Any],
    name: str,
    value: Any,
    new_table: Callable[[], MutableMapping[str, Any]],
) -> None:
    """Change only what differs. Replacing a whole table would drop the comments inside it."""
    current = table.get(name)
    if not isinstance(value, dict):
        if current != value:
            table[name] = value
        return
    entry = current if isinstance(current, MutableMapping) else new_table()
    # Last first: tomlkit loses track of dotted keys that follow a removed one.
    for stale in reversed([key for key in entry if key not in value]):
        del entry[stale]
    for key, item in value.items():
        _set(entry, key, item, new_table)
    if entry is not current:
        table[name] = entry


def _replace(target: Path, data: bytes) -> None:
    handle, temporary = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.")
    try:
        with open(handle, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if target.exists():
            shutil.copymode(target, temporary)
        _while_shared(lambda: os.replace(temporary, target))
    except BaseException:
        with suppress(OSError):
            os.unlink(temporary)
        raise
    if sys.platform != "win32":
        # The new contents are already in place, so a failure here is not a failed save.
        with suppress(OSError):
            directory = os.open(target.parent, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)


def _while_shared[T](action: Callable[[], T]) -> T:
    """Retry while another process has the file open, which Windows reports as no permission."""
    deadline = time.monotonic() + SHARING_TIMEOUT
    while True:
        try:
            return action()
        except PermissionError:
            if sys.platform != "win32" or time.monotonic() > deadline:
                raise
        time.sleep(LOCK_INTERVAL)
