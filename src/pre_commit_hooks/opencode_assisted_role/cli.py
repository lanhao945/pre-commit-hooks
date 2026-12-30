"""Command-line entry point for the opencode-assisted-role hook."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from ..common.agents import is_opencode_agent
from ..common.assisted_role import ensure_assisted_role
from ..common.trailers import (
    TrailerParseError,
    TrailerUpdateError,
)

_PROGRAM = "opencode-assisted-role"
_EXIT_OK = 0
_EXIT_ERROR = 2
_ROLE_ENV = "OPENCODE_ROLE"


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
    role = agent_env.get(_ROLE_ENV, "").strip()
    if not role or any(ord(char) < 32 for char in role):
        return _EXIT_OK
    try:
        ensure_assisted_role(args.message_file, role)
    except (TrailerParseError, TrailerUpdateError) as exc:
        _error(str(exc))
        return _EXIT_ERROR
    return _EXIT_OK
