# pre-commit-hooks

`lanhao945` 的 pre-commit hooks 集合，面向 AI coding agent 环境下的提交溯源。当前仓库只保留两个 hook：

| hook id | 阶段 | 说明 |
| --- | --- | --- |
| [`add-assisted-by`](#add-assisted-by) | `prepare-commit-msg` | 根据 harness 自带的环境变量，为所有检测到的 harness 注入 `Assisted-by: <harness>` trailer |
| [`validate-assisted-by`](#validate-assisted-by) | `commit-msg` | 校验当前检测到的每个 harness 是否都有对应的 `Assisted-by` trailer |

## 安装

在项目的 `.pre-commit-config.yaml` 中启用两个 hook：

```yaml
default_install_hook_types: [prepare-commit-msg, commit-msg]

repos:
  - repo: https://github.com/lanhao945/pre-commit-hooks
    rev: v0.8.0
    hooks:
      - id: add-assisted-by
      - id: validate-assisted-by
```

然后执行：

```bash
pre-commit install
```

`default_install_hook_types` 必须包含两个 hook 对应的阶段：`add-assisted-by` 使用 `prepare-commit-msg`，`validate-assisted-by` 使用 `commit-msg`。如果没有设置该字段，可以改为：

```bash
pre-commit install --hook-type prepare-commit-msg --hook-type commit-msg
```

只执行默认的 `pre-commit install`（只安装 `pre-commit` 阶段）时，这两个 hook 都不会运行。

## add-assisted-by

当提交发生在 coding agent 环境中时，在提交信息末尾的 trailer block 中注入 `Assisted-by`。该 hook 不使用任何模型名或角色名。

### 行为

1. 仅通过 harness 自身注入到 shell 子进程的环境变量判断当前环境，不依赖任何自行维护的插件变量，也不读取 `OPENCODE_MODEL`、`CODEX_MODEL`、`AGENT_MODEL` 或任何 `*_ROLE` 变量。
2. 一个环境可以同时命中多个 harness。所有命中的 harness 会按检测顺序分别注入一条 trailer，形成链表，例如：

   ```text
   Assisted-by: Claude Code
   Assisted-by: OpenCode
   ```

3. 注入的值始终是 harness 名称本身，格式固定为 `Assisted-by: <harness>`，不追加 `:<model>`。
4. 如果提交信息中已有某个 harness 的 `Assisted-by`，则保留已有条目，不重复添加。比较时忽略大小写并把连续空白归一化为下划线；历史值 `Assisted-by: <harness>:<model>` 也视为该 harness 已存在。
5. 其他 harness、其他类型的 trailer 和正文内容不会被改写。缺少的 harness 会按检测顺序追加；已经存在的条目保持原位置和原值。
6. 只处理 Git 识别出的末尾 trailer block。正文中的同名行不算 trailer；`git commit --trailer` 传入的值在 `prepare-commit-msg` 阶段已经在 message 文件中，因此会合并判断。注释、`---` 分隔线之后的内容、其他 trailer 和行尾格式保持不变。
7. 没有检测到任何 harness 时直接跳过，不读取也不修改提交信息。
8. 解析或写入提交信息失败时，向 stderr 输出 `add-assisted-by: ...` 并返回状态码 2。

### 支持的 harness

检测依据是各 harness 原生注入到 shell 子进程的环境变量：

| 工具 | 状态 | 运行时标记 |
| --- | --- | --- |
| Claude Code | ✅ 支持 | `CLAUDE_CODE_CHILD_SESSION`、`CLAUDECODE` |
| OpenCode | ✅ 支持 | `OPENCODE`、`OPENCODE_SESSION_ID`、`OPENCODE_PID`、`AI_AGENT=opencode` |
| Codex | ✅ 支持 | `CODEX_THREAD_ID`、`CODEX_SESSION_ID`、`CODEX_CI` |
| Gemini CLI | ✅ 支持 | `GEMINI_CLI` |
| Cursor Agent | ✅ 支持 | `CURSOR_AGENT` |
| GitHub Copilot CLI | ✅ 支持 | `COPILOT_CLI` |
| Qwen Code | ✅ 支持 | `QWEN_CODE` |
| Goose | ✅ 支持 | `GOOSE_TERMINAL`、`AGENT=goose` |
| Amp | ✅ 支持 | `AMP_CURRENT_THREAD_ID`、`AGENT=amp` |
| Pi | ✅ 支持 | `PI_SESSION_ID` |
| OpenClaw | ✅ 支持 | `OPENCLAW_SHELL=exec` |
| Cline | ⚠️ 部分场景 | `CLINE_ACTIVE`，取决于终端/后端是否注入 |
| Roo Code | ⚠️ 部分场景 | `ROO_ACTIVE`，取决于终端/后端是否注入 |
| DSH | ✅ 支持 | `DSH_SHELL` |

布尔型标记接受 `1`、`true`、`yes`、`on`（不区分大小写）；非空型标记只要值非空即命中；带 `=` 的标记只按表中精确值匹配（不区分大小写）。检测顺序与上表一致。

> 注意：`CLAUDECODE` 也可能出现在 Claude Code IDE 集成终端中，因此命中标记说明当前 shell 很可能处于 agent 环境，不等同于身份证明。

## validate-assisted-by

`validate-assisted-by` 在 `commit-msg` 阶段检查 `Assisted-by` 链表。它只检查，不修改提交信息。

### 行为

1. 使用与 `add-assisted-by` 完全相同的环境变量检测所有当前命中的 harness。
2. 没有检测到任何 harness 时直接通过，不要求提交信息带 `Assisted-by`，也不检查已有 trailer 的格式。
3. 检测到一个或多个 harness 时，解析提交信息末尾的 trailer block，并收集键名大小写不敏感的 `Assisted-by` 条目。
4. 对每个检测到的 harness，链表中必须至少存在一条对应条目：
   - 条目顺序不限；
   - 键名大小写不敏感；
   - harness 名称比较时忽略大小写并把连续空白归一化为下划线，因此 `Claude Code`、`claude_code` 和 `Claude   Code` 等价；
   - `Assisted-by: <harness>:<model>` 的前缀 `<harness>` 也视为对应 harness；
   - 额外条目或其他 harness 的条目允许存在。
5. 只要有一个检测到的 harness 缺少对应条目，就向 stderr 列出缺失的 harness 和建议的 `Assisted-by: <harness>`，返回状态码 1，阻止创建 commit。
6. 存在空值的 `Assisted-by` 条目时同样返回状态码 1。
7. 解析提交信息失败时返回状态码 2。
8. 只认提交信息末尾 trailer block 中的条目；正文中的同名行不能用于满足校验。

例如，在同时命中 Claude Code 和 OpenCode 的环境中，下面两种提交信息都通过校验：

```text
Assisted-by: Claude Code
Assisted-by: OpenCode
```

```text
Assisted-by: OpenCode
Assisted-by: Claude Code
```

而只有其中一条时会失败，因为缺少另一个检测到的 harness 对应的 `Assisted-by`。

### 限制

- 这是本地 hook，不是强制安全边界：`--no-verify`、pre-commit 的 `SKIP`、未安装 hook 等都可能绕过。
- 环境变量可能被清理、容器或 SSH 隔离，也可能在 tmux、IDE 终端、嵌套 agent 中残留；检测到标记只能说明“很可能处于 agent 环境”。
- `commit-msg` 不会在 cherry-pick 或 rebase 回放时触发；fast-forward merge 不产生 commit；GitHub/GitLab 页面上的 PR 合并和 CI 中通常也没有本地 agent 环境变量。
- `git merge` 被 hook 拦截后会停在未提交的合并状态（存在 `MERGE_HEAD`）；补上 trailer 后执行 `git commit`，或执行 `git merge --abort`。

## 已移除的能力

当前版本不再提供以下功能：

- 按 harness 拆分的模型注入 hook：`opencode-assisted-by`、`codex-assisted-by`、`claude-assisted-by`（`add-assisted-by` 现在统一处理所有 harness，且不注入模型）。
- `opencode-assisted-role`、`codex-assisted-role`、`claude-assisted-role` 以及 `Assisted-Role` trailer。
- `validate-assisted-role-owners`、`.agents/CODEOWNERS` 解析和 role 权限校验。
- `validate-assisted-by` 的 `--format freeform|agent-model` 选项；现在只校验当前 harness 对应的 `Assisted-by` 是否存在。

## 结构

```text
.
├── .pre-commit-hooks.yaml            # hook 清单：只包含两个 hook
├── pyproject.toml                    # Python 包与命令行入口
├── README.md
├── docs/superpowers/                 # 历史设计与实现记录
├── src/pre_commit_hooks/
│   ├── common/
│   │   ├── agents.py                 # harness 原生环境变量检测
│   │   ├── assisted_by.py            # Assisted-by 链表读写与匹配
│   │   ├── identity.py               # harness 名称归一化
│   │   └── trailers.py               # Git trailer 解析与追加
│   ├── add_assisted_by/              # prepare-commit-msg 注入 hook
│   └── validate_assisted_by/         # commit-msg 校验 hook
└── tests/
    ├── common/
    ├── add_assisted_by/
    └── validate_assisted_by/
```

## 开发与测试

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python -m pip install pytest pre-commit
pytest
```

也可以直接使用仓库内虚拟环境运行：

```bash
.venv/bin/python -m pytest -q
```

测试覆盖环境变量标记检测、多 harness 链表注入与校验、trailer block 边界、CRLF/注释保持、CLI 退出码，以及真实 Git 仓库中的 `prepare-commit-msg` / `commit-msg` 集成场景。
