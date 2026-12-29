"""Extract Git trailers from a commit message file."""

from __future__ import annotations

import re
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

_DIVIDER_RE = re.compile(r"^---(?:\s|$)")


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
        raise TrailerUpdateError(
            f"'git interpret-trailers' failed: {detail}"
        )
    ending = _first_line_ending(original)
    if ending != "\n":
        updated = _read_message_text(message_file)
        _write_message_text(message_file, _normalize_line_endings(updated, ending))


def _split_line_ending(line: str) -> tuple[str, str]:
    if line.endswith("\r\n"):
        return line[:-2], "\r\n"
    if line.endswith("\n"):
        return line[:-1], "\n"
    if line.endswith("\r"):
        return line[:-1], "\r"
    return line, ""


def rewrite_trailer_values(
    message_file: Path,
    token: str,
    values: Sequence[str],
) -> None:
    """Replace the values of the last len(values) trailers named token."""
    if not values:
        return
    text = _read_message_text(message_file)
    lines = text.splitlines(keepends=True)
    trailer_re = re.compile(
        rf"^(?P<prefix>(?i:{re.escape(token)})[ \t]*[:=][ \t]*)(?P<value>.*)$"
    )
    search_limit = len(lines)
    for index, line in enumerate(lines):
        content, _ = _split_line_ending(line)
        if _DIVIDER_RE.match(content):
            search_limit = index
            break
    matches: list[int] = []
    for index in range(search_limit - 1, -1, -1):
        content, _ = _split_line_ending(lines[index])
        if trailer_re.match(content):
            matches.append(index)
            if len(matches) == len(values):
                break
    if len(matches) < len(values):
        raise TrailerUpdateError(
            f"could not find {len(values)} {token!r} trailer line(s) in "
            f"{message_file}"
        )
    matches.reverse()

    replacements: list[tuple[int, int, str, str, str]] = []
    for index, new_value in zip(matches, values):
        content, line_ending = _split_line_ending(lines[index])
        match = trailer_re.match(content)
        if match is None:  # pragma: no cover - guaranteed by the scan above
            raise TrailerUpdateError(
                f"could not parse {token!r} trailer line in {message_file}"
            )
        prefix = match.group("prefix")
        if not prefix.endswith((" ", "\t")):
            prefix = f"{prefix} "
        end = index + 1
        while end < len(lines):
            continuation, _ = _split_line_ending(lines[end])
            if continuation[:1] in (" ", "\t") and continuation.strip():
                end += 1
            else:
                break
        replacements.append(
            (index, end, prefix, line_ending, new_value)
        )
    for index, end, prefix, line_ending, new_value in reversed(replacements):
        lines[index:end] = [f"{prefix}{new_value}{line_ending}"]
    _write_message_text(message_file, "".join(lines))
