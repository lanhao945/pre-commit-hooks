from __future__ import annotations

import pytest

from pre_commit_hooks.common.agents import MARKERS, detect_agents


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
def test_native_markers_are_detected(env, agent):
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
        {"AGENT_MODEL": "gpt-5"},
        {"OPENCODE_MODEL": "deepseek-flash"},
        {"CODEX_MODEL": "gpt-5"},
        {"OPENCODE_ROLE": "build"},
        {"CODEX_ROLE": "reviewer"},
        {"CLAUDE_ROLE": "reviewer"},
    ],
)
def test_non_markers_and_plugin_variables_are_not_detected(env):
    assert detect_agents(env) == []


def test_true_values_are_case_insensitive():
    assert [item.name for item in detect_agents({"OPENCODE": " TRUE "})] == [
        "OpenCode"
    ]


def test_multiple_markers_for_one_harness_are_collapsed():
    detected = detect_agents(
        {
            "OPENCODE": "1",
            "OPENCODE_SESSION_ID": "session-1",
            "OPENCODE_PID": "123",
            "AI_AGENT": "opencode",
        }
    )
    assert [item.name for item in detected] == ["OpenCode"]
    assert detected[0].markers == (
        "OPENCODE",
        "OPENCODE_SESSION_ID",
        "OPENCODE_PID",
        "AI_AGENT",
    )


def test_all_detected_harnesses_are_reported_in_registry_order():
    detected = detect_agents(
        {
            "DSH_SHELL": "1",
            "CODEX_CI": "1",
            "OPENCODE": "1",
            "CLAUDECODE": "1",
        }
    )
    assert [item.name for item in detected] == [
        "Claude Code",
        "OpenCode",
        "Codex",
        "DSH",
    ]
    assert detected[0].markers == ("CLAUDECODE",)


def test_marker_registry_has_no_model_or_role_variables():
    plugin_variables = {
        "AGENT_MODEL",
        "OPENCODE_MODEL",
        "CODEX_MODEL",
        "CLAUDE_MODEL",
        "OPENCODE_ROLE",
        "CODEX_ROLE",
        "CLAUDE_ROLE",
    }
    assert {marker.variable for marker in MARKERS}.isdisjoint(plugin_variables)
