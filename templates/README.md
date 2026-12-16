# templates/project — 新项目脚手架（P3）

这是 `pctx new` 使用的项目包模板（通用结构；不包含任何具体项目内容）。

生成的每个项目包包含：

- `project.yaml`、`card.md`、`skills/<id>-context/SKILL.md`
- `docs/{README,project/,process/,inbox/}`、`knowledge/{README,entries/,inbox/}`
- `scenarios/`、`tools/`、`evidence/`、`cache/`、`history/`、`prompts/` 占位

## 用法

```powershell
$Hub = 'C:\path\to\AgentHub'    # 用户选择的 Hub 目录
py -3 "$Hub\tools\pctx\pctx.py" new <project-id> --root <path> `
  --name "Name" --description "一句话说明" --adapters generic,dsh
```

- 不覆盖已有项目包；`id` 必须匹配 `[a-z0-9][a-z0-9-]*`。
- 自动识别技术栈（csproj/sln → csharp/dotnet/dotnet-framework；package.json → nodejs；tsconfig → typescript；pyproject/requirements → python；go.mod；Cargo.toml；pom.xml；build.gradle）。
- 默认 `--adapters generic,dsh`；默认会渲染适配入口（`AGENTS.md` 托管块 + `.dsh/skills` junction）。`--no-render` 可跳过。
- 写入后运行 `pctx validate`；有 error 时返回 1。
- 生成后的 `project.yaml` 是**草案**：`commands`、`safety`、`runtime` 仍待 Agent/人补全；未验证的命令不能标 `verified:true`。
- 首次生成后按 AgentHub 规范补：真实构建/测试命令、运行入口、日志位置、安全边界、入口 skill/card 的事实；文档导入 `docs/{project,process,inbox}`。

## 占位符

模板使用 `{{project_id}}`、`{{project_name}}`、`{{project_name_yaml}}`、`{{description}}`、`{{description_yaml}}`、`{{root}}`、`{{root_yaml}}`、`{{stack_text}}`、`{{stack_yaml}}`、`{{adapters_yaml}}`、`{{date}}`、`{{hub_path}}`。`{{project_id}}` / 名称等由 `pctx new` 替换；未替换的占位符会让命令报错。

## 模板自验证

可在一个**临时仓库 / 临时 Hub** 中运行 `pctx new <test-id> ...`，确认生成 project package、`AGENTS.md` 托管块与 `.dsh/skills` 链接，并跑 `pctx validate/doctor`。临时验证数据不要留在 Seed 中。
全局 bootstrap skill 位于 `<Hub>\skills\agenthub-bootstrap\SKILL.md`（DSH 用户级入口同名 skill）。
