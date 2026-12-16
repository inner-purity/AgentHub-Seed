# 01 · project.yaml 字段

版本：v0.1（`schemaVersion: 1`）
位置：`projects/<id>/project.yaml`，YAML / UTF-8。

## 示例

```yaml
schemaVersion: 1
id: sample-app
name: Sample App
description: "A sample project manifest; replace with your own facts."
status: active
aliases: [sample]
entrySkill: sample-app-context
root: C:/path/to/sample-app
stack: [typescript, node]
commands:
  build:
    shell: powershell
    run: "npm run build"
    cwd: "."
    verified: false
    notes: "Command is not verified yet."
runtime:
  processes:
    - name: app
      exe: dist/app.exe
  logs:
    - name: app
      glob: logs/*.log
      format: text
safety:
  environment: development
  allowed: ["local development instance only"]
  forbidden: ["production data writes"]
  confirmRequired: []
  notes: "Edit to match the real project's safety boundary."
docs:
  project: docs/project
  process: docs/process
  inbox: docs/inbox
adapters: [dsh, generic]
updatedAt: "2026-12-16"
```

## 字段

| 字段 | 必填 | 类型 | 说明 |
|---|---|---|---|
| `schemaVersion` | 是 | int | 当前为 `1` |
| `id` | 是 | string | `[a-z0-9][a-z0-9-]*`，必须等于项目目录名 |
| `name` | 是 | string | 显示名 |
| `description` | 否 | string | 一句话说明 |
| `status` | 是 | enum | `active` / `paused` / `archived` |
| `aliases` | 否 | string[] | 别名（用于查找） |
| `entrySkill` | 否 | string | 入口 skill 名；存在时 `skills/<name>/SKILL.md` 必须存在 |
| `root` | 是 | string | 项目代码根目录，绝对路径（git worktree 根也可以） |
| `stack` | 否 | string[] | 技术栈标签 |
| `commands` | 否 | map | 命名命令表，见下 |
| `runtime` | 否 | object | `processes[]` 与 `logs[]`，见下 |
| `safety` | 否 | object | `environment` / `allowed[]` / `forbidden[]` / `confirmRequired[]` / `notes`。`allowed` 仅对声明的测试环境生效；真实设备/生产库必须在 `forbidden` |
| `docs` | 是 | object | `project` / `process` / `inbox` 三个相对路径 |
| `adapters` | 否 | string[] | 启用的适配器 id（对应 `<hub>/adapters/<id>.yaml`） |
| `updatedAt` | 否 | string | ISO 日期 |

### `commands.<name>`

| 字段 | 必填 | 说明 |
|---|---|---|
| `run` | 是 | 命令字符串 |
| `shell` | 否 | `powershell`（默认）/ `cmd` / `bash` / `direct` |
| `cwd` | 否 | 相对 `root`，默认 `.` |
| `verified` | 否 | 默认 `false`。**未验证的命令不得被 Agent 当作事实** |
| `notes` | 否 | 备注、已知坑 |

### `runtime.processes[]`

`name`、`exe`（相对 `root` 的路径）、可选 `notes`。

### `runtime.logs[]`

`name`、`glob`（相对 `root`，支持 `*` `?`）、可选 `format`、`notes`。

## 校验规则（`pctx validate`）

- 必填字段齐全；`schemaVersion == 1`；`id` 合法且与目录名一致；
- `root` 为绝对路径且存在；
- `docs.project / docs.process / docs.inbox` 目录存在；
- `card.md` 存在、非空、长度 ≤ `hub.yaml.defaults.cardMaxChars`；
- `entrySkill` 与 `skills/*/SKILL.md`：有 YAML frontmatter，含 `name`（与目录名一致）和 `description`；
- `adapters` 中每个 id 都有对应的 `<hub>/adapters/<id>.yaml`；
- `runtime` 中引用的文件和 `commands` 的命令若不存在/未验证，给出警告而非失败。

## 约定

- 未知字段允许存在（向前兼容）；校验只约束已知字段。
- 破坏性变更提升 `schemaVersion`。
- `verified: false` 的命令必须在 `card.md` 里也标为“未验证”。
