"""Command-line entry point for the claude-assisted-by hook."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from ..common.agents import is_claude_agent
from ..common.assisted_by import ensure_assisted_by
from ..common.trailers import TrailerParseError, TrailerUpdateError

_PROGRAM = "claude-assisted-by"
_EXIT_OK = 0
_EXIT_ERROR = 2
_HARNESS = "Claude Code"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=_PROGRAM,
        description=(
            "Add the Assisted-by trailer for a Claude Code agent environment."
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
    if not is_claude_agent(agent_env):
        return _EXIT_OK
    try:
        ensure_assisted_by(args.message_file, _HARNESS, None)
    except (TrailerParseError, TrailerUpdateError) as exc:
        _error(str(exc))
        return _EXIT_ERROR
    return _EXIT_OK
