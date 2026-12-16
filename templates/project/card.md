# {{project_name}} · 项目卡

> AgentHub 项目包 `{{project_id}}` 的入口。由 `pctx new` 于 {{date}} 生成；标「未验证」的字段不要当作事实。

## 是什么
{{description}}

## 代码位置
- 根目录：`{{root}}`
- 自动识别的技术栈：{{stack_text}}
- 构建 / 测试 / 运行命令：尚未验证；补到 `project.yaml` → `commands`。

## 运行 / 诊断
- 待补：入口进程、日志位置、配置文件、数据库。

## 先读
- 入口 skill：`skills/{{project_id}}-context/SKILL.md`
- `docs/project/`：项目生命周期文档
- `docs/process/`：过程文档（调查、复盘、经验；可能过期）
- `knowledge/`：原子经验条目（候选 / 已验证；经验层尚在建设中）
- `scenarios/`、`tools/`：验收场景与项目 driver（待建）

## 安全边界
见 `project.yaml` → `safety`（尚未填写前，默认不做任何破坏性操作）。
