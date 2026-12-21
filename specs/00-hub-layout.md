# 00 · Hub 目录约定

版本：v0.3（2026-12-21）

## 根

Hub 根由三处确定（优先级从高到低）：CLI `--hub`、环境变量 `PCTX_HOME`、`pctx.py` 所在的 `<hub>/tools/pctx/` 向上查找 `hub.yaml`。整个目录可整体搬移；搬移后重新 `pctx render`，更新适配入口里的绝对路径。

Hub 位置由用户选择（或通过绑定/初始化向导设置）；DSH 插件的默认候选是 `~/Documents/AgentHub`（由 `os.homedir()` 推导），优先级见 `specs/06-dsh-plugin.md`。通用文档/代码中不得写死任何个人绝对路径。

## 目录树

```
<hub>/
├─ hub.yaml                      Hub 配置
├─ sharing.yaml                  （用户数据，可选）Hub 级项目共享关系：对称、不可传递
├─ seed.json                     Seed 发布清单（seedVersion / contractVersion / features）
├─ DEVELOPMENT.md                Agent 开发与维护手册（改 Seed 必读；日常记「未发布变更」，发布须用户明确授权）
├─ README.md
├─ specs/                        契约（本目录）
├─ adapters/<adapter-id>.yaml    IDE 适配器定义
├─ templates/project/            P3：新项目模板（pctx new 使用）
├─ skills/<skill-name>/SKILL.md  全局 skill（如 agenthub-bootstrap）
├─ tools/
│  └─ pctx/                      Hub 级引擎：通用、确定性命令
└─ projects/<project-id>/
   ├─ project.yaml               项目清单（机器可读）
   ├─ card.md                    短项目卡（≤ cardMaxChars）
   ├─ prompts/                   （预留）提示词包
   ├─ skills/<skill-name>/SKILL.md
   ├─ docs/
   │  ├─ project/                项目生命周期文档
   │  ├─ process/                过程文档（Agent 生成，可能过期）
   │  └─ inbox/                  待审草案
   ├─ knowledge/                 经验条目：entries/（verified/stale/superseded）、inbox/（candidate）、
   │                             history/<id>/（修订前旧版）、stats/（rejected.jsonl / reconcile.jsonl）
   ├─ scenarios/                 验收场景与断言
   ├─ evidence/                  运行证据（截图、日志摘录、报告）
   ├─ history/                   （预留）归一化历史对话
   ├─ tools/                     项目专属 driver（UIA / 构建 / 日志）
   └─ cache/                     自动生成的索引，可随时删
```

## 归属

| 路径 | 内容 | 事实性 |
|---|---|---|
| `projects/<id>/project.yaml` | 路径、命令、运行环境、安全边界 | 配置事实 |
| `projects/<id>/card.md` | 给 Agent 的第一份短上下文 | 索引，不是完整事实 |
| `projects/<id>/skills/` | 操作手册、流程、代码地图用法 | 指导，可能过期 |
| `projects/<id>/docs/project/` | 项目生命周期文档 | 项目参考，可能过期 |
| `projects/<id>/docs/process/` | 根因分析、调查、复盘等过程文档 | 历史结论，可能过期 |
| `projects/<id>/docs/inbox/` | 待审草稿 | 未采纳 |
| `projects/<id>/knowledge/` | 经验条目：entries / inbox / history / stats；带 origin、topics、visibility、revision、needs_review | 经验（需状态与出处） |
| `<hub>/sharing.yaml` | 项目间共享关系（对称项目对；只按直接邻居生效） | 用户配置（入共享索引；不进 Seed 包） |
| `projects/<id>/scenarios/` | 可执行验收场景 + 断言 | 判据 |
| `projects/<id>/evidence/` | 运行产物/证据 | 产出 |
| `projects/<id>/cache/` | 代码索引等 | 可重建，不作正本 |

规则：

- **所有 Agent 资料以 Hub 为正本**。项目 repo 只放渲染出来的薄适配入口（`AGENTS.md`、`.dsh/skills` 目录链接等）；v0.1 默认用 `.git/info/exclude` 排除这些本机入口，不提交。
- 项目代码、日志、数据库、配置原件留在原位置，由 `project.yaml.root` 引用；Hub 不复制。
- 目录名 = 项目 ID；`project.yaml.id` 必须一致。
- 文本使用 UTF-8。项目包内部路径相对 `<hub>/projects/<id>/`；`project.yaml.root` 用绝对路径。
- 不存密钥、口令、令牌。
- `sharing.yaml`、`projects/`、`knowledge/history`、`knowledge/stats` 属于用户数据：不提交到 Seed 仓库、不进入 Seed 发布包。
- 字段与目录只做加法兼容；破坏性变更提升 `schemaVersion`。

## 文档分区

`docs/project/`、`docs/process/`、`docs/inbox/` 的边界见 [04-docs-taxonomy.md](04-docs-taxonomy.md)。核心原则：过程文档与生命周期文档分目录隔离，不混放。

## 验证

`pctx validate <id>` 检查清单、目录与 skill 结构；`pctx doctor <id>` 另外检查适配入口是否已渲染、是否漂移。
