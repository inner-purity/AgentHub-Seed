# tools/（项目专属）

{{project_name}} 的确定性 driver / 校验脚本放这里（例如启动、UI 操作、日志检查、数据检查）。

- Hub 级通用引擎在 `{{hub_path}}/tools/pctx/`，不要和这里混。
- 每个工具的“什么时候用、怎么用、限制”写进 skill / README，让 Agent 知道何时调用。
- 首版脚手架没有项目 driver；接入时按需求和环境补。
