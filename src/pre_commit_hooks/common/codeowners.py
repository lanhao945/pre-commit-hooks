"""Parse and evaluate CODEOWNERS-style agent ownership rules."""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from pathspec import PathSpec

from .identity import agent_identity


class CodeownersConfigError(RuntimeError):
    """Raised when the CODEOWNERS file cannot be parsed."""


@dataclass(frozen=True)
class CodeownersRule:
    pattern: str
    owners: tuple[str, ...]
    matcher: Callable[[str], bool] = field(compare=False, repr=False)

    def matches(self, path: str) -> bool:
        return self.matcher(path)


def _compile_glob(pattern: str) -> PathSpec:
    try:
        return PathSpec.from_lines("gitignore", [pattern])
    except (KeyError, ValueError, OSError):
        return PathSpec.from_lines("gitwildmatch", [pattern])


def parse_codeowners(text: str) -> tuple[CodeownersRule, ...]:
    """Parse .agents/CODEOWNERS rules in file order."""
    rules: list[CodeownersRule] = []
    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 2:
            raise CodeownersConfigError(
                f"line {line_number}: expected a pattern and at least one owner"
            )
        pattern = parts[0]
        owners: list[str] = []
        for token in parts[1:]:
            if not token.startswith("@") or len(token) == 1:
                raise CodeownersConfigError(
                    f"line {line_number}: owner must be written as @harness/role: "
                    f"{token!r}"
                )
            harness, separator, role = token[1:].partition("/")
            if not separator or not harness or not role:
                raise CodeownersConfigError(
                    f"line {line_number}: owner must be written as @harness/role: "
                    f"{token!r}"
                )
            owners.append(agent_identity(harness, role))
        if pattern.startswith("!"):
            raise CodeownersConfigError(
                f"line {line_number}: negative patterns are not supported: "
                f"{pattern!r}"
            )
        if pattern.startswith("re:"):
            regex_text = pattern[3:]
            if not regex_text:
                raise CodeownersConfigError(
                    f"line {line_number}: empty regular expression"
                )
            try:
                compiled = re.compile(regex_text)
            except re.error as exc:
                raise CodeownersConfigError(
                    f"line {line_number}: invalid regular expression: {exc}"
                ) from exc
            matcher: Callable[[str], bool] = (
                lambda path, compiled=compiled: compiled.search(path) is not None
            )
        else:
            try:
                spec = _compile_glob(pattern)
            except (KeyError, ValueError, OSError) as exc:
                raise CodeownersConfigError(
                    f"line {line_number}: invalid path pattern: {exc}"
                ) from exc
            matcher = lambda path, spec=spec: spec.match_file(path)
        rules.append(CodeownersRule(pattern, tuple(owners), matcher))
    return tuple(rules)


def known_owner_ids(rules: Sequence[CodeownersRule]) -> set[str]:
    return {owner for rule in rules for owner in rule.owners}


def owners_for_path(
    rules: Sequence[CodeownersRule],
    path: str,
) -> tuple[str, ...]:
    """Return the owners of the last rule matching path (CODEOWNERS semantics)."""
    owners: tuple[str, ...] = ()
    for rule in rules:
        if rule.matches(path):
            owners = rule.owners
    return owners
