---
name: agenthub-bootstrap
description: 当用户说“用 AgentHub 接入这个项目”“按 AgentHub 规则初始化新项目”“给新项目做 hub 初始化”时使用：扫描仓库、生成项目包和适配入口、跑 validate/doctor，并给出需确认的清单。
---

# AgentHub 新项目接入（bootstrap）

适用于任意新项目；不绑定具体项目。前提：本机能访问 Hub。Hub 位置由用户决定：优先使用 `--hub <Hub>` 或环境变量 `PCTX_HOME`、当前项目已解析的 Hub；不要把任何固定盘符/个人目录当作默认值。

## 触发语

- “用 AgentHub 接入这个项目”
- “按 AgentHub 规则初始化这个项目”
- “给新项目做 hub 初始化 / 新项目接入”
- 用户要求把某个新仓库纳入 AgentHub 管理时

## 流程

1. 先读 Hub 规则：`<Hub>/README.md`、`<Hub>/DEVELOPMENT.md`、`<Hub>/specs/00-hub-layout.md`、`01-project-manifest.md`、`02-pctx-cli.md`、`03-ide-adapters.md`、`04-docs-taxonomy.md`；模板在 `<Hub>/templates/project/`。
2. 确认项目根目录：当前会话工作目录（或用户给的路径），必须存在。建议项目 id = 小写 slug（`[a-z0-9][a-z0-9-]*`）；可以先用自动识别，缺信息时再问。
3. 最少信息：显示名（默认目录名）、一句话说明（可先留默认“待补”）、适配器（默认 `generic,dsh`）。
4. 运行：

   ```powershell
   py -3 "<Hub>\tools\pctx\pctx.py" new <id> --root "<项目根>" --name "<名称>" --description "<一句话>" --adapters generic,dsh
   ```
   `<Hub>` 由用户选择/当前环境确定，不要写死个人路径。

   - 不覆盖已有项目包；若 id 已存在，停下报告，让用户决定改名或手工处理。
   - 命令会生成包、做 `validate`、渲染 `AGENTS.md` 托管块与 `.dsh/skills` junction。
5. 在生成后的 `<Hub>/projects/<id>/` 里补齐草案：
   - 读 repo 的 README、构建文件、运行脚本；把真实命令写入 `project.yaml` → `commands`，只有实际跑通才设 `verified: true`，否则 `false` 并写明 notes。
   - 补 `runtime`、`safety`（真实机台/生产库要放 forbidden；测试环境与环境允许操作写进 allowed）。
   - 按 `docs` 分区把已有文档导入：正式资料 → `docs/project/`；过程材料 → `docs/process/`；不确定先放 `docs/inbox/`。
   - 更新 `card.md` 与入口 skill 中“待补”的事实，删掉不适用内容；不要写未验证的断言。
   - 给用户的待确认清单：构建/测试/启动命令是否正确、运行入口、日志/配置/DB 位置、安全边界、是否需要 UI 自动化。
6. 运行 `pctx validate <id>`（必要时 `pctx doctor <id>`）；有 error 先修，warning 在报告里列出。
7. 汇报：生成位置、已确认事实、未验证项、需要用户确认的问题。不要只说“成功”，要说明哪些还只是草案。

## 规则

- 只做接入与上下文整理，不改业务代码（除非用户明确要求）。
- 不写密钥/口令/令牌；不把会话里的敏感值复制到知识文件。
- 不覆盖已有项目包；不自动合并/提交；不碰真实设备/生产库。
- “pctx new 成功”不等于“接入完成”：还差事实补齐、文档归类和用户的确认。
- 接入后日常规则：进入项目先读 card / 入口 skill；查代码用仓库搜索或代码地图；UI 验证用项目自己的 driver；变更后 `pctx validate` 并更新 card。
- 若这次接入同时修改了 Hub/Seed 核心（`pctx`、模板、规范、适配器、插件），先读 Hub 根目录的 `DEVELOPMENT.md`，结束前更新受影响的维护/设计章节，并把改动摘要记入「未发布变更」。**日常改动不要自行升版本、打 tag、push 或创建 Release**——那要等用户明确要求发布。每个 Agent 都有义务让这份文档保持准确。
