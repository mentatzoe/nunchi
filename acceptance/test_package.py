"""Test the distribution as delivered, independently of Python module layout."""

import json
import os
import re
import subprocess
import tempfile
import unittest
import zipfile
from email.parser import BytesParser
from pathlib import Path, PurePosixPath

from isolated import ROOT, environment


def evaluation_files(wheel):
    """Find evaluation paths and verbatim copies even under a different name."""
    originals = {
        p.read_bytes() for p in (ROOT / "evals").rglob("*") if p.is_file() and "__pycache__" not in p.parts
    }
    with zipfile.ZipFile(wheel) as archive:
        for entry in archive.infolist():
            path = PurePosixPath(entry.filename)
            if entry.is_dir():
                continue
            if "evals" in path.parts or archive.read(entry) in originals:
                yield entry.filename


# Ask the installed environment for *distribution* metadata, not Python APIs
# of Nunchi. APSW is the source for the loaded SQLite version when present.
INVENTORY = """
import importlib.metadata as md
import json, pathlib, sys
command = pathlib.Path(sys.argv[1])
report = {"owners": [], "versions": {}}
for dist in md.distributions():
    if any(f.name == command.name and f.locate().resolve() == command
           for f in dist.files or ()):
        report["owners"].append(dist.name)
for name in ("pydantic", "pydantic-core", "apsw", "httpx"):
    try:
        report["versions"][name] = md.version(name)
    except md.PackageNotFoundError:
        report["versions"][name] = None
if report["versions"]["apsw"]:
    import apsw
    report["versions"]["sqlite"] = apsw.sqlitelibversion()
print(json.dumps(report))
"""


class Installation(unittest.TestCase):
    def test_distribution_excludes_evaluations(self):
        self.assertEqual(list(evaluation_files(os.environ["ACCEPTANCE_WHEEL"])), [])

    def test_installed_command_and_versions(self):
        command = Path(os.environ["ACCEPTANCE_COMMAND"])
        with tempfile.TemporaryDirectory() as tmp:
            output = subprocess.check_output(
                [os.environ["ACCEPTANCE_PYTHON"], "-I", "-c", INVENTORY, command],
                cwd=tmp,
                env=environment(Path(tmp) / "home", command.parent),
                timeout=30,
            )
        report = json.loads(output)
        print("Installed command and dependencies", report, flush=True)
        with zipfile.ZipFile(os.environ["ACCEPTANCE_WHEEL"]) as wheel:
            (metadata,) = (name for name in wheel.namelist() if name.endswith(".dist-info/METADATA"))
            distribution = BytesParser().parsebytes(wheel.read(metadata))["Name"]
        (owner,) = report["owners"]
        self.assertEqual(re.sub("[-_.]+", "-", owner.lower()), re.sub("[-_.]+", "-", distribution.lower()))
        self.assertRegex(report["versions"]["pydantic"] or "", r"^2\.")
