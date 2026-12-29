from __future__ import annotations

from pre_commit_hooks.common.identity import agent_identity, normalize_identity_part


def test_normalize_identity_part_lowercases_and_collapses_whitespace():
    assert normalize_identity_part("  Claude   Code ") == "claude_code"
    assert normalize_identity_part("DSH") == "dsh"
    assert normalize_identity_part("GitHub Copilot CLI") == "github_copilot_cli"


def test_agent_identity_preserves_slashes_in_role():
    assert agent_identity("OpenCode", "Team/Reviewer") == "opencode/team/reviewer"
    assert agent_identity("Claude Code", "Build Agent") == "claude_code/build_agent"
