"""Extract Git trailers from a commit message file."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path


class TrailerParseError(RuntimeError):
    """Raised when the message file cannot be parsed."""


@dataclass(frozen=True)
class Trailer:
    token: str
    value: str


def parse_trailers(message_file: Path) -> list[Trailer]:
    """Parse the trailer block using Git's own trailer parser."""
    if not message_file.is_file():
        raise TrailerParseError(f"commit message file does not exist: {message_file}")
    try:
        result = subprocess.run(
            ["git", "interpret-trailers", "--parse", str(message_file)],
            capture_output=True,
            check=False,
            encoding="utf-8",
            errors="replace",
            text=True,
        )
    except OSError as exc:
        raise TrailerParseError(f"could not run git: {exc}") from exc
    if result.returncode != 0:
        detail = result.stderr.strip() or f"exit status {result.returncode}"
        raise TrailerParseError(f"'git interpret-trailers --parse' failed: {detail}")

    trailers: list[Trailer] = []
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        if ":" not in line:
            raise TrailerParseError(
                f"unexpected output from 'git interpret-trailers --parse': {line!r}"
            )
        token, value = line.split(":", 1)
        trailers.append(Trailer(token.strip(), value.strip()))
    return trailers
