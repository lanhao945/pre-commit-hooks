"""Assisted-by trailer helpers shared by the hooks."""

from __future__ import annotations

from pathlib import Path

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


def ensure_assisted_by(
    message_file: Path,
    harness: str,
    model: str | None,
) -> bool:
    """Add or complete Assisted-by trailers in message_file."""
    trailers = parse_trailers(message_file)
    assisted_by = [
        trailer for trailer in trailers if trailer.token.lower() == "assisted-by"
    ]
    if not assisted_by:
        append_trailer(message_file, "Assisted-by", format_assisted_by(harness, model))
        return True
    new_values = [
        _complete_value(trailer.value, harness, model) for trailer in assisted_by
    ]
    if new_values == [trailer.value for trailer in assisted_by]:
        return False
    rewrite_trailer_values(message_file, "Assisted-by", new_values)
    return True
