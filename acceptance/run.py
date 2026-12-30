"""Run the acceptance suite from this checkout against an explicit candidate."""

import argparse
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from isolated import ROOT, environment


HERE = ROOT / "acceptance"


def python_in(directory):
    return directory / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(args, work):
    print(platform.platform(), platform.machine(), sys.version, flush=True)
    if platform.python_implementation() != "CPython" or sys.version_info[:2] != (3, 15):
        sys.exit("Use the plan's development environment, CPython 3.15.")
    build_env = environment(work / "build-home")
    build_env["PIP_CONFIG_FILE"] = os.devnull

    def execute(*command, env=build_env, cwd=work):
        subprocess.run(command, cwd=cwd, env=env, check=True, timeout=300)

    def pip(python, action, *operands):
        options = ["--no-cache-dir", "--disable-pip-version-check", "--no-input"]
        if args.wheelhouse and action != "check":
            options.extend(["--no-index", "--find-links", args.wheelhouse.resolve(strict=True)])
        execute(python, "-I", "-m", "pip", action, *options, *operands)

    checks = python_in(work / "checks")
    execute(sys.executable, "-I", "-m", "venv", work / "checks")
    pip(checks, "install", "-r", HERE / "requirements.txt")
    env = environment(work / "test-home", checks.parent)

    def tests(*modules):
        execute(checks, "-B", "-m", "unittest", "-v", *modules, cwd=HERE, env=env)

    if args.actions:
        env["ACCEPTANCE_REPOSITORY"] = str(args.actions.resolve(strict=True))
        tests("test_actions")
        return

    execute(checks, "-B", "-m", "unittest", "discover", "-s", "api/checks", "-v", cwd=ROOT, env=env)
    tests("test_preflight")
    if args.preflight:
        print("Preflight only. No candidate or CI workflow was tested.")
        return

    product = python_in(work / "product")
    execute(sys.executable, "-I", "-m", "venv", work / "product")
    if args.source:
        # Build only the tracked contents of a clean checkout. Leave even ignored
        # files (local stores, .env, build output) and Git history behind.
        source = args.source.resolve(strict=True)
        git = shutil.which("git") or sys.exit("Git is needed for --source.")
        if subprocess.check_output([git, "status", "--porcelain"], cwd=source, env=build_env):
            sys.exit("Provide a clean candidate checkout, or pass a built --wheel.")
        snapshot = work / "source"
        snapshot.mkdir()
        execute(git, "checkout-index", "--all", "--prefix=" + snapshot.as_posix() + "/", cwd=source)
        wheels = work / "dist"
        pip(product, "wheel", "--no-deps", "--wheel-dir", wheels, snapshot)
        (wheel,) = wheels.glob("*.whl")
    else:
        wheel = args.wheel.resolve(strict=True)
        if wheel.suffix != ".whl":
            sys.exit("--wheel expects a wheel file")

    pip(product, "install", "--only-binary=apsw,pydantic-core", wheel)
    pip(product, "check")
    exe = product.with_name("nunchi.exe" if os.name == "nt" else "nunchi")
    if not exe.is_file() or not os.access(exe, os.X_OK):
        sys.exit(f"No executable nunchi command installed by {wheel.name}")
    env.update(ACCEPTANCE_COMMAND=str(exe), ACCEPTANCE_WHEEL=str(wheel), ACCEPTANCE_PYTHON=str(product))
    tests("test_package", "test_rpc", "test_startup", "test_configure", "test_connections")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--preflight", action="store_true", help="check the baseline and test tools")
    modes.add_argument("--source", type=Path, help="test a package built from a clean Git checkout")
    modes.add_argument("--wheel", type=Path, help="test an existing distribution without CI checks")
    modes.add_argument("--actions", type=Path, help="only examine CI declarations in this checkout")
    parser.add_argument("--wheelhouse", type=Path, help="use local dependencies with no package index")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="nunchi-acceptance-") as tmp:
        try:
            run(args, Path(tmp).resolve())
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
            sys.exit(str(error))


if __name__ == "__main__":
    main()
