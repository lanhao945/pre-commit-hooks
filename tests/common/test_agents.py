from __future__ import annotations

import pytest

from pre_commit_hooks.common.agents import (
    detect_agents,
    is_opencode_agent,
    primary_harness_name,
)


@pytest.mark.parametrize(
    ("env", "agent"),
    [
        ({"CLAUDE_CODE_CHILD_SESSION": "1"}, "Claude Code"),
        ({"CLAUDECODE": "1"}, "Claude Code"),
        ({"OPENCODE": "1"}, "OpenCode"),
        ({"OPENCODE_SESSION_ID": "session-1"}, "OpenCode"),
        ({"OPENCODE_PID": "123"}, "OpenCode"),
        ({"AI_AGENT": "opencode"}, "OpenCode"),
        ({"CODEX_THREAD_ID": "thread-1"}, "Codex"),
        ({"CODEX_SESSION_ID": "session-1"}, "Codex"),
        ({"CODEX_CI": "1"}, "Codex"),
        ({"GEMINI_CLI": "1"}, "Gemini CLI"),
        ({"CURSOR_AGENT": "1"}, "Cursor Agent"),
        ({"COPILOT_CLI": "1"}, "GitHub Copilot CLI"),
        ({"QWEN_CODE": "1"}, "Qwen Code"),
        ({"CLINE_ACTIVE": "true"}, "Cline"),
        ({"ROO_ACTIVE": "true"}, "Roo Code"),
        ({"GOOSE_TERMINAL": "1"}, "Goose"),
        ({"AGENT": "goose"}, "Goose"),
        ({"AMP_CURRENT_THREAD_ID": "thread-1"}, "Amp"),
        ({"AGENT": "amp"}, "Amp"),
        ({"PI_SESSION_ID": "session-1"}, "Pi"),
        ({"OPENCLAW_SHELL": "exec"}, "OpenClaw"),
        ({"DSH_SHELL": "1"}, "DSH"),
    ],
)
def test_markers_are_detected(env, agent):
    detected = detect_agents(env)
    assert [item.name for item in detected] == [agent]


@pytest.mark.parametrize(
    "env",
    [
        {},
        {"CLAUDECODE": "0"},
        {"OPENCODE": ""},
        {"CODEX_CI": "false"},
        {"CODEX_SANDBOX": "seatbelt"},
        {"AGENT": "1"},
        {"AI_AGENT": "not-opencode"},
        {"CURSOR_AGENT": "   "},
        {"OPENCLAW_SHELL": "tui-local"},
        {"DSH_SHELL": "0"},
    ],
)
def test_non_markers_are_not_detected(env):
    assert detect_agents(env) == []


def test_true_values_are_case_insensitive():
    assert [item.name for item in detect_agents({"OPENCODE": " TRUE "})] == [
        "OpenCode"
    ]


def test_all_detected_agents_are_reported_in_registry_order():
    detected = detect_agents(
        {
            "OPENCODE": "1",
            "CLAUDECODE": "1",
            "CODEX_CI": "1",
            "DSH_SHELL": "1",
        }
    )
    assert [item.name for item in detected] == [
        "Claude Code",
        "OpenCode",
        "Codex",
        "DSH",
    ]
    assert detected[0].markers == ("CLAUDECODE",)


def test_primary_harness_name_uses_first_detected_agent():
    assert primary_harness_name({"CODEX_CI": "1", "OPENCODE": "1"}) == "OpenCode"


def test_primary_harness_name_maps_dsh_to_deepseek_harness():
    assert primary_harness_name({"DSH_SHELL": "1"}) == "DeepSeek Harness"


def test_primary_harness_name_is_none_without_agent_markers():
    assert primary_harness_name({}) is None


@pytest.mark.parametrize(
    "env",
    [
        {"OPENCODE": "1"},
        {"OPENCODE_SESSION_ID": "session-1"},
        {"OPENCODE_PID": "123"},
        {"AI_AGENT": "opencode"},
    ],
)
def test_is_opencode_agent_accepts_opencode_markers(env):
    assert is_opencode_agent(env)


def test_is_opencode_agent_rejects_other_environments():
    assert not is_opencode_agent({})
    assert not is_opencode_agent({"CODEX_CI": "1"})
    assert not is_opencode_agent({"AI_AGENT": "not-opencode"})
