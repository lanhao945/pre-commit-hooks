"""Command-line entry point for the commit-msg hook."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from ..common.agents import DetectedAgent, detect_agents
from ..common.assisted_by import matches_harness
from ..common.trailers import TrailerParseError, parse_trailers

_PROGRAM = "validate-assisted-by"
_EXIT_OK = 0
_EXIT_INVALID = 1
_EXIT_ERROR = 2


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=_PROGRAM,
        description=(
            "Require an Assisted-by trailer for every coding-agent harness "
            "detected in the current environment."
        ),
    )
    parser.add_argument(
        "message_file",
        type=Path,
        help="path to the commit message file supplied by the commit-msg hook",
    )
    return parser


def _agent_summary(agents: Sequence[DetectedAgent]) -> str:
    return "; ".join(agent.describe() for agent in agents)


def _error(message: str) -> None:
    print(f"{_PROGRAM}: {message}", file=sys.stderr)


def _report_missing(
    agents: Sequence[DetectedAgent],
    missing: Sequence[DetectedAgent],
    *,
    had_trailer: bool,
) -> None:
    _error(f"coding agent environment detected: {_agent_summary(agents)}")
    if not had_trailer:
        _error("commit message has no Assisted-by trailer")
    else:
        missing_names = ", ".join(agent.name for agent in missing)
        _error(
            "commit message is missing Assisted-by trailer(s) for: "
            f"{missing_names}"
        )
    _error("required Assisted-by trailer(s):")
    for agent in missing:
        _error(f"  Assisted-by: {agent.name}")


def main(
    argv: Sequence[str] | None = None,
    env: Mapping[str, str] | None = None,
) -> int:
    args = _build_parser().parse_args(argv)
    agents = detect_agents(os.environ if env is None else env)
    if not agents:
        return _EXIT_OK

    try:
        trailers = parse_trailers(args.message_file)
    except TrailerParseError as exc:
        _error(str(exc))
        return _EXIT_ERROR

    assisted_by = [
        trailer for trailer in trailers if trailer.token.lower() == "assisted-by"
    ]
    if any(not trailer.value.strip() for trailer in assisted_by):
        _error(f"coding agent environment detected: {_agent_summary(agents)}")
        _error("invalid Assisted-by trailer(s): value is empty")
        return _EXIT_INVALID

    missing = [
        agent
        for agent in agents
        if not any(
            matches_harness(trailer.value, agent.name)
            for trailer in assisted_by
        )
    ]
    if missing:
        _report_missing(agents, missing, had_trailer=bool(assisted_by))
        return _EXIT_INVALID

    return _EXIT_OK
