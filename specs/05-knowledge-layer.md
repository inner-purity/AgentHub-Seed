# 05 · 经验层（knowledge）

版本：v0.3（2026-12-21，v0.6 pctx / 0.7.0 Seed：归属、领域标签、可见性、修订历史、待复核、会话级沉淀、自动对账、Hub 级共享关系）

把会话里“踩过的坑 / 用户纠正 / 验证过的流程 / 需求结论”沉淀成**经验条目**，下次按需召回。
与 `docs/` 的区别：`docs/` 是长文档（项目资料、过程记录）；`knowledge/` 是可被召回、可演进、带状态与出处的小条目。

> v0.6 的沉淀唯一主路径：DSH 会话末尾的 **“总结本次会话”**（人工触发、先预览；点击“全部入库”即直接记为 verified、`verified_by=user`，不需要再到 AgentHub 页点“通过沉淀”）→ Agent 自动整理（只对账/合并/修正/关联，不另写一份总结）→ 人工只处理“待复核”和冲突。旧的逐轮 curator 与 Agent 自主写入工具均已退役；页面手工新增/编辑是唯一另一条人工入口。

## 目录

```
projects/<id>/knowledge/
├─ README.md
├─ entries/        已生效条目（verified / stale / superseded）
├─ inbox/          候选（candidate）——页面 AI 建议、人工创建或其它非会话总结入口；会话总结确认直接进 verified
├─ history/<id>/   每次内容修订前的旧版本：r<revision>-<timestamp>.md
├─ stats/          rejected.jsonl / reconcile.jsonl 等审计日志
└─ cache/（实际在 projects/<id>/cache）curation-queue / reconcile-queue.json / reconcile-proposals.json

<Hub>/sharing.yaml   Hub 级项目共享关系（用户数据，不属于 Seed 发布包）
```

条目文件名 = `<id>.md`（如 `K-SAMPLE-0001.md`；id 前缀为 `K-<PROJECT>`）。模板在 `templates/project/knowledge/`。**ID 不复用**：被拒绝或 superseded 的 id 也不再用作新条目。

## 条目格式

```markdown
---
id: K-SAMPLE-0001
title: 示例：在测试环境执行受控重启的正确方式
kind: procedure
status: verified
confidence: high
triggers: [重启, 受控退出, shutdown, 测试环境]
source: [session:<sid>#t12-t30, evidence:2026-01-01/example-run]
created: 2026-01-01
verified: 2026-01-01
origin: sample
topics: [pump, vacuum, ui-automation]
visibility: shared
revision: 2
needs_review: true
related: [K-SAMPLE-0007]
conflict_with: [K-SAMPLE-0009]
updated: 2026-01-02
revised_by: ai
revised_at: 2026-01-02
review_requested_at: 2026-01-02
review_note: 'supplement: 补充了边界条件'
---

【结论】...
【适用条件】...
【做法或根因】...
【边界/反例】...
【证据】...
```

| 字段 | 说明 |
|---|---|
| `id` | 唯一；默认 `K-<PROJECT>-NNNN`；不复用 |
| `title` | 一句话结论（<=约 240 字符） |
| `kind` | 建议 `procedure` / `pitfall` / `decision` / `requirement` / `suspected-risk`；允许自定义类别文本 |
| `status` | `candidate` → `verified` → `stale` / `superseded` |
| `confidence` | `low` / `medium` / `high` / `absolute`（固定枚举） |
| `triggers` | 召回关键词（中英文/标签），由查询匹配 |
| `topics` | 稳定的**领域标签**（小写英文或中文，如 `pump`、`vacuum`、`rf`、`wpf-uia`），用于跨项目匹配；与 `triggers` 分开 |
| `origin` | 所属项目 id（系统默认写成当前项目）；共享时据此标注来源，不随文件移动而改变 |
| `visibility` | `shared`（可被共享邻居读取，默认）或 `private`（永不出项目）；凭据、客户数据、仅本机有效路径等应设为 `private` |
| `revision` | 从 1 开始；每次内容变化 +1（edit/merge）；旧版存 `history/<id>/` |
| `needs_review` | 布尔。AI 修订了 `verified` 条目后由 `edit --by ai` 自动设置；`review` / `promote` 清除 |
| `related` / `conflict_with` | 关联/冲突条目 id 列表；`--conflict` 同时置 `needs_review` |
| `source` | 出处：`session:<sessionId>#t<起>-t<止>` / `evidence:...` / `docs:...` / `user` / `auto:session-summary` 等 |
| `created` / `verified` / `verified_by` / `verified_commit` | 日期与验证信息 |
| `updated` / `revised_by` / `revised_at` / `review_note` / `review_requested_at` | 修订与复核信息 |
| `stale_at` / `superseded_by` / `superseded_at` | 过期 / 被取代的处理记录 |

> `confidence` 是“证据强度”，`verified` 是“用户/测试复验通过”。AI 可依据新证据自动调整 confidence、可自动应用对 verified 的修正，但必须保留历史并置 `needs_review`，不能声称“用户已验证”。

## 状态语义

- `candidate`（放 inbox）：从会话/代码/推测提炼的线索；**只是提示，不是事实**，不能直接作为自动化/流程决策依据。
- `verified`（放 entries）：用户明确纠正/确认，或复验（测试/证据）通过。默认自动召回只注入 verified。
- `stale`：环境/版本变化后可能失效；用前要重新确认。
- `superseded`：被新条目或保留条目取代（`superseded_by` 指向保留者）；软删除，仍可读，不再参与普通召回。
- `needs_review` 是独立于 status 的标记：`verified` 不变，只表示“AI 改过，待复核”。`conflict_with` 也保持双方条目都在（不自动选边）。

`pctx validate` 检查 frontmatter、status、重复 id、source 非空、candidate 30 天未处理、verified 90 天未复核、近似重复；并检查 `visibility` 合法、`origin` 与项目一致（缺失或缺少 `topics` 给出 warning）、`needs_review` / `conflict_with` 提醒；同时校验 `sharing.yaml`（未知项目、非法关系）并给出共享问题列表。

## 生命周期命令

```powershell
pctx remember <project> --title ... --kind ... --body ... [--triggers ...] [--topics ...] [--visibility shared|private] [--source ...] [--status candidate|verified]
pctx edit     <project> <id> [--title ...] [--kind ...] [--confidence ...] [--triggers ...] [--topics ...] [--visibility ...] [--body ...|--body-file ...] [--source-add ...] [--by user|ai] [--reason ...] [--reviewed]
pctx review   <project> <id> [--note ...]        # 清除 needs_review 与 conflict_with，记录 reviewed_at/by
pctx promote  <project> <id> [--by user|test|review]   # candidate → verified，清除 needs_review
pctx reject   <project> <id>                     # 删除 inbox candidate；写 rejected.jsonl
pctx stale    <project> <id>                     # → stale（entries）
pctx merge    <project> <target> <source...>     # source 并入 target，source → superseded；target 归档 + revision+1
pctx supersede <project> <id> --by <target>      # 软删除并把 superseded_by 指向 target
pctx link     <project> <id> [--related <id>] [--conflict <id>] [--remove] [--note ...]
pctx sharing  [--project <id>] [--link A B] [--unlink A B] [--json]
pctx migrate-knowledge [project] [--visibility shared|private] [--dry-run]
```

- `remember` 默认 candidate；近似查重命中报 `duplicate of <id>`，不静默覆盖；`--allow-duplicate` 可跳过（供“总结→自动对账”流程用）。
- `edit` 内容变化时先归档旧版到 `knowledge/history/<id>/r<rev>-<timestamp>.md`，再写新内容并 `revision+1`、`updated`。`--by ai` 且条目为 verified → `needs_review: true`。`--reviewed` 可清除标记。
- `recall` 默认只搜 `verified + candidate`，不返回 `stale/superseded`；`--status` 显式指定；`--min-score` 过滤弱匹配；`--include-shared` 额外读取共享邻居的 `shared` 活跃条目（见下）。
- `merge` 仍是机械追加正文；**语义合并由 DSH 插件的整理 Agent 通过 `edit`/`supersede` 完成**。

## 召回与共享（Hub 级，v0.6）

`sharing.yaml`（Hub 根，schemaVersion 1）：

```yaml
schemaVersion: 1
shares:
  - [alpha, beta]
  - [beta, gamma]
```

- 关系**对称**、**只按 1 跳直接邻居**生效、**不可传递**：A–B、B–C 共享不代表 A–C 共享。示例中 alpha 与 gamma 都连 beta，但彼此不可见。
- 知识不复制、不建全局池；条目始终属于 `origin` 项目。共享是“读取可见性”。
- `recall <me> <query> --include-shared`：候选集 = 本项目活跃条目 + 每个直接邻居中 `visibility=shared` 的活跃条目；`private` 永不返回。**排序先本项目后共享**；同层按匹配分、verified>candidate、confidence、时间。JSON 每条带 `origin`、`shared`、`topics`、`visibility`、`revision`、`needs_review`、`related`、`conflict_with`。`--status stale|superseded` 时不引入共享条目。
- DSH 自动召回只注入 verified；当 Seed 声明 `knowledge.recall.shared` 特性时带上共享层，并在注入文本中明确：本项目优先、共享仅参考、冲突以本项目为准。
- **写权限**：条目只有属主项目能直接改（edit/supersede/stale/link/conflict）。其他项目只能投递修订提案：插件把提案写入属主项目的 `cache/reconcile-proposals.json`，由属主项目的整理流程按自己的规则应用（同样保留 history、verified 标 needs_review）。提案来源记 `from:<project>:<entryId>`。
- **桥接泄漏约束**：跨项目阅读不会自动产生跨项目复制。若未来允许综合多个项目的内容生成新条目，其可见范围取所有来源可见范围的交集（否则保持 private），除非用户显式放行。

## 条目粒度与命名约定（v0.6.1 起，写入/整理必须遵守）

- **主题级、少而精**：一条经验回答一个主题；同一主题下的多个结论、步骤、边界、反例和证据合并进同一条正文，不按子问题、轮次、文件/类名、参数或证据点拆条目。一个会话总结默认只产出 **1 条**主题级经验，默认上限 `sessionSummaryMaxPoints = 3`；只有互不相关的多个主题才拆分。
- **短标题**：目标 ≤40 个字符（中英混排按字符计），概括主题或核心结论。不写项目名/项目前缀、日期、版本号、括号来源说明（如“静态代码”“实测”）或子要点罗列；具体类名、命令、参数、路径写在正文。示例：`Foreline 前级压力误报的成因与处理`（好）而非 `E187 Foreline 监控实现与 ImproveForelineVlave 改动审查要点（静态代码）`（坏）。
- **少量规范标签**：`triggers` 2-5 个短搜索词，只放未来用户最可能搜索的词；不放项目名（由 `origin` 记录）、长类名/方法名/参数名、整句或近义重复；同一概念只留最常用写法。`topics` 1-3 个稳定的高层领域标签（小写英文或中文，如 `pump`、`vacuum`、`wpf-uia`、`alarm`）。`triggers` 不重复 `topics` 中的词。
- **谁负责**：DSH 插件在 prompt 中约束模型；`normalizeSummaryPoint` / `cleanReconcileFields` 再做确定性兜底（`compactAiTitle` 去项目前缀、去日期/来源括号、冒号前主句优先、48 字符硬上限；`normalizeAiTags` topics 小写去重≤3；triggers 去项目名、去与 topics 重复、去大小写/空格-连字符变体近重复、≤5）。`agenthub_remember` 工具在写库前应用同一组 helper。手动在 UI 新建/编辑时不强制截断，但建议遵守同一风格。
- 这些约定是检索效率的一部分：条目越具体、标题越长、标签越杂，召回时越难命中同一主题；宁可将细节收进同一条经验正文。

## 工作流程（v0.6：会话级总结 + 入库对账 + 已入库知识整理）

1. 会话进行到某一点：用户点击会话末尾的 **“总结本次会话”**（首次总结到当前全部轮次；之后点击只总结游标后的新增轮次，附带上次摘要作背景；“重新总结全部”忽略游标）。
2. 插件用 DSH 的会话记录（`sessionQuery.readSession`）组装对话：**每轮保留 human 文本 + 该轮最后一条 assistant 文本**；长会话先分块压缩；用当前会话 provider/model 先归纳主题，再提炼主题级经验点（默认 1 条，硬上限 `sessionSummaryMaxPoints=3`；标题/triggers/topics 遵守上面的收敛约定；带 kind/正文/confidence/visibility/轮次区间）。
3. 结果只在 host 内存作为**预览**存在（不写盘）；用户可勾选/编辑后点击“全部入库”——这就是用户的最终采纳。确认后每条 `remember --status candidate --topics --visibility --source session:<sid>#tA-tB --source auto:session-summary` 后**立即 `promote --by user`** → 写入 entries 为 verified（`verified_by=user`），不需要用户再到 AgentHub 页点“通过沉淀”，并更新会话游标。确认之前不写任何知识文件。
4. 写入的已验证条目进入 `cache/reconcile-queue.json`，异步触发**入库对账** Agent（不是设置页的「知识自动整理」）。它读取这些条目 + `recall --include-shared` 得到相关旧条目；模型输出关系与结构化 ops：`update` / `supersede` / `stale` / `link` / `conflict` / `propose`；一个条目可影响多条旧条目。入库对账只处理新条目/提案，不再做一次独立的会话总结或新建第二份知识。
5. `update` 只能落在当前项目拥有的条目上；verified 被改时经 `--by ai` 保留历史、递增 revision、置 needs_review；候选被并入旧条目时 `supersede` 候选指向旧条目；冲突保留双方标 conflict；其他项目条目只能 `propose`。
6. 每次整理写 `knowledge/stats/reconcile.jsonl`（触发候选、关系、ops、applied、errors、模型路由）。队列成功处理后才移除；模型失败保留队列；只有本次有进展才自动继续下一批，避免失败风暴。
7. 入库对账触发：会话总结确认后异步（默认 6 秒）；跨项目提案到达属主项目后自动。它没有独立定时器。

## 已入库知识整理（knowledge review；用户所说的“知识自动整理”）

这是独立于 inbox/候选对账的另一条自动链路，作用对象是 `knowledge/entries/` 中 `status=verified` 的**已入库知识**（不含 candidate/stale/superseded）。

1. **范围与选批**：只读本项目 verified 条目；按每条的 `reviewedAt` 最久未整理优先选取一批（`knowledgeReviewMaxChars` 默认 30000、`knowledgeReviewMaxEntries` 默认 30）；大库分批覆盖，剩余条目在下次整理继续。输入可能只是全库一批，prompt 只准引用本批 id。
2. **反思**：模型通读条目，识别重复/近重复、同主题拆得过细、可互补合并、矛盾/过时、缺边界、可提炼的总纲主题；结果写入 `reflection` 字段。没有可改的 `ops: []`。
3. **知识库内校验**：只依据条目正文、来源与彼此印证；不编造输入外的代码/测试/外部事实。无法裁决的矛盾用 `conflict` 保留双方；只有输入中有明确依据才 `update`/`stale`。本轮不读项目代码（代码级校验是后续扩展）。
4. **融合**：同一主题的多个条目选 keep，`update` 综合正文（完整、自包含、保留可操作细节和边界、主题级粒度），其余 `supersede` → keep；可 `link` 相关条目；verified 的修改走 `pctx edit --by ai` → history、revision+1、needs_review；不删除条目、不改非 verified、不引用输入外 id。
5. **主题总纲（索引）**：`create` 新建 `kind=index` 条目 —— 导读而不是新事实，只汇总输入中已有结论/边界/适用并列出关键明细 id；仅有 existing index 时用 update 更新，不重复新建；每轮最多 2 篇，sourceIds 必须为本项目 verified id。新建用 `pctx remember --status verified --needs-review --source auto:knowledge-organize --source from-entry:<id>`（feature `knowledge.review-pending-create`），所以它是 verified 但带 `needs_review`，等用户复核。private 来源强制总纲 private；confidence 不高于最低来源 confidence。
6. **触发**：DSH 定时（`knowledgeReviewIntervalHours` 0/6/12/24/168，默认 0；30 分钟 tick + 启动到期补跑；`lastKnowledgeReviewAt`）、Settings「立即触发一次整理」（所有项目）/ 各项目「立即整理」、`/agenthub organize [project]`。每次运行记 `knowledge/stats/organize.jsonl`，状态 `cache/knowledge-review-state.json`（lastRunAt/lastReflection/lastStats/reviewedAt）。模型失败不写 reviewedAt；ops 错误记录但不丢弃。
7. **与入库对账的区别**：入库对账（`reconcile.jsonl`，队列/提案）由会话确认/提案触发，是“新条目对账”；知识自动整理（`organize.jsonl`，全库 verified 分批）由用户显式定时/立即触发，是“已入库知识的反思、校验、融合、总纲沉淀”。不要再用“知识自动整理”指代前者。

## 自动化边界（v0.6）

- **会话总结先预览后入库**（人工确认）；不自动逐轮写入。
- **candidate** 层可由 Agent 自动合并/改写/补证据/标 superseded；**verified** 的修正可自动应用，但必须保留历史并标 `needs_review`（人工复核清除）。
- **冲突永不自动选边**；`stale`/`superseded` 均为软删除、可回滚（history / supersede 关系）。
- Agent 不修改其他项目的条目，只投递提案；共享关系本身由用户/Hub 维护，Agent 只能建议、不能自动加边。
- 跨项目共享是本地 Hub 内、按显式关系生效的；默认 `shared`，敏感内容应 `private`；不联网、不自动上传。

## 存量迁移

旧条目（v0.5 前无新字段）用 `pctx migrate-knowledge [project] [--visibility shared|private]` 回填 `origin`（取所在项目）、`visibility`（默认 shared）、`topics: []`、`revision: 1`，并在改动前把旧版归档到 `knowledge/history/`。`topics` 由 Agent 按标题/触发词/正文批量赋值（如 pump、vacuum、rf、efem、alarm、ui-automation）。迁移不改正文与 status。

## 护栏

- 不存密钥、口令、令牌；从会话提取要先脱敏；敏感条目 `visibility: private`。
- 环境噪声不学；未验证的推测只能是 `candidate` / `suspected-risk`，不得声称用户已验证。
- 召回是辅助；与当前代码/可复现证据冲突时，以代码和证据为准，并通过整理/复核更新条目。
- 不物理删除历史与审计（history、rejected.jsonl、reconcile.jsonl、organize.jsonl）；不绕过 `pctx edit --by ai` 直接改写 verified 条目。
- `origin`、`topics`、`visibility` 是共享与排序的基础，新条目必须写；旧条目迁移后再开启共享。
