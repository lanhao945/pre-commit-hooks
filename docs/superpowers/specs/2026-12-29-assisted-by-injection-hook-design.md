# Assisted-by 自动注入 hook 设计

## 意图

`validate-assisted-by` 只校验、不补全。新增一个 `prepare-commit-msg` hook：当 Git commit 发生在 coding agent 环境中时，自动写入或补全提交信息的 `Assisted-by: <harness>[:<model>]` trailer。`model` 来自 codex/opencode 插件注入的 `AGENT_MODEL`。

## 目标

- 识别当前 harness（沿用现有环境变量检测）。
- 取 `AGENT_MODEL` 作为 model；无法取得时只写 `Assisted-by: <harness>`。
- 正确处理提交信息正文、`--trailer` 传入的 trailer、已有 `Assisted-by` 在 trailer block 中任意位置的情况。
- 保留其他 hook 注入的 trailer，不假设 `Assisted-by` 是最后一行。
- 与现有 `validate-assisted-by` 配合工作，并将注入顺序规则写进 README。

## 非目标

- 不改 `validate-assisted-by` 的校验规则（用户确认保持 `agent-model` 严格规则；`AGENT_MODEL` 中的空白、`:` 和其他控制字符在注入时替换为 `-`）。
- 不解析 `git commit --trailer` 的命令行参数；实测 Git 2.53 在 `prepare-commit-msg` 运行前已把它写入 message 文件。
- 不把正文中的同名行当作 trailer；Git 只识别消息末尾的 trailer block，与现有校验保持一致。
- 不修改其他 trailer 的内容或顺序。

## 已确认事实与设计取舍

- `--trailer` 的值在 `prepare-commit-msg` 阶段已在 message 文件中，注入 hook 只需处理该文件。
- Hook 顺序：同一 stage 内 pre-commit 按配置列出顺序执行；不同 stage 按 Git 固定顺序，`prepare-commit-msg` 先于 `commit-msg`。
- harness 命名：沿用检测结果的显示名，`DSH` 映射为 `DeepSeek Harness`；多个标记同时命中时取检测顺序中的第一个。
- `AGENT_MODEL` 处理：去掉首尾空白，再把每个空白字符、`:` 和其他控制字符替换为 `-`。
- 版本发布：本次发布 `0.2.0` 并推送 tag。

## 方案对比

- **A. 独立的 `add-assisted-by` hook（`prepare-commit-msg`） + 保留 `validate-assisted-by`（`commit-msg`）。** 注入、校验职责分离；Git 阶段顺序天然保证先补全再校验；同阶段其他注入 hook 可通过配置顺序控制先后。选用。
- **B. 让 `validate-assisted-by` 在 `commit-msg` 阶段顺便注入。** 校验 hook 变为会修改提交信息，且注入发生在其他 `prepare-commit-msg` hook 之后，顺序不清晰。不选。
- **C. 用脚本包装 `git commit`。** 无法覆盖 `git merge`、`--amend`、编辑器等所有入口，也与 pre-commit 体系重复。不选。

## 行为设计

### 新增 hook

- id：`add-assisted-by`；entry：`add-assisted-by`；language：`python`；stage：`prepare-commit-msg`。
- 未检测到 harness：不读取也不修改 message，退出 0。
- 检测到 harness：读取 `AGENT_MODEL`，清洗得到 `model`（可为空）。

### 提交信息规则

- 通过 Git 的 trailer 解析取得末尾 trailer block 中的 `Assisted-by`（大小写不敏感）。
- 完全没有 `Assisted-by`：在 trailer block 末尾追加 `Assisted-by: <harness>` 或 `Assisted-by: <harness>:<model>`。
- 已有 `Assisted-by`：
  - 值符合现有 `agent-model` 规则（恰好一个冒号、两侧非空、model 无空白）：不动。
  - 缺 model（无冒号、冒号后为空、值为空）：
    - 保留已有 agent 前缀，补 `:<model>`；前缀为空时用检测到的 harness。
    - 无 `model` 时：空值补成 `<harness>`；`Agent:` 补成 `Agent`；已有 `Agent` 不动。
  - 其他非法形态（多冒号、model 含空白等）：不改写，交给 `validate-assisted-by` 报告。
- 多条 `Assisted-by`：逐条处理；其余 trailer、正文、注释行和行尾格式保留。
- 只处理 Git trailer block；`---` 分隔线之后的内容不修改。
- 新增 trailer 使用 `git interpret-trailers --in-place`；改写已有 `Assisted-by` 值只替换对应的 trailer 行，不移动其位置。

### 配置与顺序

- 同时启用时，`.pre-commit-config.yaml` 需设置 `default_install_hook_types: [prepare-commit-msg, commit-msg]`。
- 推荐在 `hooks` 中列出 `add-assisted-by` 与 `validate-assisted-by`；同一 stage 内按列出顺序执行，不同 stage 顺序由 Git 固定。
- 后续新增其他注入 hook：若同在 `prepare-commit-msg`，调整配置中的列出顺序即可控制先后；`add-assisted-by` 不依赖也不覆盖其他 trailer。
