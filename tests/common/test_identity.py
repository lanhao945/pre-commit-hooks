from __future__ import annotations

from pre_commit_hooks.common.identity import normalize_identity_part


def test_normalize_identity_part_lowercases_and_collapses_whitespace():
    assert normalize_identity_part("  Claude   Code ") == "claude_code"
    assert normalize_identity_part("DSH") == "dsh"
    assert normalize_identity_part("GitHub Copilot CLI") == "github_copilot_cli"


def test_normalize_identity_part_handles_empty_and_tabs():
    assert normalize_identity_part("   \t  ") == ""
