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


def test_no_agent_environment_ignores_missing_message_file(tmp_path):
    assert main([str(tmp_path / "missing")], env={}) == 0


def test_agent_environment_requires_matching_trailer(tmp_path, capsys):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main([str(path)], env={"CLAUDECODE": "1"}) == 1
    captured = capsys.readouterr()
    assert "Claude Code" in captured.err
    assert "has no Assisted-by trailer" in captured.err
    assert "Assisted-by: Claude Code" in captured.err


def test_agent_environment_accepts_matching_trailer(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: Claude Code\n",
    )
    assert main([str(path)], env={"CLAUDECODE": "1"}) == 0


def test_only_unrelated_harness_trailer_is_rejected(tmp_path, capsys):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: Codex\n",
    )
    assert main([str(path)], env={"CLAUDECODE": "1"}) == 1
    captured = capsys.readouterr()
    assert "missing Assisted-by trailer" in captured.err
    assert "Claude Code" in captured.err
    assert "Assisted-by: Claude Code" in captured.err


def test_multiple_agents_require_every_matching_trailer(tmp_path, capsys):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: Claude Code\nAssisted-by: Codex\n",
    )
    env = {
        "CLAUDECODE": "1",
        "OPENCODE": "1",
        "CODEX_CI": "1",
    }
    assert main([str(path)], env=env) == 1
    captured = capsys.readouterr()
    assert "Claude Code" in captured.err
    assert "OpenCode" in captured.err
    assert "Codex" in captured.err
    assert "Assisted-by: OpenCode" in captured.err


def test_multiple_agents_accept_complete_chain_in_any_order(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: Codex\n"
        "Assisted-by: OpenCode\nAssisted-by: Claude Code\n",
    )
    env = {
        "CLAUDECODE": "1",
        "OPENCODE": "1",
        "CODEX_CI": "1",
    }
    assert main([str(path)], env=env) == 0


def test_multiple_agents_report_every_missing_harness(tmp_path, capsys):
    path = message_file(tmp_path, "feat: add a file\n")
    env = {
        "CLAUDECODE": "1",
        "OPENCODE": "1",
        "CODEX_CI": "1",
    }
    assert main([str(path)], env=env) == 1
    captured = capsys.readouterr()
    assert "Claude Code" in captured.err
    assert "OpenCode" in captured.err
    assert "Codex" in captured.err


def test_extra_assisted_by_entries_are_allowed(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: Claude Code\n"
        "Assisted-by: Human reviewer\n"
        "Assisted-by: Codex:gpt-5\n",
    )
    env = {"CLAUDECODE": "1", "CODEX_CI": "1"}
    assert main([str(path)], env=env) == 0


def test_token_and_harness_matching_are_normalized(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nassisted-by: claude_code\n",
    )
    assert main([str(path)], env={"CLAUDECODE": "1"}) == 0

    path.write_text(
        "feat: add a file\n\nAssisted-by:   Claude   Code\n",
        encoding="utf-8",
    )
    assert main([str(path)], env={"CLAUDECODE": "1"}) == 0


def test_legacy_harness_model_suffix_satisfies_harness(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: codex:gpt-5\n",
    )
    assert main([str(path)], env={"CODEX_CI": "1"}) == 0


def test_empty_trailer_is_invalid(tmp_path, capsys):
    path = message_file(tmp_path, "feat: add a file\n\nAssisted-by:\n")
    assert main([str(path)], env={"CLAUDECODE": "1"}) == 1
    captured = capsys.readouterr()
    assert "value is empty" in captured.err


def test_empty_trailer_is_invalid_even_when_required_entry_exists(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: Claude Code\nAssisted-by:\n",
    )
    assert main([str(path)], env={"CLAUDECODE": "1"}) == 1


def test_assisted_by_in_body_is_not_a_trailer(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: Claude Code\nmore body\n",
    )
    assert main([str(path)], env={"CLAUDECODE": "1"}) == 1


def test_malformed_trailer_without_agent_environment_is_ignored(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n\nAssisted-by:\n")
    assert main([str(path)], env={}) == 0


def test_missing_message_file_is_an_error(tmp_path, capsys):
    assert main([str(tmp_path / "missing")], env={"CLAUDECODE": "1"}) == 2
    captured = capsys.readouterr()
    assert "does not exist" in captured.err
