"""What the built archives contain. Evaluation data, contracts and tests must stay out."""

import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from email import message_from_bytes
from pathlib import Path

from support import ROOT

MODULES = {path.name for path in (ROOT / "src" / "nunchi").glob("*.py")}


class Distribution(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        subprocess.run([sys.executable, "-m", "hatchling", "build", "-d", directory.name],
                       cwd=ROOT, check=True, capture_output=True)
        cls.wheel, = Path(directory.name).glob("*.whl")
        cls.sdist, = Path(directory.name).glob("*.tar.gz")

    def test_wheel(self):
        with zipfile.ZipFile(self.wheel) as archive:
            names = set(archive.namelist())
            info = next(name.split("/")[0] for name in names if ".dist-info/" in name)
            metadata = message_from_bytes(archive.read(f"{info}/METADATA"))
            scripts = archive.read(f"{info}/entry_points.txt").decode()
        self.assertEqual(names, {f"nunchi/{name}" for name in MODULES} | {
            f"{info}/{name}" for name in ("METADATA", "RECORD", "WHEEL", "entry_points.txt",
                                          "licenses/LICENSE")})
        self.assertEqual(metadata["Requires-Python"], ">=3.14")
        self.assertIn("nunchi = nunchi.cli:main", scripts)

    def test_source_archive(self):
        with tarfile.open(self.sdist) as archive:
            names = {name.partition("/")[2] for name in archive.getnames()}
        self.assertEqual(names, {f"src/nunchi/{name}" for name in MODULES} | {
            "README.md", "LICENSE", "pyproject.toml", "PKG-INFO", ".gitignore"})


if __name__ == "__main__":
    unittest.main()
