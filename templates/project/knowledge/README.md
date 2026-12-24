# knowledge/（经验层）

原子经验条目：**一条只讲一件事**，带触发词 / 状态 / 出处，便于下次按需召回（而不是每轮全读）。

- `entries/` — 已生效条目（verified / stale / superseded）
- `inbox/` — 从会话总结、自动整理或手工写入、尚未采纳的候选
- `history/<id>/` — 每次内容修订前的旧版本（自动归档；便于回滚/审计）
- `stats/` — `rejected.jsonl`、`reconcile.jsonl` 等审计日志

每个条目除 id/title/kind/status/confidence/triggers/source 外，还带 `origin`（所属项目）、`topics`（领域标签）、`visibility`（`shared` / `private`）、`revision`、`needs_review` 等字段；AI 自动修订 verified 条目后必须保留历史并标“待复核”。

## 命令

```powershell
$Hub = 'C:\path\to\AgentHub'    # 用户选择的 Hub 目录
$P = "$Hub\tools\pctx\pctx.py"
py -3 $P remember <project> --title "..." --kind pitfall `
  --triggers "关键词, 关键词" --topics "pump, vacuum" --visibility shared `
  --source "session:..." --body "..."
py -3 $P recall <project> "<关键词>" --include-shared
py -3 $P edit <project> <id> --by ai --reason "补充边界" --body "..."
py -3 $P review <project> <id>
```

`status` 默认 `candidate`（写入 inbox）；用户明确纠正/已复验才用 `--status verified`（写入 entries）。
kind：`procedure | pitfall | decision | requirement | suspected-risk`。

**写之前先收敛**：一条经验回答一个主题；同一主题下的多个结论、步骤、边界、反例合并进同一条正文，不按子问题/轮次/文件拆条。标题目标 ≤40 个字符，不写项目前缀/日期/括号来源或子要点罗列；`triggers` 2-5 个短搜索词；`topics` 1-3 个高层领域标签且不重复 triggers；具体类名/命令/参数写正文。DSH 的会话总结、入库对账与已入库知识整理都按此规则约束；Agent 不再有自行写知识的工具，统一由用户确认会话总结或页面人工编辑入库。`kind: index` 是知识自动整理生成的主题总纲/索引（通常 verified + `needs_review`，等用户复核）；总纲只汇总已有 verified 结论并列出关键明细 id，不是新事实。

规则见 Hub `specs/05-knowledge-layer.md`；candidate 只是提示，不是事实。不要把密钥/环境噪声写进来。
默认 `visibility: shared`（在 Hub 共享关系里被直接邻居读取）；凭据、客户数据、仅本机有效的条目用 `private`。
