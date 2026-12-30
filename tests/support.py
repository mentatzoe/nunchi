"""Drive the installed ``nunchi`` command and hold every reply to the published contract."""

import json
import os
import shutil
import signal
import subprocess
import sys
import sysconfig
import tempfile
from dataclasses import dataclass
from pathlib import Path
from queue import SimpleQueue
from threading import Thread
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api" / "checks"))

from contracts import ContractCase, example, validator, variant  # noqa: E402

__all__ = ["TIMEOUT", "Case", "call", "encode", "example", "validator", "variant"]

TIMEOUT = 60
COMMAND = shutil.which("nunchi", path=sysconfig.get_path("scripts"))
if COMMAND is None:
    raise RuntimeError("Install the package into this environment first. See README.md.")


def call(request_id: Any, method: str = "configure", **params: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}


def encode(message: Any) -> bytes:
    return message if isinstance(message, bytes) else json.dumps(message).encode() + b"\n"


@dataclass
class Outcome:
    status: int
    stdout: bytes
    stderr: str

    @property
    def replies(self) -> list[Any]:
        return [json.loads(line) for line in self.stdout.splitlines()]


class Host:
    """A temporary home and working directory, isolated from the developer's own settings."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.home = root / "home"
        self.work = root / "work"
        self.home.mkdir()
        self.work.mkdir()
        self.env = {
            name: value for name, value in os.environ.items()
            if not name.startswith(("NUNCHI_", "XDG_")) and name != "FORCE_COLOR"
        }
        self.env.update(HOME=str(self.home), USERPROFILE=str(self.home), PYTHON_COLORS="0")
        if sys.platform == "darwin":
            config = data = self.home / "Library" / "Application Support"
        elif sys.platform == "win32":
            config = self.home / "AppData" / "Roaming"
            data = self.home / "AppData" / "Local"
            self.env.update(APPDATA=str(config), LOCALAPPDATA=str(data))
        else:
            config = self.home / ".config"
            data = self.home / ".local" / "share"
        self.config = config / "nunchi" / "config.toml"
        self.default_store = data / "nunchi" / "nunchi.sqlite"

    def write_config(self, text: str) -> None:
        self.config.parent.mkdir(parents=True, exist_ok=True)
        self.config.write_text(text, encoding="utf-8")

    def write_dotenv(self, text: str) -> None:
        (self.work / ".env").write_text(text, encoding="utf-8")

    def files(self) -> set[str]:
        """Every file below the root, to show what a run left behind."""
        return {
            path.relative_to(self.root).as_posix()
            for path in self.root.rglob("*") if path.is_file()
        }

    def run(self, *messages: Any, args: tuple[str, ...] = ("rpc",), cwd: Path | None = None,
            **env: str) -> Outcome:
        """Send every message, close the input and wait for the process to finish."""
        done = subprocess.run(
            [COMMAND, *args], input=b"".join(map(encode, messages)), capture_output=True,
            cwd=cwd or self.work, env=self.env | env, timeout=TIMEOUT, check=False,
        )
        return Outcome(done.returncode, done.stdout, done.stderr.decode())

    def popen(self, stdin: Any = subprocess.PIPE, stdout: Any = subprocess.PIPE,
              **env: str) -> subprocess.Popen[bytes]:
        return subprocess.Popen(
            [COMMAND, "rpc"], cwd=self.work, env=self.env | env,
            stdin=stdin, stdout=stdout, stderr=subprocess.PIPE,
        )

    def start(self, **env: str) -> Process:
        return Process(self.popen(**env))


class Process:
    """A running ``nunchi rpc``, for exchanges that depend on earlier replies."""

    def __init__(self, process: subprocess.Popen[bytes]) -> None:
        self._process = process
        self._lines: SimpleQueue[bytes] = SimpleQueue()
        self._reader = Thread(target=self._read, daemon=True)
        self._reader.start()

    def _read(self) -> None:
        for line in self._process.stdout:
            self._lines.put(line)

    def __enter__(self) -> Process:
        return self

    def __exit__(self, *_: object) -> None:
        if self._process.poll() is None:
            self._process.kill()
        self._process.wait(TIMEOUT)
        self._reader.join(TIMEOUT)
        for stream in (self._process.stdin, self._process.stdout, self._process.stderr):
            stream.close()

    def send(self, *messages: Any) -> None:
        for message in messages:
            self._process.stdin.write(encode(message))
        self._process.stdin.flush()

    def line(self, timeout: float = TIMEOUT) -> bytes:
        """The next line of output exactly as written."""
        return self._lines.get(timeout=timeout)

    def reply(self, timeout: float = TIMEOUT) -> Any:
        return json.loads(self.line(timeout))

    def ask(self, message: Any) -> Any:
        self.send(message)
        return self.reply()

    def finish(self) -> tuple[int, str]:
        """Close the input. Return the exit status and diagnostics."""
        self._process.stdin.close()
        return self.wait()

    def interrupt(self) -> None:
        self._process.send_signal(signal.SIGINT)

    def wait(self) -> tuple[int, str]:
        status = self._process.wait(TIMEOUT)
        return status, self._process.stderr.read().decode()


class Case(ContractCase):
    maxDiff = None

    def setUp(self) -> None:
        self.host = self.new_host()

    def new_host(self) -> Host:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        # The working directory of a process has its links resolved, for example on macOS.
        return Host(Path(directory.name).resolve())

    def result(self, reply: Any) -> Any:
        self.check("responses/configure", reply)
        self.assertIn("result", reply)
        return reply["result"]

    def rejected(self, reply: Any, reason: str, path: str) -> dict[str, Any]:
        """Check a -32602 reply to configure and return its error."""
        self.check("responses/configure", reply)
        error = reply["error"]
        self.assertEqual(error["code"], -32602)
        self.assertEqual(
            error["data"], {"reason": reason, "path": path, "settings_changed": False}
        )
        return error

    def refused_selection(self, reply: Any, reason: str, field: str) -> str:
        """Check a 1001 reply about the default provider and return its message."""
        self.check("responses/configure", reply)
        error = reply["error"]
        self.assertEqual(error["code"], 1001)
        self.assertEqual(error["data"], {
            "code": "invalid_input", "part": "configure", "reason": reason,
            "path": f"/params/{field}", "settings_changed": False})
        return error["message"]

    def started(self, **env: str) -> tuple[dict[str, Any], str]:
        """Start a process. Return its configuration at that point and its diagnostics."""
        # No operation in this version only reads the configuration, so define a connection too.
        probe = call(1, connections={"probe": {"url": "http://localhost/probe"}})
        outcome = self.host.run(probe, **env)
        self.assertEqual(outcome.status, 0, outcome.stderr)
        result = self.result(outcome.replies[0])
        del result["connections"]["probe"]
        return result, outcome.stderr
