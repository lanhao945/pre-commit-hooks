from __future__ import annotations

import pytest

from pre_commit_hooks.common.formats import FORMATS, validate_value


@pytest.mark.parametrize(
    "value",
    [
        "Claude Code",
        "generic LLM chatbot",
        "ChatGPTv5",
        "Claude Code:claude-sonnet-4-6",
    ],
)
def test_freeform_accepts_non_empty_single_line_text(value):
    assert validate_value(value, "freeform") is None


@pytest.mark.parametrize(
    "value",
    ["", "   ", "line one\nline two", "tab\tseparated", " trailing"],
)
def test_freeform_rejects_empty_or_multiline_values(value):
    assert validate_value(value, "freeform") is not None


@pytest.mark.parametrize(
    "value",
    [
        "Claude Code:claude-sonnet-4-6",
        "OpenCode:gpt-5",
        "A:B",
    ],
)
def test_agent_model_accepts_agent_and_model(value):
    assert validate_value(value, "agent-model") is None


@pytest.mark.parametrize(
    "value",
    [
        "Claude Code",
        ":claude-sonnet-4-6",
        "Claude Code:",
        "Claude Code:claude-sonnet-4-6:extra",
        "Claude Code:claude-sonnet-4-6 extra",
        "Claude Code: claude-sonnet-4-6",
        "Claude Code :claude-sonnet-4-6",
    ],
)
def test_agent_model_rejects_other_shapes(value):
    assert validate_value(value, "agent-model") is not None


def test_unknown_format_is_rejected():
    assert "freeform" in FORMATS
    with pytest.raises(ValueError):
        validate_value("Claude Code", "unknown")
