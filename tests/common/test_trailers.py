from __future__ import annotations

import shutil

import pytest

from pre_commit_hooks.common.trailers import (
    TrailerParseError,
    TrailerUpdateError,
    append_trailer,
    parse_trailers,
)

pytestmark = pytest.mark.skipif(
    shutil.which("git") is None, reason="git is not installed"
)


def write_message(tmp_path, text):
    path = tmp_path / "COMMIT_EDITMSG"
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write(text)
    return path


def test_parses_trailer_block(tmp_path):
    path = write_message(
        tmp_path,
        "subject\n\nbody\n\nAssisted-by: Claude Code\nCo-Authored-By: X <x@y>\n",
    )
    assert [(item.token, item.value) for item in parse_trailers(path)] == [
        ("Assisted-by", "Claude Code"),
        ("Co-Authored-By", "X <x@y>"),
    ]


def test_ignores_assisted_by_in_body(tmp_path):
    path = write_message(
        tmp_path,
        "subject\n\nAssisted-by: Claude Code\nmore body\n",
    )
    assert parse_trailers(path) == []


def test_keeps_empty_trailer_value(tmp_path):
    path = write_message(tmp_path, "subject\n\nAssisted-by:\n")
    assert [(item.token, item.value) for item in parse_trailers(path)] == [
        ("Assisted-by", "")
    ]


def test_unfolds_continuation_lines(tmp_path):
    path = write_message(tmp_path, "subject\n\nAssisted-by: Claude\n  Code\n")
    assert [(item.token, item.value) for item in parse_trailers(path)] == [
        ("Assisted-by", "Claude Code")
    ]


def test_multiple_trailers(tmp_path):
    path = write_message(
        tmp_path,
        "subject\n\nAssisted-by: Claude Code\nassisted-by: OpenCode\n",
    )
    assert [(item.token, item.value) for item in parse_trailers(path)] == [
        ("Assisted-by", "Claude Code"),
        ("assisted-by", "OpenCode"),
    ]


def test_missing_message_file(tmp_path):
    with pytest.raises(TrailerParseError):
        parse_trailers(tmp_path / "missing")


def test_append_trailer_adds_trailer_to_message(tmp_path):
    path = write_message(tmp_path, "feat: x\n")
    append_trailer(path, "Assisted-by", "OpenCode")
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: OpenCode\n"
    )


def test_append_trailer_reports_missing_message_file(tmp_path):
    with pytest.raises(TrailerUpdateError):
        append_trailer(tmp_path / "missing", "Assisted-by", "OpenCode")


def test_append_trailer_preserves_crlf_line_endings(tmp_path):
    path = write_message(tmp_path, "feat: x\r\n\r\nbody\r\n")
    append_trailer(path, "Assisted-by", "OpenCode")
    assert path.read_bytes().decode("utf-8") == (
        "feat: x\r\n\r\nbody\r\n\r\nAssisted-by: OpenCode\r\n"
    )


def test_append_trailer_preserves_existing_trailer_and_comment_endings(tmp_path):
    path = write_message(
        tmp_path,
        "feat: x\r\n\r\nSigned-off-by: A <a@b>\r\n# comment\r\n",
    )
    append_trailer(path, "Assisted-by", "OpenCode")
    assert path.read_bytes().decode("utf-8") == (
        "feat: x\r\n\r\nSigned-off-by: A <a@b>\r\n"
        "Assisted-by: OpenCode\r\n# comment\r\n"
    )


def test_append_trailer_handles_message_without_final_newline(tmp_path):
    path = write_message(tmp_path, "feat: x")
    append_trailer(path, "Assisted-by", "OpenCode")
    assert path.read_text(encoding="utf-8") == (
        "feat: x\n\nAssisted-by: OpenCode\n"
    )
