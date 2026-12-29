"""Check the generated review, or run this file with a saved HTML path."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

from contracts import API, METHODS, load


class Review(HTMLParser):
    """Collect copyable JSON, visible examples and fragment links without a browser."""

    def __init__(self):
        super().__init__()
        self.ids = Counter()
        self.links = set()
        self.blocks = {}
        self.expanded = {}
        self.method = None
        self.hidden = 0
        self.block = None
        self.text = []

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if "id" in attrs:
            self.ids[attrs["id"]] += 1
        if tag == "a" and attrs.get("href", "").startswith("#"):
            self.links.add(attrs["href"][1:])
        if tag == "section" and attrs.get("class") == "method":
            self.method = attrs["id"]
        if tag == "details":
            self.hidden += 1
        if tag == "pre":
            path, field = attrs["data-file"], attrs["data-field"]
            self.block = (path, field)
            if self.block in self.blocks:
                raise ValueError(f"Repeated JSON block {self.block}")
            if self.method and not self.hidden:
                self.expanded[self.method, field] = path
            self.text = []

    def handle_data(self, text):
        if self.block:
            self.text.append(text)

    def handle_endtag(self, tag):
        if tag == "pre":
            self.blocks[self.block] = json.loads("".join(self.text))
            self.block = None
        elif tag == "details":
            self.hidden -= 1
        elif tag == "section":
            self.method = None


class ReviewTests(unittest.TestCase):
    saved = None

    @classmethod
    def setUpClass(cls):
        cls.page = Review()
        with tempfile.TemporaryDirectory() as temp:
            path = cls.saved or Path(temp) / "review.html"
            if not cls.saved:
                subprocess.run([sys.executable, API / "review/render.py", path],
                               check=True, stdout=subprocess.PIPE)
            cls.page.feed(path.read_text(encoding="utf-8"))
            cls.page.close()

    def test_every_json_block_matches_the_checkout(self):
        expected = set()
        for file in sorted(API.rglob("*.json")):
            path = file.relative_to(API).as_posix()
            data = load(file)
            fields = ("request", "response") if "request" in data else ("",)
            for field in fields:
                with self.subTest(file=path, field=field):
                    key = (path, field)
                    expected.add(key)
                    self.assertIn(key, self.page.blocks)
                    self.assertEqual(self.page.blocks[key], data[field] if field else data)
        self.assertSetEqual(set(self.page.blocks), expected)

    def test_first_example_in_each_index_row_is_visible(self):
        index = (API / "README.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\| \[\x60(\w+)\x60\].*?\((examples/[^)]+\.json)\)", index, re.M)
        self.assertCountEqual([m for m, _ in rows], METHODS)
        for method, path in rows:
            with self.subTest(method=method):
                self.assertEqual(load(API / path)["request"]["method"], method)
                for field in ("request", "response"):
                    self.assertEqual(self.page.expanded.get((method, field)), path)

    def test_opening_walkthrough_shows_the_lookup_fields(self):
        def visible(method, field):
            return self.page.blocks[self.page.expanded[method, field], field]

        room = visible("set_room", "response")["result"]
        self.assertTrue({"platform", "server_name", "server_id", "channel_id", "name"} <= room.keys())
        profile = visible("set_participant", "response")["result"]
        self.assertTrue(profile["accounts"])
        for method in ("recognise", "request_reading", "classify"):
            args = visible(method, "request")["params"]
            self.assertEqual(args["room"], {k: room[k] for k in ("platform", "server_name", "name")})
            target = args["event"] if method == "recognise" else args["targets"][0]
            self.assertIn(target["author"]["name"], profile["names"])
            self.assertTrue(target["text"])

    def test_host_and_record_contracts_are_navigable(self):
        for section in ("connections", "startup", "supporting", "updates", "imports", "cli", "events-admin", "assessments", "dimensions", "recovery"):
            self.assertIn(section, self.page.links)
            self.assertEqual(self.page.ids[section], 1)

    def test_navigation_and_schema_links(self):
        self.assertTrue(self.page.links)
        self.assertFalse(self.page.links - self.page.ids.keys())
        self.assertEqual([key for key, count in self.page.ids.items() if count > 1], [])


if __name__ == "__main__":
    if len(sys.argv) == 2 and not sys.argv[1].startswith("-"):
        ReviewTests.saved = Path(sys.argv.pop())
    unittest.main()
