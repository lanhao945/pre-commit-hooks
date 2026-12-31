"""Command-line entry point for the add-assisted-by prepare-commit-msg hook."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from ..common.agents import detect_agents
from ..common.assisted_by import ensure_assisted_by
from ..common.trailers import TrailerParseError, TrailerUpdateError

_PROGRAM = "add-assisted-by"
_EXIT_OK = 0
_EXIT_ERROR = 2


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=_PROGRAM,
        description=(
            "Add an Assisted-by trailer for every coding-agent harness "
            "detected from native runtime environment markers."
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
    agents = detect_agents(os.environ if env is None else env)
    if not agents:
        return _EXIT_OK

    try:
        ensure_assisted_by(args.message_file, [agent.name for agent in agents])
    except (TrailerParseError, TrailerUpdateError) as exc:
        _error(str(exc))
        return _EXIT_ERROR
    return _EXIT_OK
