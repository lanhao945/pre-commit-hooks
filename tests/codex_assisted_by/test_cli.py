from __future__ import annotations

from pre_commit_hooks.codex_assisted_by.cli import main


def message_file(tmp_path, text):
    path = tmp_path / "COMMIT_EDITMSG"
    path.write_text(text, encoding="utf-8")
    return path


def test_no_codex_environment_skips_even_with_model_env(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={"CODEX_MODEL": "gpt-5", "OPENCODE_MODEL": "deepseek-flash"},
    ) == 0
    assert path.read_text(encoding="utf-8") == "feat: add a file\n"


def test_codex_marker_without_model_env_adds_harness_only(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main([str(path)], env={"CODEX_CI": "1"}) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: Codex\n"
    )


def test_codex_model_is_sanitized(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={
            "CODEX_THREAD_ID": "thread-1",
            "CODEX_MODEL": "gpt 5:preview",
        },
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: Codex:gpt-5-preview\n"
    )


def test_generic_agent_model_is_not_used(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={
            "CODEX_SESSION_ID": "session-1",
            "AGENT_MODEL": "deepseek-flash",
        },
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: Codex\n"
    )


def test_existing_complete_same_harness_is_preserved(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: Codex:old-model\n",
    )
    assert main(
        [str(path)],
        env={"CODEX_CI": "1", "CODEX_MODEL": "gpt-5"},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: Codex:old-model\n"
    )


def test_existing_same_harness_without_model_is_completed(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nassisted-by: codex\n",
    )
    assert main(
        [str(path)],
        env={"CODEX_CI": "1", "CODEX_MODEL": "gpt-5"},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nassisted-by: codex:gpt-5\n"
    )


def test_existing_different_harness_is_preserved_and_new_appended(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-by: OpenCode:deepseek-flash\n",
    )
    assert main(
        [str(path)],
        env={"CODEX_CI": "1", "CODEX_MODEL": "gpt-5"},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-by: OpenCode:deepseek-flash\n"
        "Assisted-by: Codex:gpt-5\n"
    )


def test_missing_message_file_is_an_error(tmp_path, capsys):
    assert main(
        [str(tmp_path / "missing")],
        env={"CODEX_CI": "1", "CODEX_MODEL": "gpt-5"},
    ) == 2
    captured = capsys.readouterr()
    assert "does not exist" in captured.err


def test_missing_message_file_is_skipped_without_codex_env(tmp_path):
    assert main([str(tmp_path / "missing")], env={}) == 0
