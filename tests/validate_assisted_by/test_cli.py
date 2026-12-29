from __future__ import annotations

from pre_commit_hooks.validate_assisted_by.cli import main


def message_file(tmp_path, text):
    path = tmp_path / "COMMIT_EDITMSG"
    path.write_text(text, encoding="utf-8")
    return path


def test_no_agent_environment_passes_without_trailer(tmp_path, capsys):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main([str(path)], env={}) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_agent_environment_requires_trailer(tmp_path, capsys):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main([str(path)], env={"CLAUDECODE": "1"}) == 1
    captured = capsys.readouterr()
    assert "Claude Code" in captured.err
    assert "has no Assisted-by trailer" in captured.err
    assert "Assisted-by: Claude Code" in captured.err


def test_agent_environment_accepts_freeform_trailer(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: generic LLM chatbot\n",
    )
    assert main([str(path)], env={"OPENCODE": "1"}) == 0


def test_agent_model_format_rejects_freeform_value(tmp_path, capsys):
    path = message_file(tmp_path, "feat: add a file\n\nAssisted-by: Claude Code\n")
    assert main(["--format", "agent-model", str(path)], env={"CODEX_CI": "1"}) == 1
    captured = capsys.readouterr()
    assert "invalid Assisted-by trailer" in captured.err
    assert "Claude Code:claude-sonnet-4-6" in captured.err


def test_agent_model_format_accepts_agent_and_model(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: Claude Code:claude-sonnet-4-6\n",
    )
    assert main(["--format", "agent-model", str(path)], env={"CODEX_CI": "1"}) == 0


def test_empty_trailer_is_invalid(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n\nAssisted-by:\n")
    assert main([str(path)], env={"CLAUDECODE": "1"}) == 1


def test_every_assisted_by_trailer_must_be_valid(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: Claude Code\nAssisted-by:\n",
    )
    assert main([str(path)], env={"CLAUDECODE": "1"}) == 1


def test_trailer_key_is_case_insensitive(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n\nassisted-by: Claude Code\n")
    assert main([str(path)], env={"CLAUDECODE": "1"}) == 0


def test_assisted_by_in_body_is_not_a_trailer(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: Claude Code\nmore body\n",
    )
    assert main([str(path)], env={"CLAUDECODE": "1"}) == 1


def test_malformed_trailer_without_agent_environment_is_ignored(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n\nAssisted-by:\n")
    assert main([str(path)], env={}) == 0


def test_multiple_agents_are_listed(tmp_path, capsys):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={"CLAUDECODE": "1", "OPENCODE": "1", "CODEX_SESSION_ID": "s"},
    ) == 1
    captured = capsys.readouterr()
    assert "Claude Code" in captured.err
    assert "OpenCode" in captured.err
    assert "Codex" in captured.err


def test_missing_message_file_is_an_error(tmp_path, capsys):
    assert main([str(tmp_path / "missing")], env={"CLAUDECODE": "1"}) == 2
    captured = capsys.readouterr()
    assert "does not exist" in captured.err
