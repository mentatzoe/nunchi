"""Use the installed command as a host would. All HTTP traffic stays on loopback."""

import json
import os
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from evals.run import rpc
from examples.trivia import example

ROOM = {"room_id": "Trivia"}
REF = {"kind": "event", **ROOM, "event_id": "question"}
WHEN = "2026-12-01T12:00:00Z"
EVENT = dict(event_id="question", type="message", content="Codex, are you hosting?", timestamp=WHEN)


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for key in list(os.environ):
        if key.startswith("NUNCHI_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("NUNCHI_STORE_PATH", str(tmp_path / "startup.db"))
    monkeypatch.setenv("NUNCHI_CONFIG", str(tmp_path / "config.json"))


def reply(job):
    value = {"evidence": "Alice asks Codex directly.", "evidence_ids": ["question"]}
    match job["kind"]:
        case "recognition":
            value.update(category="conversational", score=0.95, confidence=1, gaps=[])
        case "addressees":
            value.update(audience="participants", participant_ids=["Codex"], alternatives=[])
        case "summary":
            value.update(text="Alice asks if you will host.")
        case "classification":
            value.update(category="warm", score=0.8, confidence=0.6)
    return value


@pytest.fixture
def provider(monkeypatch):
    requests = []

    class Provider(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            user = json.loads(data["messages"][1]["content"])
            requests.append((self.path, self.headers["Authorization"], user))
            answers = {key: reply(job) for key, job in user["jobs"].items()}
            body = json.dumps({"choices": [{"message": {"content": json.dumps(answers)}}]})
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body.encode())

    with ThreadingHTTPServer(("127.0.0.1", 0), Provider) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        config = {
            "base_url": f"http://127.0.0.1:{server.server_port}/v1",
            "api_key": "test-credential",
            "structured": True,
        }
        monkeypatch.setenv("NUNCHI_ENDPOINTS", json.dumps({"local": config}))
        monkeypatch.setenv("NUNCHI_ENDPOINT", "local")
        monkeypatch.setenv("NUNCHI_MODEL", "fixed")
        try:
            yield requests
        finally:
            server.shutdown()
            thread.join()


def cli(method, **params):
    result = subprocess.run(
        ["nunchi", method], input=json.dumps(params).encode(), capture_output=True, timeout=15
    )
    assert result.returncode == 0, (method, result.stdout, result.stderr)
    assert not result.stderr
    return json.loads(result.stdout)


def test_installed_trivia_across_restart(provider):
    offline = example()
    assert not provider
    assert offline["summary"]["error"]["code"] == "provider_failed"
    assert offline["recognition"]["question"]["category"] == "conversational"
    reading = example(live=True)
    assert len(provider) == 5
    assert all(
        path == "/v1/chat/completions" and key == "Bearer test-credential"
        for path, key, _ in provider
    )
    evidence = [r["evidence"] for _, _, r in provider]
    assert list(evidence[0]) == ["event"]
    assert evidence[0]["event"]["event_id"] == "question"
    assert all(e["excerpt"] == reading["excerpt"] for e in evidence[1:])
    assert [e["event_id"] for e in reading["excerpt"]] == ["offer", "reply", "question"]
    assert reading["summary"]["text"] == "Alice asks if you will host."
    assert reading["addressees"]["question"]["participant_ids"] == ["Codex"]
    assert reading["newer"] == {"count": 0, "latest": REF}
    assert "test-credential" not in json.dumps(reading)


def test_commands_and_registered_tools_have_same_effects(tmp_path, provider, monkeypatch):
    operations = [
        ("configure", {}),
        ("tool_definitions", {"operations": ["request_reading"]}),
        ("set_room", ROOM),
        ("set_participant", dict(participant_id="Codex", memberships={"Trivia": {}})),
        ("list_rooms", {}),
        ("list_participants", ROOM),
        ("record_events", dict(**ROOM, events=[EVENT, {}, EVENT])),
        (
            "record_edit",
            dict(
                original=REF,
                event_id="revision",
                timestamp="2026-12-01T12:01:00Z",
                content="Hosting?",
            ),
        ),
        ("record_deletion", dict(original=REF, event_id="gone", timestamp="2026-12-01T12:02:00Z")),
        ("fetch", {"reference": REF}),
        ("fetch_related_events", {"reference": REF}),
        ("set_excerpt_window", dict(**ROOM, window=2)),
        ("fetch_excerpt", {"reference": REF}),
        ("search_events", ROOM),
        ("set_judge_settings", dict(**ROOM, settings={"combine": True})),
        ("fetch_settings", ROOM),
        ("recognise", {"reference": REF}),
        ("classify", {"targets": [REF]}),
        ("request_reading", dict(targets=[REF], participant="Codex")),
        ("delete_participant", {"participant_id": "Codex"}),
        ("delete_room", dict(**ROOM, delete_history=True)),
    ]
    with rpc(tmp_path) as call:
        names = [name for name, _ in operations]
        tools = call("tool_definitions", operations=names)["tools"]
        assert len(set(names)) == len(tools) == 21
        results = {}
        for tool, (name, params) in zip(tools, operations, strict=True):
            assert tool["name"] == name and tool["description"]
            assert set(params) <= set(tool["input_schema"]["properties"])
            results[name] = call(tool["name"], **params)
            if name == "fetch":
                room_ref = results[name]["references"][0]
                assert cli("fetch", reference=room_ref)["record"]["room_id"] == "Trivia"
            if name == "fetch_settings":
                assert not provider

    assert [s["status"] for s in results["record_events"]["statuses"]] == [
        "recorded",
        "failed",
        "already_present",
    ]
    assert results["request_reading"]["newer"]["count"] == 2
    assert results["request_reading"]["summary"]["status"] == "completed"
    assert len(provider) == 4
    monkeypatch.setenv("NUNCHI_STORE_PATH", str(tmp_path / "separate.db"))
    for name, params in operations:
        result = cli(name, **params)
        if name == "configure":
            assert Path(result.pop("store_path")).name == "separate.db"
            results[name].pop("store_path")
        assert result == results[name], name
    assert len(provider) == 8
    assert all(b"test-credential" not in p.read_bytes() for p in tmp_path.glob("*.db"))


def test_stdin_eof_errors_and_notifications():
    request = {"jsonrpc": "2.0", "method": "list_rooms", "id": 3}
    ignored = {"jsonrpc": "2.0", "method": "set_room", "params": ROOM}
    batch = [ignored, {**request, "id": 4}, {**request, "id": 4}]
    lines = ["{", json.dumps([ignored]), json.dumps(batch), json.dumps(request)]
    proc = subprocess.run(
        ["nunchi", "rpc"],
        input="\n".join(lines).encode(),
        capture_output=True,
        timeout=10,
        check=True,
    )
    assert not proc.stderr
    replies = list(map(json.loads, proc.stdout.splitlines()))
    assert len(replies) == 3
    (group,) = (r for r in replies if isinstance(r, list))
    assert len(group) == 2 and group[0]["result"] == {"rooms": []}
    assert group[1]["id"] is None and group[1]["error"]["code"] == -32600
    singles = {r["id"]: r for r in replies if isinstance(r, dict)}
    assert singles[None]["error"]["code"] == -32700
    assert singles[3]["result"] == {"rooms": []}
    rejected = subprocess.run(["nunchi", "fetch"], input=b"{}", capture_output=True, timeout=10)
    assert rejected.returncode == 1 and json.loads(rejected.stdout)["error"]["code"] == -32602


@pytest.mark.skipif(os.name == "nt", reason="Anonymous pipe closure differs on Windows")
def test_broken_output_with_open_stdin():
    with subprocess.Popen(
        ["nunchi", "rpc"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE
    ) as child:
        child.stdout.close()
        child.stdin.write(b'{"jsonrpc":"2.0","id":1,"method":"list_rooms"}\n')
        child.stdin.flush()
        try:
            assert child.wait(timeout=10) == 1
            assert not child.stderr.read()
        finally:
            if child.poll() is None:
                child.kill()
