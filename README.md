# pre-commit-hooks

`lanhao945` 的 pre-commit hooks 集合，主要面向 AI coding agent 环境下的提交规范。一个仓库可以包含多个 hook，当前包含：

| hook id | 阶段 | 说明 |
| --- | --- | --- |
| [`add-assisted-by`](#add-assisted-by) | `prepare-commit-msg` | 在 agent 环境中自动写入或补全 `Assisted-by` trailer |
| [`opencode-assisted-role`](#opencode-assisted-role) | `prepare-commit-msg` | 在 OpenCode 环境中写入 `Assisted-Role` trailer |
| [`validate-assisted-by`](#validate-assisted-by) | `commit-msg` | 在 agent 环境中强制要求提交信息带符合格式的 `Assisted-by` trailer |
| [`validate-assisted-role-owners`](#validate-assisted-role-owners) | `commit-msg` | 根据 `Assisted-Role` 和 `.agents/CODEOWNERS` 校验改动文件范围 |

## 安装

在项目的 `.pre-commit-config.yaml` 中选择需要的 hook：

```yaml
default_install_hook_types: [prepare-commit-msg, commit-msg]

repos:
  - repo: https://github.com/lanhao945/pre-commit-hooks
    rev: v0.5.0
    hooks:
      - id: add-assisted-by
      - id: opencode-assisted-role
      - id: validate-assisted-by
        args: [--format, agent-model]  # 可选；默认 freeform
      - id: validate-assisted-role-owners
```

然后执行：

```bash
pre-commit install
```

`default_install_hook_types` 需要包含所启用 hook 的 `stages`：`add-assisted-by` 和 `opencode-assisted-role` 使用 `prepare-commit-msg`，`validate-assisted-by` 和 `validate-assisted-role-owners` 使用 `commit-msg`。如果配置里没有 `default_install_hook_types`，可以改为：

```bash
pre-commit install --hook-type prepare-commit-msg --hook-type commit-msg
```

只执行默认的 `pre-commit install`（只安装 `pre-commit` 阶段）时，这些 hook 都不会运行。

## add-assisted-by

当提交发生在 AI coding agent 环境中时，自动写入或补全提交信息末尾的 `Assisted-by` trailer。它不校验最终格式，也不修改其他 trailer。

### 行为

1. 与 `validate-assisted-by` 使用同一套环境变量标记检测 harness；没有命中标记时，不修改提交信息。
2. harness 名称直接使用检测结果中的名称，不做别名转换；`DSH` 保持 `DSH`。如果同时命中多个 harness，取检测顺序中的第一个。
3. 优先从 `AGENT_MODEL` 取 model：去掉首尾空白，并把每个空白字符、`:` 和其他控制字符替换为 `-`（例如 `DeepSeek V4.1 Flash` → `DeepSeek-V4.1-Flash`，`llama3:8b` → `llama3-8b`）。`AGENT_MODEL` 未设置或为空时，只写 `Assisted-by: <harness>`，不写 model。
4. 以提交信息文件为准解析末尾 trailer 块；Git 会在 `prepare-commit-msg` 之前把 `git commit --trailer` 的值写入该文件，因此 message 和 `--trailer` 两个入口会合并判断。
5. 处理规则：
   - 没有 `Assisted-by`：在 trailer block 末尾追加 `Assisted-by: <harness>` 或 `Assisted-by: <harness>:<model>`。
   - 已有完整 `<agent>:<model>`：保持原样。
   - 已有 `<agent>` 但缺 model：补成 `<agent>:<model>`；值为空时使用检测到的 harness。
   - 没有 model 可补时：空值补成 `<harness>`，`Agent:` 变成 `Agent`，已有 `Agent` 保持不变。
   - 多个 `Assisted-by` 会逐个处理；其他非法形态不自动改写，交给 `validate-assisted-by` 报告。
6. 只改 `Assisted-by` 的 trailer 行，保留其他 trailer、正文、注释行和换行格式；`---` 分隔线之后的内容不会被修改；`Assisted-by` 不要求是 trailer block 的最后一行。

如果同时使用 `validate-assisted-by --format agent-model`，且当前环境取不到 `AGENT_MODEL`，生成的 `Assisted-by: <harness>` 会被 `agent-model` 校验拒绝；此时需要安装注入 `AGENT_MODEL` 的插件，或改用 `freeform`。

### 与其它 hook 的顺序

- Git 的阶段顺序固定：`prepare-commit-msg` 在 `commit-msg` 之前；因此 `add-assisted-by` 补全后，`validate-assisted-by` 会在 `commit-msg` 看到完整结果。
- 同一 stage 内，pre-commit 按 `.pre-commit-config.yaml` 中的列出顺序执行 hook。`opencode-assisted-role` 等其他注入 hook 也可以放在它之前或之后，互不影响。
- `add-assisted-by` 不依赖也不覆盖其他 trailer，因此其他 hook 在它之前或之后追加内容都可以；只有两个 hook 都修改 `Assisted-by` 时才需要明确先后。

## opencode-assisted-role

在 OpenCode agent 环境中，把环境变量 `OPENCODE_AGENT` 的值写入提交信息的 `Assisted-Role` trailer。

### 行为

1. 只在检测到 OpenCode 环境标记时运行；标记包括 `OPENCODE`、`OPENCODE_SESSION_ID`、`OPENCODE_PID`、`AI_AGENT=opencode`。其他环境直接跳过。
2. 读取 `OPENCODE_AGENT` 并去掉首尾空白。变量不存在、为空或只有空白时跳过，不修改提交信息；值包含换行或其他控制字符时也跳过。
3. 解析提交信息末尾的 trailer 块，查找 `Assisted-Role`（键名大小写不敏感）：
   - 没有时追加 `Assisted-Role: <agent>`。
   - 已有时保持原值，不重复追加，也不覆盖其他来源写入的值（包括空值）。
4. 只修改 `Assisted-Role`，保留其他 trailer、正文、注释行和换行格式。正文中的同名行不算 trailer；`---` 分隔线之后的内容不会修改。
5. 以提交信息文件为准判断；`git commit --trailer` 的值在 `prepare-commit-msg` 之前已经写入该文件，因此同样会被识别。
6. `OPENCODE_AGENT` 由 opencode 侧的 `shell-agent-env` 插件注入；当前环境没有该变量时，本 hook 不会写入任何内容。

### 与其它 hook 的顺序

- `add-assisted-by` 与 `opencode-assisted-role` 都在 `prepare-commit-msg`，分别只负责 `Assisted-by` 和 `Assisted-Role`，互不依赖、互不覆盖；pre-commit 按配置顺序依次执行，先列出哪个都可以。
- 同一 stage 内的列出顺序只影响两个 trailer 在提交信息中的先后顺序，不影响最终是否都存在。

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
| DSH | ✅ 支持 | `DSH_SHELL` |

布尔型标记接受 `1`、`true`、`yes`、`on`（大小写不敏感）；非空型标记只要值非空；`AI_AGENT=...` 等只按表格中的精确值匹配。`CLAUDECODE` 也可能出现在 Claude Code IDE 集成终端里，因此它并不严格等于“这条命令由 agent 执行”。

### 行为

1. 从环境变量判断是否处于代理（agent）环境中；没有命中任何标记时，直接通过。
2. 命中后，用 `git interpret-trailers --parse` 解析提交信息末尾的 trailer 块，必须至少存在一个 `Assisted-by`。
3. 所有 `Assisted-by` trailer 的值都必须符合当前 `--format`；否则以非零状态码报错，阻止创建 commit。
4. 不注入、不修改提交信息。需要自动补 trailer 时，可以启用同仓库的 `add-assisted-by`。

`commit-msg` 阶段会在 commit 对象创建前拿到最终提交信息，普通 commit、`--amend`、非 fast-forward merge 都会经过它。`git commit --trailer` 传入的 trailer 也会出现在这里参与校验。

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
- 需要自动补全时，可配合 `add-assisted-by` 使用，由它负责在缺失时注入，再由本 hook 校验最终格式。

## validate-assisted-role-owners

当提交信息中存在 `Assisted-Role` trailer 时，根据 `.agents/CODEOWNERS` 校验本次提交的改动文件是否在声明 identity 的允许范围内。identity 由 `Assisted-by` 的 harness 和 `Assisted-Role` 的 role 组合成 `@harness/role`。

### 身份与归一化

- harness 来自 `Assisted-by` trailer：取第一个 `:` 之前的内容；没有 `:` 则取整个值
- role 来自 `Assisted-Role` trailer
- 两端在匹配前都做归一化：去掉首尾空白，整体转小写，连续空白替换为 `_`
  - `Claude Code` → `claude_code`
  - `DSH` → `dsh`
  - `OpenCode` → `opencode`
  - `Team/Reviewer` → `team/reviewer`
- 组合成 `harness/role`，例如 `opencode/build`、`codex/default`

### 行为

1. 从提交信息末尾的 trailer 块解析 `Assisted-Role`（键名大小写不敏感）；没有非空的 `Assisted-Role` 时直接通过。
2. 读取仓库根目录的 `.agents/CODEOWNERS`；文件不存在时直接通过。
3. 从 `Assisted-by` 提取 harness：
   - 找不到 harness：报告 `missing harness in Assisted-by trailer` 并阻止提交。
   - 有多个不同 harness：报告 `ambiguous Assisted-by harnesses: ...` 并阻止提交。
4. 声明的每个 identity 都必须出现在该文件中（owner 写成 `@harness/role`）；否则报告 `unauthorized agent: @<identity>` 并阻止提交。
5. 本次提交的改动文件来自 Git index（`git diff --cached --name-only -z --no-renames`），包含新增、修改、删除以及重命名的旧路径和新路径。
6. 按文件中规则从上到下匹配，**最后一条匹配的规则生效**；声明的 identity 必须在该规则的所有者中，否则报告对应的文件和 identity 并阻止提交。
7. 存在多个 `Assisted-Role` 时，每个 role 都必须出现在所有改动文件最后匹配规则的所有者中。
8. 只检查 trailer 块，正文中的同名行不算；不会修改提交信息或文件。

### `.agents/CODEOWNERS` 格式

采用 CODEOWNERS 风格的 glob 路径和 `@harness/role`，路径均相对仓库根目录：

```text
# 整行注释
/src/ @opencode/build @opencode/reviewer
/docs/ @opencode/explore
/src/**/*.ts @opencode/build
/README.md @codex/default

# 可选：显式正则扩展
re:^tests/.*\.py$ @opencode/build
```

- 默认路径规则是 CODEOWNERS/gitignore 风格的 glob
- `re:` 开头表示后面的路径是 Python 正则，按 `re.search` 匹配
- owner token 必须为 `@harness/role`；去掉 `@` 后按第一个 `/` 拆分，role 中可以继续包含 `/`
- 旧格式 `@build` 已不再支持，需要迁移为 `@opencode/build` 这类写法
- 同一行可以有多个 owner
- 只支持整行 `#` 注释；不支持 `!` 否定规则
- 未匹配任何规则的文件没有所有者，因此声明了 `Assisted-Role` 时会被阻止
- `.agents/CODEOWNERS` 只由本 hook 读取，不是 GitHub 自己的 CODEOWNERS 文件

### 限制

- 这是本地 hook，不是强制安全边界：`--no-verify`、pre-commit 的 `SKIP`、未安装 hook、修改或删除 `.agents/CODEOWNERS` 等都可能绕过。
- `.agents/CODEOWNERS` 从工作区读取；如果同一次提交修改了该文件，校验看到的是修改后的内容。
- `git commit --amend` 检查的是当前 index 相对 `HEAD` 的改动。
- 没有 `Assisted-Role` 或没有 `.agents/CODEOWNERS` 时按设计放行。
- `Assisted-Role` 目前由 OpenCode 插件注入；`@codex/default` 等 Codex identity 需要对应的 `Assisted-Role` 来源。
- 只检查 `commit-msg` 阶段可见的本地提交。

## 结构

```text
.
├── .pre-commit-hooks.yaml            # hook 清单：每个 hook 对应一个 id
├── pyproject.toml                    # Python 包与命令行入口
├── docs/superpowers/                 # 设计与实现计划
├── src/pre_commit_hooks/
│   ├── common/                       # 多个 hook 共享的代码
│   ├── add_assisted_by/              # 每个 hook 一个子包
│   ├── opencode_assisted_role/
│   ├── validate_assisted_by/
│   └── validate_assisted_role_owners/
└── tests/
    ├── common/
    ├── add_assisted_by/
    ├── opencode_assisted_role/
    ├── validate_assisted_by/
    └── validate_assisted_role_owners/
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

测试覆盖环境变量标记、两个格式、trailer 解析与改写、`Assisted-Role` 注入与文件范围校验、CLI 退出码，以及真实 git 仓库中的 commit/merge/`--trailer` 场景。
