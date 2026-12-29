"""Normalize harness/role identities used by ownership rules."""

from __future__ import annotations

import re

_WHITESPACE_RE = re.compile(r"\s+")


def normalize_identity_part(value: str) -> str:
    """Lowercase a value and replace whitespace runs with underscores."""
    return _WHITESPACE_RE.sub("_", value.strip().lower())


def agent_identity(harness: str, role: str) -> str:
    """Return the normalized harness/role identity without a leading @."""
    return f"{normalize_identity_part(harness)}/{normalize_identity_part(role)}"
