# AgentHub

本地、文件优先、工具无关的项目上下文枢纽。给不同的 Agent / IDE 共用一套项目资料、经验与确定性命令，不绑定某个产品、某个会话。

- **事实在磁盘上**：Markdown / YAML / JSON。人可以直接读、grep、diff、备份。
- **引擎**：`tools/pctx/pctx.py`，确定性 CLI，不调用 LLM、不访问网络。任何能执行命令的 Agent 都能用。
- **适配器**：只往项目根目录写很薄的入口（如 `AGENTS.md`）和目录链接（如 `.dsh/skills`），让各 IDE 自动发现 Hub 里的资料。
- **前端**：可选的 DSH 插件（`dsh-agenthub`）+ AgentHub 页面，只是薄适配，不是事实源；插件不内置 Seed，按绑定/下载的 Hub 工作。

Hub 框架与具体项目无关。`projects/<id>/` 是用户项目数据（项目资料、知识、证据、缓存）；**`projects/` 不属于 Seed 发布包**，也不应出现在 Seed 的来源仓库里。

## Seed 发布与开发

- `seed.json`：Seed 发布清单（`seedVersion` / `contractVersion` / `minPluginVersion` / `pctxVersion` / `features`）。
- `pctx capabilities --json`：插件与 Seed 的稳定握手入口。
- [DEVELOPMENT.md](DEVELOPMENT.md)：**给 Agent 的开发维护手册**。改 Seed 前必读；每次改完 Seed 核心，追加版本记录并更新受影响的章节。
- Seed 通过 GitHub / Gitee / 自定义 HTTPS ZIP 源或本地目录由插件初始化；不内置在插件里。
- **发布前确认 `projects/` 未被提交进 Seed 仓库**（仓库根 `.gitignore` 已排除 `projects/*` 与缓存；只提交通用核心）。用户数据永远由用户自己保留/备份。

## 快速开始（本地直接使用）

要求：Python 3.8+ + PyYAML。DSH 插件会自动优先使用 DSH 自带的 Python runtime（含 PyYAML）；如果把 Seed 独立使用，请确保系统 Python 3.8+ 可用并安装 PyYAML。把下面的 `<Hub>` 换成你实际选择的 Hub 目录（插件默认候选是 `~/Documents/AgentHub`，也可在 AgentHub 页面的“切换到已有 Seed / 安装新 Seed”里选择或安装）。

```powershell
$Hub = 'C:\path\to\AgentHub'
py -3 "$Hub\tools\pctx\pctx.py" capabilities --json
py -3 "$Hub\tools\pctx\pctx.py" list
py -3 "$Hub\tools\pctx\pctx.py" validate <project-id>
py -3 "$Hub\tools\pctx\pctx.py" card <project-id>
py -3 "$Hub\tools\pctx\pctx.py" doctor <project-id>
```

Hub 位置解析：`--hub` > 环境变量 `PCTX_HOME` > 脚本所在目录（`<hub>/tools/pctx/` 向上找 `hub.yaml`）。

## 目录

- `seed.json` — Seed 发布清单与契约版本
- `DEVELOPMENT.md` — 给 Agent 的开发维护手册（读我；改 Seed 必更新）
- `AGENTS.md` — 在 Hub 根工作的 Agent 入口
- `specs/` — 契约（先读 `specs/00-hub-layout.md`）
- `adapters/` — IDE 适配器定义
- `tools/pctx/` — 引擎
- `templates/project/` — 新项目模板（`pctx new`）
- `skills/` — Hub 级全局 skill（如 `agenthub-bootstrap`）
- `projects/<id>/` — 用户项目包（不进 Seed 发布包；当前工作区私有）
- `cache/` — 生成/临时数据（可选，重建即可）

## 经验层

`projects/<id>/knowledge/` 存原子经验：`candidate`（线索，必须审阅）/ `verified`（可直接遵循）/ `stale` / `superseded`。

- 写：`pctx remember <project> ...`，默认 candidate，近似查重。
- 召回：`pctx recall <project> "<关键词>" [--status verified] [--min-score N]`；默认只返回 verified+candidate。
- 生命周期：`pctx promote / reject / stale / merge`；原文修改：`pctx get` + `pctx edit`（保留 status、写 updated；confidence 固定 低/中/高/绝对可信，kind 可自定义）。
- 详见 `specs/05-knowledge-layer.md`；DSH 插件自动召回默认只注入 verified，LLM curator 只生成 candidate。
- DSH 插件“知识”页支持：新增经验、编辑候选或已验证条目、逐条 AI 优化讨论（AI 建议只填表单，需用户保存才落盘）、通过沉淀、按标题筛选、可输入模糊搜索的标签选择器与分页。侧栏“项目绑定”可手动指定当前工作区对应的项目；该别名保存在 DSH profile，不修改 Seed 的 `project.yaml.root`。每轮对话末尾可确认本轮是否沉淀（本次不沉淀/本次沉淀/本会话持续/本会话始终不），选定后仍可在状态条下拉中改动本会话后续策略。

## 适配器 / 知识 / 插件

- `specs/02-pctx-cli.md` — 命令面
- `specs/05-knowledge-layer.md` — 知识层
- `specs/06-dsh-plugin.md` — DSH 插件（动态 Hub 绑定、Seed 源与兼容、自动召回/curator/审阅）
- `specs/03-ide-adapters.md`、`specs/04-docs-taxonomy.md` — 适配与文档分类

**开发规则：** 任何 Agent 修改 Seed 核心前读 [DEVELOPMENT.md](DEVELOPMENT.md)，结束前更新其版本记录与相关章节；不要把任何个人路径、账号或具体项目数据写进通用 Seed 文件/插件代码。

## GitHub 发布与版本

- 官方仓库：<https://github.com/inner-purity/AgentHub-Seed>
- 发布 tag：`seed-v<seedVersion>`（例：`seed-v0.6.2`）；推送 tag 后由 `.github/workflows/release.yml` 构建并创建 GitHub Release。
- 本地构建：`py -3 tools/release/package_seed.py --check-tag seed-v0.6.2 --out dist`
- Release 资产：`AgentHub-Seed-<version>.zip`、`seed-release.json`（含 `seedVersion` / `contractVersion` / `features` / `sha256` / `asset`）、`SHA256SUMS.txt`。
- ZIP 只含 Seed core，不含 `projects/*` 用户数据、`dist/`、`.git/`；`project.yaml.root` 与用户项目数据保持本地。
- 仓库根 `release-index.json` 是稳定的版本目录（`version` / `tag` / `contractVersion` / `features` / `asset` / `sha256` / `downloadUrl` / `sourceArchiveUrl`）；`.github/workflows/release.yml` 在发布后调用 `tools/release/update_release_index.py` 自动合并并提交到 `main`。插件优先读取该静态索引和 Release/tag 源码归档，GitHub REST API 仅作降级回退，避免匿名 API 配额影响版本选择。
- 兼容性以 `seed.json` → `contractVersion` + `features` 为准，`seedVersion` 是发布/选择用的版本号。新插件兼容范围内的旧 Seed；新 Seed 在相同 contract 内保持旧插件可读（未知 features 应降级隐藏），破坏性变化必须升 `contractVersion`。
- `tools/release/package_seed.py` 同样校验 tag 与 `seedVersion` 一致，并生成带 SHA256 的发布元数据。
