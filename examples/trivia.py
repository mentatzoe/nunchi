"""Record a conversation, restart Nunchi and request a social reading."""

import argparse
import json
import os
import subprocess
from contextlib import contextmanager
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory


@contextmanager
def session(env):
    with subprocess.Popen(
        ["nunchi", "rpc"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8", env=env
    ) as process:
        ids = count(1)

        def call(method, **params):
            key = next(ids)
            request = {"jsonrpc": "2.0", "id": key, "method": method, "params": params}
            process.stdin.write(json.dumps(request) + "\n")
            process.stdin.flush()
            reply = json.loads(process.stdout.readline())
            if reply["id"] != key or "error" in reply:
                raise RuntimeError(reply)
            return reply["result"]

        yield call


def example(live=False):
    with TemporaryDirectory() as tmp:
        env = dict(
            os.environ,
            NUNCHI_STORE_PATH=str(Path(tmp) / "history.db"),
            NUNCHI_CONFIG=str(Path(tmp) / "settings.json"),
        )
        if not live:
            env["NUNCHI_ENDPOINTS"] = "{}"
        with session(env) as call:
            call("set_room", room_id="Trivia", purpose="Plan a trivia night.")
            for who, kind in [("Alice", "person"), ("Codex", "agent")]:
                call("set_participant", participant_id=who, kind=kind, memberships={"Trivia": {}})
            exchange = [
                ("offer", "Alice", "I can host if nobody else wants to."),
                ("reply", "Codex", "Trivia night sounds great!"),
                ("question", "Alice", "Codex, are you hosting the first round then? What time?"),
            ]
            events = [
                {
                    "event_id": key,
                    "timestamp": f"2026-12-01T12:0{i}:00Z",
                    "type": "message",
                    "author_id": author,
                    "content": text,
                    "source": "body",
                }
                for i, (key, author, text) in enumerate(exchange)
            ]
            statuses = call("record_events", room_id="Trivia", events=events)["statuses"]
            if [item["status"] for item in statuses] != ["recorded"] * 3:
                raise RuntimeError(statuses)
            if not live:
                call("set_judge_settings", settings={"recognition": {"method": "rules"}})

        with session(env) as call:
            return call(
                "request_reading",
                participant="Codex",
                targets=[{"kind": "event", "room_id": "Trivia", "event_id": "question"}],
                window=3,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live", action="store_true", help="Send the example to the configured model"
    )
    args = parser.parse_args()
    if args.live and not all(
        os.getenv(k) for k in ("NUNCHI_ENDPOINTS", "NUNCHI_ENDPOINT", "NUNCHI_MODEL")
    ):
        parser.error("Supply NUNCHI_ENDPOINTS, NUNCHI_ENDPOINT and NUNCHI_MODEL for --live")
    print(json.dumps(example(args.live), indent=2, ensure_ascii=False))
