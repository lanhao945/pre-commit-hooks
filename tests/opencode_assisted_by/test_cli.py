from __future__ import annotations

from pre_commit_hooks.opencode_assisted_by.cli import main


def message_file(tmp_path, text):
    path = tmp_path / "COMMIT_EDITMSG"
    path.write_text(text, encoding="utf-8")
    return path


def test_no_opencode_environment_skips_even_with_model_env(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={"OPENCODE_MODEL": "deepseek-flash", "CODEX_MODEL": "gpt-5"},
    ) == 0
    assert path.read_text(encoding="utf-8") == "feat: add a file\n"


def test_opencode_marker_without_model_env_adds_harness_only(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main([str(path)], env={"OPENCODE": "1"}) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: OpenCode\n"
    )


def test_blank_model_env_adds_harness_only(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={"OPENCODE": "1", "OPENCODE_MODEL": "   "},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: OpenCode\n"
    )


def test_opencode_model_is_sanitized(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={
            "OPENCODE_SESSION_ID": "session-1",
            "OPENCODE_MODEL": "DeepSeek V4.1:Flash",
        },
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: OpenCode:DeepSeek-V4.1-Flash\n"
    )


def test_generic_agent_model_is_not_used(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={
            "OPENCODE": "1",
            "AGENT_MODEL": "deepseek-flash",
            "CODEX_MODEL": "gpt-5",
        },
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: OpenCode\n"
    )


def test_existing_complete_same_harness_is_preserved(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: OpenCode:old-model\n",
    )
    assert main(
        [str(path)],
        env={"OPENCODE": "1", "OPENCODE_MODEL": "deepseek-flash"},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: OpenCode:old-model\n"
    )


def test_existing_same_harness_without_model_is_completed(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nassisted-by: opencode\n",
    )
    assert main(
        [str(path)],
        env={"OPENCODE": "1", "OPENCODE_MODEL": "deepseek-flash"},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nassisted-by: opencode:deepseek-flash\n"
    )


def test_existing_different_harness_is_preserved_and_new_appended(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: Codex:gpt-5\n",
    )
    assert main(
        [str(path)],
        env={"OPENCODE": "1", "OPENCODE_MODEL": "deepseek-flash"},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: Codex:gpt-5\n"
        "Assisted-by: OpenCode:deepseek-flash\n"
    )


def test_missing_message_file_is_an_error(tmp_path, capsys):
    assert main(
        [str(tmp_path / "missing")],
        env={"OPENCODE": "1", "OPENCODE_MODEL": "deepseek-flash"},
    ) == 2
    captured = capsys.readouterr()
    assert "does not exist" in captured.err


def test_missing_message_file_is_skipped_without_opencode_env(tmp_path):
    assert main([str(tmp_path / "missing")], env={}) == 0
