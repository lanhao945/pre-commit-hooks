"""Command-line entry point for the opencode-assisted-role hook."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from ..common.agents import is_opencode_agent
from ..common.trailers import (
    TrailerParseError,
    TrailerUpdateError,
    append_trailer,
    parse_trailers,
)

_PROGRAM = "opencode-assisted-role"
_EXIT_OK = 0
_EXIT_ERROR = 2
_AGENT_ENV = "OPENCODE_AGENT"
_TRAILER_TOKEN = "Assisted-Role"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=_PROGRAM,
        description=(
            "Add an Assisted-Role trailer to commit messages when the commit "
            "is created from an OpenCode agent environment."
        ),
    )
    parser.add_argument(
        "message_file",
        type=Path,
        help="path to the commit message file supplied by the prepare-commit-msg hook",
    )
    return parser


def _error(message: str) -> None:
    print(f"{_PROGRAM}: {message}", file=sys.stderr)


def main(
    argv: Sequence[str] | None = None,
    env: Mapping[str, str] | None = None,
) -> int:
    args = _build_parser().parse_args(argv)
    agent_env = os.environ if env is None else env
    if not is_opencode_agent(agent_env):
        return _EXIT_OK
    agent = agent_env.get(_AGENT_ENV, "").strip()
    if not agent or any(ord(char) < 32 for char in agent):
        return _EXIT_OK
    try:
        trailers = parse_trailers(args.message_file)
        if any(
            trailer.token.lower() == _TRAILER_TOKEN.lower()
            for trailer in trailers
        ):
            return _EXIT_OK
        append_trailer(args.message_file, _TRAILER_TOKEN, agent)
    except (TrailerParseError, TrailerUpdateError) as exc:
        _error(str(exc))
        return _EXIT_ERROR
    return _EXIT_OK
