# 02 · pctx 命令面

版本：v0.6（2026-12-21）。入口：`<hub>/tools/pctx/pctx.py`，Windows 包装器 `pctx.cmd`。

## 原则

- 确定性：不调用 LLM、不访问网络、不依赖某个 IDE。
- Agent 的灵活判断由 Agent 自己做；pctx 只提供稳定的“基础指令”。
- 默认只读；写操作包括 `render`（适配入口）、`new`（项目包）、`remember` / `edit` / `promote` / `reject` / `stale` / `merge` / `supersede` / `link` / `review`（knowledge）、`sharing`（Hub 级共享关系）、`migrate-knowledge`（旧条目字段回填）。
- 数据走 stdout，诊断走 stderr；`--json` 输出机器可读结构。
- 不负责“应该做什么”，只负责“事实在哪里、结构是否有效、入口是否就绪”。

## 全局选项

| 选项 | 说明 |
|---|---|
| `--hub <path>` | 指定 Hub 根（优先级最高） |
| `--json` | JSON 输出（支持的命令见下） |
| `-h` / `--help` | 帮助 |

Hub 根解析顺序：`--hub` > 环境变量 `PCTX_HOME` > 脚本所在 `<hub>/tools/pctx/` 向上找 `hub.yaml`。

## Seed 清单与能力握手（v0.5）

Hub 根可放 `seed.json`：`seedVersion` / `contractVersion` / `minPluginVersion` / `pctxVersion` / `features`。
`pctx capabilities --json` 返回 `pctxVersion`、`seedVersion`、`contractVersion`、`features`；DSH 插件据此决定兼容/降级，不按文件布局猜能力。没有 `seed.json` 的旧 Hub 视为 legacy。

## 命令（v0.1 起，v0.6 扩展）

| 命令 | 作用 | JSON |
|---|---|---|
| `pctx capabilities` | 输出 pctx / Seed 能力、契约版本与特征列表 | 是 |
| `pctx list` | 列出 Hub 中所有项目：id / name / status / root | 是 |
| `pctx show <id>` | 打印项目清单（YAML）与包路径 | 是 |
| `pctx resolve [path]` | 从路径（默认当前目录）解析所属项目；支持 git worktree（git common dir 相同） | 是 |
| `pctx card <id>` | 打印 `card.md` | 否 |
| `pctx search <id> <query...>` | 在项目包的 card / skills / docs / scenarios 中全文搜索；`--max N` 限制条数（默认 80） | 是 |
| `pctx adapters` | 列出 `<hub>/adapters/*.yaml` 的 id / status / 入口 / skill 目录 | 是 |
| `pctx validate [id]` | 校验项目包结构（不带 id 则校验全部） | 是 |
| `pctx doctor [id]` | validate + 检查适配入口是否已渲染、链接是否指向 Hub | 是 |
| `pctx render <id> [--adapter <id> ...]` | 写/更新适配入口（`AGENTS.md` 托管块）和 skill 目录链接；幂等 | 是 |
| `pctx new <id> --root <path> [--name ...] [--description ...] [--stack ...] [--adapters generic,dsh] [--no-render]` | 从 `templates/project/` 生成新项目包（P3）：自动识别技术栈、写 16 个文件、validate、render；不覆盖已有包 | 是 |
| `pctx remember <id> --title ... --kind ... [--status candidate\|verified] [--triggers ...] [--topics ...] [--visibility shared\|private] [--origin ...] [--source ...] [--body ...] [--body-file ...] [--allow-duplicate] [--needs-review] [--review-note ...]` | 写一条经验条目（默认 candidate → `knowledge/inbox/`；verified → `knowledge/entries/`）；写 `origin`（默认当前项目）、`topics`、`visibility`（默认 shared）、`revision: 1`；默认近似查重，命中返回 duplicate of；不覆盖已有 id。`--needs-review` 只能与 `--status verified` 连用：写入 `needs_review: true` + `review_requested_at`（可带 `review_note`），用于知识整理 AI 新建 `kind=index` 主题总纲后待用户复核（feature `knowledge.review-pending-create`） | 是 |
| `pctx recall <id> [query...] [--status ...] [--limit N] [--min-score N] [--include-shared]` | 按标题/触发词/topics/正文关键词召回；默认只含 verified + candidate（不返回 stale/superseded）；`--include-shared` 额外包含共享邻居中 `visibility=shared` 的活跃条目（**本项目永远排前**；仅 1 跳；`--status stale\|superseded` 时不带共享）；JSON 带 origin/shared/topics/visibility/revision/needs_review/related/conflict_with | 是 |
| `pctx get <id> <kid>` | 读取单条知识：title/kind/status/confidence/triggers/source/body 及 origin/topics/visibility/revision/needs_review/related/conflict_with/file | 是 |
| `pctx edit <id> <kid> [--title ... --kind ... --confidence ... --triggers ... --topics ... --visibility ... --body ... --body-file ...] [--source-add ...] [--by user\|ai] [--reason ...] [--reviewed]` | 原地编辑知识条目；保留 status；内容变化时旧版归档到 `knowledge/history/<kid>/` 并 `revision+1`、写 updated；`confidence` 固定 low/medium/high/absolute；`kind` 可自定义；`--by ai` 且条目 verified 时自动 `needs_review: true`；`--reviewed` 清标记 | 是 |
| `pctx promote <id> <kid> [--by user\|test\|review]` | candidate inbox → verified entries；写 verified 日期、verified_by、verified_commit（git HEAD）；清 needs_review | 是 |
| `pctx reject <id> <kid>` | 删除 inbox 中 candidate；记 `knowledge/stats/rejected.jsonl` 审计 | 是 |
| `pctx stale <id> <kid>` | 标 stale，并移到 entries | 是 |
| `pctx merge <id> <target> <source...>` | 将 source 的 body/triggers/source 并入 target（target 归档+revision+1）；source 置 superseded（superseded_by），可多源；仍是机械追加，语义合并由整理 Agent 用 edit/supersede | 是 |
| `pctx supersede <id> <kid> --by <target-id> [--reason ...]` | 软删除：status=superseded、superseded_by/at，移到 entries | 是 |
| `pctx link <id> <kid> [--related <other>] [--conflict <other>] [--remove] [--note ...]` | 维护 related / conflict_with；写 conflict 时置 needs_review（冲突保留双方） | 是 |
| `pctx review <id> <kid> [--note ...]` | 清除 needs_review 与 conflict_with，写 reviewed_at/by（人工复核清除） | 是 |
| `pctx sharing [--project <id>] [--link A B] [--unlink A B]` | 读写 Hub 根 `sharing.yaml`：对称、不可传递的项目共享关系；`--link/--unlink` 校验项目存在；输出 byProject/peers/issues | 是 |
| `pctx migrate-knowledge [id] [--visibility shared\|private] [--dry-run]` | 给旧条目回填 origin/visibility/topics/revision，并把旧版归档到 history；不改正文与 status | 是 |

### 示例

```powershell
$Hub = 'C:\path\to\AgentHub'    # 换成你选择的 Hub 目录（或设置 PCTX_HOME）
$P = "$Hub\tools\pctx\pctx.py"
py -3 $P capabilities --json
py -3 $P list
py -3 $P resolve "C:\path\to\sample-app"
py -3 $P card sample-app
py -3 $P search sample-app "<关键词>"
py -3 $P validate sample-app
py -3 $P doctor sample-app
py -3 $P render sample-app
py -3 $P --json doctor sample-app
py -3 $P new sample-app --root "C:\path\to\sample-app" --name "Sample App" --description "一句话说明"
py -3 $P recall sample-app "<关键词>"
py -3 $P remember sample-app --title "..." --kind pitfall --triggers "关键词" --source "session:..." --body "..."
```

## 计划中（尚未实现，接口仅作方向）

| 命令 | 作用 |
|---|---|
| `pctx refresh <id>` | 刷新索引（代码地图、文档索引、过期标记） |
| `pctx retro <id>` | 从归一化历史对话提炼待审草案到 `docs/inbox/` |
| `pctx export-history <id>` | 各 IDE 的 collector 把历史导出到 `history/`（每家一个适配器） |
| `pctx import-docs <id> --from <path>` | 导入外部文档，重写链接，登记来源 |

## 退出码

| 码 | 含义 |
|---|---|
| 0 | 成功（validate/doctor 可以有 warning） |
| 1 | validate / doctor 发现 error |
| 2 | 用法错误、项目未找到、解析失败 |
| 3 | 环境错误（如缺少 PyYAML） |

## 给 Agent 的用法（约定）

- 进入已注册项目：先 `pctx doctor <id>` 确认适配，再读 `card.md` 与项目 skill。
- 查项目清单：`pctx show <id>`；查 Hub 资料：`pctx search <id> <keyword>`；查代码事实仍用仓库内搜索/读文件。
- 不要用 `pctx` 代替对代码与运行证据的核验；pctx 只提供上下文与入口。
- 不要手改 `AGENTS.md` 托管块（`<!-- pctx:managed:begin ... -->` 到 `<!-- pctx:managed:end ... -->` 之间），由 `pctx render` 维护。
