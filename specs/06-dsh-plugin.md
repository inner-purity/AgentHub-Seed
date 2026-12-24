# 06 · DSH 插件（dsh-agenthub v0.6）

插件源码位于用户选择的插件安装目录（例如 `<plugin-dir>/dsh-agenthub`；**不要写死个人绝对路径**）。
包名：`@local/dsh-agenthub`，row id：`dsh-agenthub`，Host + Web Client bundle。当前插件版本 **0.6.0**（Seed 0.7.0 配套；契约仍为 2，新增能力通过 features 握手）。

## 定位

DSH 侧薄适配：读 cwd → 调 `pctx` → 注入项目上下文 / 自动召回 / 会话级总结 / 自动整理 / 提供工具与页面。事实、规则、知识项目数据只在 Hub；插件不存项目数据，**也不内置 Seed**。

## Hub 绑定与 Seed 版本

- 用户绑定文件：`%DSH_HOME%/agenthub.json`（DSH_HOME 默认 `%USERPROFILE%/.dsh`）。优先级：`AGENTHUB_HOME` > 绑定文件 > 插件 row 的 `hubPath` 默认值。
- 默认 `hubPath` = `~/Documents/AgentHub`（`os.homedir()` 推导，不写死盘符/用户名）。
- Settings 的“切换到已有 Seed”只做校验并绑定；“安装新 Seed（GitHub Releases）”下载到新的空目录、校验 SHA256/contract、可选复制 `projects/`、再绑定。旧 Hub 保留，不做原地迁移。
- 版本列表读取仓库内静态 `release-index.json`：先用 `git ls-remote` 取 `main` 当前 commit，再读 commit-addressed raw（避免 branch CDN 旧缓存）；git 不可用 → GitHub Contents API → branch raw/jsDelivr；缓存最后成功结果。Release 资产下载失败时回退 tag 源码归档。版本按语义版本新→旧排序、列表内部滚动。
- `seed.json`：`seedVersion`、`contractVersion`（当前 2）、`minPluginVersion`、`pctxVersion`、`license`、`features`。`pctx capabilities --json` 返回 pctxVersion / seedVersion / contractVersion / features；插件不按文件布局猜能力。
- 兼容：`contractVersion` 在 `1..2` 且 manifest 正常即可解析；超出范围不解析；无 capabilities 的旧 Seed 用 legacy 模式。新能力用 feature 名称判断并**隐藏/降级**，例如 `knowledge.recall.shared`、`knowledge.sharing`、`knowledge.revise/supersede/link/conflict/review-pending`。
- 通用性 / 隐私：插件代码、README、locale、Seed 通用文档不得写个人用户名、绝对路径、项目名或项目专属内容。示例用 `<hub>`、`<project-id>` 等占位。

## 当前能力（v0.6）

### 1. 项目上下文与工具

- `agent/created`：cwd → `pctx resolve` → 注册 per-agent prompt section `agenthub:project-context`。
- 工具：`agenthub_context`、`agenthub_recall`、`agenthub_bootstrap`。**`agenthub_remember` / `agenthub_curate` 已退役且不再注册**（防止 Agent 在会话总结卡片之外自行写一份知识）；它们只在 `makeTools` 保留定义供兼容/测试，`installTools` 用 `RETIRED_TOOL_NAMES` 过滤。知识写入只走会话总结卡片（用户确认即 verified）与 AgentHub 页面人工编辑。
- `agenthub_recall` 默认带 `--include-shared`（仅当 Seed 有 `knowledge.recall.shared`）：返回 `origin`、`shared`、`topics`、`visibility`、`needs_review` 等；结果附 `precedence` 说明。页面 `knowledge-create` / `knowledge-edit` 可带 `topics`、`visibility`；Agent 侧不再有写入工具。

### 2. 自动召回（`agent/pre-step`）

英文 token + 中文 bigram query → `pctx recall --status verified --min-score`；仅 verified、按 message id 去重。有 `knowledge.recall.shared` 时加 `--include-shared`。注入文本标明 `[本项目]` / `[共享自 X]` 与 topics，并写死优先级：**本项目优先；共享只作参考/印证；冲突以本项目为准并明确指出**。注入消息 `source.kind='agenthub-recall'`。

### 3. 会话级经验总结（v0.6 主路径）

- DSH Web Client 在 `conversation.chat.turnTail` 注册 `agenthub-session-summary`（只在最新一轮显示；非最新轮次的状态查询后停止轮询）。卡片显示“已总结至第 N 轮 / 有新对话”，按钮：总结本次会话 / 总结新增对话 / 重新总结全部。
- Host 路由：`session-summary-state`、`session-summary-start`、`session-summary-confirm`、`session-summary-discard`。
- 读取 DSH 的 `sessionQuery.readSession(sessionId)`：从 `events` 中的 `turn/start`、`user/message`（仅 `source.kind='user'`）、`assistant/message` 组装。**每轮只保留最后一条 assistant 文本**；user ≤2600 字 / assistant ≤5200 字截断；不把工具往返原文放进上下文。排除 subagent 会话。
- 项目通过会话 `header.cwd` 的 `pctx resolve` 判定（手动工作区别名优先）。模型路由：live agent 的 `requestContext` → 事件里的 `request/context` 或 `request/header` → `lastModelRoute`。
- 超过 `sessionSummaryMaxChars`（52000）时先分块压缩（约 14k 字/块，单轮最多 16 块、最多 2 轮）再提炼。模型输出严格 JSON：`summary` + `entries[{title,kind,body,triggers,topics,confidence,visibility,turns}]`。
- **粒度与风格（v0.6.1 起）**：先归纳会话主题，默认只输出 **1 条**主题级经验，把同一主题下的多个相关结论、步骤、参数、边界与反例合并进同一条正文；只有互不相关的多个主题才拆分。默认硬上限 `sessionSummaryMaxPoints = 3`（可配置，但 prompt 明确“宁少勿多”）。标题 ≤40 个字符，去掉项目前缀、日期、括号来源说明与子要点罗列；`triggers` 2-5 个短搜索词；`topics` 1-3 个高层领域标签；`triggers` 不重复项目名或 topics。`normalizeSummaryPoint` 用 `compactAiTitle` / `normalizeAiTags` 做兜底归一化（去前缀与日期/来源括号、冒号前主句优先、48 字符硬上限；topics 小写去重≤3；triggers 去除项目名、与 topics 重复、大小写/空格-连字符变体近重复、≤5）。简单问答没有可提炼点时返回空。
- 首次 = 从会话开始到当前的全量；之后按会话游标只总结新增轮次（带上次摘要作背景）；“重新总结全部”忽略游标。
- 结果只存在 host 内存 **draft**（`sessionSummaryDrafts`，按 token），返回可勾选/编辑的预览：标题、类别、置信、可见性、topics、triggers、正文。**“全部入库”是用户的最终确认**：确认后逐条 `pctx remember --status candidate --topics --visibility --origin --allow-duplicate --source session:<sid>#tA-tB --source auto:session-summary`，随即 `pctx promote --by user` → `verified`（`verified_by=user`），不再把条目留在 candidate inbox 让用户在 AgentHub 页点“通过沉淀”。未确认前不写任何知识文件。确认时校验 token+sessionId；入库/提升成功才推进游标。游标存 `%DSH_HOME%/agenthub-sessions.json` 的 `sessions[<id>].summary`（lastSeq/lastTurn/entryIds/summaryText/updatedAt/mode）。
- 兼容：旧的逐轮 `ask` 询问卡片不再注册；**旧版逐轮自动沉淀/curator 整体退役**：`apply()` 不再调用 `installAutoCapture`（即使旧会话尾车还有 `policy: auto` 也不会写），`agenthub_remember` / `agenthub_curate` 也不再注册。旧 `turn-kb-state`/`turn-kb-action` 路由保留仅作历史兼容，不应恢复自动调度。正常流程下 Agent 不能在对话中自行写入知识；后台整理也不产生第二份总结。

### 4. 自动整理（对账 / 合并 / 修正）

- 会话总结确认后（默认 6s 延迟）把新确认的条目 id 写入 `projects/<id>/cache/reconcile-queue.json` 并 `scheduleReconcile`。注意：整理只对账（合并/修订/关联/提案），不另外提炼或新建一份“总结”。也可在 Settings 点「立即触发一次整理」（一次性处理所有有队列/提案的项目）或各项目行「立即整理」（只处理该项目），或 `/agenthub organize [project]`。
- `runReconcileForProject`：先处理 `cache/reconcile-proposals.json`（跨项目提案，最多 `reconcileProposalBatch` 条），再按 `reconcileBatch`（2）处理候选。
- 每个候选：`pctx get` 取全文 → 构造查询 → `pctx recall --include-shared --limit 10` 取相关旧条目（verified 优先）→ `RECONCILE_SYSTEM` 输出 JSON `{relation,note,ops[]}`。ops 类型：`update`、`supersede`、`stale`、`link`、`conflict`、`propose`。
- **权限校验**：`update`/`supersede`/`stale`/`link`/`conflict` 的写入目标必须是当前项目拥有的条目（或候选）；`update` 的 `fields` 经过白名单清理（title/kind/body/triggers/topics/confidence/visibility）。跨项目条目只能 `propose`（目标项目必须是 sharing 中当前项目的直接邻居），提案写入属主项目的 proposals 队列，由属主项目整理流程用 `pctx edit --by ai` 应用。
- 应用：`pctx edit --by ai` 对 verified 自动归档旧版到 `knowledge/history/<id>/`、`revision+1`、`needs_review=true`；`supersede` 软删除并写取代者；`link --conflict` 保留双方并置 needs_review；冲突不自动裁决。所有结果写 `knowledge/stats/reconcile.jsonl`（候选、关系、ops、applied、errors、模型路由）。
- 整理器（`RECONCILE_SYSTEM`）同样要求“合并优先于新建/拆分”：多个条目回答同一问题时 update 主条目并 supersede 其余；update 的 title ≤40 字符（不追加“补充/修正/审查要点”、项目前缀、日期、括号来源），triggers 2-5、topics 1-3 并去重；细节写进正文。`cleanReconcileFields` 对 title/triggers/topics 再套 `compactAiTitle` / `normalizeAiTags`，防止自动整理把旧条目标题/标签改长。
- 候选只有在成功处理后才从队列移除；模型失败/非 JSON 时保留并停止本轮。只有本次有进展才继续下一批（避免失败风暴）。有并发锁 per project。
- 定时整理：Settings 下拉 0/6/12/24/168 小时（默认 0=关闭），存 `%DSH_HOME%/agenthub-settings.json`。30 分钟 tick 检查是否到期；启动后延迟补跑未处理队列。定时仅在 DSH 运行期间生效。`reconcile-status` / `reconcile-now` / `reconcile-set-schedule` 路由。

### 5. 跨项目共享（Hub 级）

- 关系只在 Hub 根 `sharing.yaml`（schemaVersion 1；对称项目对；不可传递；仅直接邻居）。由用户维护：Settings 的“跨项目知识共享”勾选矩阵（`sharing-toggle` → `pctx sharing --link/--unlink`），或直接 `pctx sharing`。
- 表结构 `{schemaVersion, shares:[[a,b],...]}`；pctx validate 与 `sharing --json` 会报告未知项目等 issues。
- 知识条目不复制；共享是读取可见性。每个条目 `origin`（属主）+ `topics`（领域标签）+ `visibility`（shared/private）。召回只读本项目 + 直接邻居的 shared 活跃条目；本项目优先；private 不出项目。跨项目写只能提提案。
- 注入/工具/页面都显示来源；Settings 提示不可传递性。

### 6. Web Client

- 全高双栏工作台：Tab `概览 / 知识 / 设置`；知识下 `审阅 / 经验召回`。
- 知识：审阅候选、已验证折叠列表、按标题/标签筛选、分页（每页 4）、通过/合并/拒绝/过期/标记已复核；新增/编辑（含 topics、visibility）；AI 优化讨论（只填表单，保存才写）；候选/已验证显示 origin、topics、`待复核` 标签。召回结果显示来源（本项目/共享自 X）与共享提示。
- 设置：当前 Hub/运行环境/绑定、Seed 版本与安装切换、插件版本列表；**知识自动整理**（待整理计数、「立即触发一次整理」、各项目立即整理、定时频率）；**跨项目知识共享**（项目勾选矩阵）。「立即触发一次整理」只处理本轮：遍历有队列/提案的项目依次调用 `reconcile-now`，不修改定时设置；待整理 0 条时直接提示无需整理、不调用模型。
- 路由：`state, validate, card, recall, review, knowledge-action, knowledge-create, knowledge-edit, knowledge-assist, model-options, workspace-bind, session-summary-state, session-summary-start, session-summary-confirm, session-summary-discard, reconcile-status, reconcile-now, reconcile-set-schedule, sharing-get, sharing-toggle, turn-kb-state, turn-kb-action, seed-releases, seed-install-release, plugin-releases, bootstrap, hub-state, hub-bind, hub-init`。
- `/agenthub` 命令：`help / list / context / validate / recall / bootstrap / curate / organize [project]`。
- 工作区手动绑定：`%DSH_HOME%/agenthub-workspaces.json`（按 Hub 分组，workspace path → project id；不写 Seed）。调度与自动召回/工具/命令均先查手动绑定再回退 cwd。

### 7. 配置（DEFAULTS）

`hubPath`、`pctxPath`、`python` / `pythonArgs`、`promptInjection`、`tools`、`maxRecall`、`autoRecall`、`autoRecallLimit`(3)、`autoRecallSnippet`(300)、`autoRecallTimeoutMs`(6000)、`autoRecallMinScore`(4)、`autoRecallQueryTerms`(12)、`autoCapture`、`autoCaptureTimeoutMs`、`curator`、`curatorDelayMs`(8000)、`curatorBatch`(3)、`curatorTimeoutMs`(45000)、`curatorMaxEntries`(2)、`sessionSummary`(true)、`sessionSummaryMaxChars`(52000)、`sessionSummaryTimeoutMs`(120000)、`sessionSummaryMaxPoints`(3)、`reconcile`(true)、`reconcileDelayMs`(6000)、`reconcileBatch`(2)、`reconcileProposalBatch`(2)、`reconcileTimeoutMs`(60000)、`reconcileMaxOps`(12)、`client`、`officialSeedRepo`、`officialPluginRepo`、`seedSources`。

侧车：`agenthub-sessions.json`（旧策略 + 会话总结游标/摘要，保留最近 100 条 outcome；其余会话内 pending 只在内存）、`agenthub-settings.json`（reconcileIntervalHours / lastScheduledAt）、`agenthub-workspaces.json`、`agenthub-release-cache.json`、`agenthub.log`（UTF-8 BOM，2MB 轮转，脱敏，不记 prompt/知识正文）。全部 JSON 原子写 + `.bak` 恢复。

## 尚未实现 / 边界

- 语义/embedding 召回、反馈重排；其它 IDE collector、MCP 适配；跨 Hub/团队共享；共享关系按 topic 过滤；UI 级的共享关系图形视图（当前为勾选矩阵）。
- 不做 Seed 原地升级/迁移；不自动替换插件；Gitee 渠道未接；私有仓库交互式 token 配置未做。
- 历史版本浏览/一键回滚的 UI 未做（磁盘上的 `knowledge/history` 已可手动恢复）；冲突的人工裁决只有“标记已复核”清除标记。
- 定时整理仅在 DSH 进程运行时生效（下次启动补跑）；没有模型路由时队列保留。
- `pctx retro` 未做。

## 验证记录（v0.6）

- `node --check index.js` / `client.js` 通过；`pctx capabilities --json` 返回 Seed 0.7.0、pctx 0.6.0、contract 2、新 features。
- pctx：`tools/pctx/test_pctx_v06.py` 4 项通过（字段/历史/needs_review、supersede/link、共享直接邻居+本地优先、旧条目迁移）。
- Host harness（隔离 `DSH_HOME` 与临时 Hub）：会话转录只保留最后 assistant 文本；总结→draft→confirm→入库→queue→reconcile→history/revision/needs_review→review；跨项目共享召回不可传递；跨项目 propose 由属主项目应用；定时设置读写。
- 真实 DSH v0.6 reload：在临时项目的一个新会话走通“会话问答 → 总结本次会话 → 预览可编辑 → 全部入库 → 自动整理 → verified 待复核”；测试结束已清理临时条目/队列/会话。Settings 显示新“知识自动整理”“跨项目知识共享”区。
- 个人环境的具体截图/用户知识证据不进入 Seed 仓库。
