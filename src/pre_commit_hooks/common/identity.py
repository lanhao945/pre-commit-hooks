"""Normalize harness identities used for Assisted-by matching."""

from __future__ import annotations

import re

_WHITESPACE_RE = re.compile(r"\s+")


def normalize_identity_part(value: str) -> str:
    """Lowercase a value and replace whitespace runs with one underscore."""
    return _WHITESPACE_RE.sub("_", value.strip().lower())
