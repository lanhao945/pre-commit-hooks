from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from pre_commit_hooks.common.agents import MARKERS

pytestmark = pytest.mark.skipif(
    shutil.which("git") is None, reason="git is not installed"
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = REPO_ROOT / "src"


def clean_env() -> dict[str, str]:
    env = os.environ.copy()
    for marker in MARKERS:
        env.pop(marker.variable, None)
    for name in ("AGENT_MODEL", "OPENCODE_MODEL", "CODEX_MODEL"):
        env.pop(name, None)
    env["PYTHONPATH"] = os.pathsep.join(
        part for part in (str(SRC_DIR), env.get("PYTHONPATH", "")) if part
    )
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_SYSTEM"] = os.devnull
    return env


def run_git(repo, *args, env, check=True):
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        env=env,
        check=check,
        capture_output=True,
        text=True,
    )


def init_repo(tmp_path, modules=("pre_commit_hooks.codex_assisted_by",)):
    repo = tmp_path / "repo"
    repo.mkdir()
    env = clean_env()
    run_git(repo, "init", "-q", "-b", "main", env=env)
    run_git(repo, "config", "user.name", "Test User", env=env)
    run_git(repo, "config", "user.email", "test@example.com", env=env)
    lines = ["#!/bin/sh"]
    for module in modules:
        lines.append(
            f"{shlex.quote(sys.executable)} -m {module} \"$1\" || exit $?"
        )
    hook = repo / ".git" / "hooks" / "prepare-commit-msg"
    hook.write_text("\n".join(lines) + "\n", encoding="utf-8")
    hook.chmod(0o755)
    return repo, env


def make_change(repo, name="a.txt", content="a\n"):
    (repo / name).write_text(content, encoding="utf-8")


def commit(repo, env, *args):
    run_git(repo, "add", ".", env=env)
    return run_git(repo, "commit", *args, env=env, check=False)


def head_message(repo, env):
    return run_git(repo, "log", "-1", "--format=%B", env=env).stdout.strip()


def test_commit_message_gets_trailer_with_model(tmp_path):
    repo, env = init_repo(tmp_path)
    make_change(repo)
    agent_env = {**env, "CODEX_CI": "1", "CODEX_MODEL": "gpt-5"}
    result = commit(repo, agent_env, "-m", "feat: add a")
    assert result.returncode == 0, result.stderr
    assert head_message(repo, env) == "feat: add a\n\nAssisted-by: Codex:gpt-5"


def test_commit_message_gets_harness_only_without_model(tmp_path):
    repo, env = init_repo(tmp_path)
    make_change(repo)
    result = commit(repo, {**env, "CODEX_CI": "1"}, "-m", "feat: add a")
    assert result.returncode == 0, result.stderr
    assert head_message(repo, env) == "feat: add a\n\nAssisted-by: Codex"


def test_commit_trailer_argument_is_completed(tmp_path):
    repo, env = init_repo(tmp_path)
    make_change(repo)
    agent_env = {**env, "CODEX_CI": "1", "CODEX_MODEL": "gpt-5"}
    result = commit(
        repo,
        agent_env,
        "-m",
        "feat: add a",
        "--trailer",
        "Assisted-by: Codex",
    )
    assert result.returncode == 0, result.stderr
    message = head_message(repo, env)
    assert message.count("Assisted-by:") == 1
    assert message.endswith("Assisted-by: Codex:gpt-5")


def test_nested_codex_and_opencode_hooks_each_inject_their_own_model(tmp_path):
    repo, env = init_repo(
        tmp_path,
        modules=(
            "pre_commit_hooks.opencode_assisted_by",
            "pre_commit_hooks.codex_assisted_by",
        ),
    )
    make_change(repo)
    agent_env = {
        **env,
        "OPENCODE": "1",
        "OPENCODE_MODEL": "opencode-model",
        "CODEX_CI": "1",
        "CODEX_MODEL": "codex-model",
    }
    result = commit(repo, agent_env, "-m", "feat: add a")
    assert result.returncode == 0, result.stderr
    message = head_message(repo, env)
    assert message.count("Assisted-by:") == 2
    assert "Assisted-by: OpenCode:opencode-model" in message
    assert "Assisted-by: Codex:codex-model" in message


def test_human_commit_is_unchanged(tmp_path):
    repo, env = init_repo(tmp_path)
    make_change(repo)
    result = commit(repo, env, "-m", "feat: add a")
    assert result.returncode == 0, result.stderr
    assert head_message(repo, env) == "feat: add a"
