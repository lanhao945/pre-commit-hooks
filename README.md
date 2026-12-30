# pre-commit-hooks

`lanhao945` 的 pre-commit hooks 集合，主要面向 AI coding agent 环境下的提交规范。一个仓库可以包含多个 hook，当前包含：

| hook id | 阶段 | 说明 |
| --- | --- | --- |
| [`opencode-assisted-by`](#opencode-assisted-bycodex-assisted-by-和-claude-assisted-by) | `prepare-commit-msg` | 在 OpenCode 环境中读取 `OPENCODE_MODEL`，写入或补全 `Assisted-by` trailer |
| [`codex-assisted-by`](#opencode-assisted-bycodex-assisted-by-和-claude-assisted-by) | `prepare-commit-msg` | 在 Codex 环境中读取 `CODEX_MODEL`，写入或补全 `Assisted-by` trailer |
| [`claude-assisted-by`](#opencode-assisted-bycodex-assisted-by-和-claude-assisted-by) | `prepare-commit-msg` | 在 Claude Code 环境中写入 `Assisted-by: Claude Code`（不含 model） |
| [`opencode-assisted-role`](#opencode-assisted-rolecodex-assisted-role-和-claude-assisted-role) | `prepare-commit-msg` | 在 OpenCode 环境中读取 `OPENCODE_ROLE`，写入或追加 `Assisted-Role` trailer |
| [`codex-assisted-role`](#opencode-assisted-rolecodex-assisted-role-和-claude-assisted-role) | `prepare-commit-msg` | 在 Codex 环境中读取 `CODEX_ROLE`，写入或追加 `Assisted-Role` trailer |
| [`claude-assisted-role`](#opencode-assisted-rolecodex-assisted-role-和-claude-assisted-role) | `prepare-commit-msg` | 在 Claude Code 环境中读取 `CLAUDE_ROLE`，写入或追加 `Assisted-Role` trailer |
| [`validate-assisted-by`](#validate-assisted-by) | `commit-msg` | 在 agent 环境中强制要求提交信息带符合格式的 `Assisted-by` trailer |
| [`validate-assisted-role-owners`](#validate-assisted-role-owners) | `commit-msg` | 根据 `Assisted-Role` 和 `.agents/CODEOWNERS` 校验改动文件范围 |

## 安装

在项目的 `.pre-commit-config.yaml` 中选择需要的 hook：

```yaml
default_install_hook_types: [prepare-commit-msg, commit-msg]

repos:
  - repo: https://github.com/lanhao945/pre-commit-hooks
    rev: v0.7.0
    hooks:
      - id: opencode-assisted-by
      - id: codex-assisted-by
      - id: claude-assisted-by
      - id: opencode-assisted-role
      - id: codex-assisted-role
      - id: claude-assisted-role
      - id: validate-assisted-by
        args: [--format, agent-model]  # 可选；默认 freeform
      - id: validate-assisted-role-owners
```

然后执行：

```bash
pre-commit install
```

`default_install_hook_types` 需要包含所启用 hook 的 `stages`：所有注入 hook 都使用 `prepare-commit-msg`，两个校验 hook 使用 `commit-msg`。如果配置里没有 `default_install_hook_types`，可以改为：

```bash
pre-commit install --hook-type prepare-commit-msg --hook-type commit-msg
```

只执行默认的 `pre-commit install`（只安装 `pre-commit` 阶段）时，这些 hook 都不会运行。

## opencode-assisted-by、codex-assisted-by 和 claude-assisted-by

在对应的 agent 环境中，分别把 `OPENCODE_MODEL`、`CODEX_MODEL` 写入或补全提交信息的 `Assisted-by` trailer；`claude-assisted-by` 不写 model，只写 `Assisted-by: Claude Code`。

### 行为

1. `opencode-assisted-by` 只在检测到 OpenCode 环境标记时运行：`OPENCODE`、`OPENCODE_SESSION_ID`、`OPENCODE_PID`、`AI_AGENT=opencode`。`codex-assisted-by` 只在检测到 Codex 标记时运行：`CODEX_THREAD_ID`、`CODEX_SESSION_ID`、`CODEX_CI`。`claude-assisted-by` 只在检测到 Claude Code 标记时运行：`CLAUDE_CODE_CHILD_SESSION`、`CLAUDECODE`。其他环境直接跳过。
2. 分别读取 `OPENCODE_MODEL`、`CODEX_MODEL`：去掉首尾空白，并把空白、`:` 和其他控制字符替换为 `-`。变量不存在、为空或只有空白时，只写 `Assisted-by: OpenCode` / `Assisted-by: Codex`，不写 model。`claude-assisted-by` 不读取任何 model 变量：Claude Code 无法可靠确定当前使用的模型，因此始终只写 `Assisted-by: Claude Code`。
3. 不读取通用的 `AGENT_MODEL`。旧的 `add-assisted-by` hook 已在 0.6.0 中移除；OpenCode 和 Codex 的插件需要分别注入 `OPENCODE_MODEL` 和 `CODEX_MODEL`。
4. harness 名称保留原始大小写（`OpenCode`、`Codex`、`Claude Code`）。比较 harness 时先做归一化：去掉首尾空白、整体转小写、连续空白替换为 `_`。
5. 已有同 harness 的 `Assisted-by` 时：
   - 已带 model：保持原值，不改写。
   - 缺 model：如果当前环境提供了 model，则补全成 `<harness>:<model>`；否则保持 `<harness>`。
6. 已有其他 harness 的 `Assisted-by` 时保留原值；如果当前 harness 还没有对应 trailer，则追加当前条目。
7. 只处理提交信息末尾的 trailer block；正文中的同名行不算。`git commit --trailer` 的值在 `prepare-commit-msg` 之前已写入 message 文件，因此同样会被识别。保留其他 trailer 和行尾格式；`---` 分隔线之后的内容不会修改。
8. 嵌套环境（例如 OpenCode 中调用 Codex）同时存在多种环境标记时，两个 hook 各自添加自己的 `Assisted-by`，各带各的 model，互不覆盖。

如果同时使用 `validate-assisted-by --format agent-model`，而当前环境取不到对应的 `OPENCODE_MODEL`/`CODEX_MODEL`，生成的 `Assisted-by: <harness>` 会被 `agent-model` 校验拒绝；此时需要安装对应插件注入 model 变量，或改用 `freeform`。`claude-assisted-by` 生成的 `Assisted-by: Claude Code` 不带 model，使用 `--format agent-model` 时同样需要改用 `freeform`（默认）。

### 格式约定

- trailer 键名写作 `Assisted-by`，沿用 Git 社区 `*-by` 类 trailer 的命名习惯（`Signed-off-by`、`Co-authored-by`、`Reviewed-by` 等，连接词 `by` 小写）。键名匹配大小写不敏感，但本仓库的 hook 统一写入这一写法。
- 值的形态为 `<harness>` 或 `<harness>:<model>`，例如 `Assisted-by: Codex:deepseek-v4.1-flash`。社区目前没有强制统一的 `Assisted-by` 标准，常见写法是自由文本 `<工具名> [<版本或模型>]`（如 `Assisted-by: Claude Code`、`Assisted-by: ChatGPT`）；`<harness>:<model>` 是本仓库便于机器解析的扩展，本身也是合法的单行自由文本，使用默认的 `freeform` 校验即可与社区写法互通。
- 多个工具协作时每个工具写一条 `Assisted-by`，按检测顺序追加。

## opencode-assisted-role、codex-assisted-role 和 claude-assisted-role

在对应的 agent 环境中，分别把 `OPENCODE_ROLE`、`CODEX_ROLE`、`CLAUDE_ROLE` 写入提交信息的 `Assisted-Role` trailer。

### 定义与命名

- `Assisted-Role` 是本仓库自定义的 trailer，不是社区标准。键名采用两个实词都首字母大写的写法；Git 和本仓库解析时键名都大小写不敏感，但 hook 统一写入 `Assisted-Role`。
- role 表示 agent 会话的职责或权限范围，与 harness 正交：harness 说明“哪个工具/模型”，role 说明“这个会话被允许做什么”。两者组合成 `@harness/role`，对应 `.agents/CODEOWNERS` 的 owner。
- 建议使用受控词表，规范化写法为小写，使用字母、数字和 `-`、`_`、`/`，例如 `root`、`build`、`review`、`explore`、`team/reviewer`；不要把 role 写成句子、模型名或人名。
- 写入时按环境变量原值输出（只去掉首尾空白）；比较和校验时按归一化规则处理（转小写、连续空白替换为 `_`），因此 `ROOT`、`root`、`Team Reviewer` 分别等同于 `root`、`root`、`team_reviewer`。建议注入端直接输出规范化后的 token。
- `root` 表示顶层/主会话（非 subagent），只是 role 词表中的一个普通权限标识，不代表超级权限。使用 `root` 时应在 `.agents/CODEOWNERS` 中明确限定 `@<harness>/root` 的路径范围，或按团队习惯改用 `default`、`main` 等更中性的名称。
- 同一提交可以存在多条 `Assisted-Role`（例如嵌套 agent），每条 role 独立校验。

### 行为

1. `opencode-assisted-role` 只在检测到 OpenCode 环境标记时运行；`codex-assisted-role` 只在检测到 Codex 环境标记时运行；`claude-assisted-role` 只在检测到 Claude Code 环境标记时运行。其他环境直接跳过。
2. 分别读取 `OPENCODE_ROLE`、`CODEX_ROLE`、`CLAUDE_ROLE` 并去掉首尾空白。变量不存在、为空、只有空白或值包含换行和其他控制字符时跳过，不修改提交信息。
3. 解析提交信息末尾的 trailer 块，查找 `Assisted-Role`（键名大小写不敏感）。比较 role 时使用归一化规则：去掉首尾空白、整体转小写、连续空白替换为 `_`。
4. 去重与追加规则：
   - 没有 `Assisted-Role`：追加 `Assisted-Role: <role>`。
   - 已有同名 role（归一化后相同）：跳过，不重复追加。
   - 已有不同名 role：保留原值，并追加当前 role（可能同时存在多个 `Assisted-Role`）。
5. 只修改或追加 `Assisted-Role`，保留其他 trailer、正文和行尾格式。正文中的同名行不算 trailer；`---` 分隔线之后的内容不会修改。
6. 以提交信息文件为准判断；`git commit --trailer` 的值在 `prepare-commit-msg` 之前已写入该文件，因此同样会被识别。

对应的变量由 agent 侧的插件注入：OpenCode 的 `shell-env` 插件注入 `OPENCODE_MODEL` 和 `OPENCODE_ROLE`，Codex 的 `shell-env` 插件注入 `CODEX_MODEL` 和 `CODEX_ROLE`，Claude 的 `subagent-role-env` 插件注入 `CLAUDE_ROLE`（在 subagent 及 `claude --agent` 启动的主会话中）。嵌套环境中多种标记和变量可以同时存在，各个 role hook 会各自追加自己的 role。

所有注入 hook 都在 `prepare-commit-msg` 阶段，分别只负责自己的 trailer，互不依赖、互不覆盖；pre-commit 在同一 stage 内按 `.pre-commit-config.yaml` 的列出顺序执行，先列出哪个都可以。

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
4. 不注入、不修改提交信息。需要自动补 trailer 时，可以启用同仓库的 `opencode-assisted-by`、`codex-assisted-by`、`claude-assisted-by`。

`commit-msg` 阶段会在 commit 对象创建前拿到最终提交信息，普通 commit、`--amend`、非 fast-forward merge 都会经过它。`git commit --trailer` 传入的 trailer 也会出现在这里参与校验。

### 格式

| `--format` | 规则 | 示例 |
| --- | --- | --- |
| `freeform`（默认） | 非空、单行文本 | `Assisted-by: Claude Code` |
| `agent-model` | `<agent>:<model>`，恰好一个冒号，model 中不能有空白 | `Assisted-by: Claude Code:claude-sonnet-4-6` |

补充约定：

- 键名规范写法为 `Assisted-by`（沿用 Git `*-by` 类 trailer 的命名习惯），匹配时大小写不敏感；允许多个 `Assisted-by`，但每一个都必须合法。
- `freeform` 兼容社区常见的自由文本写法（如 `Assisted-by: Claude Code`、`Assisted-by: ChatGPT`）；`agent-model` 是本仓库的 `<harness>:<model>` 扩展格式。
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
- 需要自动补全时，可配合 `opencode-assisted-by`、`codex-assisted-by`、`claude-assisted-by` 使用，由它们负责在缺失时注入，再由本 hook 校验最终格式。

## validate-assisted-role-owners

当提交信息中存在 `Assisted-Role` trailer 时，根据 `.agents/CODEOWNERS` 校验本次提交的改动文件是否在声明 identity 的允许范围内。identity 由 `Assisted-by` 的 harness 和 `Assisted-Role` 的 role 组合成 `@harness/role`。

### 身份与归一化

- harness 来自所有 `Assisted-by` trailer：取第一个 `:` 之前的内容；没有 `:` 则取整个值
- role 来自 `Assisted-Role` trailer；role 的含义和建议词表见上文“定义与命名”
- harness 和 role 在匹配前都做归一化：去掉首尾空白，整体转小写，连续空白替换为 `_`
  - `Claude Code` → `claude_code`
  - `DSH` → `dsh`
  - `OpenCode` → `opencode`
  - `Team/Reviewer` → `team/reviewer`
- 对每个 role 和每个 `Assisted-by` harness 组合出候选 identity，例如同时存在 `OpenCode` 和 `Codex` 时，`build` 对应的候选是 `@opencode/build` 和 `@codex/build`

### 行为

1. 从提交信息末尾的 trailer 块解析 `Assisted-Role`（键名大小写不敏感）；没有非空的 `Assisted-Role` 时直接通过。
2. 读取仓库根目录的 `.agents/CODEOWNERS`；文件不存在时直接通过。
3. 从所有 `Assisted-by` trailer 提取 harness；找不到 harness 时报告 `missing harness in Assisted-by trailer` 并阻止提交。
4. 对每个 `Assisted-Role` role：
   - 如果所有 harness 对应的候选 `@harness/role` 都不在 `.agents/CODEOWNERS` 中，报告 `unauthorized agent: @h1/role or @h2/role` 并阻止提交。
   - 否则在检查改动文件时，只要存在任意一个 harness 使 `@harness/role` 是该文件最后匹配规则的 owner 就通过；否则报告文件和所有候选身份并阻止提交。
5. 本次提交的改动文件来自 Git index（`git diff --cached --name-only -z --no-renames`），包含新增、修改、删除以及重命名的旧路径和新路径。
6. 存在多个 `Assisted-Role` 时，每个 role 独立检查；不同文件、不同 role 可以分别由不同的 `@harness/role` 覆盖。
7. 只检查 trailer 块，正文中的同名行不算；不会修改提交信息或文件。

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
- `Assisted-Role` 由 OpenCode/Codex 的 `shell-env` 插件或 Claude 的 `subagent-role-env` 插件注入，也可手动写入；`validate-assisted-role-owners` 只检查 `@harness/role` 是否在 CODEOWNERS 中有效，不验证该 role 是否由当前环境真实产生。
- 只检查 `commit-msg` 阶段可见的本地提交。

## 结构

```text
.
├── .pre-commit-hooks.yaml            # hook 清单：每个 hook 对应一个 id
├── pyproject.toml                    # Python 包与命令行入口
├── docs/superpowers/                 # 设计与实现计划
├── src/pre_commit_hooks/
│   ├── common/                       # 多个 hook 共享的代码
│   ├── opencode_assisted_by/         # 每个 hook 一个子包
│   ├── codex_assisted_by/
│   ├── claude_assisted_by/
│   ├── opencode_assisted_role/
│   ├── codex_assisted_role/
│   ├── claude_assisted_role/
│   ├── validate_assisted_by/
│   └── validate_assisted_role_owners/
└── tests/
    ├── common/
    ├── opencode_assisted_by/
    ├── codex_assisted_by/
    ├── claude_assisted_by/
    ├── opencode_assisted_role/
    ├── codex_assisted_role/
    ├── claude_assisted_role/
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

测试覆盖环境变量标记、两个格式、trailer 解析与改写、`Assisted-by` 和 `Assisted-Role` 注入与文件范围校验、CLI 退出码，以及真实 git 仓库中的 commit/merge/`--trailer` 场景。
