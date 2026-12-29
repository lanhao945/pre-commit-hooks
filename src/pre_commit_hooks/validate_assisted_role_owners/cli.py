"""Command-line entry point for the validate-assisted-role-owners hook."""

from __future__ import annotations

import argparse
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

from ..common.codeowners import (
    CodeownersConfigError,
    known_owner_ids,
    owners_for_path,
    parse_codeowners,
)
from ..common.trailers import TrailerParseError, parse_trailers

_PROGRAM = "validate-assisted-role-owners"
_EXIT_OK = 0
_EXIT_INVALID = 1
_EXIT_ERROR = 2
_OWNERS_FILE = Path(".agents") / "CODEOWNERS"


class _GitError(RuntimeError):
    """Raised when a Git command needed by the hook fails."""


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=_PROGRAM,
        description=(
            "Check staged files against the agent ownership rules in "
            ".agents/CODEOWNERS when the commit message has an Assisted-Role trailer."
        ),
    )
    parser.add_argument(
        "message_file",
        type=Path,
        help="path to the commit message file supplied by the commit-msg hook",
    )
    return parser


def _error(message: str) -> None:
    print(f"{_PROGRAM}: {message}", file=sys.stderr)


def _roles_from_message(message_file: Path) -> list[str]:
    roles: list[str] = []
    for trailer in parse_trailers(message_file):
        if trailer.token.lower() != "assisted-role":
            continue
        value = trailer.value.strip()
        if value and value not in roles:
            roles.append(value)
    return roles


def _find_repo_root() -> Path:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True,
            check=False,
            encoding="utf-8",
            errors="surrogateescape",
            text=True,
        )
    except OSError as exc:
        raise _GitError(f"could not run git: {exc}") from exc
    if result.returncode != 0:
        detail = result.stderr.strip() or f"exit status {result.returncode}"
        raise _GitError(f"'git rev-parse --show-toplevel' failed: {detail}")
    root = result.stdout.strip()
    if not root:
        raise _GitError("could not determine repository root")
    return Path(root)


def _staged_paths(repo_root: Path) -> list[str]:
    try:
        result = subprocess.run(
            [
                "git",
                "diff",
                "--cached",
                "--name-only",
                "-z",
                "--no-renames",
            ],
            cwd=repo_root,
            capture_output=True,
            check=False,
        )
    except OSError as exc:
        raise _GitError(f"could not run git: {exc}") from exc
    if result.returncode != 0:
        detail = (
            result.stderr.decode("utf-8", errors="replace").strip()
            or f"exit status {result.returncode}"
        )
        raise _GitError(
            f"'git diff --cached --name-only' failed: {detail}"
        )
    output = result.stdout.decode("utf-8", errors="surrogateescape")
    return list(dict.fromkeys(path for path in output.split("\0") if path))


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        roles = _roles_from_message(args.message_file)
    except TrailerParseError as exc:
        _error(str(exc))
        return _EXIT_ERROR
    if not roles:
        return _EXIT_OK

    try:
        repo_root = _find_repo_root()
        owners_file = repo_root / _OWNERS_FILE
        if not owners_file.exists():
            return _EXIT_OK
        try:
            owners_text = owners_file.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise _GitError(f"could not read {owners_file}: {exc}") from exc
        rules = parse_codeowners(owners_text)
    except CodeownersConfigError as exc:
        _error(f"{_OWNERS_FILE}: {exc}")
        return _EXIT_ERROR
    except _GitError as exc:
        _error(str(exc))
        return _EXIT_ERROR

    known = known_owner_ids(rules)
    unknown = [role for role in roles if role not in known]
    if unknown:
        for role in unknown:
            _error(f"unauthorized agent: {role}")
        return _EXIT_INVALID

    try:
        staged_paths = _staged_paths(repo_root)
    except _GitError as exc:
        _error(str(exc))
        return _EXIT_ERROR

    failures: list[tuple[str, str]] = []
    for path in staged_paths:
        owners = owners_for_path(rules, path)
        for role in roles:
            if role not in owners:
                failures.append((path, role))
    if failures:
        for path, role in failures:
            _error(f'file "{path}" is not allowed for agent "{role}"')
        return _EXIT_INVALID
    return _EXIT_OK
