# AgentHub Seed

**文件优先、工具无关的本地项目上下文与经验库。**

[![Release](https://img.shields.io/github/v/release/inner-purity/AgentHub-Seed?label=release&style=flat-square)](https://github.com/inner-purity/AgentHub-Seed/releases)
[![DSH plugin](https://img.shields.io/badge/DSH-dsh--agenthub-24292f?style=flat-square)](https://github.com/inner-purity/dsh-agenthub)
[![License](https://img.shields.io/github/license/inner-purity/AgentHub-Seed?style=flat-square)](https://github.com/inner-purity/AgentHub-Seed/blob/main/LICENSE)

> 一套项目资料、经验与确定性命令，给不同 Agent / IDE 共用；数据留在本地，不绑定某个产品、某个会话或某个模型。

| | |
|---|---|
| **Seed 仓库** | <https://github.com/inner-purity/AgentHub-Seed> |
| **配套 DSH 插件** | <https://github.com/inner-purity/dsh-agenthub> |
| **手动维护说明** | [MAINTAINING.md](MAINTAINING.md) |
| **开发与版本手册** | [DEVELOPMENT.md](DEVELOPMENT.md) |
| **DSH 插件使用说明** | [dsh-agenthub README](https://github.com/inner-purity/dsh-agenthub/blob/main/README.md) |

## 这是什么

AgentHub Seed 是 AgentHub 的**核心发行内容**：文件格式、`pctx` 命令、规范（specs）、项目模板、适配器和通用 skill。

一个实际使用的 **Hub 实例** = Seed 内容 + 用户自己的 `projects/` 数据。Seed 发布包只包含前者；`projects/` 永远由用户本地保有，不进入 Seed 仓库或 Release。

- **事实在磁盘上**：Markdown / YAML / JSON，可以直接阅读、grep、diff 和备份。
- **确定性引擎**：`tools/pctx/pctx.py` 是 Python CLI，不调用 LLM、不访问网络。
- **薄适配器**：只写很薄的入口（如 `AGENTS.md`）和目录链接（如 `.dsh/skills`），让不同 IDE 自动发现 Hub 资料。
- **可选前端**：[dsh-agenthub](https://github.com/inner-purity/dsh-agenthub) 是 DSH 的薄适配插件；不内置 Seed，也不是事实源。

## 架构与工作原理

```mermaid
flowchart LR
  U["用户 / Agent"] --> IDE["任意 IDE / DSH"]
  DSH["dsh-agenthub<br/>可选 DSH 前端"] --> P["pctx 确定性 CLI"]
  IDE --> P
  P --> M["seed.json / hub.yaml<br/>契约与路径"]
  P --> S["specs / templates / adapters<br/>规范、模板、适配器"]
  P --> PR["projects/{id}<br/>project.yaml / card.md"]
  PR --> K["knowledge/<br/>entries / inbox"]
  PR --> EV["docs / evidence / scenarios ..."]
  P -->|"渲染"| IN["AGENTS.md / .dsh/skills"]
```

`pctx` 的工作方式：

1. 根据 `--hub`、环境变量 `PCTX_HOME` 或脚本位置找到 Hub。
2. 读取 `hub.yaml`、项目清单和文件；读命令不修改数据。
3. 写命令（`new`、`render`、`remember`、`promote` 等）显式修改项目包或适配入口。
4. `pctx capabilities --json` 返回 `seedVersion`、`contractVersion`、`pctxVersion` 与 features，供插件握手和兼容判断。

### 与 DSH 插件的关系

```mermaid
flowchart TB
  SD["AgentHub Seed<br/>文件契约 + pctx + 模板"]
  PL["dsh-agenthub 插件<br/>DSH Host + Web Client"]
  HUB["Hub 实例<br/>Seed + projects/"]
  SR["Seed Release<br/>seed-v*"]
  PR["Plugin Release<br/>dsh-v*"]
  SD -->|"提供核心内容"| HUB
  PL -->|"安装 / 绑定"| HUB
  PL -->|"调用 pctx / 读取 seed.json"| SD
  SD -->|"contractVersion / features"| PL
  SD --> SR
  PL --> PR
```

| | AgentHub Seed | `dsh-agenthub` 插件 |
|---|---|---|
| 负责 | 数据格式、`pctx`、规范、模板、适配器 | DSH 页面、hooks、工具、Hub/Seed 管理 |
| 版本 | `seed-v<version>` | `dsh-v<version>` |
| 契约 | `seed.json.contractVersion`；当前为 **2** | 声明支持契约 **1..2** |
| 数据 | `projects/` 由用户维护，不随发布包分发 | 不存项目数据；只在 `DSH_HOME` 存适配器状态 |

**兼容原则：** 兼容判断以 `contractVersion` + `features` 为准；同契约内可增加功能，未知 feature 应优雅降级；破坏性变化必须升契约并发布新插件。

## 目录结构

```text
<Hub>/
├── seed.json                 # Seed 发布清单、版本、契约、features
├── hub.yaml                  # Hub 路径配置
├── sharing.yaml              # （用户数据，不入 Seed 包）Hub 级项目共享关系
├── README.md                 # 本文件：公开介绍
├── MAINTAINING.md            # 手动维护指南
├── DEVELOPMENT.md            # 给 Agent 的详细开发/版本手册
├── LICENSE                   # MIT 许可证
├── AGENTS.md                 # Hub 根目录的 Agent 入口
├── specs/                    # 数据格式、CLI、知识层、插件契约
├── adapters/                 # IDE 适配器定义
├── templates/project/        # pctx new 使用的项目模板
├── skills/                   # Hub 级通用 skills
├── tools/
│   ├── pctx/pctx.py          # 确定性 CLI 引擎
│   └── release/              # 打包与 release-index 更新脚本
├── release-index.json        # 静态版本目录（发布 workflow 更新）
└── projects/
    └── <project-id>/         # 用户项目数据，不属于 Seed 发布包
        ├── project.yaml
        ├── card.md
        ├── docs/             # project / process / inbox
        ├── knowledge/
        │   ├── entries/      # verified / stale / superseded
        │   ├── inbox/        # candidate
        │   ├── history/      # 每次修订前的旧版本（按 id 分目录）
        │   └── stats/        # rejected.jsonl / reconcile.jsonl 等审计
        ├── cache/            # 待整理队列 / 跨项目提案等可重建数据
        ├── skills/           # 项目级入口 skill
        ├── evidence/
        ├── history/
        ├── scenarios/
        └── cache/            # 可重建的缓存/队列
```

发布包会排除 `.git/`、`dist/`、缓存、`projects/*` 等，只带 Seed core；只保留 `projects/.gitkeep`。**不要把用户项目数据提交到 Seed 仓库。**

## 快速开始

### 方式 A：通过 DSH 插件使用（推荐）

1. 安装 [dsh-agenthub](https://github.com/inner-purity/dsh-agenthub) 插件。
2. 在 AgentHub → 设置 中选择：
   - **切换到已有 Seed**：绑定一个已有本地 Seed 目录；
   - **安装新 Seed（GitHub Releases）**：从本仓库 Release 安装到新的 Hub 目录，并可选复制旧 Hub 的 `projects/`。
3. 在 DSH 的侧栏选择工作区；插件会按项目配置解析项目。首次使用也可在“项目绑定”里手动指定。
4. 之后就可以在对话中使用上下文/召回。在会话最新一轮下方点击 **“总结本次会话”**，先看可编辑预览，再点“全部入库”——这些经验点会直接记为 **已验证**（`verified_by=user`，不需要再到 AgentHub 页点“通过沉淀”）；后台整理 Agent 只对账合并/关联/修正，verified 被改时标“待复核”。
5. 在 AgentHub 页面审阅知识；在“设置 → 跨项目知识共享”用勾选矩阵配置哪些项目互为共享邻居（Hub 根 `sharing.yaml`；对称、不可传递、本项目优先）。

插件会自动优先使用 DSH 自带的 Python runtime；不用单独安装 `tar`/`unzip`。完整说明见 [dsh-agenthub README](https://github.com/inner-purity/dsh-agenthub/blob/main/README.md)。

### 方式 B：独立使用 pctx

要求：**Python 3.9+ 和 PyYAML**。在 Windows 上用 `py -3` 替换下面的 `python3`。

```bash
# 把 <Hub> 替换为 Seed 目录或 Release 解压目录
python3 <Hub>/tools/pctx/pctx.py --hub <Hub> capabilities --json
python3 <Hub>/tools/pctx/pctx.py --hub <Hub> list

# 从模板创建一个项目包，并渲染适配入口
python3 <Hub>/tools/pctx/pctx.py --hub <Hub> new my-project \
  --root /path/to/your/project --adapters generic,dsh

# 校验、看项目卡
python3 <Hub>/tools/pctx/pctx.py --hub <Hub> validate my-project
python3 <Hub>/tools/pctx/pctx.py --hub <Hub> card my-project
```

也可以直接下载本仓库 Release 的 `AgentHub-Seed-<version>.zip` 并解压；它只包含 Seed core。`pctx` 的 Hub 解析顺序：`--hub` > 环境变量 `PCTX_HOME` > 脚本所在 Hub。

## 常用使用说明

### 项目包

`pctx new <id> --root <repo>` 会从 `templates/project/` 创建项目包并调用适配器渲染。之后主要手动维护：

- `project.yaml`：id、名称、根目录、文档目录、入口 skill、适配器；
- `card.md`：给 Agent 的精简项目卡；
- `docs/project/` 与 `docs/process/`：项目资料与调查/过程记录；
- `skills/<entry>/SKILL.md`：项目入口 skill；
- `evidence/`、`scenarios/`、`history/`：证据、可执行场景、历史记录；
- `knowledge/`：候选与已验证经验。

修改后可运行：

```bash
python3 <Hub>/tools/pctx/pctx.py --hub <Hub> validate my-project
python3 <Hub>/tools/pctx/pctx.py --hub <Hub> doctor my-project
python3 <Hub>/tools/pctx/pctx.py --hub <Hub> card my-project
```

### 经验层

```text
projects/<id>/knowledge/inbox/       candidate（线索，必须审阅）
projects/<id>/knowledge/entries/     verified / stale / superseded 等
projects/<id>/knowledge/history/     AI/人工修订前的旧版本（按条目 id 分目录）
projects/<id>/knowledge/stats/       rejected.jsonl / reconcile.jsonl 等审计
```

每条经验带 `origin`（所属项目）、`topics`（领域标签）、`visibility`（`shared` / `private`）、`revision`、`needs_review` 等字段；待复核由 `pctx review` 清除。

常用命令：

```bash
pctx remember my-project --title "..." --kind procedure --topics pump,vacuum --visibility shared --body "..."
pctx recall my-project "关键词" --status verified --include-shared
pctx get my-project <id>
pctx edit my-project <id> --title "..." --confidence high --body "..." --by ai --reason "补充边界"
pctx review my-project <id>
pctx promote my-project <id>
pctx reject my-project <id>
pctx stale my-project <id>
pctx merge my-project <target-id> <source-id>
pctx supersede my-project <id> --by <target-id>
pctx link my-project <id> --related <other-id> | --conflict <other-id>
pctx sharing [--project <id>] [--link A B | --unlink A B]
pctx migrate-knowledge [project]            # 给旧条目回填 origin/visibility/topics/revision
```

- 写入 `remember` 默认是 **candidate**，不会自动成为已验证。
- 自动召回默认只注入 verified；DSH 插件会按 Hub 共享关系（`sharing.yaml`）附带读取直接邻居的 `shared` 条目，**本项目优先**，邻居仅供参照，`private` 永不出项目。关系对称且不可传递。
- `pctx edit --by ai` 修改 verified 条目时：旧版进 `history/<id>/`、`revision` 递增、`needs_review: true`。其他项目拥有的条目不能被直接修改，只能由 Agent 投递修订提案给属主项目。
- DSH 插件 v0.6 的沉淀唯一自动路径是会话末尾的 **“总结本次会话”** 按钮：由 DSH 当前模型总结到当前为止的全部轮次，先预览；点击“全部入库”即直接成为 **已验证**经验（相当于用户确认通过），不需要再到 AgentHub 页点“通过沉淀”。旧的逐轮询问、后台 curator 自动沉淀与 Agent 自主写入工具（`agenthub_remember` / `agenthub_curate`）均已退役；确认后自动整理只做对账，不再单独生成第二份知识。
- **经验条目要少而精**：会话总结先归纳主题，默认把同一主题合并成 1 条（默认硬上限 3 条）；标题 ≤40 个字符（不写项目前缀/日期/子要点），`triggers` 2-5 个短搜索词，`topics` 1-3 个高层领域标签且不与 triggers 重复；命令、类名、参数等细节放在正文。DSH 插件对模型输出及自动整理做确定性归一化兜底。
- **知识自动整理（已入库知识）**：DSH「设置 → 知识自动整理」作用于 `knowledge/entries` 的 verified 条目（不是待审候选）：反思（找重复/过细/矛盾/过时/缺边界）→ 知识库内校验（只依据条目正文/来源/互证）→ 融合（update/supersede/link/conflict）→ 沉淀 `kind=index` 主题总纲（只汇总已有结论、列关键明细 id）。可立即触发或定时（6/12/24/168 小时，默认关闭）。AI 修改 verified 会保留 history、revision+1、标待复核；AI 新建总纲也是 verified + `needs_review`，private 来源会让总纲为 private。日志 `knowledge/stats/organize.jsonl`；状态 `cache/knowledge-review-state.json`。入库对账（reconcile）仍由会话确认/提案自动触发，二者不要混淆。
- DSH 插件“知识”页可以新增/编辑、让 AI 提建议、执行生命周期操作；AI 只填表单，保存前不落盘。

更完整的字段、校验和状态规则见 [`specs/05-knowledge-layer.md`](specs/05-knowledge-layer.md)。

### 适配器

`adapters/` 定义不同 IDE 的入口方式；`pctx render` 会按项目配置写入薄入口（如 `AGENTS.md`、`.dsh/skills` 链接）。不要把项目资料复制到多个 IDE 专属目录；Hub 文件是唯一事实源。

## Seed 手动维护说明

日常维护大多数人只需要：

1. **备份**：备份整个 Hub 目录，至少包括 `projects/`；不要只备份 Seed core。不要依赖 Seed Release 保存用户项目。
2. **改项目**：优先改 `projects/<id>/` 的 `project.yaml`、`card.md`、文档、skills、knowledge；然后运行 `validate` / `doctor`。
3. **审阅知识**：候选必须经过 `promote` 或 UI 审阅才成为 verified；不要直接手改状态绕过校验。AI 修订后标“待复核”的 verified 条目，复验后用 `pctx review` / 页面按钮清除；冲突用 `pctx link --conflict` 记录，确认后 `pctx review`。
4. **共享关系**：`sharing.yaml` 属于 Hub 用户数据，可手改也可用 Settings / `pctx sharing --link`。只写对称的项目对；不要把它提交到 Seed 仓库或带进 Release。
4. **改通用能力**：`specs/`、`templates/`、`adapters/`、`tools/pctx/`、`skills/`、`hub.yaml`、`seed.json`、README、DEVELOPMENT 属于 Seed 核心。
5. **发布前检查**：`git status` 必须没有 `projects/` 用户数据；确认 `seedVersion` 和 tag 匹配；`pctx capabilities` 与 `validate` 通过。
6. **版本与发布授权**：**平时开发改动不要自动升版本或发布**；改完只做验证并把摘要记入 `DEVELOPMENT.md`「未发布变更」。只有用户明确要求发布时才升 `seedVersion`（改变插件依赖的结构/命令才升 `contractVersion` 并同步插件支持范围），并按发布流程打 tag；tag 不可移动。

完整的逐步手动维护、目录约定、备份/恢复、模板/适配器修改和发布检查，见 [MAINTAINING.md](MAINTAINING.md)。需要了解设计决定、版本历史或要改 Seed 源码时，先读 [DEVELOPMENT.md](DEVELOPMENT.md)。

## Seed 发布与版本

> **发布授权：** 日常改动（改代码/文档/模板、修 bug、加功能）不等于发布；**只有用户明确要求发布时**才升版本号、打 tag、推送并创建 Release。开发期间的改动摘要记在 `DEVELOPMENT.md` 的「未发布变更」。

- 官方仓库：<https://github.com/inner-purity/AgentHub-Seed>
- Release tag：`seed-v<seedVersion>`；推送 tag 后 `.github/workflows/release.yml` 构建并发布。
- 资产：`AgentHub-Seed-<version>.zip`、`seed-release.json`、`SHA256SUMS.txt`。
- `release-index.json`：静态版本目录，由 workflow 调用 `tools/release/update_release_index.py` 在发布后更新并提交到 `main`。插件优先读它，GitHub API 只是回退。
- `seed-release.json` 包含 `seedVersion`、`contractVersion`、`features`、`asset`、`sha256` 等；插件安装前会校验 SHA256 与 contract。
- Release 资产只包含 Seed core；**不包含 `projects/`**。

若要兼容新插件，查看 [dsh-agenthub Releases](https://github.com/inner-purity/dsh-agenthub/releases)；若改了契约，必须同时更新插件支持范围。

## 相关链接

- [dsh-agenthub 插件仓库](https://github.com/inner-purity/dsh-agenthub)
- [dsh-agenthub 使用说明](https://github.com/inner-purity/dsh-agenthub/blob/main/README.md)
- [dsh-agenthub 维护说明](https://github.com/inner-purity/dsh-agenthub/blob/main/MAINTAINING.md)
- [Seed Releases](https://github.com/inner-purity/AgentHub-Seed/releases)
- [手动维护说明](MAINTAINING.md)
- [开发与版本手册](DEVELOPMENT.md)

## License

本项目采用 [MIT License](LICENSE)。
