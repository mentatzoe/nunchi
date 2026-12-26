"""Replay development fixtures over the installed nunchi rpc command."""

import argparse
import json
import os
import subprocess
from contextlib import contextmanager
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory

from .scenes.load import read_cases


@contextmanager
def rpc(directory):
    env = dict(os.environ, NUNCHI_STORE_PATH=str(directory / "startup.db"))
    with subprocess.Popen(
        ["nunchi", "rpc"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        env=env,
        encoding="utf-8",
    ) as process:
        ids = count(1)

        def call(method, **params):
            key = next(ids)
            request = {"jsonrpc": "2.0", "id": key, "method": method, "params": params}
            process.stdin.write(json.dumps(request) + "\n")
            process.stdin.flush()
            line = process.stdout.readline()
            if not line:
                raise RuntimeError(f"{method} ended without a reply")
            reply = json.loads(line)
            if reply.get("jsonrpc") != "2.0" or reply.get("id") != key:
                raise RuntimeError(f"Unexpected RPC reply to {method}")
            if "error" in reply:
                raise RuntimeError(f"{method} failed with RPC code {reply['error']['code']}")
            return reply["result"]

        yield call


def coverage(events, case):
    ids = [event["event_id"] for event in events]
    relevant = case["relevant_event_ids"]
    missing = [key for key in relevant if key not in ids]
    return {
        "event_ids": ids,
        "covered": len(relevant) - len(missing),
        "relevant": len(relevant),
        "missing_relevant": missing,
    }


def dimension(item):
    case = item["case"]
    if case["case_id"] == "07-address":
        names = [p["participant_id"] for p in item["input"]["participants"]]
        return "answered_by", {
            "question": "Who answers the question about Friday’s start time?",
            "categories": names + ["unclear"],
        }
    if case["case_id"] in {"24-teasing", "24-brevity", "25-offer"}:
        return case["case_id"].split("-")[1], {
            "question": case["question"],
            "categories": ["yes", "no", "unclear"],
        }
    return None, None


def labelled_checks(expected, reading):
    def compare(part, key, wanted):
        if part.get("status") != "completed" or part.get(key) in (None, "unclear"):
            return "missing"
        return "correct" if part[key] == wanted else "incorrect"

    results = reading["classifications"]["targets"]
    if "explicit_offer_to_host" in expected:
        wanted = "yes" if expected["explicit_offer_to_host"] else "no"
        return {"offer": compare(results.get("offer", {}), "category", wanted)}
    return {
        "addressees": compare(
            reading["addressees"].get("e11", {}), "participant_ids", expected["addressees"]["e11"]
        ),
        "answered_by": compare(
            results.get("answered_by", {}), "category", expected["answered_by"]["e11"]
        ),
    }


def replay(call, item, store, windows=(), live=False):
    case, inputs = item["case"], item["input"]
    room_id = inputs["room"]["room_id"]
    call("configure", store_path=str(store))
    call("set_room", **inputs["room"])
    for profile in inputs["participants"]:
        call("set_participant", **profile, memberships={room_id: {"roles": []}})
    events = [{"mentions": [], "links": [], **event} for event in inputs["events"]]
    statuses = call("record_events", room_id=room_id, events=events)["statuses"]
    if len(statuses) != len(events) or any(row["status"] != "recorded" for row in statuses):
        raise RuntimeError(f"{case['case_id']} failed to record all events")

    name, spec = dimension(item)
    if live and name:
        call("set_judge_settings", room_id=room_id, settings={"dimensions": {name: spec}})
    for window in windows or [len(events)]:
        excerpt = call(
            "fetch_excerpt", room_id=room_id, event_id=case["targets"][-1], window=window
        )
        actual = excerpt["events"]
        fields = ("event_id", "author_id", "content", "type")
        if (
            excerpt.get("failures")
            or len(actual) != len(events[-window:])
            or any(
                got.get(key) != wanted[key]
                for got, wanted in zip(actual, events[-window:])
                for key in fields
            )
        ):
            raise RuntimeError(
                f"{case['case_id']} returned an unexpected excerpt at window {window}"
            )
        row = {
            "case_id": case["case_id"],
            "kind": case["kind"],
            "window": window,
            "targets": case["targets"],
            **coverage(actual, case),
        }
        if live:
            reading = call(
                "request_reading",
                participant=case["participant_id"],
                targets=[
                    {"kind": "event", "room_id": room_id, "event_id": key}
                    for key in case["targets"]
                ],
                window=window,
                dimensions=["tone", name] if name else ["tone"],
            )
            row["reading"] = {
                **coverage(reading["excerpt"], case),
                **{
                    key: reading[key]
                    for key in ("recognition", "addressees", "classifications", "summary")
                },
                "shortened": reading.get("shortened", False),
            }
            if item["expected"] is not None:
                row["checks"] = labelled_checks(item["expected"], reading)
        yield row


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--case", action="append", help="Development case ID. Repeat to select several."
    )
    parser.add_argument(
        "--window", action="append", type=int, help="Event count. Defaults to all available."
    )
    parser.add_argument(
        "--live", action="store_true", help="Send selected cases to the configured model."
    )
    args = parser.parse_args(argv)
    if args.window and min(args.window) < 1:
        parser.error("--window must be positive")
    items = {item["case"]["case_id"]: item for item in read_cases()}
    selected = dict.fromkeys(args.case or items)
    if selected.keys() - items.keys():
        parser.error("Unknown development case")
    if args.live:
        try:
            endpoint = json.loads(os.environ["NUNCHI_ENDPOINTS"])[os.environ["NUNCHI_ENDPOINT"]]
            if not endpoint["base_url"] or not os.environ["NUNCHI_MODEL"].strip():
                raise ValueError
        except KeyError, TypeError, ValueError:
            parser.error("--live requires NUNCHI_ENDPOINTS, NUNCHI_ENDPOINT and NUNCHI_MODEL")
    try:
        with TemporaryDirectory() as tmp, rpc(Path(tmp)) as call:
            for key in selected:
                for row in replay(
                    call, items[key], Path(tmp) / f"{key}.db", args.window, args.live
                ):
                    print(json.dumps(row, ensure_ascii=False), flush=True)
    except (OSError, RuntimeError, json.JSONDecodeError) as exc:
        parser.exit(1, f"Evaluation stopped. {exc}\n")


if __name__ == "__main__":
    main()
