# AgentHub Seed · Agent 开发与维护手册

> **给下一位 Agent / 开发者：先读这份文档，再改 AgentHub Seed 或 `dsh-agenthub` 插件。**
> 每次改动 Seed 核心（`tools/pctx`、`templates/`、`specs/`、`adapters/`、`seed.json`、`README.md`、`MAINTAINING.md`、本文件、Hub 级 skills）或插件后，更新受影响的「当前状态」「设计决定」「优化待办」，并把改动摘要记入「未发布变更」。
> **发布授权（用户要求，2026-12-21）：改完 ≠ 发布。** 不要自行升版本号、打 tag、push main、创建 GitHub Release 或更新 release-index；只有用户明确要求发布时才按 §7「发布授权规则」操作。
> 不要删除历史记录；版本是追加式的。发布时才把「未发布变更」移入「版本记录」并升版本；若改动了插件依赖的结构或命令契约，再同步 `contractVersion` 与插件支持范围。

**文档分工：** [README.md](README.md) 是 GitHub 公开介绍与使用；[MAINTAINING.md](MAINTAINING.md) 是 Hub 维护者的手动维护指南；本文件是 Agent / 开发者的完整设计、版本历史与维护规则。

最后更新：2026-12-21 · 当前 Seed `0.7.1` · `contractVersion 2` · pctx `0.6.0` · 插件 `0.6.1`。

---

## 1. 这个 Seed 是什么

AgentHub 是一个**文件优先、项目无关、IDE 无关**的本地项目上下文枢纽：

- `projects/<id>/` 是用户项目资料、知识、场景、证据与工具（**用户数据，不属于 Seed 发布包**）；
- `projects/<id>/knowledge/` 是原子经验（candidate / verified / stale / superseded）；
- `tools/pctx/pctx.py` 是不调用 LLM、不联网的确定性 CLI；
- `adapters/`、`templates/`、`specs/`、`skills/` 是通用规则、脚手架与规范；
- DSH 插件 `dsh-agenthub` 只是**薄适配层**：读 cwd → 调 `pctx` → 注入上下文/召回/队列化候选 → 提供工具与审阅页面。

**Seed = AgentHub 的通用发布包**：`hub.yaml`、`seed.json`、`tools/`、`specs/`、`adapters/`、`templates/`、`skills/`、`README.md`、`AGENTS.md`、本文件等；**不包含任何项目数据或个人信息**。

安装路径：安装插件 → 在 AgentHub 设置中选择“切换到已有 Seed”（校验本地 Seed 并绑定）或“安装新 Seed（GitHub Releases）”（下载/校验/解压到新的版本目录并切换绑定）→ 打开项目 → “接入当前工作区”（`pctx new`）。插件**不内置 Seed**；旧的 Gitee/自定义 ZIP 初始化 UI 已不再暴露。

### 通用性与隐私硬规则（2026-12-16 用户要求）

- **通用 Seed 与插件代码/文档中不得出现任何个人姓名、用户名、个人绝对路径、企业/项目名称或项目专属内容。**
- 不写真实用户主目录、个人盘符路径、具体机器路径、项目 id、项目专有工具名、内部知识条目 id 等。示例用 `<hub>`、`<project-id>`、`<plugin-dir>`、`C:\path\to\AgentHub` 等占位。
- 一切用户端路径来自用户选择或常规默认：`--hub` / `PCTX_HOME` / 用户绑定文件；插件默认 `~/Documents/AgentHub` 由 `os.homedir()` 推导（`path.join(os.homedir(), 'Documents', 'AgentHub')`），不写死盘符/个人目录。
- `projects/<id>/` 里可以出现具体项目事实（那是用户自己的项目包），但**不得打进 Seed 发布包**；`.gitignore` 已排除 `projects/*`。
- 发布前执行 grep 自查（示例）：`grep -riE "users[\\/]|personal-name|project-name" specs templates skills tools adapters README.md DEVELOPMENT.md AGENTS.md plugin-dir`，并检查 Release 附件不含 `projects/`。

---

## 2. 当前结构速查

```
<Hub>/
├─ hub.yaml                 Hub 配置（paths/defaults）
├─ sharing.yaml             （用户数据）Hub 级项目共享关系：对称、不可传递
├─ seed.json                发布清单：seedVersion / contractVersion / minPluginVersion / features / license
├─ AGENTS.md                在 Hub 根工作的 Agent 入口（指向本文件与维护规则）
├─ DEVELOPMENT.md           ← 本文件（Seed 自带，供 Agent 开发维护）
├─ README.md
├─ MAINTAINING.md           手动维护说明（Hub 维护者）
├─ tools/pctx/pctx.py       确定性 CLI（核心）
├─ specs/                   规范（00 布局、01 manifest、02 CLI、03 adapters、04 docs、05 knowledge、06 plugin）
├─ adapters/                适配器渲染定义
├─ templates/project/       新项目模板（pctx new）
├─ skills/agenthub-bootstrap 项目接入 skill
└─ projects/<id>/           用户/项目数据（Seed 升级不得覆盖、不得发布）
   ├─ project.yaml / card.md / docs/ / knowledge/ / evidence/ / scenarios/ / tools/ / cache/
   └─ knowledge/{entries,inbox,history,stats}  + cache/{reconcile-queue.json,reconcile-proposals.json}
```

### `seed.json` 与兼容契约

- `seedVersion`：Seed 内容版本（用户可见，如 `0.6.0`）；内容更新就升。
- `contractVersion`：插件与 Seed/`pctx` 的结构/接口契约（当前 `2`）；**只有破坏性接口变化才升**。
- `minPluginVersion`：能使用此 Seed 的最低插件版本。
- `features`：能力键列表；运行时以 `pctx capabilities --json` 为准。

`pctx capabilities --json` 是稳定握手入口，返回 `pctxVersion / seedVersion / contractVersion / features`。插件用它决定启用/隐藏哪些功能（如 `knowledge.lifecycle`、`knowledge.recall.min-score`、`knowledge.review`）。**插件不得按 Seed 的文档/目录布局猜测能力**。

### 兼容原则

1. 插件只依赖 `contractVersion` + `pctx capabilities` + 少数稳定入口（`hub.yaml`、`card.md`、`seed.json`）；其余通过 `pctx` 调用。
2. Seed 比插件新且 contract 超出插件支持范围（当前插件支持 `1..2`）→ 不解析，提示升级插件，保留 Hub 不动。
3. Seed 比插件旧但仍在支持范围 → 按 capabilities 降级；提示可升级 Seed。
4. 没有 `seed.json` / `capabilities` 的本地旧 Seed → legacy 基础模式（只使用稳定的 list/show/card/validate/render/remember/recall）。
5. Seed 升级只覆盖通用核心；**绝不覆盖 `projects/` 用户数据**；破坏性迁移必须先备份并需要插件/用户确认。
6. 用户绑定存 `%DSH_HOME%/agenthub.json`（默认 `%USERPROFILE%/.dsh/agenthub.json`），优先级：环境变量 `AGENTHUB_HOME` > 绑定文件 > 插件 row 的 `hubPath` 默认值。动态切换后清除旧 curator timer、刷新状态。

---

## 3. 已经实现的东西（截至 2026-12-21）

### 3.1 pctx 核心
- 基础：`list / show / resolve / card / adapters / search / validate / doctor / render / new`。
- 项目包：`project.yaml`、`card.md`、skills、docs、knowledge、scenarios、tools、evidence；`pctx new` 从 `templates/project/` 生成并渲染 `AGENTS.md` 与 IDE skill 链接。
- 代码地图/项目专属工具是各项目自己的工具，不在通用 Seed 里写死。

### 3.2 知识层（pctx）
- `remember`：默认 candidate→inbox；默认近似查重（重复返回 `duplicate of <id>`；`--allow-duplicate` 强制）。
- `recall`：默认只看 verified+candidate（排除 stale/superseded）；`--status`、`--min-score`、`--limit`。
- 生命周期：`promote`（→verified，写 verified_by/verified_commit）、`reject`（inbox 删除 + `stats/rejected.jsonl` 审计）、`stale`、`merge`（source→superseded 并挪到 entries）。
- `validate`：source 必填、candidate 30 天未处理、verified 90 天未复核、近似重复等警告。
- 自动分配 knowledge id 时会跳过 `rejected.jsonl` 中已出现过的历史 id，避免审计歧义。
- 背景：旧版自动沉淀曾用“用户消息正则命中即直写 candidate”，产生过元讨论噪声；现已改为**队列 + LLM curator**（只产出 candidate）。

### 3.3 DSH 插件 `dsh-agenthub`
源码：用户安装目录中的 `dsh-agenthub`（本文档不写个人路径）；包名 `@local/dsh-agenthub`。
- 项目上下文注入（`agent/created`）、3 个注册工具（`agenthub_context / recall / bootstrap`）、`/agenthub` 命令。`agenthub_remember` / `agenthub_curate` 已退役，不再注册（`installTools` 通过 `RETIRED_TOOL_NAMES` 过滤，定义仅留测试）。
- 自动召回（`agent/pre-step`）：英文 token + 中文 bigram query → `pctx recall --status verified --min-score autoRecallMinScore`（默认 4）→ 仅注入 verified 命中；candidate 仅显式工具可见。按 message id 去重。
- 旧版自动沉淀（`agent/turn-stopping` + curator）：**已整体退役**。`apply()` 不再调用 `installAutoCapture`，`agenthub_remember`/`agenthub_curate` 不注册；即使旧会话还存 `policy: auto` 也不会自动写。唯一自动写入入口是用户确认的会话总结；详见 3.5。
- Client 侧栏 AgentHub 页面 + **知识审阅**面板：候选显示 status/confidence/kind/body/source；可提升 verified / 拒绝 / 并入所选；已验证列表可标 stale。
- **v0.5 Hub 绑定与 Seed 初始化**：绑定文件 `%DSH_HOME%/agenthub.json`（优先级 env > 文件 > row 默认；默认 `~/Documents/AgentHub`）；AgentHub 页面“Hub 位置与 Seed”（版本/契约/绑定来源/seedSources）；本地已有 Seed 直接绑定；远程 ZIP（GitHub/Gitee/自定义 URL）下载→解压→校验→初始化到空目录→绑定；不覆盖非空目录。
- 配置：`hubPath`、`pctxPath`、`python`、`autoRecall*`、`autoCapture`、`curator*`、`client`、`seedSources` 等。

### 3.4 验证基线（通用）
- 对临时 Hub 做 `pctx` 生命周期自测（promote / duplicate / merge / stale / reject）通过。
- 插件 mock 覆盖：审阅路由、verified-only 召回、旧版队列/curator 内部逻辑（历史兼容）、v0.5 额外覆盖绑定文件优先于 config、legacy、未来 contract 拒绝、本地 HTTP ZIP 初始化、非空目录拒绝；确认会话总结后直接 promote 为 verified。
- 真实 DSH 页面可显示 Hub 位置/Seed 版本/契约/插件版本；重载后自动召回仍只注入 verified；DSH 工具面不再有 agenthub_remember/agenthub_curate。
- `pctx validate/doctor <project-id>`：一般只应剩项目自己的 warning（例如未验证的 build 命令）。

---

### 3.5 v0.6 会话级知识沉淀与自动整理（2026-12-21）

**要解决的问题**：逐轮沉淀只看到当轮，越早的轮次越不完整；同一会话不断长出相似但不全的 KEY；curator 只看得到前 30 条旧知识的标题，规则是“旧条目已覆盖就返回空”，新补充/修正会被丢弃；`merge` 只是把正文机械追加，不做关系判断；`source` 没有轮次锚点；跨项目只能复制或手工搬运。

**三条主线（用户确认）**

1. **会话级总结（人工触发、预览后入库）**
   - DSH 插件在会话最新一轮下方的 `conversation.chat.turnTail` 槽位提供“AgentHub 会话经验”卡片（`SessionSummaryTail` → slot id `agenthub-session-summary`）：总结本次会话 / 总结新增对话 / 重新总结全部。
   - Host 通过 DSH `sessionQuery.readSession(sessionId)` 读取 `session` header（cwd）与 `events`：`turn/start`、`user/message`（只取 `source.kind === 'user'`）、`assistant/message`。**每轮只保留最后一条 assistant 文本**（中间工具往返不入上下文），user 2600 / assistant 5200 字截断；按 turn 号组装成 `### 第 N 轮` 文本。长会话先用分块摘要压缩（约 14k 字/块，单轮最多 16 块、2 轮）。
   - 模型路由：live agent 的 `requestContext` → 事件的 `request/context` 或 `request/header` → `lastModelRoute`；统一走 `callModelText`。
   - 输出严格 JSON：`summary` + `entries[{title,kind,body,triggers,topics,confidence,visibility,turns}]`。**v0.6.1 收敛**：先归纳主题，默认只输出 1 条主题级经验（同一主题的多个结论/步骤/边界/反例合并进同一条正文），默认上限 `sessionSummaryMaxPoints=3`；只有互不相关的多个主题才拆分。简单问答返回空。标题 ≤40 字符、去项目前缀/日期/括号来源/子要点罗列；triggers 2-5 个短搜索词，topics 1-3 个高层标签，两者不重复；具体类名/命令/参数写进正文。
   - 预览存在 host 内存 `sessionSummaryDrafts`（按 token + sessionId 校验），可勾选、编辑、改可见性；确认“全部入库”后逐条 `pctx remember --status candidate --topics --visibility --origin --allow-duplicate --source session:<sid>#tA-tB --source auto:session-summary` 并**立即 `pctx promote --by user` → verified（verified_by=user）**，不再回到待审候选让用户点第二次“通过沉淀”。未确认不写盘。
   - 每个会话游标在 `%DSH_HOME%/agenthub-sessions.json` 的 `sessions[<id>].summary = {lastSeq,lastTurn,entryIds,summaryText,updatedAt,mode}`。默认增量；首次或“重新总结全部”为全量。`pendingNew` 由会话最后的 seq 与 `lastSeq` 比较。
   - 旧的逐轮 `ask` 卡片、`agent/turn-stopping` 自动沉淀与旧 curator 均已退役；`apply()` 不再安装 `installAutoCapture`，`agenthub_remember`/`agenthub_curate` 也不再注册。
   - 迁移：已有条目的 `origin`/`visibility`/`revision`/`topics` 用 `pctx migrate-knowledge` 回填；topics 由 Agent 按内容批量赋值；旧版归档到 `knowledge/history/`。
   - **v0.6.1 质量兜底**（用户反馈一次总结冒出 5-6 条、标题长、标签杂之后加）：`compactAiTitle`（去项目前缀、去日期/来源括号、冒号前主句优先、48 字符硬上限）与 `normalizeAiTags`（topics 小写去重≤3；triggers 去项目名、去与 topics 重复、去大小写/空格-连字符变体近重复、≤5）。用于 summary、整理器 update/propose 的 title/triggers/topics，以及 `agenthub_remember` 工具写库前。`sessionSummaryMaxPoints` 默认从 6 调到 3；project prompt 也加入知识风格约束。手动 UI 新建/编辑不强制截断。

2. **入库对账（reconcile；不是“知识自动整理”）**
   - 会话总结确认后把新条目 ids 写入 `projects/<id>/cache/reconcile-queue.json`，`scheduleReconcile` 延迟异步；它只处理新条目/跨项目提案，**不是**设置页的“知识自动整理”。Settings 的「立即触发一次整理」/「立即整理」/定时与 `/agenthub organize` 已改走下方 2b 的已入库知识整理。
   - `runReconcileForProject` 先处理 `cache/reconcile-proposals.json`（跨项目提案），再逐候选 `pctx get` + `recall --include-shared` 取相关旧条目 → `RECONCILE_SYSTEM` 输出 `{relation,note,ops[]}`；ops：`update` / `supersede` / `stale` / `link` / `conflict` / `propose`。
   - 应用规则：写入目标必须是当前项目拥有（origin=当前项目）；字段白名单；`pctx edit --by ai` 对 verified 自动归档旧版 + `revision+1` + `needs_review: true`；`pctx review` 清除；`supersede` 软删除；冲突保留双方并置 needs_review；其他项目条目只能 `propose`，提案由属主项目处理。
   - 每次整理写 `knowledge/stats/reconcile.jsonl`。候选仅成功处理后移除；模型失败保留队列；只有有进展才继续下一批，避免失败风暴；per-project 锁。
   - 入库对账没有独立定时器：只由会话确认/提案触发；启动时 `catchUpReconcile` 补跑遗留队列。旧 `reconcileIntervalHours` / `lastScheduledAt` 仅作为新设置键的迁移回退与兼容路由。

2b. **已入库知识整理（knowledge-review，2026-12-24 按用户澄清重做）**
   - 只读 `knowledge/entries/` 中 `status=verified` 的已入库条目（不含 candidate/stale/superseded）。`selectKnowledgeReviewBatch` 按 `reviewedAt` 最久未整理优先，受 `knowledgeReviewMaxChars`(30000)/`knowledgeReviewMaxEntries`(30) 限制；状态 `cache/knowledge-review-state.json`（lastRunAt/lastReflection/lastStats/reviewedAt）；日志 `knowledge/stats/organize.jsonl`。
   - `KNOWLEDGE_REVIEW_SYSTEM` 产出 `{reflection, ops}`：反思（重复/过细/矛盾/过时/缺边界/可提炼总纲）→ 知识库内校验（只依据输入正文、来源与互证，不读代码、不编造输入外事实/id）→ 融合（update 综合正文 + supersede 被并条目 + link/conflict/stale）→ `create` 新建 `kind=index` 主题总纲（≤2 篇/轮，sourceIds 必须是本项目 verified id，正文只汇总已有结论并列出关键明细 id）。不删除条目。
   - `applyReconcileOps` 扩展 `{maxOps: knowledgeReviewMaxOps, allowCreateIndex: true}`；update 仍走 `pctx edit --by ai` → history、revision+1、needs_review；create 用 `pctx remember --status verified --needs-review ...`（新 Seed flag/feature `knowledge.review-pending-create`）→ verified + needs_review。private 来源强制总纲 private；confidence 不高于最低来源；`cleanReconcileFields` 的标题/标签收敛继续生效。
   - Settings「知识自动整理」只显示/触发此 pass：已入库 verified 数、主题总纲篇数、待复核数、上次整理时间、上次反思；全局「立即触发一次整理」遍历 `verified>0` 的项目；各项目「立即整理」只跑本项目；定时 `knowledgeReviewIntervalHours` / `lastKnowledgeReviewAt`（0/6/12/24/168，30 分钟 tick + 启动到期补跑）由 `installKnowledgeReviewScheduler` 管。无 verified 不调模型；失败不写 reviewedAt，下次可重试。路由 `knowledge-review-status/now/set-schedule`；旧 `reconcile-*` 仅兼容，UI 不再用。

3. **Hub 级共享关系图（不是全局通用库）**
   - `sharing.yaml` 在 Hub 根：`schemaVersion: 1`，`shares: [[a,b], ...]`；**对称、只按 1 跳直接邻居、不可传递**；由用户在 Settings 勾选矩阵或 `pctx sharing --link/--unlink` 维护。
   - 条目新增 `origin`（属主）、`topics`（领域标签）、`visibility`（shared/private，默认 shared）。共享 = 读取可见性，不复制、不建池；`private` 不出项目。
   - `recall --include-shared` 仅在需要时返回直接邻居的 shared 活跃条目；**本项目永远优先**；`--status stale|superseded` 时不带共享。自动召回/工具/命令/页面都使用该规则并标注来源。
   - 跨项目修改只能是提案；属主项目应用。不要放开“其他项目直接 edit”的口子，否则会绕过共享读权限与桥接泄漏约束。

**不变的护栏**：candidate 只是线索；verified 被 AI 修正必须保留历史并待复核；冲突不自动选边；不物理删除历史/审计；不存密钥；共享默认 shared、敏感 private；不自动上传。

**验证基线**：`tools/pctx/test_pctx_v06.py`（5 项，含 `remember --needs-review`）；隔离 `DSH_HOME` 的 Host harness（总结→预览→入库→对账→history/needs_review；共享不可传递+本地优先；跨项目提案由属主应用；知识整理 update/supersede/link/create index、private/low-confidence 继承、organize journal/state、知识整理定时；旧入库对账定时设置）；真实 DSH reload 后在临时项目会话走通全链路并清理测试数据。证据记录在用户项目证据目录，不进 Seed 仓库。

## 4. 关键设计决定与经验教训（防止下个 Agent 走回头路）

1. **文件优先、项目无关、IDE 无关**：Hub 是唯一核心；插件只是薄适配；任何 Agent 都能读这些文件。
2. **知识必须有状态**：candidate 只是线索，不能作为自动化依据；只有 verified 可直接遵循。自动召回只注入 verified 且过阈值；candidate 留审阅。
3. **单一沉淀线，确认即采纳（2026-12-21 修订）**：唯一自动写入入口是用户确认的会话总结（“全部入库”即 `remember → promote --by user → verified`，不再需要在 AgentHub 页点第二次）；旧 turn-stopping/curator 与 Agent 自主写入工具（`agenthub_remember`/`agenthub_curate`）退役；会话确认后的入库对账只对账（合并/修订/关联/提案），不生成第二份总结。已入库知识的复盘/校验/融合/总纲是独立的 **知识自动整理**（knowledge review，定时/立即触发，见 3.5-2b），不是候选对账。候选仍只能来自页面/人工等非总结入口。
4. **查重双条件**：先只看标题相似会误杀；现在要求 body 证据（body≥0.88 或 title≥0.80 且 body≥0.55 或 title≥0.95 且 body≥0.45）。
5. **不内置 Seed**：Seed 从 GitHub/Gitee/本地源获取，插件包只带代码。Seed 必须声明版本；升级要保留用户数据并兼容旧 Seed。
6. **插件不按文件布局硬编码**：用 `contractVersion` + `pctx capabilities --json` 协商能力；未知/过新拒绝解析并提示升级。
7. **审阅要留痕**：reject 写 `stats/rejected.jsonl`；promote 写 verified 日期/by/git commit；merge source→superseded。
8. **防误操作**：不静默覆盖非空/非 Hub 目录；不把 secrets 写入知识；不碰真实设备/生产系统。
9. **热修后检查 JSON/YAML BOM**：某些 PowerShell 写法会给 JSON 加 BOM，导致插件加载报 `Unexpected token '﻿'`；JSON/YAML 优先用无 BOM UTF-8 写。
10. **通用化**：通用文档/插件不得包含任何个人路径、用户名、项目名、项目专属条目/证据引用；示例只用占位符。项目数据放 `projects/<id>/`，不进 Seed 发布包。
11. **延迟 curator 的 route 要随队列入队保存**：turn-stopping 后再等 8s，session 的 requestContext 可能已失效；不保存 route 会导致队列滞留。

---

## 5. 版本记录

> **发布授权（2026-12-21）：** 平时的研发改动记在「未发布变更」，不要升版本号；只有用户明确要求发布时，才整理成下面的一行并执行发布流程。

### 未发布变更（待发布）

- 2026-12-21 · 文档：新增「发布授权规则」——日常改代码/文档不等于发布，不自行升版本号、打 tag、push 或创建 Release；等用户明确要求发布后再走发布流程（Seed DEVELOPMENT / AGENTS / MAINTAINING / README / skills / specs，插件 MAINTAINING 与 project prompt 同步）。
- 2026-12-21 · 修复“确认后还要再审 + 两条沉淀线”：会话总结“全部入库”由写 candidate 改为 `remember` 后立即 `promote --by user` → **verified（verified_by=user）**，无需再到 AgentHub 页点“通过沉淀”；`agenthub_remember` / `agenthub_curate` 不再注册，旧逐轮 `installAutoCapture`/curator 不再安装；project prompt 禁止 Agent 自主写知识；会话总结是唯一自动写入链路，后台整理仅对账。插件 README/MAINTAINING、Seed specs 05/06、README、模板知识 README 同步。**未发布**（版本仍 0.7.1 / 0.6.1）。
- 2026-12-24 · 修正“知识自动整理”语义（用户澄清：不是候选对账，而是对已入库 verified 知识的反思、知识库内校验、融合、主题总纲/索引沉淀）：新增 knowledge-review pass 与 `knowledge-review-status/now/set-schedule`、`KNOWLEDGE_REVIEW_SYSTEM`、`organize.jsonl`、`cache/knowledge-review-state.json`、`knowledgeReview*` 配置；Settings「知识自动整理」改显示 verified/总纲/待复核/上次时间/上次反思；「立即触发一次整理」与定时都走此 pass（reconcile 仍由会话确认/提案自动触发，不再占这个名称/定时）；Seed pctx 新增 `remember --status verified --needs-review [--review-note]` 与 feature `knowledge.review-pending-create`（AI 新建总纲 verified+needs_review；private 来源→private；confidence 不高于最低来源）。插件 README/MAINTAINING、Seed specs 02/05/06/README、模板知识 README、本文件同步。harness 增补 update/supersede/link/create index、private/low-confidence 继承、状态/日志/定时断言；pctx 回归 5 项通过。**未发布**（仍 0.7.1 / 0.6.1）。
- 2026-12-24 · 修复知识统计自相矛盾：`knowledgeCounts` 之前把 `entries/` 下所有 .md（含 stale/superseded）都算作 verified（E187 显示 22，审阅列表 19）。改为解析 frontmatter `status/kind/needs_review` 得到 verified/candidate/stale/superseded/indexes/needsReview；`inspectKnowledgeEntryCounts` 同口径；知识页顶部改显示“已验证 / 待审候选 / 主题总纲 / 待复核”，概览卡第三项改为“主题总纲”。真实库校验：e187 verified=19（=review 列表 19）、e127=10、e184=0，匹配。**未发布**（仍 0.7.1 / 0.6.1）。

| 日期 | Seed | 插件 | 主要变化 |
|---|---|---|---|
| 2026-12-15 | 早期核心（未单独 tag） | — | pctx 基础：list/show/resolve/card/search/validate/doctor/render/new；项目包模板 + adapters |
| 2026-12-15 | 知识层 v0.1 | — | `remember/recall`、entries/inbox、source、知识校验 |
| 2026-12-15 | — | v0.2 | 自动召回（agent/pre-step）、启发式自动沉淀（后替换）、4 工具、上下文注入 |
| 2026-12-15 | — | v0.3 | Client 侧栏 AgentHub 页面 / 校验 / 项目卡 / 召回 / 接入表单；`/agenthub` 命令 |
| 2026-12-15 | 知识层 v0.2（内部版本） | v0.4 | 查重、source、复核检查、promote/reject/stale/merge、`recall --status/--min-score`；队列 + LLM curator；知识审阅 UI；`agenthub_curate`；自动召回 verified-only + 阈值 |
| 2026-12-16 | **0.6.0** | **0.5.0** | Seed 版本契约：`seed.json`、`pctx capabilities`、`contractVersion 2`；动态 Hub 绑定（`%DSH_HOME%/agenthub.json`，env→binding→row 默认）；初始化向导（本地已有 Seed / GitHub / Gitee / 自定义 URL）；无内置 Seed；兼容性门控与旧 Seed 降级；`DEVELOPMENT.md`、`AGENTS.md` 纳入 Seed；curator route 随队列入队；id 分配避开 rejected 历史 id；**通用文档/插件去个人化/去项目化** |
| 2026-12-16 | 0.6.0（同版修订） | 0.5.0（同版修订） | 清理通用 Seed/插件中的个人路径与具体项目引用，仅保留通用抽象；新增仓库根 `.gitignore` 保护 `projects/`，避免 Seed 发布泄露用户数据；curator `maxTokens` 800→1800，避免长轮次产生截断 JSON |
| 2026-12-16 | 0.6.0（同版修订） | 0.5.0（同版修订） | DSH Client UI 重设计：全高双栏布局（固定项目侧栏 + 独立内容区）、`概览 / 知识 / 设置` 三个 Tab、知识下 `审阅 / 经验召回` 子 Tab、知识审阅卡片折叠正文、字号整体上调（标题 26px / 区块 19px / 正文 13-14px）、不再整页上下堆叠滚动；功能 API 不变 |
| 2026-12-16 | 0.6.0（同版修订） | 0.5.0（同版修订） | UI 反馈修正：提示改为顶部浮动 toast 且自动消失（成功 3.8s / 失败 6s）；项目列表按当前工作区 `pctx resolve` 结果过滤（不再把无关项目泄漏到其他工作区）；状态/置信度/类型/绑定来源/按钮标签中文化（保留 Hub/Seed/pctx 等专业名词）；绑定文件路径等均为 hub-state 动态数据；已验证条目展开后显示完整正文与来源，候选卡片显示两行正文预览 |
| 2026-12-16 | 0.6.0（同版修订） | 0.5.0（同版修订） | 知识作者能力：`pctx get/edit`（保留 status）；`confidence` 固定 `low/medium/high/absolute`（低/中/高/绝对可信），`kind` 可自定义；capabilities/seed.features 增加 `knowledge.edit/assist/custom-kind`；插件 UI 新增经验、编辑候选/已验证条目、逐条 AI 优化讨论（AI 只填表，需保存才写 Markdown/通过沉淀）、标签筛选、分页（每页 4 条）；Host 路由 `knowledge-create/edit/assist` + `model-options`；已验证条目默认折叠显示标题+标签+两行预览，底部展开全文与来源；AI 模型下拉从 DSH `llm.listProviders/listModels` 动态读取用户实际可用路由；仍保留无未验证写入原则 |
| 2026-12-16 | 0.6.0（同版修订） | 0.5.0（同版修订） | 知识筛选增强：原生标签下拉替换为可输入模糊搜索的选择器（子串优先、顺序字符 fuzzy 回退；Enter 选首项/Esc 关闭/全部标签/清除筛选；选中高亮）；新增按标题筛选（候选、已验证、召回；大小写不敏感；与标签 AND；页码重置）；空态和过滤后计数同步；`pctx` 规则/文档同步（固定 confidence、自定义 kind） |
| 2026-12-16 | 0.6.0（同版修订） | 0.5.0（同版修订） | 工作区→项目手动绑定：新增 `%DSH_HOME%/agenthub-workspaces.json`（按 Hub 路径分组、workspace path 归一化最长前缀匹配；不写 Seed、不改 `project.yaml.root`）；`resolveProject` 先手动绑定后回退 pctx 自动解析（对 state、自动召回/捕获/curator、工具、prompt、/agenthub 全入口生效）；Host `state` 返回 `resolved.source` 与 `autoResolved`，新路由 `workspace-bind`；侧栏“项目绑定”下拉 + 概览手动绑定/目录自动匹配提示；删除/重建 DSH 工作区不丢 Seed 数据，新路径可手动绑定原项目 |
| 2026-12-16 | 0.6.0（同版修订） | 0.5.0（同版修订） | 会话知识沉淀策略：默认每轮末尾在 `conversation.chat.turnTail` 提示（本次不沉淀/本次沉淀/本会话持续沉淀/本会话始终不沉淀），默认不选则不沉淀且不入队；策略/结果持久化于 `agenthub-sessions.json`，未决轮次只暂存 Host 内存；选定后状态条下拉可随时取反（更改仅下一轮起生效），只显示最新已处理轮次；Host 路由 `turn-kb-state`/`turn-kb-action`；`off/never` 只阻止未来入队，不删已有队列/候选；`agent/turn-stopping` 由 `ask/auto/off` 策略驱动 |
| 2026-12-16 | 0.6.0（首版 GitHub Release） | 0.5.0（首版 GitHub Release） | Git 发布/版本受控基础设施：Seed 仓库与插件仓库初始化 `main` + 不可移动 tag（`seed-v0.6.0` / `dsh-v0.5.0`），各加 GitHub Actions Release 工作流；新增 `tools/release/package_seed.py`、`scripts/package_plugin_release.py` 生成 zip/manifest/SHA256；插件新增 GitHub Releases 版本目录：`seed-releases`、`plugin-releases`、`seed-install-release`（校验 sha256/contract、解压到新目录、默认复制当前 Hub projects、写 release 绑定元数据）；Settings 提供 Seed 版本选择/安装与插件版本/下载链接 |
| 2026-12-16 | 0.6.1 | 0.5.1 | GitHub Release 补丁：插件 0.5.0 实测匿名 API 配额耗尽时 release 读取失败 → 0.5.1 用 `GITHUB_TOKEN`/`GH_TOKEN` 或现有 Git credential helper（非交互）获取 GitHub token，Release 资产改用已鉴权 asset API，release 列表缓存 5 分钟；Seed 0.6.1 仅同步版本文档，发布 `seed-v0.6.1`；实测官方 Release 列表、插件版本列表、SHA256 下载安装与绑定 |
| 2026-12-16 | 0.6.2 | 0.5.2 | 稳定版本发现（去 API 硬依赖）：两仓库根新增 `release-index.json` 静态版本目录（含 contract/features/supportedContracts/sha256/downloadUrl/sourceArchiveUrl），发布 workflow 后自动 `update_release_index.py` 合并并 push main；插件 Host 优先 `raw.githubusercontent.com` / jsDelivr 读取索引（本地 `agenthub-release-cache.json` 离线缓存），GitHub API 仅作最后回退；Seed 安装优先 Release 资产（SHA256 校验），失败回退 `codeload.github.com` tag 源码归档并校验 seedVersion/contract；补充 Git credential token fallback 与 5 分钟 API 缓存；本轮发布 `seed-v0.6.2` 与 `dsh-v0.5.2` 验证自动索引提交 |
| 2026-12-16 | 0.6.2（同版修订） | 0.5.3 | Settings 操作梳理：原“Hub 位置 / 新目录 + 使用已有 Seed + 从远程源初始化”合并为独立“切换到已有 Seed”（输入、校验并绑定、生效范围放一起，明确不会复制/移动/删除文件）；移除已废弃的远程 ZIP 初始化 UI；Seed 与插件仓库都显示“官方默认 + 使用官方地址”，输入留空按官方仓库读取；安装新 Seed 文案改为“安装并切换”，迁移 projects 默认勾选并显示当前 Hub 路径、复制结果与旧 Hub 保留说明 |
| 2026-12-18 | 0.6.2（同版修订） | 0.5.4 | 跨设备审计与修复：插件优先自动发现 DSH 自带 Python runtime（含 PyYAML），再回退 `AGENTHUB_PYTHON` / 配置 python / Windows `py -3` / PATH `python3`/`python`；每个候选执行 `import yaml` 验证，失败时设置 `runtime_error` 并显示候选与安装提示，不再把 `python: py` 写死在默认配置；Seed 解压改为纯 Node ZIP（zlib、CRC、路径穿越/符号链接/大小检查），不依赖 tar/PowerShell；`~` 路径展开、Windows 才大小写折叠、旧设备绑定路径缺失的明确提示与配置回退、pctxPath 失效自动回退；JSON 侧车文件原子写入 + `.bak` 备份/恢复；新增 `agenthub.log`（2MB 轮转、token/主目录脱敏、不记录正文）；Host 状态与 Settings 显示运行环境（Python/PyYAML/来源）和异常原因 |
| 2026-12-18 | 0.6.2（同版修订） | 0.5.5 | 日志编码修复：`agenthub.log` 改为 UTF-8 with BOM（Windows PowerShell 5.1/旧编辑器正常显示中文），已有日志在下次写入时补 BOM；子进程 stdout/stderr 改为先严格 UTF-8 解码、失败回退 GB18030/GBK/Windows-1252，避免 Python/系统中文错误（如缺 PyYAML）乱码；日志字段上限提升至 4000 字符并保留完整错误摘要，确保用户能看到根因 |
| 2026-12-18 | 0.6.3 | 0.5.6 | 公开文档重构：插件 `README.md` 改为 GitHub 展示页（定位、功能、架构/Seed 关系图、DSH 使用、目录、运行环境、配置摘要、数据安全、交叉链接），新增 `MAINTAINING.md` 承载代码地图、路由/hooks、完整配置、日志/备份、发布与维护规则；Seed `README.md` 改为公开介绍（pctx 原理、插件/Seed 关系图、目录、快速开始、经验层、手动维护摘要），新增 `MAINTAINING.md` 承载手动维护流程；`DEVELOPMENT.md` 保留深层设计与版本手册并补文档分工；插件包纳入 `MAINTAINING.md`；Python 最低版本统一为 3.9+ |
| 2026-12-18 | 0.6.4 | 0.5.9 | 许可与插件入口文案：两仓库统一采用 MIT License，新增根 `LICENSE`（package.json/seed.json 声明 license 字段）；Seed README 增加 License badge 与 MIT section，MAINTAINING 补 License；插件 README 开头改为“AgentHub 在 DeepSeek Harness 里的插件”并先引流到 AgentHub 再展开介绍，去掉文件先行表述；插件包把 LICENSE 纳入发布文件 |
| 2026-12-21 | 0.7.0 | 0.6.0 | 会话级知识沉淀与自动整理：会话末尾按钮总结到当前（游标增量/全量、长会话压缩、可编辑预览、一键入库 candidate、证据锚点）；自动整理 Agent 对账（update/supersede/stale/link/conflict/propose，verified 修订保留 history 并标 needs_review，journal）；Hub 级 sharing.yaml 共享关系（对称、不可传递，origin/topics/visibility，本项目优先，跨项目只读+提案）；pctx 0.6.0（remember/edit 新字段、历史归档、supersede/link/review/sharing/migrate-knowledge、recall --include-shared）；旧条目迁移 + 插件 Settings 新 UI |
| 2026-12-21 | 0.7.1 | 0.6.1 | 知识粒度与标题/标签收敛：会话总结改为“先归纳主题、默认同一主题合并为 1 条、默认上限 3”，标题 ≤40 字符、去项目前缀/日期/来源括号，triggers 2-5 个短词、topics 1-3 个高层标签且互不重复；`compactAiTitle` / `normalizeAiTags` 兜底并同步用于 `agenthub_remember`、自动整理 update/propose 与 project prompt；文档与默认配置同步 |

> 之后每次对外发布 Seed 必须更新 `seed.json` 的 `seedVersion` 并在 Release/Tag 说明中列出变更，同时在本表追加一行。

---

## 6. 下一步优化待办

- GitHub 仓库/Release 已建立；可选的 Gitee / GitHub Pages 镜像、更强的断网/限流回退。
- 已绑定 Hub 的 **Seed 核心升级/迁移执行器**（备份、保留 `projects/`、按需迁移脚本）；目前只有初始化/绑定/兼容检查。
- 自动检查新 Seed 版本 / 更新提示。
- 语义/embedding 召回、反馈重排、查询评测（当前仍是词法 + 阈值；跨项目共享 v0.6 已用显式关系图实现，可再考虑按 topic 的边过滤与共享图可视化）。
- 其它 IDE 适配器 / collector；MCP 适配；跨 Hub / 团队共享（需权限与同步设计，v0.6 明确不做）。
- `pctx retro` / 归一化 `history/` 仍未实现；知识历史版本浏览/一键回滚 UI 未做（history 已落盘）。
- 自动整理的可配置强度（例如是否自动把 candidate 升为 verified）未做；当前永不自动变为“用户已验证”。

---

## 7. 如何优化（给下个 Agent 的操作清单）

### 改 Seed 核心前
1. 读本文件 + `specs/02-pctx-cli.md`、`specs/05-knowledge-layer.md`、`specs/06-dsh-plugin.md`。
2. 先跑基线（`<Hub>` 换成实际路径，`<project-id>` 换成一个已存在项目）：
   ```powershell
   py -3 "<Hub>\tools\pctx\pctx.py" capabilities --json
   py -3 "<Hub>\tools\pctx\pctx.py" validate <project-id>
   ```
3. 确认改动属于 Seed 通用核心还是某个 `projects/<id>` 用户数据；两者不要混。

### 改 `pctx` / Seed 结构时
- 在 `<Hub>/tools/pctx/pctx.py` 改代码；改完 `py -3 -m py_compile`，用**临时 Hub**测试新增命令（不要污染任何项目 knowledge）；再跑 `pctx validate/doctor`。
- 新命令/参数/校验写进 `specs/02-pctx-cli.md`；知识模型写 `specs/05-knowledge-layer.md`；插件接口写 `specs/06-dsh-plugin.md`。
- **开发期间不要改版本号**：把改了什么、影响哪些能力/契约写入「未发布变更」。
- **只有用户明确要求发布时才升版本**（按下面「发布授权规则」执行）：
  - 内容/文档/模板更新 → 升 `seed.json` 的 `seedVersion`；
  - 若改变插件接口/文件布局/命令契约 → 升 `contractVersion` 并同步调整插件 `SUPPORTED_CONTRACT`、`minPluginVersion`。
- 更新本文件第 3、4 节（现状/设计）与待办；不要删除历史。版本记录只在发布时追加一行。
- 发版前（用户已要求发布后）：确认 `pctx capabilities --json` 输出与 `seed.json` 一致；验证压缩包根目录能识别 `seed.json`/`hub.yaml`；确认 `projects/` 不在发布包里，grep 不含个人路径/项目信息。
- 不要在通用文件里写死本机/个人路径。需要默认值就用 `os.homedir()` 等常规路径推导，或由用户选择/绑定。

### 发布授权规则（用户指令，2026-12-21）

- **改完代码/文档 ≠ 发布。** 默认只做：改代码 → 本地验证 → 可选本地 commit → 汇报「已改动并验证，未发布」。
- **未获用户明确发布要求时，禁止**：修改 `seed.json.seedVersion` / `pctxVersion` / `minPluginVersion` / `contractVersion`、插件 `package.json.version` / `PLUGIN_VERSION`、追加版本记录、打 tag、push `main` 或 tag、触发 GitHub Release / `release-index.json` 更新，或把未发布版本安装/宣称为已发布。
- “优化 / 修复 / 继续 / 开始”不是发布授权。只有用户说出“发布 / 发版 / 推送 / Release”或等价明确指令，才进入发布流程；如认为需要发布，先询问用户。
- 用户要求发布时：先确认发布范围 → 在 `DEVELOPMENT.md` 把「未发布变更」整理为新的版本记录行并升版本号（Seed `seedVersion`，必要时 `contractVersion`/`minPluginVersion`；插件 `package.json.version` 与 `PLUGIN_VERSION`）→ 同步 README/specs → 跑测试与打包 → 本地 commit → annotated tag → push main + tag → 等 Actions 成功 → 核对 Release 资产/`seed-release.json`/`plugin-release.json`/`release-index.json`。
- 插件侧同样适用：详见插件 `MAINTAINING.md` §6；只有用户明确要求发布时才 bump/tag/push/Release。

### 发布 GitHub Release（Seed / 插件）

- Seed 官方仓库：`inner-purity/AgentHub-Seed`，tag 格式 `seed-v<seedVersion>`；插件官方仓库：`inner-purity/dsh-agenthub`，tag 格式 `dsh-v<pluginVersion>`。两个仓库的 `.github/workflows/release.yml` 在对应 tag 推送时构建并发布 GitHub Release。
- Seed 本地产物：`py -3 tools/release/package_seed.py --check-tag seed-v<version> --out dist`；插件：`py -3 scripts/package_plugin_release.py --check-tag dsh-v<version> --out dist`。
- Release 资产命名：Seed `AgentHub-Seed-<version>.zip` + `seed-release.json` + `SHA256SUMS.txt`；插件 `dsh-agenthub-<version>.zip` + `plugin-release.json` + `SHA256SUMS.txt`。
- 发布校验：tag 必须等于 manifest/package 版本；脚本从 `index.js` 校验 `PLUGIN_VERSION` 与 `MIN/MAX_SUPPORTED_CONTRACT`；CI 产出带 SHA256 的 manifest；**发布 tag 不可移动，主分支不是发布通道**。
- 稳定版本目录：仓库根 `release-index.json` 由 `.github/workflows/release.yml` 发布后自动更新（`tools/release/update_release_index.py` / `scripts/update_release_index.py`），含每个版本的 contract/features/supportedContracts、SHA256、下载地址与 codeload tag 源码归档地址。插件优先读 `raw.githubusercontent.com/.../main/release-index.json`，缓存到 `~/.dsh/agenthub-release-cache.json`；GitHub API 只作索引与缓存都失败时的回退。安装优先 Release 资产，失败时回退 tag 源码归档，避免匿名 API 配额成为硬依赖。
- 版本适配：以 `contractVersion` + `features` 为准；插件声明支持契约范围，Seed 发布增加 features 时旧插件应能读取并隐藏未知功能；破坏性变更升 contract 并发布新插件。插件不覆盖/修改 Seed 数据。
- 数据边界：安装新 Seed 版本到新目录；默认保留旧目录；插件可选用 `copyProjectsFrom` 复制旧 Hub 的 `projects/` 到新版本，绝不覆盖已有非空目标。测试 release 下载/选择器后再删除临时 Hub。

### 改 DSH 插件时
- 插件在用户选择的文件夹中（本文档不记录个人路径）；包 `@local/dsh-agenthub`。
- 改 `index.js` / `client.js` 后 `node --check`，mock（临时 Hub + 伪 ctx/LLM）覆盖新增路由/工具/队列/curator；真实 UI 验证关键流程（hot reload 用 plugin_manager `set_bundle @local/dsh-agenthub enabled:true`；如 `set_plugin include:dsh-agenthub` 报 unaddressable，用 set_bundle）。
- 不要把 Seed 拷贝进插件包；源 URL 列表在插件配置/向导中；保留本地已有 Seed 入口。
- 绑定变化后注意 `config.hubPath`/`pctxPath` 是运行时共享对象；切换后清 curator timer/锁，刷新 `state`。
- JSON/YAML 文件保持无 BOM；版本号（`package.json`、`PLUGIN_VERSION`、README/本文件）属于**发布动作**，只在用户明确要求发布时才同步更新；平时改动记「未发布变更」。
- **通用文档/插件中禁止写个人路径、用户名、项目名；示例用占位符。**

### 让每个 Agent 都维护这份文档
- **硬性规则：任何优化 Seed 的 Agent，在结束前必须更新受影响的「当前状态 / 设计决定 / 优化待办」，并把改动摘要记入「未发布变更」。** 不要自行更新版本号、版本记录行或发布。
- 只有用户明确要求发布时，才把「未发布变更」移入「版本记录」加一行（日期 / seedVersion / 插件版本 / 改了什么 / 验证什么），并执行发布流程。
- 如果只改某个项目的数据，不必改 Seed 版本；若涉及 Seed 规则，再改本文件。
- Hub 根 `AGENTS.md`、`pctx` 渲染的 AGENTS.md managed block、项目入口 skill 模板、bootstrap skill、插件系统 prompt 都保留指向本文件的提示。
- 提交前自查：本文件是否反映“现在是什么、为什么、改过什么、下一步”？通用文件是否不含个人/项目信息？

---

## 8. 已知安全/行为边界

- 不存密钥、口令、令牌；会话摘录入库前由 curator 过滤；不采集生产敏感数据。
- 不要自动化真实生产设备/生产库；各项目在自己的 `project.yaml` → `safety` 里声明允许范围。
- 自动召回是辅助；若与当前代码/可复现证据冲突，以代码/证据为准并更新知识状态。
- 插件不因自动召回/自动沉淀失败阻塞对话；queue 失败保留可重试。
- 切换 Hub 不等于迁移数据：旧 Hub 原地保留，**不会自动移动项目/知识**；新 Hub 里没有的项目需重新 `pctx new`（或后续“导入旧项目”功能）。
