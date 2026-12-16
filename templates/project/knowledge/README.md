# knowledge/（经验层）

原子经验条目：**一条只讲一件事**，带触发词 / 状态 / 出处，便于下次按需召回（而不是每轮全读）。

- `entries/` — 已生效条目（candidate / verified / stale / superseded）
- `inbox/` — 从会话中自动提炼、尚未采纳的候选

## 命令

```powershell
$Hub = 'C:\path\to\AgentHub'    # 用户选择的 Hub 目录
$P = "$Hub\tools\pctx\pctx.py"
py -3 $P remember <project> --title "..." --kind pitfall `
  --triggers "关键词, 关键词" --source "session:..." --body "..."
py -3 $P recall <project> "<关键词>"
```

`status` 默认 `candidate`（写入 inbox）；用户明确纠正/已复验才用 `--status verified`（写入 entries）。
kind：`procedure | pitfall | decision | requirement | suspected-risk`。
规则见 Hub `specs/05-knowledge-layer.md`；candidate 只是提示，不是事实。不要把密钥/环境噪声写进来。
