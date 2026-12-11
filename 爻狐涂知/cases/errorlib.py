# -*- coding: utf-8 -*-
"""错因库（errors.jsonl）：每次翻车 24h 内入库，月度出 Top3。

五类错因（与「工程化差距与问题清单」口径一致）：
  盘错 / 取象错 / 规则错 / 表述错 / 信息不足

每条字段：
  id          唯一 ID（ERR-YYYYMMDD-NN）
  date        发现日期
  category    五类之一
  method      术法
  case        关联案例 ID（金标 G01… / 案例文件 / 现场描述）
  summary     一句话错在哪
  evidence    证据（盘面字段/原文行号/回归输出）
  fix         修复方式
  status      open / fixed / wontfix
  regression  修复后必须挂的回归用例（文件::用例名）

纪律：
- 只记「能复现/能指认」的错，不记情绪性差评；
- status=fixed 必须带 regression，且该回归须实际存在（本模块可校验）。

用法：
  python cases/errorlib.py --add ...      # 交互式新增（或直接改 jsonl）
  python cases/errorlib.py --stats        # 出统计与 Top3
  python cases/errorlib.py --check        # 校验：fixed 必须有 regression 且文件存在
"""
import datetime as _dt
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PATH = os.path.join(HERE, "errors.jsonl")

CATEGORIES = ("盘错", "取象错", "规则错", "表述错", "信息不足")
STATUS = ("open", "fixed", "wontfix")
REQUIRED = ("id", "date", "category", "method", "case", "summary", "evidence",
            "fix", "status", "regression")


def load(path=PATH):
    """读全部错因记录。文件不存在返回 []。"""
    if not os.path.exists(path):
        return []
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def validate(rec):
    """校验单条记录结构。返回 issues[]（空则合格）。"""
    iss = []
    for k in REQUIRED:
        if k not in rec:
            iss.append(f"缺字段 {k}")
    if rec.get("category") not in CATEGORIES:
        iss.append(f"category「{rec.get('category')}」非法")
    if rec.get("status") not in STATUS:
        iss.append(f"status「{rec.get('status')}」非法")
    if rec.get("status") == "fixed" and not str(rec.get("regression") or "").strip():
        iss.append("status=fixed 但缺 regression")
    for k in ("summary", "evidence", "fix"):
        if not str(rec.get(k) or "").strip():
            iss.append(f"{k} 为空")
    return iss


def next_id(rows=None):
    """生成下一个 ID：ERR-YYYYMMDD-NN。"""
    rows = rows if rows is not None else load()
    day = _dt.date.today().strftime("%Y%m%d")
    n = sum(1 for r in rows if str(r.get("id", "")).startswith(f"ERR-{day}-")) + 1
    return f"ERR-{day}-{n:02d}"


def add(rec, path=PATH):
    """追加一条错因。结构不合格直接抛错（不入库脏数据）。"""
    row = dict(rec)
    row.setdefault("id", next_id())
    row.setdefault("date", _dt.date.today().isoformat())
    iss = validate(row)
    if iss:
        raise ValueError("；".join(iss))
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    return row


def check_regressions(rows=None, root=ROOT):
    """校验 fixed 项的 regression 用例真实存在（文件::用例名）。"""
    rows = rows if rows is not None else load()
    bad = []
    for r in rows:
        if r.get("status") != "fixed":
            continue
        reg = str(r.get("regression") or "")
        if "::" not in reg:
            bad.append(f"{r.get('id')} regression 未用「文件::用例」格式")
            continue
        fn, _case = reg.split("::", 1)
        if not os.path.exists(os.path.join(root, fn)):
            bad.append(f"{r.get('id')} 回归文件不存在：{fn}")
    return bad


def stats(rows=None):
    """错因统计 + Top3（按 category 计数）。"""
    from collections import Counter
    rows = rows if rows is not None else load()
    by_cat = Counter(r.get("category") for r in rows)
    by_status = Counter(r.get("status") for r in rows)
    by_method = Counter(r.get("method") for r in rows)
    return {
        "总数": len(rows),
        "分类": dict(by_cat),
        "状态": dict(by_status),
        "术法": dict(by_method),
        "Top3": by_cat.most_common(3),
        "未关闭": [r.get("id") for r in rows if r.get("status") == "open"],
    }


def format_stats(s):
    lines = [f"【错因库】共 {s['总数']} 条（未关闭 {len(s['未关闭'])}）"]
    lines.append("  分类：" + "、".join(f"{k} {v}" for k, v in s["分类"].items()))
    lines.append("  状态：" + "、".join(f"{k} {v}" for k, v in s["状态"].items()))
    lines.append("  Top3：" + "、".join(f"{k} {v}" for k, v in s["Top3"]))
    if s["未关闭"]:
        lines.append("  未关闭：" + "、".join(s["未关闭"]))
    return "\n".join(lines)


def main(argv):
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    if "--stats" in argv:
        print(format_stats(stats()))
    elif "--check" in argv:
        rows = load()
        bad = []
        for r in rows:
            bad += [f"{r.get('id')}: {x}" for x in validate(r)]
        bad += check_regressions(rows)
        if bad:
            print("错因库校验失败：")
            for b in bad:
                print("  - " + b)
            sys.exit(1)
        print(f"错因库校验通过：{len(rows)} 条")
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
