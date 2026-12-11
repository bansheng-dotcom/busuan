# -*- coding: utf-8 -*-
"""后验闭环（outcome）：预注册预测 → 实际结果 → 四态裁决 → 校准统计。

为什么要这个模块
----------------
断卦最大的自欺是「事后觉得准」。本模块用两道锁把这件事变成可检验的：

1. **预测哈希锁**：登记时把 `pred + timing + confidence` 规范化后取 sha256；
   回填时必须重算出同一个哈希，对不上就拒绝——防止「结果出来后改预测」。
2. **一次裁决**：每条记录只能回填一次；已裁决的再回填直接报错（要改就新建一条）。

四态裁决（与 `cases/预注册模板.md` 一致）：
  命中 / 部分命中 / 未命中 / 未知

转校准的口径（**保守**）：
  命中 → hit=True；部分命中 / 未命中 → hit=False；未知 → 不进统计。
  「部分命中」不算命中，是为了不虚高置信度——宁可低估。

用法：
  python cases/outcome.py --register  --case G01 --method 小六壬 \
      --pred "此事本月内能成" --timing "本月内" --confidence 中
  python cases/outcome.py --fill --id O-20261211-01 --actual "最终谈成" --verdict 命中
  python cases/outcome.py --stats
  python cases/outcome.py --calibration        # 输出校准曲线
"""
import datetime as _dt
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "outcomes.jsonl")

VERDICTS = ("命中", "部分命中", "未命中", "未知")
CONF = ("高", "中", "低")
REQUIRED = ("id", "case", "method", "registered_at", "pred", "timing",
            "confidence", "pred_hash", "status", "actual", "verdicts")


def _canon(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def pred_hash(pred, timing, confidence):
    """预测指纹：预测文本 + 应期 + 置信度。用于防事后改预测。"""
    return hashlib.sha256(_canon({"pred": pred, "timing": timing,
                                  "confidence": confidence}).encode("utf-8")).hexdigest()


def load(path=PATH):
    if not os.path.exists(path):
        return []
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _dump(rows, path=PATH):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")


def validate(rec):
    """结构校验。返回 issues[]（空则合格）。"""
    iss = []
    for k in REQUIRED:
        if k not in rec:
            iss.append(f"缺字段 {k}")
    if rec.get("confidence") not in CONF:
        iss.append(f"confidence「{rec.get('confidence')}」非法")
    if rec.get("status") not in ("pending", "adjudicated"):
        iss.append(f"status「{rec.get('status')}」非法")
    pred = rec.get("pred")
    if not isinstance(pred, list) or not pred:
        iss.append("pred 必须是至少一条预测的可证伪陈述")
    else:
        for i, p in enumerate(pred):
            if not str((p or {}).get("text", "")).strip():
                iss.append(f"pred[{i}] 缺 text")
    t = rec.get("timing")
    if not str((t or {}).get("text", "") if isinstance(t, dict) else (t or "")).strip():
        iss.append("缺应期（可写「应期难定」）")
    if not str(rec.get("case") or "").strip():
        iss.append("缺 case 标识")
    if not str(rec.get("method") or "").strip():
        iss.append("缺 method")
    if rec.get("status") == "adjudicated":
        vs = rec.get("verdicts") or []
        if len(vs) != len(pred or []):
            iss.append(f"裁决数 {len(vs)} 与预测数 {len(pred or [])} 不一致")
        for v in vs:
            if v not in VERDICTS:
                iss.append(f"裁决「{v}」非法（只允许 {'/'.join(VERDICTS)}）")
        if not str(rec.get("actual") or "").strip():
            iss.append("已裁决但缺 actual（实际结果）")
    return iss


def next_id(rows=None):
    rows = rows if rows is not None else load()
    day = _dt.date.today().strftime("%Y%m%d")
    n = sum(1 for r in rows if str(r.get("id", "")).startswith(f"O-{day}-")) + 1
    return f"O-{day}-{n:02d}"


def register(case, method, pred, timing, confidence, path=PATH, sim=False):
    """登记一条预注册预测。pred 可为字符串或字符串列表。返回记录。"""
    rows = load(path)
    if any(r.get("case") == case for r in rows):
        raise ValueError(f"case「{case}」已登记过，不得重复登记（要重测请换新 case 标识）")
    if isinstance(pred, str):
        pred = [{"text": pred}]
    pred = [p if isinstance(p, dict) else {"text": str(p)} for p in pred]
    timing = timing if isinstance(timing, dict) else {"text": str(timing)}

    rec = {
        "id": next_id(rows),
        "case": case,
        "method": method,
        "registered_at": _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "pred": pred,
        "timing": timing,
        "confidence": confidence,
        "pred_hash": pred_hash(pred, timing, confidence),
        "status": "pending",
        "actual": "",
        "verdicts": [],
    }
    if sim:
        rec["sim"] = True
    iss = validate(rec)
    if iss:
        raise ValueError("；".join(iss))
    rows.append(rec)
    _dump(rows, path)
    return rec


def fill(oid, actual, verdicts, path=PATH):
    """回填实际结果与裁决。必须命中预测哈希，且只能回填一次。"""
    rows = load(path)
    idx = next((i for i, r in enumerate(rows) if r.get("id") == oid), None)
    if idx is None:
        raise ValueError(f"找不到记录 {oid}")
    rec = rows[idx]
    if rec.get("status") == "adjudicated":
        raise ValueError(f"{oid} 已裁决，不得二次回填（要改请新建记录）")

    expect = pred_hash(rec["pred"], rec["timing"], rec["confidence"])
    if expect != rec.get("pred_hash"):
        raise ValueError(
            f"{oid} 预测指纹不匹配：登记的 pred_hash={rec.get('pred_hash')}，"
            f"按当前 pred 重算={expect}——预测被改动过，拒绝回填")

    if isinstance(verdicts, str):
        verdicts = [verdicts]
    rec["actual"] = str(actual)
    rec["verdicts"] = list(verdicts)
    rec["status"] = "adjudicated"
    rec["filled_at"] = _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    iss = validate(rec)
    if iss:
        rec["status"], rec["verdicts"], rec["actual"] = "pending", [], ""
        raise ValueError("；".join(iss))
    rows[idx] = rec
    _dump(rows, path)
    return rec


def to_calibration(rows=None, method=None):
    """把已裁决记录转成校准样本（保守口径：只有「命中」算 hit）。"""
    rows = rows if rows is not None else load()
    out = []
    for r in rows:
        if r.get("status") != "adjudicated":
            continue
        if method and r.get("method") != method:
            continue
        vs = r.get("verdicts") or []
        if not vs or all(v == "未知" for v in vs):
            continue                      # 未知不进统计
        # 多预测取最保守：全部命中才算命中
        hit = all(v == "命中" for v in vs)
        out.append({"confidence": r.get("confidence"), "hit": hit,
                    "method": r.get("method"), "case": r.get("case")})
    return out


def stats(rows=None):
    """按术法/置信度统计。样本不足如实报；模拟数据单独计数并强制告警。"""
    from collections import Counter
    rows = rows if rows is not None else load()
    pend = [r for r in rows if r.get("status") == "pending"]
    adj = [r for r in rows if r.get("status") == "adjudicated"]
    by_method = Counter(r.get("method") for r in adj)
    by_verdict = Counter(v for r in adj for v in (r.get("verdicts") or []))
    calib = to_calibration(rows)
    by_conf = {}
    for c in CONF:
        sub = [x for x in calib if x["confidence"] == c]
        by_conf[c] = {"n": len(sub), "hit": sum(1 for x in sub if x["hit"]),
                      "rate": round(sum(1 for x in sub if x["hit"]) / len(sub), 3) if sub else None}
    return {"总数": len(rows), "待回填": len(pend), "已裁决": len(adj),
            "模拟": sum(1 for r in rows if r.get("sim")),
            "按术法": dict(by_method), "按裁决": dict(by_verdict),
            "按置信度": by_conf, "校准样本": len(calib)}


def format_stats(s):
    lines = [f"【后验闭环】共 {s['总数']} 条：待回填 {s['待回填']}，已裁决 {s['已裁决']}"]
    if s.get("模拟"):
        lines.append(f"  ⚠ 其中 {s['模拟']} 条为「模拟数据」（sim=true）：仅用于流程验证，"
                     f"不得当作真实成绩对外引用")
    if s["按裁决"]:
        lines.append("  裁决分布：" + "、".join(f"{k} {v}" for k, v in s["按裁决"].items()))
    if s["按术法"]:
        lines.append("  按术法：" + "、".join(f"{k} {v}" for k, v in s["按术法"].items()))
    for c in CONF:
        b = s["按置信度"][c]
        rate = b["rate"] if b["rate"] is not None else "—"
        lines.append(f"  {c}置信：{b['hit']}/{b['n']}（{rate}）")
    if s["校准样本"] < 30:
        lines.append(f"  ⚠ 校准样本 {s['校准样本']} 条，不足 30 条，不给置信度结论（如实标注，不外推）")
    elif s.get("模拟"):
        lines.append("  ⚠ 校准样本已达阈值，但含模拟数据，结论不可作真实成绩")
    return "\n".join(lines)


def main(argv):
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    _lib = os.path.join(os.path.dirname(HERE), "scripts", "libs")
    if _lib not in sys.path:
        sys.path.insert(0, _lib)

    def arg(name, default=None):
        return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default

    if "--register" in argv:
        pred = arg("--pred")
        preds = [p.strip() for p in pred.split("|")] if pred else []
        r = register(arg("--case"), arg("--method"), preds,
                     arg("--timing", "应期难定"), arg("--confidence", "中"))
        print(f"已登记 {r['id']}（指纹 {r['pred_hash'][:12]}…）")
    elif "--fill" in argv:
        vs = [v.strip() for v in (arg("--verdict") or "").split(",") if v.strip()]
        r = fill(arg("--id"), arg("--actual", ""), vs)
        print(f"已回填 {r['id']}：{('/'.join(r['verdicts']))}")
    elif "--stats" in argv:
        s = stats()
        print(format_stats(s))
        if s["校准样本"]:
            from judge import calibration
            print()
            print(calibration.format_curve(calibration.curve(to_calibration())))
    elif "--calibration" in argv:
        from judge import calibration
        print(calibration.format_curve(calibration.curve(to_calibration())))
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
