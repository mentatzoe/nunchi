"""Print the JSON-RPC requests for one evaluation in a fresh store. No execution."""

import argparse
import json
from datetime import datetime, timedelta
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


def activity(room, start, number):
    """A synthetic burst between e7 and e8, with independent linked events."""
    message_id = f"extra-{number}-0"
    for offset, (kind, author, text, link) in enumerate([
        ("message", "Charlie", f"Table {number + 1} is free.", None),
        ("reaction", "Alice", "👍", "reacts_to"),
        ("edit", "Charlie", f"Table {number + 1} is free until six.", "edits"),
        ("join", None, "Sam joined the room.", None),
        ("notice", None, "Room settings updated.", None),
        ("departure", None, "Sam left the room.", None),
    ]):
        stamp = start + timedelta(seconds=6 * number + offset + 1)
        event = dict(event_id=f"extra-{number}-{offset}", type=kind, content=text,
                     timestamp=stamp.isoformat().replace("+00:00", "Z"))
        if author:
            event["author_id"] = author
        if link:
            event["links"] = [dict(relation=link, target=dict(
                kind="event", room_id=room, event_id=message_id))]
        yield event


def control(case):
    """Export controls independently of the approved transcripts and answer keys."""
    if case["kind"] == "window":
        scene, = (s for s in rows("scenes/inputs.jsonl") if s["scene_id"] == case["scene_id"])
        room = scene["room"]["room_id"]
        events = scene["events"]
        start = datetime.fromisoformat(events[-2]["timestamp"].replace("Z", "+00:00"))
        extra = [e for block in range(case["blocks"]) for e in activity(room, start, block)]
        yield from setup(scene, events[:-1] + extra + events[-1:])
        target = dict(kind="event", room_id=room, event_id="e8")
        for window in (5, 8, 16, 32, 64, 80):
            yield "request_reading", dict(participant="Codex", targets=[target], window=window)
        return

    room = "meeting"
    paired = case["kind"] == "perspective"
    names = [["Pia"], ["Max"]] if paired else case["names"]
    roles = case.get("roles", ["member"] * len(names))
    profiles = [dict(participant_id="p0", names=["Lee"], kind="person")]
    for i, (aliases, role) in enumerate(zip(names, roles, strict=True), 1):
        profiles.append(dict(participant_id=f"p{i}", names=aliases, kind="person",
                             memberships=[dict(room_id=room, roles=[role])]))
    messages = [("p1", "Hi!"), ("p2", "Hello!")] if paired else []
    messages.append(("p0", case["text"]))
    events = [dict(event_id=f"e{i}", type="message", author_id=author, content=text,
                   timestamp=f"2026-10-01T12:00:0{i}Z")
              for i, (author, text) in enumerate(messages, 1)]
    yield from setup(dict(room=dict(room_id=room), participants=profiles), events)
    target = dict(kind="event", room_id=room, event_id=events[-1]["event_id"])
    for participant in (["p1", "p2"] if paired else ["p0"]):
        params = dict(participant=participant, targets=[target], window={"rule": "all"})
        if paired:
            yield "request_reading", params
            yield "classify", params
        else:
            yield "request_reading", dict(params, parts=["addressees"])


if __name__ == "__main__":
    events = {r["case_id"]: r for r in rows("recognition/events.jsonl")}
    scenes = {r["case_id"]: r for r in rows("scenes/cases.jsonl")}
    controls = {r["case_id"]: r for r in rows("controls.jsonl")}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=[*events, *scenes, *controls])
    parser.add_argument("--ids", action="store_true", help="Use stored references for a scene")
    args = parser.parse_args()
    if args.case in controls:
        calls = control(controls[args.case])
    elif args.case in events:
        calls = recognition(events[args.case])
    else:
        calls = social(scenes[args.case], args.ids)
    for number, (method, params) in enumerate(calls, 1):
        request = dict(jsonrpc="2.0", id=f"req-{number}", method=method, params=params)
        print(json.dumps(request, separators=(",", ":")))
