"""The ``nunchi`` command."""

import argparse
import asyncio
import logging
import os
import sys
from pathlib import Path
from typing import NoReturn

from nunchi import rpc
from nunchi.configuration import Settings, StartupError, load, user_file_path
from nunchi.operations import OPERATIONS

log = logging.getLogger("nunchi")

TRANSPORT_FAILED = 1
STARTUP_FAILED = 2
INTERRUPTED = 130


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        """Leave out argparse's own message, which quotes the rejected argument."""
        self.print_usage(sys.stderr)
        self.exit(STARTUP_FAILED, "nunchi: Supply a command and only the arguments it takes.\n")


def main() -> int:
    """Run the command line and return its exit status. Diagnostics go to standard error."""
    logging.basicConfig(format="nunchi: %(message)s")
    parser = _Parser(prog="nunchi", description="Social readings of shared conversations.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "rpc",
        help="answer JSON-RPC 2.0 requests, one per line, until standard input ends",
    )
    parser.parse_args()
    try:
        settings = _start()
    except StartupError as error:
        log.error("%s", error)
        return STARTUP_FAILED
    try:
        asyncio.run(rpc.serve(OPERATIONS, settings, source=0, sink=1))
    except rpc.TransportError as error:
        log.error("%s", error)
        return TRANSPORT_FAILED
    except KeyboardInterrupt:
        return INTERRUPTED
    return 0


def _start() -> Settings:
    try:
        directory = Path.cwd()
    except OSError:
        raise StartupError("The starting directory is not available.") from None
    user_file = user_file_path(os.environ)
    configuration, warnings = load(os.environ, directory, user_file)
    for warning in warnings:
        log.warning("%s", warning)
    return Settings(configuration, directory, user_file)
