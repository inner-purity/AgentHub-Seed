# AgentHub Seed · Agent 入口

> 通过 DSH / 其它 IDE 在本目录（Hub 根）工作的 Agent 先读这里。

- 本目录是 **AgentHub Seed / Hub 核心**，不是某个具体项目。项目数据在 `projects/`（由用户维护，不属于 Seed 发布包）。
- 文档入口：用户安装/使用看 [README.md](README.md)，Hub 手动维护看 [MAINTAINING.md](MAINTAINING.md)，修改 Seed 核心前读 [DEVELOPMENT.md](DEVELOPMENT.md)。
- **先读 [DEVELOPMENT.md](DEVELOPMENT.md)**：它说明这个 Seed 是什么、当前结构、关键设计决定、历史版本、优化待办和维护规则。
- **如果你修改了 Seed 核心**（`tools/pctx`、`templates/`、`specs/`、`adapters/`、`seed.json`、README、本文件或任何通用 skill），结束前必须在 `DEVELOPMENT.md` 的「版本记录」追加一行，并更新受影响的「当前状态 / 设计决定 / 优化待办」章节。
- 只改某个项目（`projects/<id>/`）的代码、文档或知识时，不需要改 Seed 版本；但如果产生通用规则变化，请一并更新 DEVELOPMENT.md。
- Seed/插件接口变更时：同步升 `seed.json` 的 `seedVersion`；若改变插件依赖的结构或命令契约，再升 `contractVersion`、调整 `minPluginVersion` 和插件支持范围。
- 不要把 `projects/` 用户数据打进 Seed 发布包；不要把 Seed 内置到插件；不要自动覆盖已有非空目录；不要在通用文档/代码里写死个人路径。
- 验证：
  - `py -3 tools/pctx/pctx.py capabilities --json`
  - `py -3 tools/pctx/pctx.py validate <project-id>`

完整约定见 [DEVELOPMENT.md](DEVELOPMENT.md)。
