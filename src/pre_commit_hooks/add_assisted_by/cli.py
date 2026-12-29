"""Command-line entry point for the prepare-commit-msg hook."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from ..common.agents import primary_harness_name
from ..common.assisted_by import ensure_assisted_by, normalize_model
from ..common.trailers import TrailerParseError, TrailerUpdateError

_PROGRAM = "add-assisted-by"
_EXIT_OK = 0
_EXIT_ERROR = 2


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=_PROGRAM,
        description=(
            "Add or complete an Assisted-by trailer in commit messages when "
            "the commit is created from a coding-agent environment."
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
    harness = primary_harness_name(agent_env)
    if harness is None:
        return _EXIT_OK
    model = normalize_model(agent_env.get("AGENT_MODEL", "")) or None
    try:
        ensure_assisted_by(args.message_file, harness, model)
    except (TrailerParseError, TrailerUpdateError) as exc:
        _error(str(exc))
        return _EXIT_ERROR
    return _EXIT_OK
