from __future__ import annotations

from pre_commit_hooks.codex_assisted_role.cli import main


def message_file(tmp_path, text):
    path = tmp_path / "COMMIT_EDITMSG"
    path.write_text(text, encoding="utf-8")
    return path


def test_no_codex_environment_skips_even_with_role_env(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main([str(path)], env={"CODEX_ROLE": "researcher"}) == 0
    assert path.read_text(encoding="utf-8") == "feat: add a file\n"


def test_codex_marker_without_role_env_skips(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main([str(path)], env={"CODEX_CI": "1"}) == 0
    assert path.read_text(encoding="utf-8") == "feat: add a file\n"


def test_blank_role_env_skips(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={"CODEX_SESSION_ID": "session-1", "CODEX_ROLE": "   "},
    ) == 0
    assert path.read_text(encoding="utf-8") == "feat: add a file\n"


def test_non_codex_marker_skips(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={"OPENCODE": "1", "CODEX_ROLE": "researcher"},
    ) == 0
    assert path.read_text(encoding="utf-8") == "feat: add a file\n"


def test_adds_assisted_role_for_codex_agent(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={"CODEX_CI": "1", "CODEX_ROLE": "researcher"},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-Role: researcher\n"
    )


def test_role_env_is_trimmed(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={"CODEX_THREAD_ID": "thread-1", "CODEX_ROLE": "  reviewer  "},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-Role: reviewer\n"
    )


def test_custom_role_id_is_written_verbatim(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={"CODEX_CI": "1", "CODEX_ROLE": "team/reviewer"},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-Role: team/reviewer\n"
    )


def test_existing_different_role_is_preserved_and_new_appended(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-Role: reviewer\n",
    )
    assert main(
        [str(path)],
        env={"CODEX_CI": "1", "CODEX_ROLE": "researcher"},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-Role: reviewer\n"
        "Assisted-Role: researcher\n"
    )


def test_existing_same_role_is_deduplicated(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-Role: researcher\n",
    )
    assert main(
        [str(path)],
        env={"CODEX_CI": "1", "CODEX_ROLE": "researcher"},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-Role: researcher\n"
    )


def test_existing_same_role_with_different_normalization_is_deduplicated(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nassisted-role: Reviewer Agent\n",
    )
    assert main(
        [str(path)],
        env={"CODEX_CI": "1", "CODEX_ROLE": "reviewer_agent"},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nassisted-role: Reviewer Agent\n"
    )


def test_existing_assisted_role_token_is_case_insensitive(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nASSISTED-ROLE: reviewer\n",
    )
    assert main(
        [str(path)],
        env={"CODEX_CI": "1", "CODEX_ROLE": "researcher"},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nASSISTED-ROLE: reviewer\n"
        "Assisted-Role: researcher\n"
    )


def test_other_trailers_are_preserved(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nCo-Authored-By: A <a@example.com>\n",
    )
    assert main(
        [str(path)],
        env={"CODEX_CI": "1", "CODEX_ROLE": "researcher"},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nCo-Authored-By: A <a@example.com>\n"
        "Assisted-Role: researcher\n"
    )


def test_body_like_trailer_does_not_count_as_existing(tmp_path):
    path = message_file(
        tmp_path,
        "feat: add a file\n\nAssisted-Role: body\nmore body\n",
    )
    assert main(
        [str(path)],
        env={"CODEX_CI": "1", "CODEX_ROLE": "researcher"},
    ) == 0
    assert path.read_text(encoding="utf-8") == (
        "feat: add a file\n\nAssisted-Role: body\nmore body\n\n"
        "Assisted-Role: researcher\n"
    )


def test_role_env_with_control_character_is_ignored(tmp_path):
    path = message_file(tmp_path, "feat: add a file\n")
    assert main(
        [str(path)],
        env={"CODEX_CI": "1", "CODEX_ROLE": "build\nnext"},
    ) == 0
    assert path.read_text(encoding="utf-8") == "feat: add a file\n"


def test_missing_message_file_is_an_error(tmp_path, capsys):
    assert main(
        [str(tmp_path / "missing")],
        env={"CODEX_CI": "1", "CODEX_ROLE": "researcher"},
    ) == 2
    captured = capsys.readouterr()
    assert "does not exist" in captured.err


def test_missing_message_file_is_skipped_without_codex_env(tmp_path):
    assert main([str(tmp_path / "missing")], env={}) == 0
