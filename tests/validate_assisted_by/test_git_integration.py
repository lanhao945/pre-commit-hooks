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


def init_repo(tmp_path, extra_hook_args=()):
    repo = tmp_path / "repo"
    repo.mkdir()
    env = clean_env()
    run_git(repo, "init", "-q", "-b", "main", env=env)
    run_git(repo, "config", "user.name", "Test User", env=env)
    run_git(repo, "config", "user.email", "test@example.com", env=env)
    hook = repo / ".git" / "hooks" / "commit-msg"
    extra = " ".join(shlex.quote(arg) for arg in extra_hook_args)
    hook.write_text(
        "#!/bin/sh\n"
        f"exec {shlex.quote(sys.executable)} "
        f"-m pre_commit_hooks.validate_assisted_by {extra} \"$1\"\n",
        encoding="utf-8",
    )
    hook.chmod(0o755)
    return repo, env


def commit(repo, env, message, *extra):
    run_git(repo, "add", ".", env=env)
    return run_git(repo, "commit", "-m", message, *extra, env=env, check=False)


def head(repo, env):
    return run_git(repo, "rev-parse", "--verify", "HEAD", env=env, check=False)


def test_commit_requires_matching_trailer_under_agent_environment(tmp_path):
    repo, env = init_repo(tmp_path)
    (repo / "a.txt").write_text("a\n", encoding="utf-8")
    agent_env = {**env, "CLAUDECODE": "1"}

    failed = commit(repo, agent_env, "feat: add a")
    assert failed.returncode != 0
    assert "has no Assisted-by trailer" in failed.stderr
    assert "Assisted-by: Claude Code" in failed.stderr
    assert head(repo, env).returncode != 0

    passed = commit(
        repo,
        agent_env,
        "feat: add a\n\nAssisted-by: Claude Code\n",
    )
    assert passed.returncode == 0, passed.stderr
    assert head(repo, env).returncode == 0


def test_human_commit_does_not_require_trailer(tmp_path):
    repo, env = init_repo(tmp_path)
    (repo / "a.txt").write_text("a\n", encoding="utf-8")
    result = commit(repo, env, "feat: add a")
    assert result.returncode == 0, result.stderr


def test_commit_trailer_argument_can_satisfy_validator(tmp_path):
    repo, env = init_repo(tmp_path)
    (repo / "a.txt").write_text("a\n", encoding="utf-8")
    result = commit(
        repo,
        {**env, "CODEX_CI": "1"},
        "feat: add a",
        "--trailer",
        "Assisted-by: Codex",
    )
    assert result.returncode == 0, result.stderr


def test_nested_agents_require_complete_assisted_by_chain(tmp_path):
    repo, env = init_repo(tmp_path)
    (repo / "a.txt").write_text("a\n", encoding="utf-8")
    agent_env = {
        **env,
        "CLAUDECODE": "1",
        "OPENCODE": "1",
        "CODEX_CI": "1",
    }

    failed = commit(
        repo,
        agent_env,
        "feat: add a\n\nAssisted-by: Claude Code\nAssisted-by: Codex\n",
    )
    assert failed.returncode != 0
    assert "OpenCode" in failed.stderr
    assert "Assisted-by: OpenCode" in failed.stderr

    passed = commit(
        repo,
        agent_env,
        "feat: add a\n\nAssisted-by: Claude Code\n"
        "Assisted-by: OpenCode\nAssisted-by: Codex\n",
    )
    assert passed.returncode == 0, passed.stderr


def test_merge_commit_requires_trailer(tmp_path):
    repo, env = init_repo(tmp_path)
    (repo / "a.txt").write_text("a\n", encoding="utf-8")
    assert commit(repo, env, "chore: base").returncode == 0

    run_git(repo, "checkout", "-q", "-b", "feature", env=env)
    (repo / "feature.txt").write_text("feature\n", encoding="utf-8")
    assert commit(repo, env, "feat: feature").returncode == 0

    run_git(repo, "checkout", "-q", "main", env=env)
    (repo / "main.txt").write_text("main\n", encoding="utf-8")
    assert commit(repo, env, "feat: main").returncode == 0

    agent_env = {**env, "CLAUDECODE": "1"}
    failed = run_git(
        repo,
        "merge",
        "--no-ff",
        "--no-edit",
        "feature",
        env=agent_env,
        check=False,
    )
    assert failed.returncode != 0
    assert "has no Assisted-by trailer" in failed.stderr
    run_git(repo, "merge", "--abort", env=env, check=False)

    passed = run_git(
        repo,
        "merge",
        "--no-ff",
        "-m",
        "Merge branch 'feature'\n\nAssisted-by: Claude Code",
        "feature",
        env=agent_env,
        check=False,
    )
    assert passed.returncode == 0, passed.stderr
