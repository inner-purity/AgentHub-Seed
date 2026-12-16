# 05 · 经验层（knowledge）

版本：v0.2（2026-12-15，加入生命周期、查重、审阅、自动召回/LLM curator）

把会话里“踩过的坑 / 用户纠正 / 验证过的流程 / 需求结论”沉淀成**原子经验条目**，下次按需召回。
与 `docs/` 的区别：`docs/` 是长文档（项目资料、过程记录）；`knowledge/` 是一条一事、带触发词与状态、可直接用于决策的小条目。

## 目录

```
projects/<id>/knowledge/
├─ README.md
├─ entries/        已生效条目（verified / stale / superseded）
├─ inbox/          候选（candidate），来自 LLM curator 或 Agent 随手记录
├─ stats/          rejected.jsonl 等审计日志（可选）
└─ cache/curation-queue/  （实际在 projects/<id>/cache）待 LLM curator 整理的原始轮次
```

条目文件名 = `<id>.md`（如 `K-SAMPLE-0001.md`；id 前缀为 `K-<PROJECT>`）。模板在 `templates/project/knowledge/`。

## 条目格式

```markdown
---
id: K-SAMPLE-0001
title: 示例：在测试环境执行受控重启的正确方式
kind: procedure
status: verified
confidence: high
triggers: [重启, 受控退出, shutdown, 测试环境]
source: [evidence:2026-01-01/example-run, session:2026-01-01]
created: 2026-01-01
verified: 2026-01-01
---

命令：...
不要：...
```

| 字段 | 说明 |
|---|---|
| `id` | 唯一；默认 `K-<PROJECT>-NNNN` |
| `title` | 一句话 |
| `kind` | `procedure` / `pitfall` / `decision` / `requirement` / `suspected-risk` |
| `status` | `candidate` → `verified` → `stale` / `superseded` |
| `confidence` | `low` / `medium` / `high` / `absolute`（界面显示 低/中/高/绝对可信）；固定枚举，不可自定义 |
| `kind` | 内置建议：`procedure` / `pitfall` / `decision` / `requirement` / `suspected-risk`；**允许用户自定义类别文本** |
| `triggers` | 触发词/标签（next recall 靠它 + 标题/正文关键词） |
| `source` | 出处：`session:...` / `evidence:...` / `docs:...` / `user` |
| `created` / `verified` | 日期 |
| `verified_by` | `user` / `test` / `review`（promote 写入） |
| `verified_commit` | promote 时项目 git HEAD 短哈希（可追溯） |
| `stale_at` / `superseded_by` | `stale` / `superseded` 处理记录 |

## 状态语义

- `candidate`（放 inbox）：从会话提炼的候选，或代码阅读得到的怀疑；**只是提示，不是事实**，不能直接作为自动化/流程决策依据。
- `verified`（放 entries）：用户明确纠正/确认，或复验（测试/证据）通过。
- `stale`：环境/版本变化后可能失效；用前要重新确认。
- `superseded`：被新条目取代（新条目通过 `supersedes` 指向旧 id；旧条目标 superseded）。

`pctx validate` 会检查 frontmatter、status、重复 id、source 非空、candidate 30 天未处理、verified 90 天未复核、以及近似重复（title/body 相似度），并对 “candidate 放在 entries” / “verified 放在 inbox” 给 warning。

## 生命周期命令

```powershell
pctx promote <project> <id> [--by user|test|review]   # candidate inbox → verified entries；写 verified 日期/by/commit
pctx reject  <project> <id>                            # 删除 inbox candidate；写 knowledge/stats/rejected.jsonl 审计
pctx stale   <project> <id>                            # candidate/verified → stale（挪到 entries）
pctx merge   <project> <target> <source...>            # 内容并入 target；source → superseded（写 superseded_by）
```

- `remember` 默认近似查重（body 相似度 ≥0.88，或 title≥0.80 且 body≥0.55 等）；命中则报 `duplicate of <id>` 不写。确实要新建可 `--allow-duplicate`。
- `recall` 默认只搜 `verified + candidate`，不再返回 `stale/superseded`；`--status` 可显式指定。`--min-score N` 可过滤弱匹配。
- 自动召回（DSH）只注入 **verified** 且 `score >= autoRecallMinScore` 的条目；candidate 仅在显式 `agenthub_recall` 中可见。

## 命令

```powershell
$Hub = 'C:\path\to\AgentHub'    # 用户选择的 Hub 目录
$P = "$Hub\tools\pctx\pctx.py"

# 记录（默认 candidate → inbox）
py -3 $P remember <project> --title "..." --kind pitfall `
  --triggers "关键词,关键词" --source "session:<id>" --body "..."

# 用户明确纠正/已验证的流程 → verified（写 entries）
... --status verified --confidence high

# 召回（默认 verified + candidate，按相关度、status、confidence 排序）
py -3 $P recall <project> "<关键词>"
py -3 $P recall <project> --status verified --limit 20
```

`--body-file` 可读入长正文；`--id` 可指定 id。`pctx remember` 不覆盖已有 id；已有条目用 `pctx edit` 原地编辑（`pctx get` 读取单条；status 保留，写 `updated` 日期）。
`confidence` **固定为 4 级**：`low/medium/high/absolute`（界面显示 低/中/高/绝对可信），用户只能选择不能自定义；`kind` 与 `triggers` 标签可以由用户自定义。
插件富界面：新增经验 / 编辑候选或已验证条目 / 逐条 AI 优化讨论（AI 只返回建议，需用户保存）/ 通过沉淀 / 按标题筛选 / 可搜索、可模糊匹配的标签选择器 / 分页。标题与标签筛选为 AND，作用于候选、已验证与召回结果。AI 建议不直接写文件。
`pctx search` 也会搜 `knowledge/`。

工作区手动绑定只存在于 DSH 插件 profile（`agenthub-workspaces.json`），是 workspace path → project id 的别名，不会修改 `project.yaml.root` 或知识数据；独立 pctx CLI 在没有插件绑定时仍按 `root`/git common dir 解析，新路径可用显式 project id。

## 工作流程（Agent 工具调用 + DSH 自动召回/LLM curator）

1. 任务开始：`pctx recall <project> "<任务关键词>"`（DSH 会自动召回 verified；也可用 `agenthub_recall` 显式搜索）→ 看相关条目（带状态/置信/出处）。
2. 执行中：`verified` 可直接遵循；`candidate` 只能当探索线索；`suspected-risk` 先验证。
3. 任务结束/用户纠正时，写一条：
   - 用户明确说的做法/纠正 → `--status verified`（写清出处）；
   - 自己调查后、还没被确认的 → `candidate`；
   - 需求实现完成后：解决的问题、根因、高风险怀疑点（怀疑点用 `kind: suspected-risk`，不写成已验证）。
4. 周期性审阅 inbox：复验后移入 entries（改 status/verified 日期）；过期标 stale；冲突标 superseded。

## 自动化边界（v0.4）

- **已有**：`pctx remember / recall / promote / reject / stale / merge`、校验、Agent 按入口 skill 主动记录/召回。
- **DSH 插件 v0.4**：
  - 自动召回：`agent/pre-step` → verified-only + 分数阈值 + 中文 bigram query → 注入 `agenthub-recall` 消息。
  - 自动沉淀：`agent/turn-stopping` 只把非琐碎的顶层轮次写入 `projects/<id>/cache/curation-queue/*.json`（**不直接写 knowledge**）；8s 后（可配置）自动用 LLM curator 整理；LLM 只产出 candidate。
  - `/agenthub curate` 和 `agenthub_curate` 工具可立即处理队列；`agenthub-review` 面板可 promote/reject/stale/merge。
- **尚未实现**：其它 IDE 的 collector/hook（仍靠入口 skill 规则）、embedding 语义检索与反馈重排、跨项目提升。
- `history/` 仍为空占位；`pctx retro` 是计划项。

## 护栏

- 不存密钥、口令、令牌；从会话提取要先脱敏。
- 环境噪声不学（baseline 告警、FabConnect No Active Connection 等）。
- 不把推测写成 verified；`suspected-risk` 必须验证后才能升级。
- 召回是辅助；与当前代码/可复现证据冲突时，以代码和证据为准，并更新条目状态。
- 全局经验（跨项目的通用做法）先项目内验证；提升到全局是单独动作（未来）。
