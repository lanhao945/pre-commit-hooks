from __future__ import annotations

from pre_commit_hooks.validate_assisted_role_owners import cli


def write_message(tmp_path, text):
    path = tmp_path / "COMMIT_EDITMSG"
    path.write_text(text, encoding="utf-8")
    return path


def write_owners(root, text):
    path = root / ".agents" / "CODEOWNERS"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def configure(monkeypatch, root, files):
    monkeypatch.setattr(cli, "_find_repo_root", lambda: root)
    monkeypatch.setattr(cli, "_staged_paths", lambda repo_root: list(files))


def role_message(tmp_path, *roles):
    lines = ["feat: add a file", ""] + [
        f"Assisted-Role: {role}" for role in roles
    ]
    return write_message(tmp_path, "\n".join(lines) + "\n")


def test_no_assisted_role_passes(tmp_path, monkeypatch):
    message = write_message(tmp_path, "feat: add a file\n")
    root = tmp_path / "repo"
    write_owners(root, "/src/ @build\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 0


def test_body_like_role_does_not_trigger_check(tmp_path, monkeypatch):
    message = write_message(
        tmp_path,
        "feat: add a file\n\nAssisted-Role: build\nmore body\n",
    )
    root = tmp_path / "repo"
    write_owners(root, "/docs/ @explore\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 0


def test_empty_assisted_role_value_is_ignored(tmp_path, monkeypatch):
    message = write_message(
        tmp_path,
        "feat: add a file\n\nAssisted-Role:\n",
    )
    root = tmp_path / "repo"
    write_owners(root, "/docs/ @explore\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 0


def test_allowed_file_passes(tmp_path, monkeypatch):
    message = role_message(tmp_path, "build")
    root = tmp_path / "repo"
    write_owners(root, "/src/ @build\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 0


def test_disallowed_file_fails(tmp_path, monkeypatch, capsys):
    message = role_message(tmp_path, "build")
    root = tmp_path / "repo"
    write_owners(root, "/src/ @build\n")
    configure(monkeypatch, root, ["docs/b.md"])
    assert cli.main([str(message)]) == 1
    captured = capsys.readouterr()
    assert 'file "docs/b.md" is not allowed for agent "build"' in captured.err


def test_only_disallowed_files_are_reported(tmp_path, monkeypatch, capsys):
    message = role_message(tmp_path, "build")
    root = tmp_path / "repo"
    write_owners(root, "/src/ @build\n")
    configure(monkeypatch, root, ["src/a.py", "docs/b.md"])
    assert cli.main([str(message)]) == 1
    captured = capsys.readouterr()
    assert 'file "docs/b.md"' in captured.err
    assert 'file "src/a.py"' not in captured.err


def test_unknown_agent_fails(tmp_path, monkeypatch, capsys):
    message = role_message(tmp_path, "reviewer")
    root = tmp_path / "repo"
    write_owners(root, "/src/ @build\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 1
    captured = capsys.readouterr()
    assert "unauthorized agent: reviewer" in captured.err


def test_missing_codeowners_passes(tmp_path, monkeypatch):
    message = role_message(tmp_path, "reviewer")
    root = tmp_path / "repo"
    root.mkdir()
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 0


def test_empty_codeowners_makes_agent_unauthorized(tmp_path, monkeypatch, capsys):
    message = role_message(tmp_path, "build")
    root = tmp_path / "repo"
    write_owners(root, "")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 1
    captured = capsys.readouterr()
    assert "unauthorized agent: build" in captured.err


def test_multiple_roles_must_all_be_listed(tmp_path, monkeypatch, capsys):
    message = role_message(tmp_path, "build", "reviewer")
    root = tmp_path / "repo"
    write_owners(root, "/src/ @build\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 1
    captured = capsys.readouterr()
    assert "unauthorized agent: reviewer" in captured.err


def test_multiple_roles_all_must_cover_file(tmp_path, monkeypatch, capsys):
    message = role_message(tmp_path, "build", "reviewer")
    root = tmp_path / "repo"
    write_owners(root, "/src/ @build\n/docs/ @reviewer\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 1
    captured = capsys.readouterr()
    assert 'file "src/a.py" is not allowed for agent "reviewer"' in captured.err


def test_multiple_roles_all_present_in_effective_owners(tmp_path, monkeypatch):
    message = role_message(tmp_path, "build", "reviewer")
    root = tmp_path / "repo"
    write_owners(root, "/src/ @build @reviewer\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 0


def test_last_matching_rule_controls_subpath(tmp_path, monkeypatch, capsys):
    root = tmp_path / "repo"
    write_owners(root, "/src/ @build\n/src/secret/ @reviewer\n")

    build_message = role_message(tmp_path, "build")
    configure(monkeypatch, root, ["src/secret/a.py"])
    assert cli.main([str(build_message)]) == 1
    captured = capsys.readouterr()
    assert 'file "src/secret/a.py" is not allowed for agent "build"' in captured.err

    reviewer_message = role_message(tmp_path, "reviewer")
    assert cli.main([str(reviewer_message)]) == 0


def test_team_like_agent_id_is_supported(tmp_path, monkeypatch):
    message = role_message(tmp_path, "team/reviewer")
    root = tmp_path / "repo"
    write_owners(root, "/src/ @team/reviewer\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 0


def test_regex_rule_is_supported(tmp_path, monkeypatch):
    message = role_message(tmp_path, "build")
    root = tmp_path / "repo"
    write_owners(root, r"re:^tests/.*\.py$ @build" + "\n")
    configure(monkeypatch, root, ["tests/a.py"])
    assert cli.main([str(message)]) == 0


def test_assisted_role_token_is_case_insensitive(tmp_path, monkeypatch):
    message = write_message(
        tmp_path,
        "feat: add a file\n\nassisted-role: build\n",
    )
    root = tmp_path / "repo"
    write_owners(root, "/src/ @build\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 0


def test_invalid_codeowners_returns_error(tmp_path, monkeypatch, capsys):
    message = role_message(tmp_path, "build")
    root = tmp_path / "repo"
    write_owners(root, "/src/ build\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 2
    captured = capsys.readouterr()
    assert "line 1" in captured.err


def test_missing_message_file_returns_error(tmp_path, capsys):
    assert cli.main([str(tmp_path / "missing")]) == 2
    captured = capsys.readouterr()
    assert "does not exist" in captured.err
