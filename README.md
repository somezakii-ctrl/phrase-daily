# phrase-daily

每天 12:30（北京时间）自动生成 10 条英语短语学习卡片并推送到微信（PushPlus）。

## 目录

| 路径 | 说明 |
|---|---|
| `scripts/push.py` | 取词 → 生成 Markdown 卡片 → 推 PushPlus → 成功后才推进进度 |
| `data/phrases.json` | 词库（每条含 id / scene / phrase / cn / ex / ex_cn / words / note） |
| `state.json` | 推送进度 `next` 与历史 `history`（复习抽题依据） |
| `outbox/<日期>.md` | 每日卡片存档 |
| `.github/workflows/daily-push.yml` | 云端定时任务 |

## 云端任务配置（一次性）

1. 打开仓库 **Settings → Secrets and variables → Actions → New repository secret**
2. Name 填 `PUSHPLUS_TOKEN`，Secret 填 PushPlus 的 token，保存
3. 打开 **Actions → daily-phrase-push → Run workflow** 手动跑一次验证（或任意修改 `run-now.txt` 提交一次，也会触发单次运行）

完成后每天 UTC 04:30（北京时间 12:30）自动运行：推文成功才把 `state.json` 与当日 `outbox` 提交回仓库；推送失败则不提交，次日自动重试同一批，不丢词。

## 注意

- `PUSHPLUS_TOKEN` 只放 Secrets，不进仓库；`push_config.json` 已加入 `.gitignore`
- 每天的状态提交也会保持仓库活跃，避免 GitHub 因 60 天无活动自动停用定时任务
- 改词库：直接编辑 `data/phrases.json`（保持合法 JSON，新条目须带 `words` 逐词解析与 `note` 短语解析）
- 词库剩不足 10 条时工作流日志会出现 `[warn]`，需补充 60 条
- 本机 WorkBuddy 的每日定时任务与云端二选一，不要同时开启
