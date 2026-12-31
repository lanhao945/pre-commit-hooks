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
    for name in (
        "AGENT_MODEL",
        "OPENCODE_MODEL",
        "CODEX_MODEL",
        "CLAUDE_MODEL",
        "OPENCODE_ROLE",
        "CODEX_ROLE",
        "CLAUDE_ROLE",
    ):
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


def init_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    env = clean_env()
    run_git(repo, "init", "-q", "-b", "main", env=env)
    run_git(repo, "config", "user.name", "Test User", env=env)
    run_git(repo, "config", "user.email", "test@example.com", env=env)
    hook = repo / ".git" / "hooks" / "prepare-commit-msg"
    hook.write_text(
        "#!/bin/sh\n"
        f"exec {shlex.quote(sys.executable)} -m pre_commit_hooks.add_assisted_by \"$1\"\n",
        encoding="utf-8",
    )
    hook.chmod(0o755)
    return repo, env


def install_commit_msg_hook(repo):
    hook = repo / ".git" / "hooks" / "commit-msg"
    hook.write_text(
        "#!/bin/sh\n"
        f"exec {shlex.quote(sys.executable)} -m pre_commit_hooks.validate_assisted_by \"$1\"\n",
        encoding="utf-8",
    )
    hook.chmod(0o755)


def make_change(repo, name="a.txt", content="a\n"):
    (repo / name).write_text(content, encoding="utf-8")


def commit(repo, env, *args):
    run_git(repo, "add", ".", env=env)
    return run_git(repo, "commit", *args, env=env, check=False)


def head_message(repo, env):
    return run_git(repo, "log", "-1", "--format=%B", env=env).stdout.strip()


def test_commit_message_gets_harness_only_for_single_harness(tmp_path):
    repo, env = init_repo(tmp_path)
    make_change(repo)
    agent_env = {
        **env,
        "CODEX_CI": "1",
        "CODEX_MODEL": "gpt-5",
        "AGENT_MODEL": "generic-model",
    }
    result = commit(repo, agent_env, "-m", "feat: add a")
    assert result.returncode == 0, result.stderr
    assert head_message(repo, env) == "feat: add a\n\nAssisted-by: Codex"


def test_commit_message_gets_multiple_harnesses_in_order(tmp_path):
    repo, env = init_repo(tmp_path)
    make_change(repo)
    agent_env = {
        **env,
        "CLAUDECODE": "1",
        "OPENCODE": "1",
        "OPENCODE_MODEL": "opencode-model",
        "CODEX_CI": "1",
        "CODEX_MODEL": "codex-model",
        "DSH_SHELL": "1",
    }
    result = commit(repo, agent_env, "-m", "feat: add a")
    assert result.returncode == 0, result.stderr
    assert head_message(repo, env) == (
        "feat: add a\n\n"
        "Assisted-by: Claude Code\n"
        "Assisted-by: OpenCode\n"
        "Assisted-by: Codex\n"
        "Assisted-by: DSH"
    )


def test_existing_trailer_argument_is_not_duplicated(tmp_path):
    repo, env = init_repo(tmp_path)
    make_change(repo)
    result = commit(
        repo,
        {**env, "OPENCODE": "1", "CODEX_CI": "1"},
        "-m",
        "feat: add a",
        "--trailer",
        "Assisted-by: Codex:gpt-5",
    )
    assert result.returncode == 0, result.stderr
    message = head_message(repo, env)
    assert message.count("Assisted-by: Codex") == 1
    assert "Assisted-by: Codex:gpt-5" in message
    assert "Assisted-by: OpenCode" in message


def test_human_commit_is_unchanged(tmp_path):
    repo, env = init_repo(tmp_path)
    make_change(repo)
    result = commit(repo, env, "-m", "feat: add a")
    assert result.returncode == 0, result.stderr
    assert head_message(repo, env) == "feat: add a"


def test_add_and_validate_hooks_work_together_in_nested_environment(tmp_path):
    repo, env = init_repo(tmp_path)
    install_commit_msg_hook(repo)
    make_change(repo)
    agent_env = {
        **env,
        "CLAUDECODE": "1",
        "OPENCODE": "1",
        "CODEX_CI": "1",
        "DSH_SHELL": "1",
        "OPENCODE_MODEL": "opencode-model",
        "CODEX_MODEL": "codex-model",
        "AGENT_MODEL": "generic-model",
    }
    result = commit(repo, agent_env, "-m", "feat: nested agents")
    assert result.returncode == 0, result.stderr
    assert head_message(repo, env) == (
        "feat: nested agents\n\n"
        "Assisted-by: Claude Code\n"
        "Assisted-by: OpenCode\n"
        "Assisted-by: Codex\n"
        "Assisted-by: DSH"
    )
