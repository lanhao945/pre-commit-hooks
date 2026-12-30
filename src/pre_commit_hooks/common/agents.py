"""Detect coding-agent shells using runtime-injected environment markers."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum


class MatchKind(Enum):
    TRUTHY = "truthy"
    NON_EMPTY = "non-empty"
    EQUALS = "equals"


_TRUTHY_VALUES = frozenset({"1", "true", "yes", "on"})


@dataclass(frozen=True)
class Marker:
    agent: str
    variable: str
    kind: MatchKind
    expected: str | None = None

    def matches(self, env: Mapping[str, str]) -> bool:
        value = env.get(self.variable)
        if value is None:
            return False
        if self.kind is MatchKind.TRUTHY:
            return value.strip().lower() in _TRUTHY_VALUES
        if self.kind is MatchKind.NON_EMPTY:
            return bool(value.strip())
        if self.kind is MatchKind.EQUALS:
            return (
                self.expected is not None
                and value.strip().lower() == self.expected.lower()
            )
        return False


@dataclass(frozen=True)
class DetectedAgent:
    name: str
    markers: tuple[str, ...]

    def describe(self) -> str:
        return f"{self.name} ({', '.join(self.markers)})"


# Only runtime-injected child-process markers belong here. Variables that
# prove installation, configuration, API credentials, or CI usage do not
# identify an agent-controlled shell and must not be used.
MARKERS: tuple[Marker, ...] = (
    # Claude Code
    Marker("Claude Code", "CLAUDE_CODE_CHILD_SESSION", MatchKind.TRUTHY),
    Marker("Claude Code", "CLAUDECODE", MatchKind.TRUTHY),
    # OpenCode
    Marker("OpenCode", "OPENCODE", MatchKind.TRUTHY),
    Marker("OpenCode", "OPENCODE_SESSION_ID", MatchKind.NON_EMPTY),
    Marker("OpenCode", "OPENCODE_PID", MatchKind.NON_EMPTY),
    Marker("OpenCode", "AI_AGENT", MatchKind.EQUALS, "opencode"),
    # Codex
    Marker("Codex", "CODEX_THREAD_ID", MatchKind.NON_EMPTY),
    Marker("Codex", "CODEX_SESSION_ID", MatchKind.NON_EMPTY),
    Marker("Codex", "CODEX_CI", MatchKind.TRUTHY),
    # Gemini CLI
    Marker("Gemini CLI", "GEMINI_CLI", MatchKind.TRUTHY),
    # Cursor Agent
    Marker("Cursor Agent", "CURSOR_AGENT", MatchKind.NON_EMPTY),
    # GitHub Copilot CLI
    Marker("GitHub Copilot CLI", "COPILOT_CLI", MatchKind.TRUTHY),
    # Qwen Code
    Marker("Qwen Code", "QWEN_CODE", MatchKind.TRUTHY),
    # Cline and Roo Code terminals
    Marker("Cline", "CLINE_ACTIVE", MatchKind.TRUTHY),
    Marker("Roo Code", "ROO_ACTIVE", MatchKind.TRUTHY),
    # Goose
    Marker("Goose", "GOOSE_TERMINAL", MatchKind.TRUTHY),
    Marker("Goose", "AGENT", MatchKind.EQUALS, "goose"),
    # Amp
    Marker("Amp", "AMP_CURRENT_THREAD_ID", MatchKind.NON_EMPTY),
    Marker("Amp", "AGENT", MatchKind.EQUALS, "amp"),
    # Pi
    Marker("Pi", "PI_SESSION_ID", MatchKind.NON_EMPTY),
    # OpenClaw
    Marker("OpenClaw", "OPENCLAW_SHELL", MatchKind.EQUALS, "exec"),
    # DSH
    Marker("DSH", "DSH_SHELL", MatchKind.TRUTHY),
)


def detect_agents(env: Mapping[str, str]) -> list[DetectedAgent]:
    """Return every agent whose runtime marker is present, in registry order."""
    markers_by_agent: dict[str, list[str]] = {}
    for marker in MARKERS:
        if marker.matches(env):
            markers_by_agent.setdefault(marker.agent, []).append(marker.variable)
    return [
        DetectedAgent(name, tuple(variables))
        for name, variables in markers_by_agent.items()
    ]


def is_claude_agent(env: Mapping[str, str]) -> bool:
    """Return whether any Claude Code runtime marker is present."""
    return any(agent.name == "Claude Code" for agent in detect_agents(env))


def is_opencode_agent(env: Mapping[str, str]) -> bool:
    """Return whether any OpenCode runtime marker is present."""
    return any(agent.name == "OpenCode" for agent in detect_agents(env))


def is_codex_agent(env: Mapping[str, str]) -> bool:
    """Return whether any Codex runtime marker is present."""
    return any(agent.name == "Codex" for agent in detect_agents(env))
