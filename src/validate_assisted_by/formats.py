"""Validation for the supported Assisted-by trailer value formats."""

from __future__ import annotations

FORMATS: tuple[str, ...] = ("freeform", "agent-model")
DEFAULT_FORMAT = "freeform"

_DESCRIPTIONS = {
    "freeform": "any non-empty, single-line text, e.g. 'Claude Code'",
    "agent-model": "<agent>:<model>, e.g. 'Claude Code:claude-sonnet-4-6'",
}

_EXAMPLES = {
    "freeform": "Claude Code",
    "agent-model": "Claude Code:claude-sonnet-4-6",
}


def describe_format(fmt: str) -> str:
    if fmt not in FORMATS:
        raise ValueError(f"unknown format: {fmt}")
    return _DESCRIPTIONS[fmt]


def example_for(fmt: str) -> str:
    if fmt not in FORMATS:
        raise ValueError(f"unknown format: {fmt}")
    return f"Assisted-by: {_EXAMPLES[fmt]}"


def validate_value(value: str, fmt: str) -> str | None:
    """Return a reason when the value is invalid for the format, else None."""
    if fmt not in FORMATS:
        raise ValueError(f"unknown format: {fmt}")
    if not value:
        return "value is empty"
    if value != value.strip():
        return "value must not have leading or trailing whitespace"
    if any(ord(char) < 32 for char in value):
        return "value must be a single line without control characters"
    if fmt == "freeform":
        return None
    parts = value.split(":")
    if len(parts) != 2:
        return "expected exactly one ':' separating <agent> and <model>"
    agent, model = parts
    if not agent or not model:
        return "both <agent> and <model> must be non-empty"
    if agent != agent.strip() or model != model.strip():
        return "<agent> and <model> must not have outer whitespace"
    if any(char.isspace() for char in model):
        return "<model> must not contain whitespace"
    return None
