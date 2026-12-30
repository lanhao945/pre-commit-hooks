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
    env.pop("AGENT_MODEL", None)
    env.pop("OPENCODE_MODEL", None)
    env.pop("CODEX_MODEL", None)
    env.pop("OPENCODE_ROLE", None)
    env.pop("CODEX_ROLE", None)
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


def install_prepare_hook(repo, modules):
    lines = ["#!/bin/sh"]
    for module in modules:
        lines.append(
            f"{shlex.quote(sys.executable)} -m {module} \"$1\" || exit $?"
        )
    hook = repo / ".git" / "hooks" / "prepare-commit-msg"
    hook.write_text("\n".join(lines) + "\n", encoding="utf-8")
    hook.chmod(0o755)


def init_repo(tmp_path, modules=("pre_commit_hooks.opencode_assisted_role",)):
    repo = tmp_path / "repo"
    repo.mkdir()
    env = clean_env()
    run_git(repo, "init", "-q", "-b", "main", env=env)
    run_git(repo, "config", "user.name", "Test User", env=env)
    run_git(repo, "config", "user.email", "test@example.com", env=env)
    install_prepare_hook(repo, modules)
    return repo, env


def make_change(repo, name="a.txt", content="a\n"):
    (repo / name).write_text(content, encoding="utf-8")


def commit(repo, env, *args):
    run_git(repo, "add", ".", env=env)
    return run_git(repo, "commit", *args, env=env, check=False)


def head_message(repo, env):
    return run_git(repo, "log", "-1", "--format=%B", env=env).stdout.strip()


def opencode_env(env, agent="build"):
    return {**env, "OPENCODE": "1", "OPENCODE_ROLE": agent}


def test_commit_message_gets_assisted_role(tmp_path):
    repo, env = init_repo(tmp_path)
    make_change(repo)
    result = commit(repo, opencode_env(env), "-m", "feat: add a")
    assert result.returncode == 0, result.stderr
    assert head_message(repo, env) == "feat: add a\n\nAssisted-Role: build"


def test_existing_different_trailer_argument_is_preserved(tmp_path):
    repo, env = init_repo(tmp_path)
    make_change(repo)
    result = commit(
        repo,
        opencode_env(env),
        "-m",
        "feat: add a",
        "--trailer",
        "Assisted-Role: reviewer",
    )
    assert result.returncode == 0, result.stderr
    message = head_message(repo, env)
    assert message.count("Assisted-Role:") == 2
    assert "Assisted-Role: reviewer" in message
    assert "Assisted-Role: build" in message


def test_existing_same_trailer_argument_is_deduplicated(tmp_path):
    repo, env = init_repo(tmp_path)
    make_change(repo)
    result = commit(
        repo,
        opencode_env(env),
        "-m",
        "feat: add a",
        "--trailer",
        "Assisted-Role: build",
    )
    assert result.returncode == 0, result.stderr
    message = head_message(repo, env)
    assert message.count("Assisted-Role:") == 1
    assert message.endswith("Assisted-Role: build")


def test_other_trailer_argument_is_preserved(tmp_path):
    repo, env = init_repo(tmp_path)
    make_change(repo)
    result = commit(
        repo,
        opencode_env(env),
        "-m",
        "feat: add a",
        "--trailer",
        "Signed-off-by: Test User <test@example.com>",
    )
    assert result.returncode == 0, result.stderr
    message = head_message(repo, env)
    assert message.count("Assisted-Role:") == 1
    assert message.endswith("Assisted-Role: build")
    assert "Signed-off-by: Test User <test@example.com>" in message


def test_no_opencode_agent_environment_is_skipped(tmp_path):
    repo, env = init_repo(tmp_path)
    make_change(repo)
    result = commit(repo, {**env, "OPENCODE": "1"}, "-m", "feat: add a")
    assert result.returncode == 0, result.stderr
    assert head_message(repo, env) == "feat: add a"


def test_non_opencode_environment_is_skipped(tmp_path):
    repo, env = init_repo(tmp_path)
    make_change(repo)
    result = commit(repo, {**env, "OPENCODE_ROLE": "build"}, "-m", "feat: add a")
    assert result.returncode == 0, result.stderr
    assert head_message(repo, env) == "feat: add a"


@pytest.mark.parametrize(
    "modules",
    [
        (
            "pre_commit_hooks.opencode_assisted_by",
            "pre_commit_hooks.opencode_assisted_role",
        ),
        (
            "pre_commit_hooks.opencode_assisted_role",
            "pre_commit_hooks.opencode_assisted_by",
        ),
    ],
)
def test_both_injection_hooks_coexist(tmp_path, modules):
    repo, env = init_repo(tmp_path, modules=modules)
    make_change(repo)
    agent_env = {
        **opencode_env(env),
        "OPENCODE_MODEL": "deepseek-flash",
    }
    result = commit(repo, agent_env, "-m", "feat: add a")
    assert result.returncode == 0, result.stderr
    message = head_message(repo, env)
    assert message.count("Assisted-by:") == 1
    assert message.count("Assisted-Role:") == 1
    assert "Assisted-by: OpenCode:deepseek-flash" in message
    assert "Assisted-Role: build" in message
