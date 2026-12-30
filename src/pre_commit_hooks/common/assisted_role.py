"""Assisted-Role trailer helpers shared by the hooks."""

from __future__ import annotations

from pathlib import Path

from .identity import normalize_identity_part
from .trailers import append_trailer, parse_trailers


def ensure_assisted_role(message_file: Path, role: str) -> bool:
    """Append role unless an equivalent Assisted-Role trailer already exists."""
    role = role.strip()
    if not role:
        return False
    normalized = normalize_identity_part(role)
    for trailer in parse_trailers(message_file):
        if trailer.token.lower() != "assisted-role":
            continue
        if normalize_identity_part(trailer.value.strip()) == normalized:
            return False
    append_trailer(message_file, "Assisted-Role", role)
    return True
