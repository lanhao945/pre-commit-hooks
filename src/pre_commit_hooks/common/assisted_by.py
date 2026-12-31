"""Assisted-by trailer helpers shared by the injection and validation hooks."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from .identity import normalize_identity_part
from .trailers import append_trailer, parse_trailers


def harness_from_assisted_by(value: str) -> str:
    """Return the harness portion of an Assisted-by value."""
    return value.split(":", 1)[0].strip()


def matches_harness(value: str, harness: str) -> bool:
    """Return whether an Assisted-by value identifies the given harness."""
    return normalize_identity_part(harness_from_assisted_by(value)) == (
        normalize_identity_part(harness)
    )


def ensure_assisted_by(message_file: Path, harnesses: Sequence[str]) -> bool:
    """Ensure every harness has an Assisted-by trailer, in the given order."""
    if not harnesses:
        return False

    trailers = parse_trailers(message_file)
    values = [
        trailer.value
        for trailer in trailers
        if trailer.token.lower() == "assisted-by"
    ]
    present = {
        normalize_identity_part(harness_from_assisted_by(value))
        for value in values
        if harness_from_assisted_by(value)
    }

    changed = False
    for harness in harnesses:
        normalized = normalize_identity_part(harness)
        if not normalized or normalized in present:
            continue
        append_trailer(message_file, "Assisted-by", harness)
        present.add(normalized)
        changed = True
    return changed
