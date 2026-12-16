# 06 · DSH 插件（dsh-agenthub v0.5）

插件源码位于用户选择的插件安装目录（例如 `<plugin-dir>/dsh-agenthub`；**不要写死个人绝对路径**）。
包名：`@local/dsh-agenthub`，row id：`dsh-agenthub`，Host + Web Client bundle（v0.5.0，2026-12-16）。

## 定位

DSH 侧薄适配：读 cwd → 调 `pctx` → 注入上下文 / 自动召回 / 队列化沉淀候选 / 提供工具。事实、规则、知识项目数据只在 Hub；插件不存项目数据，**也不内置 Seed**。

Seed = Hub 通用发布包（`hub.yaml`, `seed.json`, `tools/`, `specs/`, `adapters/`, `templates/`, `skills/`, `DEVELOPMENT.md`, `AGENTS.md`, README），不含 `projects/` 用户数据。Seed 从 GitHub/Gitee/自定义 HTTPS ZIP/本地已有目录获取。

## Hub 绑定（v0.5）

- 用户绑定文件：`%DSH_HOME%/agenthub.json`（DSH_HOME 默认 `%USERPROFILE%/.dsh`）。
- 优先级：`AGENTHUB_HOME` 环境变量 > 绑定文件 > 插件 row 的 `hubPath` 默认值。
- 默认 `hubPath` 由 `os.homedir()` 推导为 `~/Documents/AgentHub`（不写死盘符/用户名）；可随时由用户在页面改绑到任意合法 Hub 目录。
- 动态切换：页面“绑定已有 Seed” → `POST /api/dsh-agenthub/hub-bind`，校验 `hub.yaml` + `tools/pctx/pctx.py` + 兼容性 → 写入绑定文件 → 更新运行时 `config.hubPath/pctxPath` → 清 curator timer/锁 → 刷新状态。
- 不会自动移动旧 Hub 数据；新 Hub 中没有的项目需重新 `pctx new` 或手工迁移。

## Seed 初始化与版本 / 兼容（v0.5）

- 无内置 Seed。初始化向导提供：本地已有 Seed 目录（直接绑定），或远程 Seed `.zip` 源（GitHub / Gitee / 自定义 URL）。
- 源列表在插件配置 `seedSources`（对象/数组均可；`{id,label,url}`），默认 GitHub/Gitee 两项、URL 为空等待发布后填写；UI 会显示“未配置 URL”。也可直接粘贴 `.zip` 地址。远程采用 HTTP(S) 下载 zip + 解压（tar，Windows 回退 Expand-Archive）→ 找同时含 `hub.yaml` 与 `seed.json` 的根目录 → 复制到空/不存在目录 → 校验 → 写绑定。
- `seed.json`：`seedVersion`（用户可见内容版本）、`contractVersion`（插件/Seed 接口契约，当前 2）、`minPluginVersion`、`pctxVersion`、`features`。
- 握手：`pctx capabilities --json` 返回 pctxVersion / seedVersion / contractVersion / features。插件不按文件布局猜能力。
- 兼容：
  - `contractVersion` 在 `1..2` 且 manifest 正常 → 正常；
  - 超出插件最大支持 → 不解析；`hub-bind` / `hub-init` 拒绝，页面显示“需升级插件”；
  - 无 manifest 或 pctx 无 capabilities → `legacy` 兼容模式，只用基础命令；自动召回降级为：老 `recall` 结果在插件侧过滤 `status=verified` 和 `score>=autoRecallMinScore`；
  - `knowledge.review` capability 缺失时隐藏审阅面板，直接调用 `knowledge-action` 会报错提示升级 Seed。
- 目前没有内置的 Seed 升级/迁移执行器；“升级 Hub 核心”与迁移脚本是后续工作。绑定/初始化不会覆盖 `projects/`。
- 每个 Seed 根目录有 `DEVELOPMENT.md`（给 Agent 开发看）：Seed 是什么、当前实现、对话决定、版本记录、优化清单、维护规则。所有优化 Seed 的 Agent 结束时必须更新它；项目 prompt、AGENTS.md 托管块、bootstrap skill、模板 context skill 都提示此规则。
- **通用性 / 隐私**：插件代码、README、locale、Seed 通用文档不得出现个人用户名、绝对路径、项目名或项目专属内容。示例只用 `<hub>`、`<project-id>`、`C:\path\to\AgentHub` 等占位。

## 已实现（v0.4 及以前，v0.5 保留）

1. **项目上下文注入**（`agent/created`）：cwd → `pctx resolve` → 已登记项目注册 per-agent prompt section `agenthub:project-context`。
2. **工具**：`agenthub_context` / `agenthub_recall` / `agenthub_remember` / `agenthub_bootstrap` / `agenthub_curate`。
3. **自动召回**（`agent/pre-step`）：英文 token + 中文 bigram query → `pctx recall --status verified --min-score`；仅 verified；按 message id 去重。v0.5 增加 capabilities 降级。
4. **队列 + LLM curator**：`turn-stopping` 按会话知识策略处理：`ask`（默认）仅将本轮暂存 Host 内存，不写队列；`auto` 写 `projects/<id>/cache/curation-queue/*.json` 并安排 curator；`off` 丢弃。用户确认的 `本次沉淀` 才写队列；`ask` 下未回答的轮次在下一轮到来或被清理时视为 skipped。队列记录含当轮 provider/model；延迟约 8s（用户显式确认时 0s）用 `ctx.llm.stream` 生成严格 JSON ≤2 条 candidate；经 `pctx remember` 查重；成功后删队列；失败保留；`/agenthub curate` 与 `agenthub_curate` 可手动触发。已有队列/候选不会被“始终不沉淀”追溯删除。
5. **Web Client**：全高双栏工作台（固定项目侧栏 + 独立内容区）；Tab `概览 / 知识 / 设置`；知识下 `审阅 / 经验召回` 子 Tab。**知识审阅**支持 promote/reject/merge/stale，且 v0.5 working tree 增加：
   - **新增经验**（可视化表单）、**编辑**候选/已验证条目（标题、类型、自定义置信等级、标签、Markdown 正文）；
   - 每条候选/已验证条目可打开 **AI 优化讨论**（`knowledge-assist`）：多轮指令、AI 返回 `message + proposed`，只填回表单，需用户“保存修改/保存并通过沉淀”才写文件；已验证条目保存保留已验证状态；
   - **通过沉淀**（promote）、**按标题筛选**（候选/已验证/召回；大小写不敏感子串，与标签 AND）、**可搜索的标签选择器**（输入即时过滤候选：先子串、再顺序字符 fuzzy；Enter 选择首项、Esc 关闭、选中高亮、全部标签可清除）、**分页**（每页 4 条，已验证条目默认折叠显示标题+标签+两行预览，底部展开全文与来源；候选两行预览）；
   - Toast 浮动提示自动消失（成功 3.8s / 错误 6s）；项目列表按当前工作区 `pctx resolve` 过滤；状态/置信度/类型/按钮均为中文（保留 Hub/Seed/pctx 等专业名词）。
   路由：`state, validate, card, recall, review, knowledge-action, knowledge-create, knowledge-edit, knowledge-assist, model-options, workspace-bind, turn-kb-state, turn-kb-action, seed-releases, seed-install-release, plugin-releases, bootstrap, hub-state, hub-bind, hub-init`。
6. **`/agenthub` 命令**：`help / list / context / validate / recall / bootstrap / curate`。
7. 元数据：locale、icon、README；`package.json` 导出 host / `./client` / locale / icon，`dsh.client={platform:'web',immediately:true}`。
8. **知识作者/编辑/优化（pctx + Host）**：`pctx get <project> <id>`、`pctx edit <project> <id> ...`（保留 status、写 updated）；`confidence` 固定为 `low/medium/high/absolute`（低/中/高/绝对可信），`kind` 可自定义短类别；Host 的 `knowledge-create` 默认 candidate（也可 status=verified）、`knowledge-edit`、`knowledge-assist`。`knowledge-assist` 可用所选 provider/model 路由调用 `ctx.llm.stream`（请求可带 provider/model）；`model-options` 通过 `ctx.get('llm').listProviders()` + `listModels()` 动态列出当前用户真实可用的 AI 路由。与 curator 分开的编辑器 prompt。`knowledge.edit/assist/custom-kind` 以 pctx capabilities 公告，UI 按支持度显示。已验证列表每项默认折叠显示标题/标签/两行正文预览，底部“展开全部内容与来源”才显示完整正文与来源。
9. **工作区 → 项目手动绑定**：DSH 工作区是路径/会话层概念，AgentHub 的 `project.yaml.root` 是规范目录；`pctx resolve` 只按目录/git common dir 自动匹配。插件在 `%DSH_HOME%/agenthub-workspaces.json` 保存按 Hub 隔离的 `workspace path → project id` 别名（不写入 Seed、不改 `project.yaml.root`）。`workspace-bind` 路由接收 `{cwd, project}`，`project=空` 解除；所有 Host 解析入口（state、自动召回/捕获/curator、tools、项目 prompt、/agenthub 命令）先查手动绑定再回退自动解析。`hostState` 返回 `resolved.source`（manual/auto）和 `autoResolved`；UI 侧栏提供“项目绑定”下拉（自动匹配 + 全部项目），概览显示手动绑定与目录自动匹配。
10. **会话知识沉淀策略**：每会话三态 `ask`（默认，每轮询问）/ `auto`（本会话持续沉淀）/ `off`（本会话始终不沉淀），持久化于 `%DSH_HOME%/agenthub-sessions.json`（只存策略及 outcome，不存原文；未决轮次只暂存在 Host 内存）。Client 通过 `conversation.chat.turnTail` slot 在每轮末尾显示四按钮卡片：本次不沉淀 / 本次沉淀 / 本会话持续沉淀 / 本会话始终不沉淀；不选默认不沉淀。决定后显示结果及“每轮询问 / 持续沉淀 / 始终不沉淀”下拉状态条（取反窗口），更改仅从下一轮生效；只显示最新的已处理轮次（状态查询轮询；新轮次后旧卡片隐藏）。`turn-kb-state` 查询状态，`turn-kb-action` 执行 `save_once/skip_once/always/never/policy_ask/policy_auto/policy_off`。`off/never` 仅阻止未来入队，不删除已有队列或候选。
11. **GitHub Release 版本选择器**：`seed-releases` 读取 GitHub Releases（官方或自定义 `owner/repo`，可用 `GITHUB_TOKEN`/`GH_TOKEN` 访问私有仓库），读取每版 `seed-release.json`，列出 `seedVersion`、`contractVersion`、`features`、兼容状态与失败原因（缺少 manifest / 契约过高或过低）；`seed-install-release` 按 tag 下载 `AgentHub-Seed-<version>.zip`、校验 manifest.sha256、解压到新的空目录（默认 `~/AgentHub-Seeds/v<version>`）、可把当前 Hub 的 `projects/` 复制进新目录（源 Hub 不改不删）、再校验并绑定，写入 `agenthub.json` 的 `release` 元数据；`plugin-releases` 读取插件 `plugin-release.json`，列出 `supportedContracts`、是否适用于当前 Seed 契约和资产下载链接。Settings 新增 Seed 版本列表与“下载并绑定”、插件版本列表/下载链接；当前插件不自替换，插件升级/降级由 DSH 插件管理安装对应 Release zip。版本资产与 tag 由各仓库 `release.yml` 在 push tag 时生成并发布，tag 不可移动。

## 配置

`hubPath`（默认 `~/Documents/AgentHub`，由 os.homedir 推导）、`pctxPath`（默认 `<hubPath>/tools/pctx/pctx.py`）、`python` / `pythonArgs`、`promptInjection`、`tools`、`maxRecall`、`autoRecall`、`autoRecallLimit`、`autoRecallSnippet`、`autoRecallTimeoutMs`、`autoRecallMinScore`（4）、`autoRecallQueryTerms`（12）、`autoCapture`、`autoCaptureTimeoutMs`、`curator`、`curatorDelayMs`（8000）、`curatorBatch`（3）、`curatorTimeoutMs`（45000）、`curatorMaxEntries`（2）、`client`、`seedSources`（[{id,label,url}]）、`officialSeedRepo` / `officialPluginRepo`（默认 `inner-purity/AgentHub-Seed` / `inner-purity/dsh-agenthub`，可覆盖为 fork）。

插件自带的 `cordis.patch.yml` 不含固定 `hubPath` / `pctxPath`；`seedSources` 的 GitHub/Gitee URL 为空，发布后填写。工作区手动绑定存储在 DSH home 的 `agenthub-workspaces.json`（与 `agenthub.json` 分离，按 Hub 路径分组；workspace 路径小写归一化并做最长前缀匹配）。会话知识沉淀策略存于 `agenthub-sessions.json`（默认 `ask`；保留最近 100 条 outcome；未决对话原文仅在 Host 内存，不落盘）。

## 尚未实现

- Seed 升级/迁移执行器（备份 core、保留 `projects/`、按需迁移脚本）；目前只做初始化/绑定/兼容检查、以及“新版本目录 + 可选复制 projects/”的 Release 安装，不做原地迁移。
- Gitee 发布渠道、自动插件安装（插件只列下载链接，实际安装交给 DSH 插件管理）、私有仓库的交互式 token 配置（当前读取 `GITHUB_TOKEN` / `GH_TOKEN` 环境变量）。
- 语义/embedding 召回、反馈重排、其它 IDE collector、MCP 适配、跨项目知识提升、`pctx retro`。

## 验证记录

- `node --check index.js`、`node --check client.js` 通过；`pctx capabilities --json` 返回预期版本与 features。
- v0.5 mock：绑定文件优先于 config、legacy 兼容、未来 contract 拒绝且不改绑定、本地 HTTP zip 下载→解压→初始化→绑定、非空目录拒绝、auto-recall 仅注入 verified。
- 真实 DSH 重载：页面显示 Hub 位置/Seed 版本/契约/插件版本；自动召回只注入 verified；`agenthub_curate` 可处理队列。
- 个人环境的具体截图/验证证据由使用者自己保存，不放进 Seed 通用仓库。
