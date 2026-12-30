"""Assisted-by trailer helpers shared by the hooks."""

from __future__ import annotations

from pathlib import Path

from .identity import normalize_identity_part
from .trailers import (
    append_trailer,
    parse_trailers,
    rewrite_trailer_values,
)


def normalize_model(raw: str) -> str:
    """Trim the model and replace whitespace, colons and controls with dashes."""
    return "".join(
        "-" if char.isspace() or char == ":" or ord(char) < 32 else char
        for char in raw.strip()
    )


def format_assisted_by(harness: str, model: str | None) -> str:
    """Format the Assisted-by trailer value as harness or harness:model."""
    if not model:
        return harness
    return f"{harness}:{model}"


def _complete_value(value: str, harness: str, model: str | None) -> str:
    if ":" in value:
        agent, model_part = value.split(":", 1)
        if model_part.strip():
            return value
        prefix = agent.strip() or harness
    else:
        prefix = value.strip() or harness
    if model:
        return f"{prefix}:{model}"
    return prefix


def _harness_part(value: str) -> str:
    return value.split(":", 1)[0].strip()


def _matches_harness(value: str, harness: str) -> bool:
    return normalize_identity_part(_harness_part(value)) == normalize_identity_part(
        harness
    )


def ensure_assisted_by(
    message_file: Path,
    harness: str,
    model: str | None,
) -> bool:
    """Add or complete the Assisted-by trailer for a single harness."""
    trailers = parse_trailers(message_file)
    assisted_by = [
        trailer for trailer in trailers if trailer.token.lower() == "assisted-by"
    ]
    values = [trailer.value for trailer in assisted_by]
    new_values: list[str] = []
    harness_present = False
    for value in values:
        if _matches_harness(value, harness):
            harness_present = True
            new_values.append(_complete_value(value, harness, model))
        else:
            new_values.append(value)
    changed = False
    if new_values != values:
        rewrite_trailer_values(message_file, "Assisted-by", new_values)
        changed = True
    if not harness_present:
        append_trailer(message_file, "Assisted-by", format_assisted_by(harness, model))
        changed = True
    return changed
