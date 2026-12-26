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
3. 打开 **Actions → daily-phrase-push → Run workflow**，选择 `mode=test` 跑一次连通测试；微信收到测试消息后即完成配置。测试不改变学习进度。
4. 正常推送使用 `mode=daily`（默认），或任意修改根目录的 `run-now.txt` 提交一次。今日已推送时会跳过，避免重跑导致双推。

完成后每天 UTC 04:30（北京时间 12:30）定时触发（GitHub 调度可能延迟）：推文成功才把 `state.json` 与当日 `outbox` 提交回仓库；推送失败则不推进学习进度。

## 注意

- `PUSHPLUS_TOKEN` 只放 Secrets，不进仓库；`push_config.json` 已加入 `.gitignore`
- 缺少 Secret 或 PushPlus 拒绝请求时工作流会明确失败，不会显示虚假的推送成功；发送前也会检查仓库写入权限
- 如已推送但回写失败，可从失败运行的 `phrase-daily-recovery-<运行编号>` 附件恢复 `state.json` 和 `outbox` 后再重跑，避免重复发送
- 公开仓库连续 60 天没有活动时，GitHub 可能停用定时工作流；可在 Actions 中重新启用
- 改词库：直接编辑 `data/phrases.json`（保持合法 JSON，新条目须带 `words` 逐词解析与 `note` 短语解析）
- 词库剩不足 10 条时工作流日志会出现 `[warn]`，需补充 60 条
- 本机 WorkBuddy 的每日定时任务与云端二选一，不要同时开启
