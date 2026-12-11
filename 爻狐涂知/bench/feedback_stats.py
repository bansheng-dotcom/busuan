# -*- coding: utf-8 -*-
"""反馈统计（P1-5）：只统计、只告警，不改任何规则/类象库。

数据源：
  cases/feedback/feedback.jsonl   现场反馈（类型见 cases/README.md）
  cases/_feedback.jsonl           早期反馈样本

输出（按月）：
  1. 反馈类型分布；
  2. 「哪类判断信心虚高」——把 feedback 里标「未命中/不准」的项按 method+confidence 聚合；
  3. 样本不足时明说不足，不给结论。

红线：本脚本不写回任何规则文件，不自动调权重。所有调整必须人工 + 回归用例。

用法：
  python bench/feedback_stats.py
  python bench/feedback_stats.py --month 2026-12
"""
import json
import os
import sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES = [os.path.join(ROOT, "cases", "feedback", "feedback.jsonl"),
           os.path.join(ROOT, "cases", "_feedback.jsonl")]

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

NEG = ("未命中", "不准", "错", "fail", "wrong")


def load():
    rows = []
    for p in SOURCES:
        if not os.path.exists(p):
            continue
        with open(p, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return rows


def _month(r):
    for k in ("date", "time", "created_at", "ts"):
        v = str(r.get(k) or "")
        if len(v) >= 7:
            return v[:7]
    return "未知"


def _is_negative(r):
    blob = " ".join(str(r.get(k, "")) for k in ("type", "verdict", "result", "note", "detail"))
    return any(n in blob for n in NEG)


def report(rows, month=None):
    if month:
        rows = [r for r in rows if _month(r) == month]
    by_month = defaultdict(list)
    for r in rows:
        by_month[_month(r)].append(r)

    out = {"按月": {}, "告警": []}
    for m, rs in sorted(by_month.items()):
        types = Counter(str(r.get("type") or "未标") for r in rs)
        neg = [r for r in rs if _is_negative(r)]
        hot = Counter(f"{r.get('method', '?')}/{r.get('confidence', '?')}" for r in neg)
        out["按月"][m] = {"总数": len(rs), "类型": dict(types),
                          "负反馈": len(neg),
                          "信心虚高": hot.most_common(3)}
        if len(rs) < 10:
            out["告警"].append(f"{m} 样本 {len(rs)} < 10，该月不给「信心虚高」结论")
        elif neg:
            top = hot.most_common(1)[0]
            rate = round(len(neg) / len(rs), 3)
            out["告警"].append(f"{m} 负反馈占比 {rate}，最高为 {top[0]}（{top[1]} 次），"
                               f"建议下调该口径置信度定义（须人工 + 回归）")
    return out


def format_report(r):
    lines = ["【反馈统计 · 只统计不改规则】"]
    if not r["按月"]:
        lines.append("  （无反馈数据）")
    for m, v in r["按月"].items():
        lines.append(f"  {m}：{v['总数']} 条，负反馈 {v['负反馈']}")
        lines.append("    类型：" + "、".join(f"{k} {n}" for k, n in v["类型"].items()))
        if v["信心虚高"]:
            lines.append("    信心虚高 Top：" + "、".join(f"{k}×{n}" for k, n in v["信心虚高"]))
    for w in r["告警"]:
        lines.append("  ⚠ " + w)
    lines.append("  注：本报告不修改任何规则文件；调整须人工 + 回归用例。")
    return "\n".join(lines)


def main():
    month = None
    if "--month" in sys.argv:
        month = sys.argv[sys.argv.index("--month") + 1]
    rows = load()
    print(f"读入反馈 {len(rows)} 条（来源：{', '.join(os.path.basename(p) for p in SOURCES)}）")
    print(format_report(report(rows, month)))


if __name__ == "__main__":
    main()
