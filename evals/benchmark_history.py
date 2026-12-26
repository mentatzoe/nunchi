"""Measure warm 20-event reads before and during imports from another process.

Run from the project root with PYTHONPATH=src python evals/benchmark_history.py.
Setup batches inserts through the real validator and SQL writer to save time.
Use --seed-per-event for normal commit boundaries during setup too. Timed work
always uses normal operations with validation and one transaction per import.
The benchmark uses a disposable local database and prints JSON to stdout.
"""

import argparse
import asyncio
import json
import math
import multiprocessing
import platform
import statistics
import tempfile
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import apsw

from nunchi import room_events
from nunchi.room import ROOM_METHODS, Store

ROOM = "Benchmark"
START = datetime(2026, 1, 1, tzinfo=UTC)
WINDOW = 20
BATCH = 1000


def _event(index):
    return {
        "event_id": f"e{index}",
        "timestamp": (START + timedelta(seconds=index)).isoformat(),
        "author_id": "Alice" if index % 2 else "Codex",
        "content": f"Recorded message {index}",
        "type": "message",
    }


async def _call(store, method, params):
    validated = ROOM_METHODS[method].model_validate(params)
    return await store.call(method, validated.model_dump(exclude_unset=True))


def _seed_batch(db, first, end):
    for index in range(first, end):
        status = room_events.record(db, ROOM, _event(index))
        if status["status"] != "recorded":
            raise RuntimeError("Failed to prepare history")


async def _import(store, first, end):
    events = [_event(index) for index in range(first, end)]
    result = await _call(store, "record_events", {"room_id": ROOM, "events": events})
    if len(result["statuses"]) != len(events) or any(
        item["status"] != "recorded" for item in result["statuses"]
    ):
        raise RuntimeError("Unexpected recording status")


async def _prepare(path, count, per_event):
    store = Store(path)
    try:
        await _call(store, "set_room", {"room_id": ROOM})
        for first in range(0, count, BATCH):
            end = min(first + BATCH, count)
            if per_event:
                await _import(store, first, end)
            else:
                # Only seed data shares a transaction. The timed writer never takes this path.
                await store._pool.run(_seed_batch, first, end, write=True)
    finally:
        await store.close()


async def _append(path, count, pipe):
    store = Store(path)
    try:
        await _import(store, count, count + 1)
        pipe.send("ready")
        index = count + 1
        start = time.perf_counter()
        while not pipe.poll():
            await _import(store, index, index + 10)
            index += 10
        elapsed = time.perf_counter() - start
        pipe.send({"events": index - count - 1, "seconds": elapsed})
    finally:
        await store.close()


def _writer(path, count, pipe):
    try:
        asyncio.run(_append(path, count, pipe))
    finally:
        pipe.close()


async def _read(store, count, samples):
    params = {"room_id": ROOM, "event_id": f"e{count - 1}", "window": WINDOW}
    expected = [f"e{i}" for i in range(count - WINDOW, count)]
    timings = []
    for _ in range(samples):
        start = time.perf_counter_ns()
        result = await _call(store, "fetch_excerpt", params)
        timings.append((time.perf_counter_ns() - start) / 1e6)
        if [event["event_id"] for event in result["events"]] != expected:
            raise RuntimeError("Unexpected excerpt order or contents")
    timings.sort()
    return {
        "median_ms": statistics.median(timings),
        "p95_ms": timings[math.ceil(0.95 * samples) - 1],
    }


async def _measure(path, count, samples):
    reader = Store(path)
    try:
        await _read(reader, count, 10)
        baseline = await _read(reader, count, samples)
        ctx = multiprocessing.get_context("spawn")
        control, child = ctx.Pipe()
        process = ctx.Process(target=_writer, args=(path, count, child))
        process.start()
        child.close()
        try:
            if not control.poll(30) or control.recv() != "ready":
                raise RuntimeError("Importer failed to start")
            busy = await _read(reader, count, samples)
            control.send("stop")
            if not control.poll(30):
                raise RuntimeError("Importer did not finish")
            imports = control.recv()
        finally:
            control.close()
            process.join(timeout=30)
            if process.is_alive():
                process.terminate()
                process.join()
        if process.exitcode or not imports["events"]:
            raise RuntimeError("No concurrent writes completed. Increase --samples.")
        imports["events_per_second"] = imports["events"] / imports["seconds"]
        latest = await _call(
            reader,
            "search_events",
            {"room_id": ROOM, "after": f"e{count - 1}", "limit": imports["events"] + 1},
        )
        if len(latest["events"]) != imports["events"] + 1:
            raise RuntimeError("Importer acknowledgements did not match stored data")
        return {"idle": baseline, "concurrent": busy, "concurrent_import": imports}
    finally:
        await reader.close()


async def run(args):
    with tempfile.TemporaryDirectory(prefix="nunchi-bench-", dir=args.temp_dir) as root:
        path = Path(root) / "history.sqlite3"
        start = time.perf_counter()
        await _prepare(path, args.events, args.seed_per_event)
        elapsed = time.perf_counter() - start
        return {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "python": platform.python_version(),
            "apsw": apsw.apswversion(),
            "sqlite": apsw.sqlitelibversion(),
            "initial_events": args.events,
            "initial_bytes": path.stat().st_size,
            "seed_events_per_transaction": 1 if args.seed_per_event else BATCH,
            "seed_seconds": elapsed,
            "operation": "fetch_excerpt",
            "window": WINDOW,
            "anchor": f"e{args.events - 1}",
            "samples_per_case": args.samples,
            **await _measure(path, args.events, args.samples),
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--temp-dir", type=Path)
    parser.add_argument("--events", type=int, default=1_000_000)
    parser.add_argument("--samples", type=int, default=5_000)
    parser.add_argument("--seed-per-event", action="store_true")
    args = parser.parse_args()
    if args.events < WINDOW or args.samples < 1:
        parser.error("Supply at least 20 events and a positive sample count")
    print(json.dumps(asyncio.run(run(args)), indent=2))
