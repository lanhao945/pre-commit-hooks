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


def trailer_message(tmp_path, *trailers):
    lines = ["feat: add a file", ""] + list(trailers)
    return write_message(tmp_path, "\n".join(lines) + "\n")


def role_message(
    tmp_path,
    *roles,
    harness="OpenCode:deepseek-flash",
):
    return trailer_message(
        tmp_path,
        f"Assisted-by: {harness}",
        *(f"Assisted-Role: {role}" for role in roles),
    )


def test_no_assisted_role_passes(tmp_path, monkeypatch):
    message = write_message(tmp_path, "feat: add a file\n")
    root = tmp_path / "repo"
    write_owners(root, "/src/ @opencode/build\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 0


def test_body_like_role_does_not_trigger_check(tmp_path, monkeypatch):
    message = write_message(
        tmp_path,
        "feat: add a file\n\nAssisted-Role: build\nmore body\n",
    )
    root = tmp_path / "repo"
    write_owners(root, "/docs/ @opencode/explore\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 0


def test_empty_assisted_role_value_is_ignored(tmp_path, monkeypatch):
    message = trailer_message(
        tmp_path,
        "Assisted-by: OpenCode:deepseek-flash",
        "Assisted-Role:",
    )
    root = tmp_path / "repo"
    write_owners(root, "/docs/ @opencode/explore\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 0


def test_allowed_file_passes(tmp_path, monkeypatch):
    message = role_message(tmp_path, "build")
    root = tmp_path / "repo"
    write_owners(root, "/src/ @opencode/build\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 0


def test_disallowed_file_fails(tmp_path, monkeypatch, capsys):
    message = role_message(tmp_path, "build")
    root = tmp_path / "repo"
    write_owners(root, "/src/ @opencode/build\n")
    configure(monkeypatch, root, ["docs/b.md"])
    assert cli.main([str(message)]) == 1
    captured = capsys.readouterr()
    assert (
        'file "docs/b.md" is not allowed for agent "@opencode/build"'
        in captured.err
    )


def test_only_disallowed_files_are_reported(tmp_path, monkeypatch, capsys):
    message = role_message(tmp_path, "build")
    root = tmp_path / "repo"
    write_owners(root, "/src/ @opencode/build\n")
    configure(monkeypatch, root, ["src/a.py", "docs/b.md"])
    assert cli.main([str(message)]) == 1
    captured = capsys.readouterr()
    assert 'file "docs/b.md"' in captured.err
    assert 'file "src/a.py"' not in captured.err


def test_unknown_agent_fails(tmp_path, monkeypatch, capsys):
    message = role_message(tmp_path, "reviewer")
    root = tmp_path / "repo"
    write_owners(root, "/src/ @opencode/build\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 1
    captured = capsys.readouterr()
    assert "unauthorized agent: @opencode/reviewer" in captured.err


def test_missing_codeowners_passes(tmp_path, monkeypatch):
    message = role_message(tmp_path, "reviewer")
    root = tmp_path / "repo"
    root.mkdir()
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 0


def test_missing_codeowners_wins_over_missing_harness(tmp_path, monkeypatch):
    message = trailer_message(tmp_path, "Assisted-Role: build")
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
    assert "unauthorized agent: @opencode/build" in captured.err


def test_multiple_roles_must_all_be_listed(tmp_path, monkeypatch, capsys):
    message = role_message(tmp_path, "build", "reviewer")
    root = tmp_path / "repo"
    write_owners(root, "/src/ @opencode/build\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 1
    captured = capsys.readouterr()
    assert "unauthorized agent: @opencode/reviewer" in captured.err


def test_multiple_roles_all_must_cover_file(tmp_path, monkeypatch, capsys):
    message = role_message(tmp_path, "build", "reviewer")
    root = tmp_path / "repo"
    write_owners(
        root,
        "/src/ @opencode/build\n/docs/ @opencode/reviewer\n",
    )
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 1
    captured = capsys.readouterr()
    assert (
        'file "src/a.py" is not allowed for agent "@opencode/reviewer"'
        in captured.err
    )


def test_multiple_roles_all_present_in_effective_owners(tmp_path, monkeypatch):
    message = role_message(tmp_path, "build", "reviewer")
    root = tmp_path / "repo"
    write_owners(root, "/src/ @opencode/build @opencode/reviewer\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 0


def test_last_matching_rule_controls_subpath(tmp_path, monkeypatch, capsys):
    root = tmp_path / "repo"
    write_owners(
        root,
        "/src/ @opencode/build\n/src/secret/ @opencode/reviewer\n",
    )

    build_message = role_message(tmp_path, "build")
    configure(monkeypatch, root, ["src/secret/a.py"])
    assert cli.main([str(build_message)]) == 1
    captured = capsys.readouterr()
    assert (
        'file "src/secret/a.py" is not allowed for agent "@opencode/build"'
        in captured.err
    )

    reviewer_message = role_message(tmp_path, "reviewer")
    assert cli.main([str(reviewer_message)]) == 0


def test_role_with_slash_is_supported(tmp_path, monkeypatch):
    message = role_message(tmp_path, "team/reviewer")
    root = tmp_path / "repo"
    write_owners(root, "/src/ @opencode/team/reviewer\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 0


def test_regex_rule_is_supported(tmp_path, monkeypatch):
    message = role_message(tmp_path, "build")
    root = tmp_path / "repo"
    write_owners(root, r"re:^tests/.*\.py$ @opencode/build" + "\n")
    configure(monkeypatch, root, ["tests/a.py"])
    assert cli.main([str(message)]) == 0


def test_assisted_role_token_is_case_insensitive(tmp_path, monkeypatch):
    message = trailer_message(
        tmp_path,
        "Assisted-by: OpenCode:deepseek-flash",
        "assisted-role: build",
    )
    root = tmp_path / "repo"
    write_owners(root, "/src/ @opencode/build\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 0


def test_harness_without_model_is_supported(tmp_path, monkeypatch):
    message = trailer_message(
        tmp_path,
        "Assisted-by: OpenCode",
        "Assisted-Role: build",
    )
    root = tmp_path / "repo"
    write_owners(root, "/src/ @opencode/build\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 0


def test_dsh_harness_is_normalized(tmp_path, monkeypatch):
    message = role_message(tmp_path, "build", harness="DSH:deepseek-flash")
    root = tmp_path / "repo"
    write_owners(root, "/src/ @dsh/build\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 0


def test_harness_and_role_are_normalized(tmp_path, monkeypatch):
    message = trailer_message(
        tmp_path,
        "Assisted-by: Claude Code:claude-sonnet-4-6",
        "Assisted-Role: Build Agent",
    )
    root = tmp_path / "repo"
    write_owners(root, "/src/ @Claude_Code/Build_Agent\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 0


def test_missing_harness_fails(tmp_path, monkeypatch, capsys):
    message = trailer_message(tmp_path, "Assisted-Role: build")
    root = tmp_path / "repo"
    write_owners(root, "/src/ @opencode/build\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 1
    captured = capsys.readouterr()
    assert "missing harness in Assisted-by trailer" in captured.err


def test_multiple_harnesses_pass_when_any_matching_owner(tmp_path, monkeypatch):
    message = trailer_message(
        tmp_path,
        "Assisted-by: OpenCode:deepseek-flash",
        "Assisted-by: Codex:gpt-5",
        "Assisted-Role: build",
    )
    root = tmp_path / "repo"
    write_owners(root, "/src/ @opencode/build\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 0

    write_owners(root, "/src/ @codex/build\n")
    assert cli.main([str(message)]) == 0


def test_multiple_harnesses_fail_when_no_matching_owner(
    tmp_path,
    monkeypatch,
    capsys,
):
    message = trailer_message(
        tmp_path,
        "Assisted-by: OpenCode:deepseek-flash",
        "Assisted-by: Codex:gpt-5",
        "Assisted-Role: build",
    )
    root = tmp_path / "repo"
    write_owners(root, "/docs/ @opencode/build\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 1
    captured = capsys.readouterr()
    assert (
        'file "src/a.py" is not allowed for agent '
        '"@opencode/build" or "@codex/build"'
        in captured.err
    )


def test_multiple_harnesses_unauthorized_role_fails(
    tmp_path,
    monkeypatch,
    capsys,
):
    message = trailer_message(
        tmp_path,
        "Assisted-by: OpenCode:deepseek-flash",
        "Assisted-by: Codex:gpt-5",
        "Assisted-Role: reviewer",
    )
    root = tmp_path / "repo"
    write_owners(root, "/src/ @opencode/build\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 1
    captured = capsys.readouterr()
    assert (
        "unauthorized agent: @opencode/reviewer or @codex/reviewer"
        in captured.err
    )


def test_multiple_roles_can_match_different_harnesses(tmp_path, monkeypatch):
    message = trailer_message(
        tmp_path,
        "Assisted-by: OpenCode:deepseek-flash",
        "Assisted-by: Codex:gpt-5",
        "Assisted-Role: build",
        "Assisted-Role: researcher",
    )
    root = tmp_path / "repo"
    write_owners(root, "/src/ @opencode/build @codex/researcher\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 0


def test_multiple_roles_unauthorized_when_role_has_no_harness_owner(
    tmp_path,
    monkeypatch,
    capsys,
):
    message = trailer_message(
        tmp_path,
        "Assisted-by: OpenCode:deepseek-flash",
        "Assisted-by: Codex:gpt-5",
        "Assisted-Role: build",
        "Assisted-Role: researcher",
    )
    root = tmp_path / "repo"
    write_owners(root, "/src/ @opencode/build\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 1
    captured = capsys.readouterr()
    assert (
        "unauthorized agent: @opencode/researcher or @codex/researcher"
        in captured.err
    )


def test_per_file_existence_allows_different_harness_for_each_file(
    tmp_path,
    monkeypatch,
):
    message = trailer_message(
        tmp_path,
        "Assisted-by: OpenCode:deepseek-flash",
        "Assisted-by: Codex:gpt-5",
        "Assisted-Role: build",
    )
    root = tmp_path / "repo"
    write_owners(
        root,
        "/src/ @opencode/build\n/docs/ @codex/build\n",
    )
    configure(monkeypatch, root, ["src/a.py", "docs/b.md"])
    assert cli.main([str(message)]) == 0


def test_invalid_codeowners_returns_error(tmp_path, monkeypatch, capsys):
    message = role_message(tmp_path, "build")
    root = tmp_path / "repo"
    write_owners(root, "/src/ build\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 2
    captured = capsys.readouterr()
    assert "line 1" in captured.err


def test_old_owner_format_is_invalid(tmp_path, monkeypatch, capsys):
    message = role_message(tmp_path, "build")
    root = tmp_path / "repo"
    write_owners(root, "/src/ @build\n")
    configure(monkeypatch, root, ["src/a.py"])
    assert cli.main([str(message)]) == 2
    captured = capsys.readouterr()
    assert "@harness/role" in captured.err


def test_missing_message_file_returns_error(tmp_path, capsys):
    assert cli.main([str(tmp_path / "missing")]) == 2
    captured = capsys.readouterr()
    assert "does not exist" in captured.err
