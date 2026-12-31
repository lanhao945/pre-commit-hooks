"""Extract and append Git trailers in a commit message file."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path


class TrailerParseError(RuntimeError):
    """Raised when the message file cannot be parsed."""


class TrailerUpdateError(RuntimeError):
    """Raised when the message file cannot be updated."""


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


def _read_message_text(message_file: Path) -> str:
    try:
        with message_file.open("r", encoding="utf-8", newline="") as handle:
            return handle.read()
    except OSError as exc:
        raise TrailerUpdateError(
            f"could not read commit message file {message_file}: {exc}"
        ) from exc


def _write_message_text(message_file: Path, text: str) -> None:
    try:
        with message_file.open("w", encoding="utf-8", newline="") as handle:
            handle.write(text)
    except OSError as exc:
        raise TrailerUpdateError(
            f"could not write commit message file {message_file}: {exc}"
        ) from exc


def _first_line_ending(text: str) -> str:
    match = re.search(r"\r\n|\n|\r", text)
    return match.group(0) if match else "\n"


def _normalize_line_endings(text: str, ending: str) -> str:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if ending == "\n":
        return normalized
    return normalized.replace("\n", ending)


def append_trailer(message_file: Path, token: str, value: str) -> None:
    """Append a trailer to the message using Git's trailer editor."""
    if not message_file.is_file():
        raise TrailerUpdateError(f"commit message file does not exist: {message_file}")
    original = _read_message_text(message_file)
    try:
        result = subprocess.run(
            [
                "git",
                "interpret-trailers",
                "--in-place",
                "--trailer",
                f"{token}: {value}",
                str(message_file),
            ],
            capture_output=True,
            check=False,
            encoding="utf-8",
            errors="replace",
            text=True,
        )
    except OSError as exc:
        raise TrailerUpdateError(f"could not run git: {exc}") from exc
    if result.returncode != 0:
        detail = result.stderr.strip() or f"exit status {result.returncode}"
        raise TrailerUpdateError(f"'git interpret-trailers' failed: {detail}")
    ending = _first_line_ending(original)
    if ending != "\n":
        updated = _read_message_text(message_file)
        _write_message_text(message_file, _normalize_line_endings(updated, ending))
