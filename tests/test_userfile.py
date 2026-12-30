"""Saving to the user file: what survives, what fails safely and what may run at once."""

import asyncio
import json
import os
import sys
import tomllib
import unittest
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from threading import Event
from unittest import mock

import tomlkit
from support import Case, call, variant

from nunchi import userfile
from nunchi.configuration import Configuration, Settings
from nunchi.operations import OPERATIONS
from nunchi.rpc import Session

LOCAL = {"url": "http://localhost:11434/v1"}
FULL = {"url": "https://gateway.example/v1", "protocol": "responses", "key_env": "KEY",
        "schema_models": ["a", "b"]}
PAIR = {"endpoint": "a", "model": "m"}
CHAT = {"a": LOCAL}


class Merging(Case):
    """Save through the installed command and compare the whole file."""

    def save(self, text, **params):
        self.host.config.parent.mkdir(parents=True, exist_ok=True)
        self.host.config.write_bytes(text.encode())
        reply, = self.host.run(call(1, save=True, **params)).replies
        self.result(reply)
        return self.host.config.read_bytes().decode()

    def test_every_other_byte_survives(self):
        original = '''\
# Kept by hand.
store_path = "/a.sqlite"   # the usual one
future = { nested = [1, 2,] }

[provider] # default
endpoint = "b"
model = "old"

[connections.b]
url = "https://b.example"  # keep me

[[plugins]]  # from a later version
name = "x"  # why x
note = """one
two"""

# trailing remark
'''
        store = json.dumps(str(self.host.work / "b.sqlite"))
        for text in (original, original.replace("\n", "\r\n")):
            self.assertEqual(self.save(text, store_path="b.sqlite"),
                             text.replace('"/a.sqlite"', store))
            self.assertEqual(self.save(text, connections={"b": LOCAL}),
                             text.replace("https://b.example", LOCAL["url"]))
            added = self.save(text, connections={"c": LOCAL})
            entry = ("[connections.c]", f'url = "{LOCAL["url"]}"')
            self.assertEqual([line for line in added.splitlines() if line not in entry],
                             text.splitlines())
            self.assertEqual(self.save(text, provider={"endpoint": "b", "model": "new"}),
                             text.replace('model = "old"', 'model = "new"'))

    def test_every_way_of_writing_connections(self):
        forms = {
            "absent": "",
            "headers": '[connections.a]\nurl = "https://a.example"\nkey_env = "OLD"\n'
                       '[connections.b]\nurl = "https://b.example"\n',
            "parent header": '[connections]\n[connections.a]\nurl = "https://a.example"\n'
                             '[connections.b]\nurl = "https://b.example"\n',
            "inline entries": '[connections]\na = { url = "https://a.example", key_env = "OLD" }\n'
                              'b = { url = "https://b.example" }\n',
            "inline table": 'connections = { a = { url = "https://a.example" }, '
                            'b = { url = "https://b.example" } }\n',
            "dotted keys": 'connections.a.url = "https://a.example"\n'
                           'connections.b.url = "https://b.example"\n',
            "split by another table": '[connections.a]\nurl = "https://a.example"\n[provider]\n'
                                      'endpoint = "a"\nmodel = "m"\n[connections.b]\n'
                                      'url = "https://b.example"\n',
            "quoted names": '["connections"."a"]\nurl = "https://a.example"\n'
                            "[connections.'b']\nurl = \"https://b.example\"\n",
            "dotted keys below a header": '[connections]\na.url = "https://a.example"\n'
                                          'b.url = "https://b.example"\n',
            "split entry": '[connections.a]\nurl = "https://a.example"\n[connections]\n'
                           'b.url = "https://b.example"\n',
        }
        for form, text in forms.items():
            with self.subTest(form):
                expected = tomllib.loads(text)
                expected.setdefault("connections", {}).update({"a": FULL, "new one": LOCAL})
                expected["provider"] = PAIR
                after = self.save(text, connections={"a": FULL, "new one": LOCAL}, provider=PAIR)
                self.assertEqual(tomllib.loads(after), expected)
                # Dropping fields takes another path through the file than adding them.
                expected["connections"]["a"] = LOCAL
                after = self.save(after, connections={"a": LOCAL})
                self.assertEqual(tomllib.loads(after), expected)

    def test_only_supplied_changes_are_saved(self):
        with self.host.start(NUNCHI_STORE="env.sqlite", NUNCHI_ENDPOINT="a", NUNCHI_MODEL="m",
                             NUNCHI_CONNECTIONS=json.dumps({"env": LOCAL, "a": FULL})) as nunchi:
            self.result(nunchi.ask(call(1, connections={"session": LOCAL})))
            result = self.result(nunchi.ask(call(2, connections={"saved": FULL}, save=True)))
            self.assertEqual(result["connections"].keys(), {"a", "env", "session", "saved"})
        self.assertEqual(tomllib.loads(self.host.config.read_text(encoding="utf-8")),
                         {"connections": {"saved": FULL}})

    def test_key_values_are_never_written_or_returned(self):
        outcome = self.host.run(call(1, connections={"a": FULL}, save=True), KEY="EXAMPLE_ONLY")
        self.result(outcome.replies[0])
        text = self.host.config.read_text(encoding="utf-8")
        self.assertNotIn("EXAMPLE_ONLY", outcome.stdout.decode() + outcome.stderr + text)

    @unittest.skipIf(sys.platform == "win32", "Windows needs privileges to create links")
    def test_a_linked_file_stays_a_link(self):
        real = self.host.root / "dotfiles" / "nunchi.toml"
        real.parent.mkdir()
        real.write_text("# mine\n")
        real.chmod(0o640)
        self.host.config.parent.mkdir(parents=True)
        self.host.config.symlink_to(real)
        self.result(self.host.run(call(1, provider=PAIR, connections=CHAT, save=True)).replies[0])
        self.assertTrue(self.host.config.is_symlink())
        self.assertTrue(real.read_text().startswith("# mine\n"))
        self.assertEqual(tomllib.loads(real.read_text())["provider"], PAIR)
        self.assertEqual(real.stat().st_mode & 0o777, 0o640)
        # A file of our own making is private.
        self.host.config.unlink()
        self.result(self.host.run(call(1, provider=PAIR, connections=CHAT, save=True)).replies[0])
        self.assertEqual(self.host.config.stat().st_mode & 0o777, 0o600)


class Failure(Case):
    """Block the save in ways that also stop a privileged user, on every platform."""


    def test_a_failed_save_changes_nothing(self):
        document = variant("save-failed")
        for edit in (None, b"[broken", b"connections = 1", b'store_path = "\xff"',
                     b"a = " + b"[" * 100_000):
            with self.subTest(edit=(edit or b"")[:30]):
                self.host = self.new_host()
                self.host.write_config('store_path = "a.sqlite"\n')
                before = str(self.host.config.parent / "a.sqlite")
                probe = call(1, connections={"probe": LOCAL})
                with self.host.start() as nunchi:
                    active = self.result(nunchi.ask(probe))
                    self.assertEqual(active["store_path"], before)
                    if edit is None:
                        self.host.config.with_name("config.toml.lock").mkdir()
                    else:
                        self.host.config.write_bytes(edit)
                    contents = self.host.config.read_bytes()
                    files = self.host.files()
                    self.assertEqual(nunchi.ask(document["request"]), document["response"])
                    self.assertEqual(self.result(nunchi.ask(probe)), active)
                    self.assertEqual(self.host.config.read_bytes(), contents)
                    self.assertLessEqual(self.host.files() - files, {
                        path + ".lock" for path in files})
                    # Changes that need no save still work.
                    self.result(nunchi.ask(call(2, store_path="b")))
                    status, diagnostics = nunchi.finish()
                    self.assertEqual(status, 0)
                    self.assertIn("could not be saved", diagnostics)
                    self.assertNotIn("Traceback", diagnostics)
                if edit is None:
                    self.assertEqual(self.started()[0]["store_path"], before)

    def test_the_directory_cannot_be_created(self):
        blocker = self.host.config.parent
        blocker.parent.mkdir(parents=True)
        blocker.write_text("in the way")
        outcome = self.host.run(call(1, store_path="a", save=True))
        self.assertEqual(outcome.replies[0]["error"], variant("save-failed")["response"]["error"])
        self.assertEqual(blocker.read_text(), "in the way")

    @unittest.skipIf(sys.platform == "win32" or os.geteuid() == 0, "Modes do not bind this user")
    def test_modes_are_respected(self):
        self.host.write_config("# mine\n")
        for path, mode in ((self.host.config, 0o400), (self.host.config.parent, 0o500)):
            with self.subTest(path=path.name):
                original = path.stat().st_mode
                path.chmod(mode)
                try:
                    reply, = self.host.run(call(1, store_path="a", save=True)).replies
                finally:
                    path.chmod(original)
                self.assertEqual(reply["error"]["code"], 1004)
                self.assertEqual(self.host.config.read_text(encoding="utf-8"), "# mine\n")


class Simultaneous(unittest.IsolatedAsyncioTestCase, Case):
    async def asyncSetUp(self):
        self.sent = []
        self.path = self.host.config
        self.settings = Settings(Configuration("/a", None, {}), self.host.work, self.path, {})
        self.session = Session(OPERATIONS, self.settings,
                               lambda line: self.sent.append(json.loads(line)))

    def send(self, message):
        self.session.receive(json.dumps(message).encode())

    def held(self):
        """Hold the lock as another process saving the same file would."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        return userfile._exclusive(Path(f"{self.path}.lock"), Event())

    async def test_changes_queue_behind_a_pending_save(self):
        with self.held():
            self.send(call(1, store_path="b", connections={"a": LOCAL}, save=True))
            self.send(call(2, provider=PAIR))
            self.send(call(3, connections={"a": FULL}, save=True))
            await asyncio.sleep(0.1)
            self.assertEqual(self.sent, [])
            self.assertEqual(self.settings.current.store_path, "/a")
        await self.session.drain()
        store = str(self.host.work / "b")
        self.assertEqual([self.result(reply) for reply in self.sent], [
            {"store_path": store, "provider": None, "connections": {"a": LOCAL}},
            {"store_path": store, "provider": PAIR, "connections": {"a": LOCAL}},
            {"store_path": store, "provider": PAIR, "connections": {"a": FULL}}])

    async def test_a_default_is_checked_against_the_file_that_the_save_finds(self):
        shared = {"url": FULL["url"]}
        self.send(call(0, connections={"a": shared}, save=True))
        await self.session.drain()
        url = {"endpoint": FULL["url"], "model": "m"}
        for number, (params, reason, field) in enumerate((
            # Another process adds a second match for a default that this one selects.
            ({"provider": url}, "ambiguous_connection", "provider/endpoint"),
            # Another process saves a default whose only match this one replaces.
            ({"connections": {"a": LOCAL}}, "unknown_connection", "connections"),
        )):
            with self.held():
                self.send(call(1, save=True, **params))
                await asyncio.sleep(0.1)
                theirs = ({"provider": url, "connections": {"a": shared}} if number
                          else {"connections": {"a": shared, "b": shared}})
                self.path.write_text(tomlkit.dumps(theirs), encoding="utf-8")
                self.assertEqual(len(self.sent), number + 1)
            before, active = self.path.read_bytes(), self.settings.current
            await self.session.drain()
            self.refused_selection(self.sent[-1], reason, field)
            self.assertEqual(self.path.read_bytes(), before)
            self.assertIs(self.settings.current, active)

    async def test_cancelling_a_waiting_save_changes_nothing(self):
        cancelled = {"code": 1008, "message": "Request cancelled.",
                     "data": {"code": "cancelled", "part": "configure"}}
        with self.held():
            self.send(call(1, store_path="b", save=True))
            self.send(call(2, provider=PAIR, connections=CHAT))
            await asyncio.sleep(0.1)
            for request_id in (1, 2):
                self.send({"jsonrpc": "2.0", "method": "$/cancelRequest",
                           "params": {"id": request_id}})
            await self.session.drain()
        self.assertCountEqual(self.sent, [
            {"jsonrpc": "2.0", "id": request_id, "error": cancelled} for request_id in (1, 2)])
        self.assertEqual(self.settings.current, Configuration("/a", None, {}))
        self.assertFalse(self.path.exists())
        self.send(call(3, store_path="c", save=True))
        await self.session.drain()
        self.result(self.sent[-1])

    async def test_a_save_that_has_begun_ignores_cancellation(self):
        merge, reached, finished = userfile._merge, asyncio.Event(), Future()
        loop = asyncio.get_running_loop()

        def slow(*arguments):
            loop.call_soon_threadsafe(reached.set)
            finished.result(timeout=10)
            merge(*arguments)

        userfile._merge = slow
        self.addCleanup(setattr, userfile, "_merge", merge)
        self.send(call(1, store_path="b", save=True))
        await reached.wait()
        for _ in range(2):
            self.send({"jsonrpc": "2.0", "method": "$/cancelRequest", "params": {"id": 1}})
            await asyncio.sleep(0.05)
        self.assertEqual(self.sent, [])
        finished.set_result(None)
        await self.session.drain()
        store = str(self.host.work / "b")
        self.assertEqual(self.result(self.sent[0])["store_path"], store)
        self.assertEqual(self.settings.current.store_path, store)
        self.assertEqual(userfile.read(self.path), {"store_path": store})

    async def test_a_write_that_fails_part_way_leaves_the_file_whole(self):
        self.host.write_config('store_path = "/a"\n')
        for step in ("fsync", "replace"):
            with (self.subTest(step), self.assertLogs("nunchi") as logs,
                  mock.patch.object(userfile.os, step, side_effect=OSError(28, "No space"))):
                self.send(call(1, store_path="b", save=True))
                await self.session.drain()
            self.assertIn("No space", logs.output[0])
            self.assertEqual(self.sent.pop()["error"],
                             variant("save-failed")["response"]["error"])
            self.assertEqual(self.settings.current.store_path, "/a")
            self.assertEqual(self.path.read_text(encoding="utf-8"), 'store_path = "/a"\n')
            self.assertEqual({path.name for path in self.path.parent.iterdir()},
                             {"config.toml", "config.toml.lock"})

    async def test_a_save_replaces_the_file_in_one_step(self):
        self.host.write_config("# old\n")
        before = self.path.read_bytes()
        states = []

        def observe(source, target):
            states.append((Path(source).read_bytes(), Path(target).read_bytes()))
            replace(source, target)

        replace = os.replace
        with mock.patch.object(userfile.os, "replace", observe):
            self.send(call(1, provider=PAIR, connections=CHAT, save=True))
            await self.session.drain()
        # The new contents are complete before the old ones go.
        self.assertEqual(states, [(self.path.read_bytes(), before)])

    def test_a_file_created_during_the_read_is_read(self):
        self.host.write_config("")
        with mock.patch.object(Path, "read_bytes", side_effect=[FileNotFoundError, b"a = 1"]):
            self.assertEqual(userfile.read(self.path), {"a": 1})

    def test_windows_waits_for_other_readers(self):
        attempts = mock.Mock(side_effect=[PermissionError, PermissionError, "done"])
        with mock.patch.object(userfile.sys, "platform", "win32"):
            self.assertEqual(userfile._while_shared(attempts), "done")
            with (mock.patch.object(userfile, "SHARING_TIMEOUT", 0.05),
                  self.assertRaises(PermissionError)):
                userfile._while_shared(mock.Mock(side_effect=PermissionError))
        with (mock.patch.object(userfile.sys, "platform", "linux"),
              self.assertRaises(PermissionError)):
            userfile._while_shared(mock.Mock(side_effect=[PermissionError, "done"]))

    async def test_a_lock_that_is_never_released_fails_the_save(self):
        timeout, userfile.LOCK_TIMEOUT = userfile.LOCK_TIMEOUT, 0.1
        self.addCleanup(setattr, userfile, "LOCK_TIMEOUT", timeout)
        with self.held(), self.assertLogs("nunchi") as logs:
            self.send(call(1, store_path="b", save=True))
            await self.session.drain()
        self.assertIn("another process", logs.output[0])
        self.assertEqual(self.sent[0]["error"]["code"], 1004)
        self.assertEqual(self.settings.current.store_path, "/a")

    def test_processes_do_not_lose_each_others_changes(self):
        def save(worker):
            calls = (call(n, connections={f"{worker}-{n}": LOCAL}, save=True) for n in range(15))
            return self.host.run(*calls)

        with ThreadPoolExecutor(5) as pool:
            for outcome in pool.map(save, range(5)):
                for reply in outcome.replies:
                    self.result(reply)
                self.assertEqual((outcome.status, len(outcome.replies)), (0, 15))
        saved = tomllib.loads(self.path.read_text(encoding="utf-8"))["connections"]
        self.assertEqual(saved, {f"{w}-{n}": LOCAL for w in range(5) for n in range(15)})
        # Only the file and its lock remain.
        self.assertEqual({path.name for path in self.path.parent.iterdir()},
                         {"config.toml", "config.toml.lock"})


if __name__ == "__main__":
    unittest.main()
