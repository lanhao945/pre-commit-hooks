from __future__ import annotations

from pre_commit_hooks.claude_assisted_by.cli import main


def message_file(tmp_path, text):
    path = tmp_path / "COMMIT_EDITMSG"
    path.write_text(text, encoding="utf-8")
    return path


def test_no_claude_environment_skips_even_with_model_env(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={"CLAUDE_MODEL": "claude-sonnet-5", "OPENCODE_MODEL": "deepseek-flash"},
    ) == 0
    assert path.read_text(encoding="utf-8") == "feat: add a file\n"


def test_claude_marker_adds_harness_only(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main([str(path)], env={"CLAUDECODE": "1"}) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: Claude Code\n"
    )


def test_child_session_marker_adds_harness_only(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main([str(path)], env={"CLAUDE_CODE_CHILD_SESSION": "1"}) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: Claude Code\n"
    )


def test_model_env_is_never_read(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={
            "CLAUDECODE": "1",
            "CLAUDE_MODEL": "claude-sonnet-5",
            "AGENT_MODEL": "deepseek-flash",
            "CODEX_MODEL": "gpt-5",
        },
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: Claude Code\n"
    )


def test_existing_complete_same_harness_is_preserved(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: Claude Code:claude-sonnet-5\n",
    )
    assert main([str(path)], env={"CLAUDECODE": "1"}) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: Claude Code:claude-sonnet-5\n"
    )


def test_existing_same_harness_is_not_duplicated(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nassisted-by: claude code\n",
    )
    assert main([str(path)], env={"CLAUDECODE": "1"}) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nassisted-by: claude code\n"
    )


def test_existing_different_harness_is_preserved_and_new_appended(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: Codex:gpt-5\n",
    )
    assert main([str(path)], env={"CLAUDECODE": "1"}) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: Codex:gpt-5\n"
        "Assisted-by: Claude Code\n"
    )


def test_missing_message_file_is_an_error(tmp_path, capsys):
    assert main(
        [str(tmp_path / "missing")],
        env={"CLAUDECODE": "1"},
    ) == 2
    captured = capsys.readouterr()
    assert "does not exist" in captured.err


def test_missing_message_file_is_skipped_without_claude_env(tmp_path):
    assert main([str(tmp_path / "missing")], env={}) == 0
