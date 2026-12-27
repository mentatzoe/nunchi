"""Print the JSON-RPC requests for one evaluation in a fresh store. No execution."""

import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def rows(name):
    for line in (HERE / name).read_text(encoding="utf-8").splitlines():
        yield json.loads(line)


def setup(data, events):
    yield "set_room", data["room"]
    for participant in data["participants"]:
        yield "set_participant", participant
    yield "record_events", {"room_id": data["room"]["room_id"], "events": events}


def recognition(case):
    event, = case["events"]
    yield from setup(case, [event])
    ref = dict(kind="event", room_id=case["room"]["room_id"], event_id=event["event_id"])
    args = {"event": ref}
    if "settings_for" in case:
        args["settings_for"] = case["settings_for"]
    yield "recognise", args


def social(case, use_ids):
    scene, = (s for s in rows("scenes/inputs.jsonl") if s["scene_id"] == case["scene_id"])
    events = scene["events"]
    end = [e["event_id"] for e in events].index(case["through"]) + 1
    yield from setup(scene, events[:end])
    if "settings" in case:
        yield "set_judge_settings", case["settings"]

    params = case["params"].copy()
    if use_ids:
        name = params["participant"]["name"]
        participant, = (p for p in scene["participants"] if name in p["names"])
        params["participant"] = participant["participant_id"]
        params.pop("room")
        params["targets"] = [
            dict(kind="event", room_id=scene["room"]["room_id"], event_id=t["event_id"])
            for t in params["targets"]
        ]
    yield "request_reading", params
    yield "classify", params


if __name__ == "__main__":
    events = {r["case_id"]: r for r in rows("recognition/events.jsonl")}
    scenes = {r["case_id"]: r for r in rows("scenes/cases.jsonl")}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=[*events, *scenes])
    parser.add_argument("--ids", action="store_true", help="Use stored references for a scene")
    args = parser.parse_args()
    if args.case in events:
        calls = recognition(events[args.case])
    else:
        calls = social(scenes[args.case], args.ids)
    for number, (method, params) in enumerate(calls, 1):
        request = dict(jsonrpc="2.0", id=number, method=method, params=params)
        print(json.dumps(request, separators=(",", ":")))
