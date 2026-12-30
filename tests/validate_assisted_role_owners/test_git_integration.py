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


def install_hook(repo, hook_type, *modules):
    lines = ["#!/bin/sh"]
    for module in modules:
        lines.append(
            f"{shlex.quote(sys.executable)} -m {module} \"$1\" || exit $?"
        )
    hook = repo / ".git" / "hooks" / hook_type
    hook.write_text("\n".join(lines) + "\n", encoding="utf-8")
    hook.chmod(0o755)


def write_owners(repo, text):
    path = repo / ".agents" / "CODEOWNERS"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def init_repo(
    tmp_path,
    owners="/src/ @opencode/build\n",
    *,
    role_injector=False,
    prepare_modules=None,
):
    repo = tmp_path / "repo"
    repo.mkdir()
    env = clean_env()
    run_git(repo, "init", "-q", "-b", "main", env=env)
    run_git(repo, "config", "user.name", "Test User", env=env)
    run_git(repo, "config", "user.email", "test@example.com", env=env)
    (repo / "README.md").write_text("init\n", encoding="utf-8")
    if owners is not None:
        write_owners(repo, owners)
    if role_injector and prepare_modules is None:
        prepare_modules = (
            "pre_commit_hooks.opencode_assisted_by",
            "pre_commit_hooks.opencode_assisted_role",
        )
    if prepare_modules is not None:
        install_hook(
            repo,
            "prepare-commit-msg",
            *prepare_modules,
        )
    install_hook(
        repo,
        "commit-msg",
        "pre_commit_hooks.validate_assisted_role_owners",
    )
    run_git(repo, "add", ".", env=env)
    init_result = run_git(
        repo,
        "commit",
        "-m",
        "chore: init",
        env=env,
        check=False,
    )
    assert init_result.returncode == 0, init_result.stderr
    return repo, env


def make_change(repo, name, content="a\n"):
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def commit(repo, env, *args):
    run_git(repo, "add", ".", env=env)
    return run_git(repo, "commit", *args, env=env, check=False)


def head_message(repo, env):
    return run_git(repo, "log", "-1", "--format=%B", env=env).stdout.strip()


def identity_trailers(role, harness="OpenCode:deepseek-flash"):
    return (
        "--trailer",
        f"Assisted-by: {harness}",
        "--trailer",
        f"Assisted-Role: {role}",
    )


def test_allowed_file_with_trailers_passes(tmp_path):
    repo, env = init_repo(tmp_path)
    make_change(repo, "src/a.py")
    result = commit(
        repo,
        env,
        "-m",
        "feat: add a",
        *identity_trailers("build"),
    )
    assert result.returncode == 0, result.stderr
    message = head_message(repo, env)
    assert "Assisted-by: OpenCode:deepseek-flash" in message
    assert "Assisted-Role: build" in message


def test_disallowed_file_is_blocked(tmp_path):
    repo, env = init_repo(tmp_path, "/docs/ @opencode/explore\n")
    make_change(repo, "src/a.py")
    head_before = run_git(repo, "rev-parse", "HEAD", env=env).stdout.strip()
    result = commit(
        repo,
        env,
        "-m",
        "feat: add a",
        *identity_trailers("explore"),
    )
    assert result.returncode != 0
    assert (
        'file "src/a.py" is not allowed for agent "@opencode/explore"'
        in result.stderr
    )
    assert run_git(repo, "rev-parse", "HEAD", env=env).stdout.strip() == head_before


def test_no_assisted_role_passes(tmp_path):
    repo, env = init_repo(tmp_path, "/docs/ @opencode/explore\n")
    make_change(repo, "src/a.py")
    result = commit(repo, env, "-m", "feat: add a")
    assert result.returncode == 0, result.stderr
    assert "Assisted-Role:" not in head_message(repo, env)


def test_missing_codeowners_passes(tmp_path):
    repo, env = init_repo(tmp_path, owners=None)
    make_change(repo, "src/a.py")
    result = commit(
        repo,
        env,
        "-m",
        "feat: add a",
        *identity_trailers("build"),
    )
    assert result.returncode == 0, result.stderr


def test_unknown_agent_is_blocked(tmp_path):
    repo, env = init_repo(tmp_path, "/src/ @opencode/build\n")
    make_change(repo, "src/a.py")
    result = commit(
        repo,
        env,
        "-m",
        "feat: add a",
        *identity_trailers("reviewer"),
    )
    assert result.returncode != 0
    assert "unauthorized agent: @opencode/reviewer" in result.stderr


def test_missing_harness_is_blocked(tmp_path):
    repo, env = init_repo(tmp_path, "/src/ @opencode/build\n")
    make_change(repo, "src/a.py")
    result = commit(
        repo,
        env,
        "-m",
        "feat: add a",
        "--trailer",
        "Assisted-Role: build",
    )
    assert result.returncode != 0
    assert "missing harness in Assisted-by trailer" in result.stderr


def test_last_matching_rule_controls_subpath(tmp_path):
    repo, env = init_repo(
        tmp_path,
        "/src/ @opencode/build\n/src/secret/ @opencode/reviewer\n",
    )
    make_change(repo, "src/secret/a.py")
    result = commit(
        repo,
        env,
        "-m",
        "feat: add a",
        *identity_trailers("build"),
    )
    assert result.returncode != 0
    assert (
        'file "src/secret/a.py" is not allowed for agent "@opencode/build"'
        in result.stderr
    )


def test_role_injected_by_prepare_hook_is_checked(tmp_path):
    repo, env = init_repo(
        tmp_path,
        "/src/ @opencode/build\n/docs/ @opencode/explore\n",
        role_injector=True,
    )
    make_change(repo, "src/a.py")
    build_env = {
        **env,
        "OPENCODE": "1",
        "OPENCODE_MODEL": "deepseek-flash",
        "OPENCODE_ROLE": "build",
    }
    result = commit(repo, build_env, "-m", "feat: add a")
    assert result.returncode == 0, result.stderr
    message = head_message(repo, env)
    assert "Assisted-by: OpenCode:deepseek-flash" in message
    assert "Assisted-Role: build" in message

    make_change(repo, "src/b.py")
    explore_env = {
        **env,
        "OPENCODE": "1",
        "OPENCODE_MODEL": "deepseek-flash",
        "OPENCODE_ROLE": "explore",
    }
    result = commit(repo, explore_env, "-m", "feat: add b")
    assert result.returncode != 0
    assert (
        'file "src/b.py" is not allowed for agent "@opencode/explore"'
        in result.stderr
    )


def test_nested_harnesses_and_roles_are_checked(tmp_path):
    repo, env = init_repo(
        tmp_path,
        "/src/ @opencode/build @codex/researcher\n",
        prepare_modules=(
            "pre_commit_hooks.opencode_assisted_by",
            "pre_commit_hooks.codex_assisted_by",
            "pre_commit_hooks.opencode_assisted_role",
            "pre_commit_hooks.codex_assisted_role",
        ),
    )
    make_change(repo, "src/a.py")
    nested_env = {
        **env,
        "OPENCODE": "1",
        "OPENCODE_MODEL": "opencode-model",
        "OPENCODE_ROLE": "build",
        "CODEX_CI": "1",
        "CODEX_MODEL": "codex-model",
        "CODEX_ROLE": "researcher",
    }
    result = commit(repo, nested_env, "-m", "feat: nested")
    assert result.returncode == 0, result.stderr
    message = head_message(repo, env)
    assert "Assisted-by: OpenCode:opencode-model" in message
    assert "Assisted-by: Codex:codex-model" in message
    assert "Assisted-Role: build" in message
    assert "Assisted-Role: researcher" in message
