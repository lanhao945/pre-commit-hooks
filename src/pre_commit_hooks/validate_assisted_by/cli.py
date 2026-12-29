"""Command-line entry point for the commit-msg hook."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from ..common.agents import DetectedAgent, detect_agents
from ..common.formats import (
    DEFAULT_FORMAT,
    FORMATS,
    describe_format,
    example_for,
    validate_value,
)
from ..common.trailers import TrailerParseError, parse_trailers

_PROGRAM = "validate-assisted-by"
_EXIT_OK = 0
_EXIT_INVALID = 1
_EXIT_ERROR = 2


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=_PROGRAM,
        description=(
            "Require an Assisted-by trailer in commit messages when the commit "
            "is created from a coding-agent environment."
        ),
    )
    parser.add_argument(
        "--format",
        dest="format_name",
        choices=FORMATS,
        default=DEFAULT_FORMAT,
        help=(
            "Accepted Assisted-by value format. "
            f"Default: {DEFAULT_FORMAT}."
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
    if not assisted_by:
        _error(f"coding agent environment detected: {_agent_summary(agents)}")
        _error("commit message has no Assisted-by trailer")
        _error(f"expected format ({args.format_name}): {describe_format(args.format_name)}")
        _error(f"add a trailer such as: {example_for(args.format_name)}")
        return _EXIT_INVALID

    invalid = [
        (trailer.value, reason)
        for trailer in assisted_by
        if (reason := validate_value(trailer.value, args.format_name)) is not None
    ]
    if invalid:
        _error(f"coding agent environment detected: {_agent_summary(agents)}")
        _error(f"invalid Assisted-by trailer(s) for format '{args.format_name}':")
        for value, reason in invalid:
            print(f"  - {value!r}: {reason}", file=sys.stderr)
        _error(f"expected format ({args.format_name}): {describe_format(args.format_name)}")
        _error(f"example: {example_for(args.format_name)}")
        return _EXIT_INVALID

    return _EXIT_OK
