from __future__ import annotations

from pre_commit_hooks.add_assisted_by.cli import main


def message_file(tmp_path, text):
    path = tmp_path / "COMMIT_EDITMSG"
    path.write_text(text, encoding="utf-8")
    return path


def test_no_agent_environment_leaves_message_untouched(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main([str(path)], env={}) == 0
    assert path.read_text(encoding="utf-8") == "feat: add a file\n"


def test_agent_environment_adds_trailer_with_model(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={"OPENCODE": "1", "AGENT_MODEL": "DeepSeek V4.1 Flash"},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: OpenCode:DeepSeek-V4.1-Flash\n"
    )


def test_codex_harness_is_used(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={"CODEX_CI": "1", "AGENT_MODEL": "gpt-5"},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: Codex:gpt-5\n"
    )


def test_dsh_harness_is_not_renamed(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={"DSH_SHELL": "1", "AGENT_MODEL": "deepseek-flash"},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: DSH:deepseek-flash\n"
    )


def test_missing_agent_model_adds_harness_only(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main([str(path)], env={"OPENCODE": "1"}) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: OpenCode\n"
    )


def test_blank_agent_model_adds_harness_only(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={"OPENCODE": "1", "AGENT_MODEL": "   "},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: OpenCode\n"
    )


def test_colon_in_model_is_sanitized(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={"OPENCODE": "1", "AGENT_MODEL": "llama3:8b"},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: OpenCode:llama3-8b\n"
    )


def test_existing_complete_trailer_is_left_alone(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: Codex:gpt-5\n",
    )
    assert main(
        [str(path)],
        env={"OPENCODE": "1", "AGENT_MODEL": "deepseek-flash"},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: Codex:gpt-5\n"
    )


def test_existing_agent_prefix_is_completed(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: Claude Code\n",
    )
    assert main(
        [str(path)],
        env={"OPENCODE": "1", "AGENT_MODEL": "deepseek-flash"},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: Claude Code:deepseek-flash\n"
    )


def test_missing_message_file_is_an_error(tmp_path, capsys):
    assert main(
        [str(tmp_path / "missing")],
        env={"OPENCODE": "1", "AGENT_MODEL": "deepseek-flash"},
    ) == 2
    captured = capsys.readouterr()
    assert "does not exist" in captured.err
