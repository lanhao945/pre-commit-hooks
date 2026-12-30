"""Command-line entry point for the codex-assisted-by hook."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from ..common.agents import is_codex_agent
from ..common.assisted_by import ensure_assisted_by, normalize_model
from ..common.trailers import TrailerParseError, TrailerUpdateError

_PROGRAM = "codex-assisted-by"
_EXIT_OK = 0
_EXIT_ERROR = 2
_HARNESS = "Codex"
_MODEL_ENV = "CODEX_MODEL"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=_PROGRAM,
        description=(
            "Add or complete the Assisted-by trailer for a Codex agent "
            "environment."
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
    if not is_codex_agent(agent_env):
        return _EXIT_OK
    model = normalize_model(agent_env.get(_MODEL_ENV, "")) or None
    try:
        ensure_assisted_by(args.message_file, _HARNESS, model)
    except (TrailerParseError, TrailerUpdateError) as exc:
        _error(str(exc))
        return _EXIT_ERROR
    return _EXIT_OK
