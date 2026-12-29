from __future__ import annotations

import pytest

from pre_commit_hooks.common.codeowners import (
    CodeownersConfigError,
    known_owner_ids,
    owners_for_path,
    parse_codeowners,
)


def test_parse_empty_and_comment_lines():
    assert parse_codeowners("\n# comment\n") == ()


def test_parse_strips_at_sign_and_keeps_multiple_owners():
    rules = parse_codeowners("/src/ @build @reviewer\n")
    assert [(rule.pattern, rule.owners) for rule in rules] == [
        ("/src/", ("build", "reviewer"))
    ]


def test_parse_supports_team_like_agent_ids():
    rules = parse_codeowners("/src/ @team/reviewer\n")
    assert rules[0].owners == ("team/reviewer",)


def test_glob_directory_pattern_matches_descendants():
    rules = parse_codeowners("/src/ @build\n")
    assert rules[0].matches("src/a.py")
    assert rules[0].matches("src/sub/b.py")
    assert not rules[0].matches("docs/a.md")


def test_glob_double_star_pattern_matches_nested_files():
    rules = parse_codeowners("/src/**/*.ts @build\n")
    assert rules[0].matches("src/a.ts")
    assert rules[0].matches("src/deep/sub/a.ts")
    assert not rules[0].matches("src/a.py")


def test_glob_wildcard_pattern_matches_nested_files():
    rules = parse_codeowners("*.py @build\n")
    assert rules[0].matches("a.py")
    assert rules[0].matches("src/a.py")
    assert not rules[0].matches("docs/a.md")


def test_regex_rule_matches_with_search():
    rules = parse_codeowners(r"re:^tests/.*\.py$ @build" + "\n")
    assert rules[0].matches("tests/a.py")
    assert not rules[0].matches("tests/a.txt")


def test_last_matching_rule_wins():
    rules = parse_codeowners(
        "/src/ @build\n/src/secret/ @reviewer\n",
    )
    assert owners_for_path(rules, "src/a.py") == ("build",)
    assert owners_for_path(rules, "src/secret/a.py") == ("reviewer",)


def test_unmatched_path_has_no_owners():
    rules = parse_codeowners("/src/ @build\n")
    assert owners_for_path(rules, "docs/a.md") == ()


def test_known_owner_ids_collects_owners_from_all_rules():
    rules = parse_codeowners(
        "/src/ @build\n/docs/ @explore @build\n",
    )
    assert known_owner_ids(rules) == {"build", "explore"}


def test_owner_must_have_at_sign():
    with pytest.raises(CodeownersConfigError, match="line 1"):
        parse_codeowners("/src/ build\n")


def test_line_without_owner_is_invalid():
    with pytest.raises(CodeownersConfigError, match="line 1"):
        parse_codeowners("/src/\n")


def test_invalid_regex_is_rejected():
    with pytest.raises(CodeownersConfigError, match="line 1"):
        parse_codeowners("re:[ @build\n")


def test_negative_pattern_is_rejected():
    with pytest.raises(CodeownersConfigError, match="negative"):
        parse_codeowners("!src/ @build\n")
