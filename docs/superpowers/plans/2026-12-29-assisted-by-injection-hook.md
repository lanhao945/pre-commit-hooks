# Assisted-by 自动注入 hook Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 `pre-commit-hooks` 仓库新增 `add-assisted-by`（`prepare-commit-msg`）hook，自动写入或补全 `Assisted-by: <harness>[:<model>]` trailer。

**Architecture:** 复用现有 `detect_agents` 环境变量检测选择 harness，新增共享的 trailer 写入/改写能力；新 hook 只改 `Assisted-by`，保留其他 trailer 和正文；现有 `validate-assisted-by` 保持在 `commit-msg` 阶段不变。

**Tech Stack:** Python 3.9+、setuptools console scripts、pytest、Git 2.53 trailer 语义、pre-commit hook manifest。

**Spec:** `docs/superpowers/specs/2026-12-29-assisted-by-injection-hook-design.md`

## Global Constraints

- `AGENT_MODEL` 原样取值，仅去掉首尾空白，并把每个空白字符替换为 `-`；取不到或为空时只写 `Assisted-by: <harness>`。
- `validate-assisted-by` 的 `agent-model` 校验规则不修改（恰好一个冒号、两侧非空、model 无空白）。
- 不修改正文、注释行、其他 trailer；`Assisted-by` 在 trailer block 中不要求是最后一行。
- 不解析 `git commit --trailer` 命令行参数；以 Git 写入 message 文件的结果为准。
- 保持 `pass_filenames: true`，hook stage 为 `prepare-commit-msg`；发布版本 `0.2.0` 并推送 tag。

## Review Focus

- message 文件使用 CRLF / 无结尾换行时，改写不能破坏其他行或丢失换行。
- 多条 `Assisted-by` 中混合完整与不完整值、大小写不同，逐条改写后顺序不变。
- 正文中同名行不应被当作 trailer 改写；`--trailer` 与 `-m` 组合只能产生一条目标 trailer。
- 注释行（`# ...`）位于 trailer block 之后时，插入/改写仍在 Git 可识别的 trailer 区域。
- `AGENT_MODEL` 含多空格、制表符、首尾空白时的清洗结果稳定。

---

### Task 1: harness 名称与 model 清洗

**Files:**
- Modify: `src/pre_commit_hooks/common/agents.py`
- Add: `src/pre_commit_hooks/common/assisted_by.py`
- Test: `tests/common/test_agents.py`
- Test: `tests/common/test_assisted_by.py`

**Interfaces:**
- Produces: `primary_harness_name(env: Mapping[str, str]) -> str | None`（`DSH` → `DeepSeek Harness`，多个命中取检测顺序第一个）
- Produces: `normalize_model(raw: str) -> str`（去首尾空白，每个空白字符替换为 `-`）
- Produces: `format_assisted_by(harness: str, model: str | None) -> str`（`model` 为空返回 `harness`）

- [ ] **Step 1: 写失败测试**

```python
def test_primary_harness_name_uses_first_detected_agent():
    assert primary_harness_name({"CODEX_CI": "1", "OPENCODE": "1"}) == "OpenCode"

def test_primary_harness_name_maps_dsh():
    assert primary_harness_name({"DSH_SHELL": "1"}) == "DeepSeek Harness"

def test_normalize_model_replaces_whitespace():
    assert normalize_model("  DeepSeek V4.1\\tFlash  ") == "DeepSeek-V4.1-Flash"
```

- [ ] **Step 2: 运行测试确认失败**

Run: `.venv/bin/python -m pytest tests/common/test_agents.py tests/common/test_assisted_by.py -q`
Expected: FAIL（`primary_harness_name` / `normalize_model` 不存在）

- [ ] **Step 3: 实现最小函数**

在 `agents.py` 增加 `_TRAILER_HARNESS_NAMES = {"DSH": "DeepSeek Harness"}` 与 `primary_harness_name`；在 `assisted_by.py` 实现 `normalize_model`、`format_assisted_by`。

- [ ] **Step 4: 运行测试确认通过**

Run: `.venv/bin/python -m pytest tests/common/test_agents.py tests/common/test_assisted_by.py -q`
Expected: PASS

- [ ] **Step 5: 暂不提交，继续 Task 2**

### Task 2: trailer 读取、追加与原地改写

**Files:**
- Modify: `src/pre_commit_hooks/common/trailers.py`
- Modify: `src/pre_commit_hooks/common/assisted_by.py`
- Test: `tests/common/test_trailers.py`
- Test: `tests/common/test_assisted_by.py`

**Interfaces:**
- Produces: `TrailerUpdateError(RuntimeError)`
- Produces: `append_trailer(message_file: Path, token: str, value: str) -> None`（调用 `git interpret-trailers --in-place --trailer`）
- Produces: `rewrite_trailer_values(message_file: Path, token: str, values: Sequence[str]) -> None`（从文件底部找到该 token 的 trailer 行，按顺序替换 value，保留 key/分隔符/换行；折叠 value 折成单行）
- Produces: `ensure_assisted_by(message_file: Path, harness: str, model: str | None) -> bool`

`ensure_assisted_by` 规则：无 `Assisted-by` 则追加；有则仅补缺失 model（保留已有 agent 前缀，空前缀用 harness；无 model 时空值补 harness、`Agent:` 变成 `Agent`）；其他非法形态不改。

- [ ] **Step 1: 写失败测试**

在 `test_trailers.py` 覆盖：
```python
def test_rewrite_trailer_values_preserves_other_trailers(tmp_path):
    msg = write_message(tmp_path, "feat: x\\n\\nCo-Authored-By: A\\nAssisted-by: Foo\\nSigned-off-by: B\\n")
    rewrite_trailer_values(msg, "Assisted-by", ["Foo:model"])
    assert msg.read_text() == "feat: x\\n\\nCo-Authored-By: A\\nAssisted-by: Foo:model\\nSigned-off-by: B\\n"
```
在 `test_assisted_by.py` 覆盖无 trailer 追加、完整值不动、`Assisted-by: ` 空值、多条混合、无 model 仅 harness、正文同名行忽略、注释行保留。

- [ ] **Step 2: 运行测试确认失败**

Run: `.venv/bin/python -m pytest tests/common/test_trailers.py tests/common/test_assisted_by.py -q`
Expected: FAIL

- [ ] **Step 3: 实现**

`trailers.py` 复用 `subprocess.run` 风格实现 `append_trailer` 与 `rewrite_trailer_values`；`assisted_by.py` 用 `parse_trailers` 取得 `Assisted-by`，用 `append_trailer` / `rewrite_trailer_values` 写回。注意保留 CRLF 与无结尾换行，并将 `TrailerUpdateError` 用于 Git 调用失败或定位失败。

- [ ] **Step 4: 运行测试确认通过**

Run: `.venv/bin/python -m pytest tests/common/test_trailers.py tests/common/test_assisted_by.py -q`
Expected: PASS

- [ ] **Step 5: 暂不提交，继续 Task 3**

### Task 3: CLI hook、manifest 与 Git 集成

**Files:**
- Add: `src/pre_commit_hooks/add_assisted_by/__init__.py`
- Add: `src/pre_commit_hooks/add_assisted_by/__main__.py`
- Add: `src/pre_commit_hooks/add_assisted_by/cli.py`
- Modify: `pyproject.toml`（`[project.scripts]` 增加 `add-assisted-by`）
- Modify: `.pre-commit-hooks.yaml`（增加 `add-assisted-by` 条目）
- Test: `tests/add_assisted_by/test_cli.py`
- Test: `tests/add_assisted_by/test_git_integration.py`

**Interfaces:**
- Consumes: `primary_harness_name`、`normalize_model`、`ensure_assisted_by`、`TrailerUpdateError`、`TrailerParseError`
- Produces: `pre_commit_hooks.add_assisted_by.cli:main(argv=None, env=None) -> int`

主流程：未检测到 harness 直接 0；检测到则取 `AGENT_MODEL` 清洗（空为 `None`）并调用 `ensure_assisted_by`；解析/写入失败打印 `add-assisted-by: ...` 到 stderr 并返回 2。

- [ ] **Step 1: 写 CLI 失败测试**

覆盖：无 harness 不改文件；有 harness + model 追加；model 含空格变 `-`；无 `AGENT_MODEL` 只追加 harness；已有完整值不改；已有 `Assisted-by: Foo` 补成 `Foo:<model>`；message 文件不存在返回 2。

- [ ] **Step 2: 写 Git 集成失败测试**

用真实 `git init` + prepare-commit-msg wrapper 覆盖：
- `git commit -m "feat: x"` 自动生成 `Assisted-by: OpenCode:DeepSeek-V4.1-Flash`
- `git commit -m "feat: x" --trailer "Assisted-by: OpenCode"` 被补全且不重复
- 已有完整 `--trailer "Assisted-by: Codex:gpt-5"` 保持原值
- 无 `AGENT_MODEL` 时生成 `Assisted-by: OpenCode`
- 同时安装 add + validate hook，`--format agent-model` 下 commit 成功

- [ ] **Step 3: 运行测试确认失败**

Run: `.venv/bin/python -m pytest tests/add_assisted_by -q`
Expected: FAIL

- [ ] **Step 4: 实现 CLI、manifest、entry point**

- [ ] **Step 5: 运行测试确认通过**

Run: `.venv/bin/python -m pytest tests -q`
Expected: 全部 PASS

### Task 4: 文档、版本与发布

**Files:**
- Modify: `README.md`
- Modify: `pyproject.toml`（version `0.2.0`）
- Modify: `src/pre_commit_hooks/__init__.py`（`__version__ = "0.2.0"`）

- [ ] **Step 1: 更新 README**

补充 `add-assisted-by` 行为、`AGENT_MODEL` 清洗规则、无 model 行为、`--trailer` 说明、trailer block 位置说明、hook 顺序示例（`default_install_hook_types: [prepare-commit-msg, commit-msg]`），安装示例 rev 改为 `v0.2.0`，结构树加入 `add_assisted_by`。

- [ ] **Step 2: 更新版本并验证**

Run: `.venv/bin/python -m pytest -q`；`.venv/bin/pre-commit validate-manifest .pre-commit-hooks.yaml`
Expected: 全部 PASS / 无输出

- [ ] **Step 3: 提交、打 tag、推送**

```bash
git add <changed files>
git commit -m "feat: add Assisted-by trailer injection hook" -m "Assisted-by: DeepSeek Harness:deepseek-flash"
git tag -a v0.2.0 -m "pre-commit-hooks v0.2.0"
GIT_SSH_COMMAND='ssh -F /dev/null' git push origin main
GIT_SSH_COMMAND='ssh -F /dev/null' git push origin v0.2.0
```
