---
name: {{project_id}}-context
description: {{project_name}} 项目总入口。进入该项目仓库或处理需求、缺陷、验证前先加载：项目结构、文档与经验入口、pctx 用法与安全边界。
---

# {{project_name}} 项目入口（AgentHub）

本 skill 是「{{project_id}}」上下文的路由入口。项目包在 `{{hub_path}}/projects/{{project_id}}/`。

## 什么时候用

- 在本仓库做任何分析、改代码、验证之前。
- 处理需求、缺陷、现场问题、UI 验证、发布检查。

## 先做

1. 读项目卡 `{{hub_path}}/projects/{{project_id}}/card.md`。
2. 用 `pctx show {{project_id}}` 看清单；`pctx doctor {{project_id}}` 看适配状态；`pctx search {{project_id}} <关键词>` 搜 Hub 资料。
3. 开始任务前按关键词召回经验：`pctx recall {{project_id}} "<任务关键词>"`；verified 可直接遵循，candidate 只是线索。
4. 查代码事实一律回到仓库内搜索 / 读文件，不要只凭本 skill 或历史文档。

## 文档与经验怎么读

- `docs/project/` — 项目生命周期文档（相对权威，但可能过期）。
- `docs/process/` — 过程文档（调查、复盘、历史结论）；可能过期。
- `knowledge/` — 原子经验条目（candidate 只是提示，verified 才可直接遵循）。任务结束/用户纠正后用 `pctx remember {{project_id}} ...` 沉淀（详见 Hub `specs/05-knowledge-layer.md`）。
- `docs/inbox/` — 待审草稿，不能当结论。
- 与当前代码或可复现证据冲突时，以代码和证据为准；任务结束时提出文档修订建议。

## 还没补全的（刚接入时）

- 构建 / 测试 / 运行命令（`project.yaml` → `commands`；验证后才把 `verified` 改为 true）。
- 运行入口进程、日志位置、配置 / 数据库位置。
- 安全边界（`project.yaml` → `safety`）。
- 第一个验收场景（`scenarios/`）。

## 维护

- 新调查 / 方案 → `docs/process/`；正式项目资料 → `docs/project/`；待审稿 → `docs/inbox/`。
- 重要事实变化后更新 `card.md`，再运行 `pctx validate {{project_id}}`。
- 不要直接改 `.dsh/skills` 链接（它指向 Hub 的 `skills/`）。
- **若要修改的是 Hub/Seed 本身**（`tools/pctx`、`templates/`、`specs/`、适配器或插件，而不是本项目），先读 `{{hub_path}}/DEVELOPMENT.md`，结束前更新受影响的章节并把改动记入「未发布变更」；**不要自行升版本、打 tag、push 或发布**，只有用户明确要求发布时才走发布流程。普通项目代码/知识改动不需要改 Seed 版本。
