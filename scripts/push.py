#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
每日短语推送：取 10 条新短语 + 5 条到期复习，拼成 Markdown 卡片，推送到微信（PushPlus）。

用法：
  python scripts/push.py            # 正常执行：生成卡片 -> 推送到微信 -> 推进进度
  python scripts/push.py --dry-run  # 只打印卡片，不推送、不写状态
  python scripts/push.py --preview  # 只写 outbox 文件，不推送、不推进进度
  python scripts/push.py --test     # 发送一条云端连通性测试，不推进进度

退出码：0 成功或今日已推送；1 配置/推送失败（状态不推进）。
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date, timedelta

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_FILE = os.path.join(ROOT, "data", "phrases.json")
STATE_FILE = os.path.join(ROOT, "state.json")
CONFIG_FILE = os.path.join(ROOT, "push_config.json")
OUTBOX_DIR = os.path.join(ROOT, "outbox")

NEW_PER_DAY = 10
REVIEW_PLAN = {1: 2, 3: 2, 7: 1}  # 间隔天数 -> 复习条数，共 5 条
PUSHPLUS_API = "https://www.pushplus.plus/send"


def load_json(path, default):
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_items():
    raw = load_json(DATA_FILE, [])
    items, seen = [], set()
    for i, it in enumerate(raw):
        pid = it.get("id") or "p%03d" % (i + 1)
        if pid in seen or not it.get("phrase"):
            continue
        seen.add(pid)
        it["id"] = pid
        items.append(it)
    return items


def interleave(items):
    """按场景分组后轮转交错，保证每天 10 条来自不同场景。"""
    groups = {}
    for it in items:
        groups.setdefault(it.get("scene") or "其他", []).append(it)
    order = list(groups.keys())
    out, idx = [], 0
    while True:
        added = False
        for k in order:
            g = groups[k]
            if idx < len(g):
                out.append(g[idx])
                added = True
        if not added:
            break
        idx += 1
    return out


def pick_review(history, today, exclude):
    picks = []
    for gap, n in REVIEW_PLAN.items():
        target = (today - timedelta(days=gap)).isoformat()
        for rec in history:
            if rec.get("date") == target:
                cand = [i for i in rec.get("ids", []) if i not in exclude and i not in picks]
                picks.extend(cand[:n])
    return picks


def build_card(today, new_items, rev_items, by_id):
    cn_date = f"{today.month}月{today.day}日"
    lines = [f"## 今日 10 条 · {cn_date}", ""]
    for n, it in enumerate(new_items, 1):
        lines.append(f"**{n}. {it['phrase']}**  ")
        lines.append(f"{it.get('cn', '')}  ")
        if it.get("words"):
            lines.append(f'<font color="#2563eb">**单词**：{it["words"]}</font>  ')
        if it.get("note"):
            lines.append(f"**解析**：{it['note']}  ")
        if it.get("ex"):
            lines.append(f"> {it['ex']}  ")
        if it.get("ex_cn"):
            lines.append(f"> {it['ex_cn']}")
        lines.append("")
    if rev_items:
        lines += ["---", "### 复习 5 条（间隔 1 / 3 / 7 天）", ""]
        for it in rev_items:
            lines.append(f"- **{it['phrase']}** — {it.get('cn', '')}")
        lines.append("")
    lines += ["---", "今天挑 3 条各造一个句子，就算过关。"]
    return "\n".join(lines)


def send_pushpplus(token, title, content):
    payload = json.dumps(
        {"token": token, "title": title, "content": content, "template": "markdown"},
        ensure_ascii=False,
    ).encode("utf-8")
    req = urllib.request.Request(
        PUSHPLUS_API,
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        body = resp.read().decode("utf-8", errors="replace")
    return json.loads(body)


def push_message(token, title, content):
    try:
        res = send_pushpplus(token, title, content)
    except (urllib.error.URLError, TimeoutError, ValueError):
        print("[error] PushPlus 请求失败；进度未推进，请检查服务后重跑。")
        return False
    if not isinstance(res, dict) or str(res.get("code")) != "200":
        code = res.get("code", "unknown") if isinstance(res, dict) else "invalid-response"
        print(f"[error] PushPlus 返回失败，code={code}；进度未推进。")
        return False
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="只打印卡片，不推送、不改状态")
    ap.add_argument("--preview", action="store_true", help="只写卡片文件，不推送、不改状态")
    ap.add_argument("--test", action="store_true", help="只发送连通性测试，不写卡片、不改状态")
    args = ap.parse_args()

    today = date.today()
    cfg = load_json(CONFIG_FILE, {})
    token = (os.environ.get("PUSHPLUS_TOKEN") or cfg.get("token") or "").strip()
    if not (args.dry_run or args.preview) and not token:
        print("[error] 未配置 PushPlus token；请设置 Actions Secret PUSHPLUS_TOKEN 或本机 push_config.json。")
        print("[error] 未推送、未写卡片、进度未推进。")
        return 1
    if args.test:
        if args.dry_run or args.preview:
            ap.error("--test 不能与 --dry-run / --preview 同用")
        ok = push_message(token, "每日短语 · 云端连通测试", "GitHub Actions 已连接 PushPlus。每天北京时间 12:30 生成短语卡片；本条测试不改变学习进度。")
        if ok:
            print("[ok] PushPlus 已接受测试推送；卡片与学习进度未改变。")
        return 0 if ok else 1

    items = interleave(load_items())
    by_id = {it["id"]: it for it in items}
    state = load_json(STATE_FILE, {"next": 0, "history": []})
    history = state.get("history", [])
    nxt = int(state.get("next", 0))
    if not (args.dry_run or args.preview) and any(rec.get("date") == today.isoformat() for rec in history):
        print(f"[skip] {today.isoformat()} 已推送，跳过重复执行；进度未改变。")
        return 0

    remaining = len(items) - nxt
    if remaining < NEW_PER_DAY:
        print(f"[warn] 词库只剩 {remaining} 条新短语，不足 {NEW_PER_DAY} 条，请补充 data/phrases.json。")
        print(f"[warn] 当前词库共 {len(items)} 条。")

    new_items = items[nxt:nxt + NEW_PER_DAY]
    if not new_items:
        print("[error] 词库已用尽，无法生成卡片。")
        return 1

    new_ids = [it["id"] for it in new_items]
    rev_ids = pick_review(history, today, set(new_ids))
    rev_items = [by_id[i] for i in rev_ids if i in by_id]

    card = build_card(today, new_items, rev_items, by_id)
    title = f"每日短语 · {today.month}/{today.day} · {len(new_items)} 条"

    if args.dry_run:
        print(card)
        print(f"\n[dry-run] 本次将取 {new_ids}, 复习 {rev_ids}，未写入任何状态。")
        return 0

    os.makedirs(OUTBOX_DIR, exist_ok=True)
    out_path = os.path.join(OUTBOX_DIR, f"{today.isoformat()}.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(card + "\n")
    print(f"[ok] 卡片已写入 {out_path}")

    if args.preview:
        print("[preview] 未推送、未推进进度。")
        return 0

    if not push_message(token, title, card):
        return 1

    state["next"] = nxt + len(new_items)
    history.append({"date": today.isoformat(), "ids": new_ids})
    state["history"] = history[-60:]
    temp_state = STATE_FILE + ".tmp"
    with open(temp_state, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(temp_state, STATE_FILE)
    print(f"[ok] 已推送：{title}")
    print(f"[ok] 进度推进到 {state['next']}/{len(items)}，复习 {len(rev_items)} 条。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
