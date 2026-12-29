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


def install_hook(repo, hook_type, module, args=()):
    hook = repo / ".git" / "hooks" / hook_type
    extra = " ".join(shlex.quote(arg) for arg in args)
    hook.write_text(
        "#!/bin/sh\n"
        f"exec {shlex.quote(sys.executable)} -m {module} {extra} \"$1\"\n",
        encoding="utf-8",
    )
    hook.chmod(0o755)


def init_repo(tmp_path, validate=False):
    repo = tmp_path / "repo"
    repo.mkdir()
    env = clean_env()
    run_git(repo, "init", "-q", "-b", "main", env=env)
    run_git(repo, "config", "user.name", "Test User", env=env)
    run_git(repo, "config", "user.email", "test@example.com", env=env)
    install_hook(repo, "prepare-commit-msg", "pre_commit_hooks.add_assisted_by")
    if validate:
        install_hook(
            repo,
            "commit-msg",
            "pre_commit_hooks.validate_assisted_by",
            ("--format", "agent-model"),
        )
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
    agent_env = {
        **env,
        "OPENCODE": "1",
        "AGENT_MODEL": "DeepSeek V4.1 Flash",
    }
    result = commit(repo, agent_env, "-m", "feat: add a")
    assert result.returncode == 0, result.stderr
    assert head_message(repo, env) == (
        "feat: add a\n\nAssisted-by: OpenCode:DeepSeek-V4.1-Flash"
    )


def test_dsh_harness_is_preserved(tmp_path):
    repo, env = init_repo(tmp_path)
    make_change(repo)
    agent_env = {
        **env,
        "DSH_SHELL": "1",
        "AGENT_MODEL": "deepseek-flash",
    }
    result = commit(repo, agent_env, "-m", "feat: add a")
    assert result.returncode == 0, result.stderr
    assert head_message(repo, env) == (
        "feat: add a\n\nAssisted-by: DSH:deepseek-flash"
    )


def test_commit_trailer_argument_is_completed(tmp_path):
    repo, env = init_repo(tmp_path)
    make_change(repo)
    agent_env = {
        **env,
        "OPENCODE": "1",
        "AGENT_MODEL": "DeepSeek V4.1 Flash",
    }
    result = commit(
        repo,
        agent_env,
        "-m",
        "feat: add a",
        "--trailer",
        "Assisted-by: OpenCode",
    )
    assert result.returncode == 0, result.stderr
    message = head_message(repo, env)
    assert message.count("Assisted-by:") == 1
    assert message.endswith("Assisted-by: OpenCode:DeepSeek-V4.1-Flash")


def test_existing_complete_commit_trailer_is_preserved(tmp_path):
    repo, env = init_repo(tmp_path)
    make_change(repo)
    agent_env = {**env, "CODEX_CI": "1", "AGENT_MODEL": "other-model"}
    result = commit(
        repo,
        agent_env,
        "-m",
        "feat: add a",
        "--trailer",
        "Assisted-by: Codex:gpt-5",
    )
    assert result.returncode == 0, result.stderr
    message = head_message(repo, env)
    assert message.endswith("Assisted-by: Codex:gpt-5")
    assert "other-model" not in message


def test_without_agent_model_adds_harness_only(tmp_path):
    repo, env = init_repo(tmp_path)
    make_change(repo)
    agent_env = {**env, "OPENCODE": "1"}
    result = commit(repo, agent_env, "-m", "feat: add a")
    assert result.returncode == 0, result.stderr
    assert head_message(repo, env).endswith("Assisted-by: OpenCode")


def test_other_trailers_are_preserved_when_assisted_by_is_not_last(tmp_path):
    repo, env = init_repo(tmp_path)
    make_change(repo)
    agent_env = {**env, "OPENCODE": "1", "AGENT_MODEL": "deepseek-flash"}
    message = (
        "feat: add a\n\nAssisted-by: OpenCode\n"
        "Signed-off-by: Test User <test@example.com>"
    )
    result = commit(repo, agent_env, "-m", message)
    assert result.returncode == 0, result.stderr
    assert head_message(repo, env) == (
        "feat: add a\n\nAssisted-by: OpenCode:deepseek-flash\n"
        "Signed-off-by: Test User <test@example.com>"
    )


def test_human_commit_is_unchanged(tmp_path):
    repo, env = init_repo(tmp_path)
    make_change(repo)
    result = commit(repo, env, "-m", "feat: add a")
    assert result.returncode == 0, result.stderr
    assert head_message(repo, env) == "feat: add a"


def test_injected_trailer_passes_validation_hook(tmp_path):
    repo, env = init_repo(tmp_path, validate=True)
    make_change(repo)
    agent_env = {
        **env,
        "OPENCODE": "1",
        "AGENT_MODEL": "DeepSeek V4.1 Flash",
    }
    result = commit(repo, agent_env, "-m", "feat: add a")
    assert result.returncode == 0, result.stderr
    assert head_message(repo, env).endswith(
        "Assisted-by: OpenCode:DeepSeek-V4.1-Flash"
    )


def test_colon_model_is_sanitized_and_passes_validation(tmp_path):
    repo, env = init_repo(tmp_path, validate=True)
    make_change(repo)
    agent_env = {
        **env,
        "OPENCODE": "1",
        "AGENT_MODEL": "llama3:8b",
    }
    result = commit(repo, agent_env, "-m", "feat: add a")
    assert result.returncode == 0, result.stderr
    assert head_message(repo, env).endswith("Assisted-by: OpenCode:llama3-8b")


def test_content_after_divider_is_preserved(tmp_path):
    repo, env = init_repo(tmp_path)
    make_change(repo)
    agent_env = {
        **env,
        "OPENCODE": "1",
        "AGENT_MODEL": "deepseek-flash",
    }
    message = (
        "feat: add a\n\nAssisted-by: OpenCode\n"
        "---\nAssisted-by: Patch body"
    )
    result = commit(repo, agent_env, "-m", message)
    assert result.returncode == 0, result.stderr
    assert head_message(repo, env) == (
        "feat: add a\n\nAssisted-by: OpenCode:deepseek-flash\n"
        "---\nAssisted-by: Patch body"
    )
