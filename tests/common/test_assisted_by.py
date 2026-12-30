from __future__ import annotations

from pre_commit_hooks.common.assisted_by import (
    ensure_assisted_by,
    format_assisted_by,
    normalize_model,
)


def write_message(tmp_path, text):
    path = tmp_path / "COMMIT_EDITMSG"
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write(text)
    return path


def test_normalize_model_replaces_whitespace():
    assert normalize_model("  DeepSeek V4.1\tFlash  ") == "DeepSeek-V4.1-Flash"


def test_normalize_model_replaces_each_whitespace_character():
    assert normalize_model("A  B") == "A--B"


def test_normalize_model_keeps_other_characters():
    assert normalize_model("lds/deepseek-flash#high") == "lds/deepseek-flash#high"


def test_normalize_model_replaces_colon():
    assert normalize_model("llama3:8b") == "llama3-8b"
    assert normalize_model("a b:c") == "a-b-c"


def test_normalize_model_replaces_control_characters():
    assert normalize_model("a\x01b") == "a-b"


def test_normalize_model_can_be_empty():
    assert normalize_model("   ") == ""


def test_format_assisted_by_with_model():
    assert format_assisted_by("OpenCode", "deepseek-flash") == "OpenCode:deepseek-flash"


def test_format_assisted_by_without_model():
    assert format_assisted_by("OpenCode", None) == "OpenCode"
    assert format_assisted_by("OpenCode", "") == "OpenCode"


def test_ensure_assisted_by_adds_trailer_when_missing(tmp_path):
    path = write_message(tmp_path, "feat: x\n")
    assert ensure_assisted_by(path, "OpenCode", "deepseek-flash") is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: OpenCode:deepseek-flash\n"
    )


def test_ensure_assisted_by_adds_harness_only_without_model(tmp_path):
    path = write_message(tmp_path, "feat: x\n")
    assert ensure_assisted_by(path, "OpenCode", None) is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: OpenCode\n"
    )


def test_ensure_assisted_by_skips_complete_same_harness(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\n\nAssisted-by: OpenCode:old-model\n",
    )
    assert ensure_assisted_by(path, "OpenCode", "deepseek-flash") is False
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: OpenCode:old-model\n"
    )


def test_ensure_assisted_by_completes_missing_model_for_same_harness(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\n\nAssisted-by: OpenCode\n",
    )
    assert ensure_assisted_by(path, "OpenCode", "deepseek-flash") is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: OpenCode:deepseek-flash\n"
    )


def test_ensure_assisted_by_completes_empty_model_for_same_harness(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\n\nAssisted-by: OpenCode:\n",
    )
    assert ensure_assisted_by(path, "OpenCode", "deepseek-flash") is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: OpenCode:deepseek-flash\n"
    )


def test_ensure_assisted_by_harness_comparison_is_normalized(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\n\nassisted-by: opencode\n",
    )
    assert ensure_assisted_by(path, "OpenCode", "deepseek-flash") is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nassisted-by: opencode:deepseek-flash\n"
    )


def test_ensure_assisted_by_preserves_other_harness_and_appends_new(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\n\nAssisted-by: Codex:gpt-5\n",
    )
    assert ensure_assisted_by(path, "OpenCode", "deepseek-flash") is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: Codex:gpt-5\n"
        "Assisted-by: OpenCode:deepseek-flash\n"
    )


def test_ensure_assisted_by_preserves_other_harness_without_model(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\n\nAssisted-by: Codex:gpt-5\n",
    )
    assert ensure_assisted_by(path, "OpenCode", None) is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: Codex:gpt-5\nAssisted-by: OpenCode\n"
    )


def test_ensure_assisted_by_handles_mixed_multiple_trailers(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\n\nAssisted-by: Foo\nCo-Authored-By: A\n"
        "assisted-by: Codex:gpt-5\n",
    )
    assert ensure_assisted_by(path, "OpenCode", "deepseek-flash") is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: Foo\nCo-Authored-By: A\n"
        "assisted-by: Codex:gpt-5\n"
        "Assisted-by: OpenCode:deepseek-flash\n"
    )


def test_ensure_assisted_by_completes_all_matching_entries(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\n\nAssisted-by: OpenCode\nAssisted-by: OpenCode:\n",
    )
    assert ensure_assisted_by(path, "OpenCode", "deepseek-flash") is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: OpenCode:deepseek-flash\n"
        "Assisted-by: OpenCode:deepseek-flash\n"
    )


def test_ensure_assisted_by_ignores_body_like_trailer(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\n\nAssisted-by: Foo\nmore body\n",
    )
    assert ensure_assisted_by(path, "OpenCode", "deepseek-flash") is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: Foo\nmore body\n\n"
        "Assisted-by: OpenCode:deepseek-flash\n"
    )


def test_ensure_assisted_by_does_not_touch_content_after_divider(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\n\nAssisted-by: Foo\n---\nAssisted-by: Bar\n",
    )
    assert ensure_assisted_by(path, "Foo", "model") is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: Foo:model\n---\nAssisted-by: Bar\n"
    )


def test_ensure_assisted_by_appends_before_divider(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\n\nAssisted-by: Foo\n---\nAssisted-by: Bar\n",
    )
    assert ensure_assisted_by(path, "OpenCode", "model") is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: Foo\nAssisted-by: OpenCode:model\n"
        "---\nAssisted-by: Bar\n"
    )


def test_ensure_assisted_by_preserves_crlf_on_completion(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\r\n\r\nAssisted-by: Foo\r\n",
    )
    assert ensure_assisted_by(path, "Foo", "model") is True
    assert path.read_bytes().decode("utf-8") == (
        "feat: x\r\n\r\nAssisted-by: Foo:model\r\n"
    )


def test_ensure_assisted_by_preserves_crlf_on_append(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\r\n\r\nAssisted-by: Foo\r\n",
    )
    assert ensure_assisted_by(path, "OpenCode", "model") is True
    assert path.read_bytes().decode("utf-8") == (
        "feat: x\r\n\r\nAssisted-by: Foo\r\nAssisted-by: OpenCode:model\r\n"
    )


def test_ensure_assisted_by_preserves_comments_when_completing(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\n\n# comment here\nAssisted-by: Foo\n\n"
        "# Please enter the commit message\n",
    )
    assert ensure_assisted_by(path, "Foo", "deepseek-flash") is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\n# comment here\nAssisted-by: Foo:deepseek-flash\n\n"
        "# Please enter the commit message\n"
    )


def test_ensure_assisted_by_inserts_before_trailing_comments(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\n\n# Please enter the commit message\n",
    )
    assert ensure_assisted_by(path, "OpenCode", "deepseek-flash") is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: OpenCode:deepseek-flash\n\n"
        "# Please enter the commit message\n"
    )


def test_ensure_assisted_by_keeps_other_invalid_shapes_and_appends(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\n\nAssisted-by: Foo:Bar Baz\n",
    )
    assert ensure_assisted_by(path, "OpenCode", "deepseek-flash") is True
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: Foo:Bar Baz\n"
        "Assisted-by: OpenCode:deepseek-flash\n"
    )
