from __future__ import annotations

from pre_commit_hooks.add_assisted_by.cli import main


def message_file(tmp_path, text):
    path = tmp_path / "COMMIT_EDITMSG"
    path.write_text(text, encoding="utf-8")
    return path


def test_no_agent_environment_skips_even_with_plugin_variables(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={
            "OPENCODE_MODEL": "deepseek-flash",
            "CODEX_MODEL": "gpt-5",
            "AGENT_MODEL": "generic-model",
            "OPENCODE_ROLE": "build",
            "CODEX_ROLE": "reviewer",
            "CLAUDE_ROLE": "reviewer",
        },
    ) == 0
    assert path.read_text(encoding="utf-8") == "feat: add a file\n"


def test_single_harness_adds_harness_only_trailer(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={
            "CODEX_CI": "1",
            "CODEX_MODEL": "gpt 5:preview",
            "AGENT_MODEL": "generic-model",
        },
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: Codex\n"
    )


def test_multiple_harnesses_add_all_trailers_in_detection_order(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={
            "DSH_SHELL": "1",
            "CODEX_CI": "1",
            "OPENCODE": "1",
            "CLAUDECODE": "1",
            "OPENCODE_MODEL": "opencode-model",
            "CODEX_MODEL": "codex-model",
        },
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\n"
        "Assisted-by: Claude Code\n"
        "Assisted-by: OpenCode\n"
        "Assisted-by: Codex\n"
        "Assisted-by: DSH\n"
    )


def test_existing_same_harness_is_preserved_without_duplicate(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: Codex:old-model\n",
    )
    assert main([str(path)], env={"CODEX_CI": "1"}) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: Codex:old-model\n"
    )


def test_existing_normalized_harness_is_preserved(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nassisted-by: claude_code\n",
    )
    assert main([str(path)], env={"CLAUDECODE": "1"}) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nassisted-by: claude_code\n"
    )


def test_partial_chain_appends_only_missing_harnesses(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: OpenCode\n",
    )
    assert main(
        [str(path)],
        env={"OPENCODE": "1", "CODEX_CI": "1", "DSH_SHELL": "1"},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: OpenCode\n"
        "Assisted-by: Codex\n"
        "Assisted-by: DSH\n"
    )


def test_body_like_trailer_is_not_counted(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: Codex\nmore body\n",
    )
    assert main([str(path)], env={"CODEX_CI": "1"}) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: Codex\nmore body\n\n"
        "Assisted-by: Codex\n"
    )


def test_missing_message_file_is_an_error_in_agent_environment(tmp_path, capsys):
    assert main([str(tmp_path / "missing")], env={"CODEX_CI": "1"}) == 2
    captured = capsys.readouterr()
    assert "does not exist" in captured.err


def test_missing_message_file_is_skipped_without_agent_environment(tmp_path):
    assert main([str(tmp_path / "missing")], env={}) == 0
