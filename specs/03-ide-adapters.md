# 03 · IDE 适配清单

版本：v0.1（2026-12-15）

## 适配器是什么

适配器是 Hub 与某个 Agent/IDE 之间的**薄前端**。它只做两件事：

1. 在项目根目录写一个很短的入口文件（如 `AGENTS.md`），告诉 Agent：项目已登记在 AgentHub，先读 card、入口 skill 和哪些文档；
2. （可选）把 Hub 的 `skills/` 目录暴露到该 IDE 会自动发现的位置（目录链接/复制）。

正文永远只在 Hub 一份。适配器不拥有逻辑、不存数据、不存提示词副本。

## v0.1 已实现

| id | 名称 | 入口文件 | skills 暴露 | 状态 |
|---|---|---|---|---|
| `dsh` | DeepSeek Harness | `AGENTS.md`（托管块） | `.dsh/skills` 目录 junction → `<hub>/projects/<id>/skills` | 已实现，已在首个接入项目验证 |
| `generic` | AGENTS.md 通用 | `AGENTS.md`（托管块） | 无 | 已实现，已在首个接入项目验证 |

依据（本机 DSH 0.3.0-rc.2）：项目级 skill 从“最近的含 `.git` 的祖先”下的 `.dsh/skills`、`.agents/skills` 发现；AGENTS.md 系列指令按 cwd 加载。因此不需要写 DSH 插件。

## 计划中（需验证后启用）

| id | 入口文件 | skills 暴露 | 备注 |
|---|---|---|---|
| `claude-code` | `CLAUDE.md` | `.claude/skills` | 以目标版本实际规则为准 |
| `codex` | `AGENTS.md` | 待核（可能 `.agents/skills`） | 复用 AGENTS.md 入口 |
| `cursor` | `.cursor/rules/agenthub.mdc` | 待核 | 规则文件格式待验证 |
| `copilot-vscode` | `.github/copilot-instructions.md` | 待核 | 也可用 instructions 子文件 |
| `gemini-cli` | `GEMINI.md` | 待核 | — |
| `windsurf` | `.windsurf/rules/...` | 待核 | — |
| `mcp` | — | — | 可选：把 `pctx` 命令暴露为 MCP 工具，供支持 MCP 的 IDE 使用；不是必须 |

计划中的适配器没有 `adapters/*.yaml` 定义，也不会被 `pctx render` 选中。

## 适配器定义

`<hub>/adapters/<id>.yaml`：

```yaml
schemaVersion: 1
id: dsh
name: DeepSeek Harness
status: active          # active | planned
notes: "依据版本与备注"
entry:
  file: AGENTS.md       # 相对项目根
  mode: managed-block   # pctx 管理的文本块
skills:
  dir: .dsh/skills      # 相对项目根；可选
  mode: junction        # Windows 目录 junction（v0.1 只支持这个）
```

## 渲染行为（`pctx render <id>`）

- 在入口文件写入/更新一段带标记的托管块：

  ```
  <!-- pctx:managed:begin project=<id> -->
  ...（Hub 路径、card、入口 skill、pctx 命令、文档目录、安全边界指针）
  <!-- pctx:managed:end project=<id> -->
  ```

  文件不存在则创建；已存在则只在末尾追加托管块；已有托管块则原位替换。其他内容不动。**幂等**。
- 为 `skills.dir` 创建目录 junction（若不存在）；若已存在且指向同一目标则跳过；若指向别处或是一个普通目录则报错，不覆盖。
- 把入口文件和 skills 目录加入 `<repo>/.git/info/exclude`（本机适配入口默认不提交）。如果项目不是 git 仓库则跳过。
- 渲染结果不包含完整项目手册，只指向 Hub；真正的上下文由 skill 按需加载。

## 新增一个 IDE 适配器

1. 在 `adapters/` 新建 `<id>.yaml`，写清 entry 文件与 skills 位置（依据该 IDE 当前版本文档，并在 notes 记版本）；
2. 如果它的加载方式不能由现有 mode 表达，再扩 `pctx` 的 renderer（并在本文件记录）；
3. 在项目 `project.yaml` 的 `adapters` 中加上 id，运行 `pctx render <project>` 与 `pctx doctor <project>`；
4. 用那个 IDE 实测“新会话能看到入口提示、能加载 skill”；把结果记在 PR/备注里。

## 为什么是 AGENTS.md + SKILL.md

- `AGENTS.md`：通用的项目指令入口，多个 Agent 工具读取；入口里只放指针，避免重复和维护两份提示词。
- `SKILL.md`（Markdown + YAML frontmatter）：跨工具的 skill 格式；DSH 已支持从项目目录发现。每个 skill 一个目录，按需加载。
- 不支持自动加载的 IDE，用它的入口文件指向 `skills/INDEX`（后续生成）或 `card.md` 作为降级。
