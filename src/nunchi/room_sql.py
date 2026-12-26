"""A bounded SQLite pool. Transactions and connections stay on their owning threads."""

import asyncio
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from itertools import cycle
from pathlib import Path

import apsw

from .common import Fault

# Version 1 is the record layout. Version 2 adds indexes without rewriting history.
APPLICATION_ID = 0x4E554E43
MIGRATIONS = (
    """
    CREATE TABLE store (cursor_key BLOB NOT NULL);
    INSERT INTO store VALUES(randomblob(32));

    CREATE TABLE rooms (
        room_id TEXT PRIMARY KEY,
        generation TEXT NOT NULL,
        parent_id TEXT REFERENCES rooms ON DELETE SET NULL,
        fields TEXT NOT NULL
    ) STRICT;
    CREATE TABLE participants (
        participant_id TEXT PRIMARY KEY,
        fields TEXT NOT NULL
    ) STRICT;
    CREATE TABLE memberships (
        room_id TEXT REFERENCES rooms ON DELETE CASCADE,
        participant_id TEXT REFERENCES participants ON DELETE CASCADE,
        fields TEXT NOT NULL,
        PRIMARY KEY (room_id, participant_id)
    ) STRICT;
    CREATE TABLE settings (
        scope TEXT PRIMARY KEY,
        room_id TEXT REFERENCES rooms ON DELETE CASCADE,
        participant_id TEXT REFERENCES participants ON DELETE CASCADE,
        fields TEXT NOT NULL
    ) STRICT;
    CREATE TABLE windows (
        scope TEXT PRIMARY KEY,
        room_id TEXT REFERENCES rooms ON DELETE CASCADE,
        rule TEXT NOT NULL
    ) STRICT;

    CREATE TABLE events (
        seq INTEGER PRIMARY KEY AUTOINCREMENT,
        room_id TEXT NOT NULL REFERENCES rooms ON DELETE CASCADE,
        event_id TEXT NOT NULL,
        stamp TEXT NOT NULL,
        unordered INTEGER NOT NULL,
        ordinal INTEGER NOT NULL,
        author_id TEXT,
        type TEXT NOT NULL,
        content TEXT,
        payload TEXT NOT NULL,
        UNIQUE(room_id, event_id)
    ) STRICT;
    -- Only the source has to exist. An original can arrive after a deletion.
    CREATE TABLE links (
        room_id TEXT NOT NULL,
        event_id TEXT NOT NULL,
        position INTEGER NOT NULL,
        relation TEXT NOT NULL,
        target_room TEXT NOT NULL,
        target_event TEXT NOT NULL,
        PRIMARY KEY (room_id, event_id, position),
        FOREIGN KEY (room_id, event_id) REFERENCES events(room_id, event_id) ON DELETE CASCADE
    ) STRICT;
    """,
    """
    CREATE INDEX children ON rooms(parent_id);
    CREATE INDEX joined ON memberships(participant_id);
    CREATE INDEX room_settings ON settings(room_id);
    CREATE INDEX participant_settings ON settings(participant_id);
    CREATE INDEX chronology ON events(room_id, stamp, unordered, ordinal, event_id);
    CREATE INDEX imports ON events(room_id, seq);
    CREATE INDEX last_spoke ON events(room_id, author_id, stamp, unordered, ordinal, event_id)
        WHERE type = 'message';
    CREATE INDEX incoming ON links(target_room, target_event, relation);
    """,
)
VERSION = len(MIGRATIONS)


@contextmanager
def _transaction(db, write):
    db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
    try:
        yield
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise


def _version(db, *, upgrading=False):
    version = db.pragma("user_version")
    application = db.pragma("application_id")
    if (
        upgrading
        and version == 0
        and application == 0
        and db.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone() is None
    ):
        return 0
    if application == APPLICATION_ID and (
        version == VERSION or (upgrading and 0 < version < VERSION)
    ):
        return version
    raise Fault("storage_unavailable", "Incompatible store schema", version=version)


def _migrate(db):
    with _transaction(db, write=True):
        previous = _version(db, upgrading=True)
        if previous == VERSION:
            return
        for index in range(previous, VERSION):
            db.execute(MIGRATIONS[index])
            db.pragma("user_version", index + 1)
        db.pragma("application_id", APPLICATION_ID)
        if (
            db.pragma("integrity_check") != "ok"
            or db.execute("PRAGMA foreign_key_check").fetchone()
        ):
            raise Fault("storage_unavailable", "Store integrity check failed")


def _open(path, *, first):
    if tuple(map(int, apsw.sqlitelibversion().split("."))) < (3, 51, 3):
        raise Fault("storage_unavailable", "SQLite 3.51.3 or newer required")
    if not path or "\x00" in path:
        raise Fault("storage_unavailable", "Invalid store path")
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = apsw.Connection(path)
    try:
        db.set_busy_timeout(5000)
        db.pragma("foreign_keys", True)
        db.pragma("trusted_schema", False)
        with _transaction(db, write=False):
            version = _version(db, upgrading=first)
        if version < VERSION:
            _migrate(db)
        if path != ":memory:":
            # Concurrent first opens can contend while switching to WAL mode.
            deadline = time.monotonic() + 5
            while True:
                try:
                    if db.pragma("journal_mode", "wal") != "wal":
                        raise Fault("storage_unavailable", "WAL mode unavailable")
                    break
                except apsw.BusyError:
                    if time.monotonic() >= deadline:
                        raise
                    time.sleep(0.02)
        db.pragma("synchronous", "full")
        return db
    except BaseException:
        db.close()
        raise


class _Worker:
    def __init__(self):
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="nunchi-db")
        self.db = None

    def transact(self, pool, action, args, write):
        try:
            if self.db is None:
                with pool.open_lock:
                    self.db = _open(pool.path, first=not pool.opened)
                    pool.opened = True
            with _transaction(self.db, write):
                _version(self.db)
                return action(self.db, *args)
        except (apsw.Error, OSError, json.JSONDecodeError, UnicodeError) as exc:
            raise Fault("storage_unavailable", "Store operation failed") from exc

    def close(self):
        if self.db is not None:
            self.db.close()
            self.db = None


class Pool:
    """One writer and two readers per file, or one worker for a private :memory: store."""

    def __init__(self, path):
        self.path = str(path)
        self.open_lock = threading.Lock()
        self.opened = False
        self.workers = [_Worker() for _ in range(1 if self.path == ":memory:" else 3)]
        self.readers = cycle(self.workers[1:] or self.workers)

    async def run(self, action, *args, write=False):
        worker = self.workers[0] if write else next(self.readers)
        return await asyncio.get_running_loop().run_in_executor(
            worker.executor, worker.transact, self, action, args, write
        )

    async def close(self):
        loop = asyncio.get_running_loop()
        await asyncio.gather(*(loop.run_in_executor(w.executor, w.close) for w in self.workers))
        for worker in self.workers:
            worker.executor.shutdown()
