# pre-commit-hooks

`lanhao945` 的 pre-commit hooks 集合，主要面向 AI coding agent 环境下的提交规范。一个仓库可以包含多个 hook，当前包含：

| hook id | 阶段 | 说明 |
| --- | --- | --- |
| [`validate-assisted-by`](#validate-assisted-by) | `commit-msg` | 在 agent 环境中强制要求提交信息带符合格式的 `Assisted-by` trailer |

## 安装

在项目的 `.pre-commit-config.yaml` 中选择需要的 hook：

```yaml
default_install_hook_types: [commit-msg]

repos:
  - repo: https://github.com/lanhao945/pre-commit-hooks
    rev: v0.1.0
    hooks:
      - id: validate-assisted-by
        args: [--format, agent-model]  # 可选；默认 freeform
```

然后执行：

```bash
pre-commit install
```

`default_install_hook_types` 需要包含所启用 hook 的 `stages`。以 `validate-assisted-by` 为例，它声明了 `stages: [commit-msg]`，所以必须安装 `commit-msg` 类型的 hook。如果配置里没有 `default_install_hook_types`，可以改为：

```bash
pre-commit install --hook-type commit-msg
```

只执行默认的 `pre-commit install`（只安装 `pre-commit` 阶段）时，这个 hook 不会运行。

## validate-assisted-by

当提交发生在 AI coding agent 环境中时，强制要求提交信息末尾存在符合格式的 `Assisted-by` trailer。它只检查，不修改提交信息。

### 支持的工具

检测依据是各运行时注入到 shell 子进程的环境变量：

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
| DeepSeek Harness | ✅ 支持 | `DSH_SHELL` |

布尔型标记接受 `1`、`true`、`yes`、`on`（大小写不敏感）；非空型标记只要值非空；`AI_AGENT=...` 等只按表格中的精确值匹配。`CLAUDECODE` 也可能出现在 Claude Code IDE 集成终端里，因此它并不严格等于“这条命令由 agent 执行”。

### 行为

1. 从环境变量判断是否处于代理（agent）环境中；没有命中任何标记时，直接通过。
2. 命中后，用 `git interpret-trailers --parse` 解析提交信息末尾的 trailer 块，必须至少存在一个 `Assisted-by`。
3. 所有 `Assisted-by` trailer 的值都必须符合当前 `--format`；否则以非零状态码报错，阻止创建 commit。
4. 不注入、不修改提交信息。如果需要自动补 trailer，应另配一个 `prepare-commit-msg` hook（本 hook 在 `commit-msg` 阶段运行，能看到补完后的最终消息）。

`commit-msg` 阶段会在 commit 对象创建前拿到最终提交信息，普通 commit、`--amend`、非 fast-forward merge 都会经过它。

### 格式

| `--format` | 规则 | 示例 |
| --- | --- | --- |
| `freeform`（默认） | 非空、单行文本 | `Assisted-by: Claude Code` |
| `agent-model` | `<agent>:<model>`，恰好一个冒号，model 中不能有空白 | `Assisted-by: Claude Code:claude-sonnet-4-6` |

补充约定：

- trailer 键名大小写不敏感；允许多个 `Assisted-by`，但每一个都必须合法。
- 只认提交信息末尾的 trailer 块；正文中的同名行不算。
- 不要求 trailer 里的 agent 名与检测到的环境变量一致（嵌套 agent 时可能同时存在多个标记）。
- `agent-model` 的 model 部分不支持再附加工具列表；需要自由文本时可使用 `freeform`。

### 限制

- 只检查本地创建 commit 的路径。`git commit --no-verify` 会跳过 `commit-msg`，本工具不处理这种绕过。
- `commit-msg` 不会在 cherry-pick 或 rebase 回放时触发；fast-forward merge 不产生 commit；GitHub/GitLab 页面上的 PR 合并、CI 中也没有本地代理环境变量。
- `git merge` 被本 hook 拦截后会停在未提交的合并状态（存在 `MERGE_HEAD`）；补上 trailer 后执行 `git commit`，或执行 `git merge --abort`。
- 环境变量可能被清理、容器或 SSH 隔离，也可能在 tmux、IDE 终端、嵌套 agent 中残留；检测到标记只能说明“很可能处于 agent 环境”，不是身份证明。
- 多个 agent 同时命中时采用“或”判断并全部报告，不会推断具体是哪一个 agent 发起了这次提交。
- 没有命中标记时不会校验已有 trailer 的格式；这是有意的：人工提交不需要 `Assisted-by`。
- 需要人工提交和代理提交同时有效时，建议由另一个 hook 负责在缺失时注入，再由本 hook 校验最终格式。

## 结构

```text
.
├── .pre-commit-hooks.yaml            # hook 清单：每个 hook 对应一个 id
├── pyproject.toml                    # Python 包与命令行入口
├── src/pre_commit_hooks/
│   ├── common/                       # 多个 hook 共享的代码
│   └── validate_assisted_by/         # 每个 hook 一个子包
└── tests/
    ├── common/
    └── validate_assisted_by/
```

新增 hook 时：

1. 在 `src/pre_commit_hooks/<hook_name>/` 新建子包（目录名用下划线），提供 `cli.py:main` 入口；需要在 hook 里执行 `python -m` 时再添加 `__main__.py`。
2. 在 `pyproject.toml` 的 `[project.scripts]` 注册命令行入口。
3. 在 `.pre-commit-hooks.yaml` 追加对应条目，至少包含 `id`、`name`、`entry`、`language`，并按需设置 `stages`。
4. hook 自己的测试放在 `tests/<hook_name>/`；可复用的逻辑放到 `common/`，测试放在 `tests/common/`。

使用方通过 `repo + id` 选择 hook；同一仓库里的多个 hook 共用同一个 `rev` 和安装环境。

## 开发与测试

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python -m pip install pytest pre-commit
pytest
```

测试覆盖环境变量标记、两个格式、trailer 解析、CLI 退出码，以及真实 git 仓库中的 commit/merge 场景。
