# AgentHub Seed 手动维护说明

本文面向 **Hub 维护者 / 日常操作者**：如何维护项目包、经验、模板与发布，不要求修改 `pctx` 源码。如果要改 `tools/pctx/`、契约或 Seed 核心设计，请同时阅读面向开发者的 [DEVELOPMENT.md](DEVELOPMENT.md)。面向安装与使用的概览见 [README.md](README.md)。

> 下文用 `<Hub>` 表示实际 Hub 目录、`<python>` 表示可用的 Python 3.9+。Windows 通常可写成 `py -3`；DSH 插件会自动优先使用 DSH 自带 Python runtime。单独使用时需要自行安装 Python 和 PyYAML。

## 1. 先分清：什么属于 Seed，什么属于用户

| 路径                                                                                                   | 归属         | 是否进入 Seed 发布包 |
| ------------------------------------------------------------------------------------------------------ | ------------ | -------------------- |
| `seed.json` / `hub.yaml` / `README.md` / `MAINTAINING.md` / `DEVELOPMENT.md` / `AGENTS.md` | Seed 核心    | 是                   |
| `specs/`、`templates/`、`adapters/`、`skills/`、`tools/`                                     | Seed 核心    | 是                   |
| `projects/<id>/`                                                                                     | 用户项目数据 | **否**         |
| `sharing.yaml`（Hub 根，若存在）                                                                      | 用户共享关系 | **否**         |
| `dist/`、缓存、`.git/`、`__pycache__`                                                            | 生成/临时    | 否                   |

**手动维护的第一条规则：**  `projects/` 里的项目资料、经验、证据、知识是用户资产；不要把它们复制进 Seed 核心，不要提交到 Seed 仓库，也不要依赖 Seed Release 备份它们。备份时至少备份整个 `projects/`（推荐备份整个 Hub）。

## 2. 日常维护流程

```text
查看状态  →  修改项目/知识/模板  →  validate + doctor  →  按需发布
   │               │                       │
   └─ 看 card /   └─ 保留证据/文档       └─ 错误先修再发布
      project.yaml
```

最常用的检查：

```bash
<python> <Hub>/tools/pctx/pctx.py --hub <Hub> capabilities --json
<python> <Hub>/tools/pctx/pctx.py --hub <Hub> list
<python> <Hub>/tools/pctx/pctx.py --hub <Hub> validate <project-id>
<python> <Hub>/tools/pctx/pctx.py --hub <Hub> doctor <project-id>
<python> <Hub>/tools/pctx/pctx.py --hub <Hub> card <project-id>
```

- `capabilities`：确认 Seed 版本、契约、pctx 版本和 features。
- `validate` / `doctor`：结构有问题先修，不要带着错误发布。
- 如果通过 DSH 插件打开，页面顶部也会显示当前 Seed、契约与运行环境。

## 3. 新增或维护一个项目

### 新增项目

```bash
<python> <Hub>/tools/pctx/pctx.py --hub <Hub> new my-project \
  --root /path/to/your/project --adapters generic,dsh
```

这会从 `templates/project/` 生成项目包，并渲染通用/Dsh 适配入口（例如 `AGENTS.md`、`.dsh/skills`）。

### 维护项目

1. 先读项目 `card.md` 与 `project.yaml`；`project.yaml.root` 是项目代码的规范位置，不要随意改到另一台机器。
2. 更新资料：
   - `docs/project/`：相对稳定的项目资料；
   - `docs/process/`：调查、复盘、过程结论（注明日期）；
   - `docs/inbox/`：待审草稿，不能当结论；
   - `evidence/`：命令输出、截图、测试证据；
   - `history/`、`scenarios/`：历史与可执行场景；
   - `skills/<entry>/SKILL.md`：给 Agent 的项目入口 skill。
3. 修改适配器配置或项目入口后运行：

```bash
<python> <Hub>/tools/pctx/pctx.py --hub <Hub> render <project-id>
<python> <Hub>/tools/pctx/pctx.py --hub <Hub> validate <project-id>
<python> <Hub>/tools/pctx/pctx.py --hub <Hub> doctor <project-id>
```

4. 项目目录路径变化时：先确认 `project.yaml.root`、`card.md`、文档中的路径和适配入口都更新；不要留下指向旧设备的路径。
5. 只改某个 `projects/<id>/` 的代码/资料/知识时，**不需要**改 Seed 版本；只有通用规则变化才需要。

## 4. 手动维护经验（knowledge）

```text
remember  ──>  candidate (knowledge/inbox)
                   │
              promote / 审阅
                   ▼
                 verified (knowledge/entries)
                   │  stale / merge
                   ▼
             stale / superseded
```

- 新写入默认是 **candidate**，必须先审阅；UI 中“通过沉淀”或命令 `promote` 才转为 verified。
- `remember` 近似查重，不会静默覆盖旧条目。v0.6 起新条目还带 `origin`（所属项目）、`topics`（领域标签）、`visibility`（`shared` / `private`，默认 `shared`）、`revision`。
- `get` 读完整正文/source；`edit` 可改 title / kind / confidence / triggers / topics / visibility / body，保留 status。内容变化时旧版自动归档到 `knowledge/history/<id>/` 并递增 `revision`。
- `edit --by ai` 修改 verified 条目会自动设 `needs_review: true`（AI 修订、待复核）；复验后用 `pctx review` 或页面“标记已复核”清除。
- `reject` 会把拒绝记录写入 `rejected.jsonl`；不要直接删除审计文件。
- `stale` 标记过期；`merge` 把 source 合并到 target，source 标为 superseded；`supersede <id> --by <target-id>` 是软删除且记录取代者。
- `link <id> --related <other>` 建立关联；`--conflict <other>` 记录冲突并置 needs_review。冲突保留双方，不自动选边。
- 自动整理日志在 `knowledge/stats/reconcile.jsonl`；它记录哪个候选、什么关系、应用了哪些 ops。不要直接删除该日志。
- 旧条目（没有新字段）可运行 `pctx migrate-knowledge [project]` 回填 origin/visibility/topics/revision；`topics` 需由 Agent 或人按内容补充。

常用命令：

```bash
<python> <Hub>/tools/pctx/pctx.py --hub <Hub> remember <id> \
  --title "标题" --kind procedure --body "正文" --triggers "关键词,场景" \
  --topics "pump,vacuum" --visibility shared
<python> <Hub>/tools/pctx/pctx.py --hub <Hub> recall <id> "关键词" --status verified --include-shared
<python> <Hub>/tools/pctx/pctx.py --hub <Hub> promote <id> <entry-id>
<python> <Hub>/tools/pctx/pctx.py --hub <Hub> stale <id> <entry-id>
<python> <Hub>/tools/pctx/pctx.py --hub <Hub> merge <id> <target-id> <source-id>
<python> <Hub>/tools/pctx/pctx.py --hub <Hub> supersede <id> <entry-id> --by <target-id>
<python> <Hub>/tools/pctx/pctx.py --hub <Hub> link <id> <entry-id> --related <other-id>
<python> <Hub>/tools/pctx/pctx.py --hub <Hub> review <id> <entry-id>
<python> <Hub>/tools/pctx/pctx.py --hub <Hub> sharing --link alpha beta
```

**跨项目共享**：`sharing.yaml`（Hub 根）里保存对称的项目对，**只按直接邻居生效、不可传递**。Settings 的“跨项目知识共享”勾选矩阵或 `pctx sharing --link/--unlink` 维护；`pctx sharing --json` 与 `validate` 查看校验。召回 `--include-shared` 只包含直接邻居里 `visibility: shared` 的活跃条目，本项目优先；`private` 永不出项目。跨项目条目只读，修改只能由 Agent 投递提案、由属主项目处理。

更细的状态机、frontmatter 和审计文件约定见 [`specs/05-knowledge-layer.md`](specs/05-knowledge-layer.md)。

## 5. 维护模板、适配器和规范

- **项目模板**：`templates/project/`。改动前先看它是否仍能被 `pctx new` 正确复制；创建临时项目试运行，确认 `validate` / `doctor` 通过。模板应是空项目骨架，不能带任何具体用户数据。
- **适配器**：`adapters/*.yaml`。改动后用 `pctx adapters` 查看定义，并用 `pctx render` / `doctor` 验证入口。不要让 Hub 文件依赖某个 IDE 的私有目录作为事实源。
- **规范**：`specs/` 是项目包结构、CLI、知识层与插件契约的事实说明。改字段/命令时同步更新对应 spec、`seed.json`（如果影响能力声明）、模板、测试与 README/DEVELOPMENT。
- **Hub 级 skills**：只放通用流程；不要写具体项目、账号或机器路径。

改完通用内容后：

```bash
<python> <Hub>/tools/pctx/pctx.py --hub <Hub> validate <project-id>
<python> <Hub>/tools/pctx/pctx.py --hub <Hub> doctor <project-id>
```

## 6. 备份、恢复和设备迁移（手动）

### 备份

建议备份整个 Hub（或至少 `projects/` + `hub.yaml` + `seed.json` + 你手动改过的 Seed 核心文件）：

- `projects/<id>/`：项目资料、知识（含 `knowledge/history`、`knowledge/stats/reconcile.jsonl`）、证据、skills；
- `sharing.yaml`（如果存在）：Hub 的项目共享关系；不要只备份 projects 而漏掉它；
- 若你的 Hub 同时是 Seed 仓库：不要假设 `git push` 会保存 `projects/`、`sharing.yaml`——它们被 `.gitignore` 排除；
- DSH 插件侧的 `%DSH_HOME%/agenthub.json`、`agenthub-workspaces.json`、`agenthub-sessions.json`、`agenthub-settings.json` 是插件绑定/策略/会话游标/定时设置，不等同于项目数据；换机时按需保留或重新创建；
- `%DSH_HOME%/agenthub.json.bak` 等是插件自动保留的上一份 JSON，不是完整备份系统。

### 恢复/迁移

1. 在新设备放置 Seed（或解压 Release zip）和项目资料；
2. 不要把旧机器的绝对路径直接写进新设备：用 DSH 插件的“切换到已有 Seed”重新绑定，或手动调整 `project.yaml.root`；
3. 如果旧 Hub 与新 Hub 不在同一路径，用插件的“安装新 Seed（GitHub Releases）+ 迁移当前项目”复制 `projects/`，或手动复制；
4. 运行 `validate` / `doctor`；确认 `pctx resolve` 能解析工作区；
5. 确认旧 Hub 仍保留，直到新 Hub 验证完成。

Seed 没有原地升级/自动迁移命令：升级时使用新的版本目录，保留旧 Hub 作为回退；迁移只应复制用户数据。

## 7. 版本和发布（Seed 维护者）

> **发布授权（用户要求，2026-12-21）：只有用户明确要求发布时才执行本节。** 日常修 bug、加功能、改文档或改模板后，只做本地修改与验证，并把改动记在 `DEVELOPMENT.md`「未发布变更」；**不要自行升 `seedVersion`、打 tag、push main 或创建 GitHub Release**。用户说“优化 / 修复 / 继续”不是发布授权；只有“发布 / 发版 / 推送 / Release”等明确要求才可执行下面的步骤。

### 什么时候升版本（仅在用户要求发布后）

- **`seedVersion`**：Seed 内容/文档/模板/通用能力有可见更新；
- **`contractVersion`**：改变了插件依赖的文件结构、命令或数据格式；
- **`minPluginVersion`**：依赖了只有较新插件才支持的能力时同步；
- 发布时把 `DEVELOPMENT.md` 的「未发布变更」整理为版本记录行，并同步相关章节；日常改动不要升版本。

### 发布步骤（先确认用户已明确要求发布）

1. 更新 `seed.json.seedVersion`（需要时更新 `contractVersion`、`minPluginVersion`、`features`）、README/DEVELOPMENT 等文档，并把「未发布变更」移入版本记录。
2. 确认 `git status` 不包含 `projects/` 用户数据；检查没有个人路径/账号。
3. 用与版本匹配的 tag 构建并校验：

```bash
<python> tools/release/package_seed.py --check-tag seed-v<version> --out dist
```

4. 提交 `main`，创建并推送 annotated tag `seed-v<version>`。
5. 等待 `.github/workflows/release.yml` 创建 GitHub Release 并更新 `release-index.json`。
6. 核对 Release 资产、`seed-release.json`、SHA256 和 index；发布后的 tag 不移动，修复用新补丁版本。
7. 确认 `projects/`、`sharing.yaml` 不在 zip 中（构建脚本会排除 `projects/*`、只保留 `projects/.gitkeep`；`sharing.yaml` 也应排除）。

## 8. 安全与隐私清单

- [ ] 没有把 `projects/`、证据截图、日志、数据库连接串或账号写进 Seed 仓库/Release。
- [ ] 通用文档/代码里没有个人路径、用户名、设备名、具体客户项目名。
- [ ] 不写入生产数据库、不连接真实机台/PLC；模拟测试遵循项目安全边界。
- [ ] 不随意删除 `rejected.jsonl`、`knowledge/`、`evidence/`；如要清理先备份。
- [ ] 不把 AI curator / 会话总结生成的候选直接当作已验证事实；它只是待审线索。
- [ ] 自动整理把 `verified` 标为 `needs_review` 后，要复验再 `pctx review`；不要无视“待复核”。
- [ ] 跨项目共享只在本机 Hub 内按 `sharing.yaml` 生效；`private` 条目不共享；凭据/客户数据/仅本机路径要标 `private`。
- [ ] 只从可信来源下载 Seed/插件 Release；SHA256 与 contract 校验失败时停止安装。
- [ ] 若 Hub 对外共享，先按组织政策脱敏；Seed 本身不提供权限/加密系统。

## 9. 常见维护问题

| 问题                           | 处理                                                                                      |
| ------------------------------ | ----------------------------------------------------------------------------------------- |
| `validate` 报错              | 按错误修项目包字段/目录；`doctor` 检查适配入口                                          |
| `pctx` 缺 PyYAML             | 安装 PyYAML；DSH 内通常可直接用自带 Python runtime                                        |
| 插件显示 `运行环境异常`      | 看 Settings 运行环境与 `agenthub.log`；确认 DSH runtime / Python 3.9+ / PyYAML          |
| 新设备插件找不到旧 Hub         | 旧绑定路径可能失效；在设置中重新“校验并绑定”新 Seed 目录                                |
| 改模板后 `new` 失败          | 用 `templates/project/` 临时生成测试项目并运行 `validate`/`doctor`                  |
| 发布包看起来少了 `projects/` | 正常：用户数据不随 Seed 发布；只保留 `projects/.gitkeep`                                |
| 经验没有自动召回               | 默认只注入 verified；candidate 需先审阅；检查 features / 阈值；共享条目需两边在同一 Hub、有直接关系且 `visibility: shared` |
| 条目显示 `needs_review` / 待复核 | AI 修订了 verified 条目；查看 `knowledge/history/<id>/` 旧版与正文，复验后 `pctx review` 或页面“标记已复核” |
| 旧条目缺 `origin/topics`       | 运行 `pctx migrate-knowledge [project]` 回填 origin/visibility/topics/revision；topics 再按内容补充 |
| 共享关系不生效                 | `pctx sharing --json` 查看是否对称、项目 id 是否存在、是否误以为关系可传递（只直接邻居生效） |
| 不确定是 Seed 还是插件问题     | 先看 `pctx capabilities --json`、`validate`；插件侧看 `agenthub.log` 和当前运行环境 |

## 10. 相关文档

- [README.md](README.md)：公开介绍、安装、使用与架构图
- [DEVELOPMENT.md](DEVELOPMENT.md)：Seed 设计决定、完整结构、版本历史和开发规则
- [`specs/02-pctx-cli.md`](specs/02-pctx-cli.md)：CLI 与输出契约
- [`specs/05-knowledge-layer.md`](specs/05-knowledge-layer.md)：知识层
- [`specs/06-dsh-plugin.md`](specs/06-dsh-plugin.md)：插件与 Seed 的交互契约
- [dsh-agenthub 插件](https://github.com/inner-purity/dsh-agenthub) · [插件维护说明](https://github.com/inner-purity/dsh-agenthub/blob/main/MAINTAINING.md)

## License

本项目采用 [MIT License](LICENSE)。
