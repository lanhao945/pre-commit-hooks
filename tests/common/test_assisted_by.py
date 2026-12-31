from __future__ import annotations

from pre_commit_hooks.common.assisted_by import (
    ensure_assisted_by,
    harness_from_assisted_by,
    matches_harness,
)


def write_message(tmp_path, text):
    path = tmp_path / "COMMIT_EDITMSG"
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write(text)
    return path


def test_harness_from_assisted_by_uses_harness_prefix():
    assert harness_from_assisted_by("Codex") == "Codex"
    assert harness_from_assisted_by("Claude Code:claude-sonnet") == "Claude Code"
    assert harness_from_assisted_by("  OpenCode : model  ") == "OpenCode"
    assert harness_from_assisted_by(":model") == ""


def test_matches_harness_normalizes_case_and_whitespace():
    assert matches_harness("OpenCode", "OpenCode")
    assert matches_harness("opencode", "OpenCode")
    assert matches_harness("claude_code", "Claude Code")
    assert matches_harness("Claude   Code", "Claude Code")
    assert matches_harness("Codex:gpt-5", "Codex")


def test_matches_harness_rejects_other_or_empty_values():
    assert not matches_harness("OpenCode", "Codex")
    assert not matches_harness("", "OpenCode")
    assert not matches_harness(":gpt-5", "OpenCode")


def test_ensure_assisted_by_adds_harness_only_trailer(tmp_path):
    path = write_message(tmp_path, "feat: x\n")
    assert ensure_assisted_by(path, ["OpenCode"]) is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: OpenCode\n"
    )


def test_ensure_assisted_by_adds_every_harness_in_order(tmp_path):
    path = write_message(tmp_path, "feat: x\n")
    assert ensure_assisted_by(
        path,
        ["Claude Code", "OpenCode", "Codex", "DSH"],
    ) is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\n"
        "Assisted-by: Claude Code\n"
        "Assisted-by: OpenCode\n"
        "Assisted-by: Codex\n"
        "Assisted-by: DSH\n"
    )


def test_ensure_assisted_by_does_not_modify_without_harnesses(tmp_path):
    path = write_message(tmp_path, "feat: x\n")
    assert ensure_assisted_by(path, []) is False
    assert path.read_text(encoding="utf-8") == "feat: x\n"


def test_ensure_assisted_by_skips_existing_normalized_harness(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\n\nassisted-by: opencode\n",
    )
    assert ensure_assisted_by(path, ["OpenCode"]) is False
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nassisted-by: opencode\n"
    )


def test_ensure_assisted_by_preserves_existing_model_suffix(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\n\nAssisted-by: OpenCode:old-model\n",
    )
    assert ensure_assisted_by(path, ["OpenCode"]) is False
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: OpenCode:old-model\n"
    )


def test_ensure_assisted_by_adds_only_missing_harnesses(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\n\nAssisted-by: Codex:gpt-5\nCo-Authored-By: A\n",
    )
    assert ensure_assisted_by(path, ["OpenCode", "Codex", "DSH"]) is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: Codex:gpt-5\nCo-Authored-By: A\n"
        "Assisted-by: OpenCode\n"
        "Assisted-by: DSH\n"
    )


def test_ensure_assisted_by_does_not_duplicate_existing_harness(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\n\nAssisted-by: OpenCode\nAssisted-by: OpenCode\n",
    )
    assert ensure_assisted_by(path, ["OpenCode", "Codex"]) is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: OpenCode\nAssisted-by: OpenCode\n"
        "Assisted-by: Codex\n"
    )


def test_ensure_assisted_by_ignores_empty_and_unrelated_values(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\n\nAssisted-by:\nAssisted-by: Generic Tool\n",
    )
    assert ensure_assisted_by(path, ["OpenCode"]) is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: \nAssisted-by: Generic Tool\n"
        "Assisted-by: OpenCode\n"
    )


def test_ensure_assisted_by_ignores_body_like_trailer(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\n\nAssisted-by: OpenCode\nmore body\n",
    )
    assert ensure_assisted_by(path, ["OpenCode"]) is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: OpenCode\nmore body\n\n"
        "Assisted-by: OpenCode\n"
    )


def test_ensure_assisted_by_preserves_divider_content(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\n\nAssisted-by: OpenCode\n---\nAssisted-by: Other\n",
    )
    assert ensure_assisted_by(path, ["OpenCode", "Codex"]) is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: OpenCode\nAssisted-by: Codex\n"
        "---\nAssisted-by: Other\n"
    )


def test_ensure_assisted_by_preserves_crlf_for_multiple_appends(tmp_path):
    path = write_message(tmp_path, "feat: x\r\n\r\nbody\r\n")
    assert ensure_assisted_by(path, ["OpenCode", "Codex"]) is True
    assert path.read_bytes().decode("utf-8") == (
        "feat: x\r\n\r\nbody\r\n\r\n"
        "Assisted-by: OpenCode\r\n"
        "Assisted-by: Codex\r\n"
    )


def test_ensure_assisted_by_inserts_before_trailing_comments(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\n\n# Please enter the commit message\n",
    )
    assert ensure_assisted_by(path, ["OpenCode"]) is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: OpenCode\n\n"
        "# Please enter the commit message\n"
    )
