# pctx v0.5

AgentHub 的确定性命令行引擎。完整命令与契约见 [`../../specs/02-pctx-cli.md`](../../specs/02-pctx-cli.md)。

## 调用

```powershell
$Hub = 'C:\path\to\AgentHub'    # 用户选择的 Hub 目录（或 PCTX_HOME / --hub）
py -3 "$Hub\tools\pctx\pctx.py" list
& "$Hub\tools\pctx\pctx.cmd" list
```

要求：Python 3.9+、PyYAML。不调用 LLM、不访问网络。

## 当前命令

`capabilities` / `list` / `show` / `resolve` / `card` / `search` / `adapters` / `validate` / `doctor` / `render` / `new` / `remember` / `recall` / `promote` / `reject` / `stale` / `merge`

全局：`--hub <path>`、`--json`。

写命令：`render`（适配入口）、`new`（生成项目包）、`remember / promote / reject / stale / merge`（knowledge）；其余为只读。`render` 幂等；旧命令与知识生命周期详见 `specs/02-pctx-cli.md` 与 `specs/05-knowledge-layer.md`。

## 退出码

0 成功（可有 warning）；1 validate/doctor 有 error；2 用法/未找到/配置错误；3 环境错误（缺 PyYAML）。
