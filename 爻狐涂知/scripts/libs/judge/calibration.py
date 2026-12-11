# -*- coding: utf-8 -*-
"""校准曲线 + 案例检索 A/B 统计（只统计，不改任何规则）。

两部分：
1. 校准（Q0-7）：按 置信度（高/中/低）统计实际命中率，检查单调性。
   - 样本不足时明确输出「样本不足」，不得给出假曲线；
   - 不单调 → 只报警，不自动改规则权重（改规则必须人工 + 回归）。
2. 案例检索 A/B（Q1-6）：同一批问事，开/关案例检索各跑一次，统计
   「检索是否返回同类案例」的可用性基线。
   - 明确标注这是「检索可用性」代理指标，不是「断卦准确率增益」；
   - 无模型可跑时不得声称有增益。

用法：
  from judge import calibration
  calibration.curve(records)
  calibration.case_ab(queries, method="六爻")
"""

MIN_SAMPLES = 10          # 单档最小样本
MIN_TOTAL = 30            # 总体最小样本


def curve(records):
    """置信度校准曲线。

    records: [{"confidence": "高/中/低", "hit": True/False}]
    返回 {样本数, 各档{置信: {n, hit, rate}}, 单调, 结论, 告警[]}
    """
    buckets = {"高": {"n": 0, "hit": 0}, "中": {"n": 0, "hit": 0}, "低": {"n": 0, "hit": 0}}
    bad = []
    for i, r in enumerate(records or []):
        c = r.get("confidence")
        if c not in buckets:
            bad.append(f"records[{i}] confidence「{c}」非法")
            continue
        buckets[c]["n"] += 1
        if r.get("hit"):
            buckets[c]["hit"] += 1

    total = sum(b["n"] for b in buckets.values())
    out = {}
    for c, b in buckets.items():
        out[c] = {"n": b["n"], "hit": b["hit"],
                  "rate": round(b["hit"] / b["n"], 3) if b["n"] else None}

    warn = list(bad)
    enough = total >= MIN_TOTAL and all(out[c]["n"] >= MIN_SAMPLES for c in ("高", "中", "低"))
    if not enough:
        warn.append(f"样本不足（总 {total}，单档需 ≥{MIN_SAMPLES}，总需 ≥{MIN_TOTAL}），本轮不给单调性结论")
        return {"样本数": total, "各档": out, "单调": None,
                "结论": "样本不足，不下结论", "告警": warn}

    rates = [out[c]["rate"] for c in ("高", "中", "低")]
    mono = rates[0] >= rates[1] >= rates[2]
    if not mono:
        warn.append(f"校准不单调（高{rates[0]} 中{rates[1]} 低{rates[2]}），该口径置信度定义需下调，须人工复核")
    return {"样本数": total, "各档": out, "单调": mono,
            "结论": "单调，置信度口径可用" if mono else "不单调，须下调该口径置信度定义",
            "告警": warn}


def case_ab(queries, method=None, k=5, search=None):
    """案例检索 A/B：统计「开检索」是否返回同类案例、「关检索」基线。

    queries: [(问事文本, 期望关键词)]，期望关键词用于判「是否同类」。
    返回 {样本, 开检索{命中, 命中率, 平均top1}, 关检索{命中:0}, 结论}
    说明：关检索即纯关键词兜底（无返回），故基线命中恒为 0；
         这是「检索可用性」代理指标，不等于断卦准确率增益。
    """
    if search is None:
        from util import case_search as _cs
        search = lambda q, m=method, kk=k: _cs.search(q, k=kk, method=m)  # noqa: E731

    n, hit, top1 = 0, 0, []
    detail = []
    for q, kw in queries or []:
        n += 1
        try:
            rows = search(q) or []
        except Exception as e:  # noqa: BLE001
            detail.append({"问事": q, "错误": str(e)})
            continue
        ok = any(kw in f"{r.get('title', '')}{r.get('question', '')}" for r in rows)
        if ok:
            hit += 1
        if rows:
            top1.append(float(rows[0].get("score") or 0))
        detail.append({"问事": q, "返回": len(rows), "同类": ok})

    return {"样本": n,
            "开检索": {"命中": hit,
                     "命中率": round(hit / n, 3) if n else None,
                     "平均top1": round(sum(top1) / len(top1), 4) if top1 else None},
            "关检索": {"命中": 0, "说明": "纯关键词兜底无返回，基线恒 0"},
            "结论": ("开检索能返回同类案例，可作为辅助证据"
                     if n and hit / n >= 0.5 else "开检索命中率偏低，暂不宜作主要证据"),
            "说明": "本指标为检索可用性代理，非断卦准确率增益；增益须另用命中/未命中样本对测",
            "明细": detail}


def format_curve(r):
    lines = [f"【校准曲线】样本 {r['样本数']} → {r['结论']}"]
    for c in ("高", "中", "低"):
        b = r["各档"][c]
        lines.append(f"  {c}：{b['hit']}/{b['n']}（{b['rate'] if b['rate'] is not None else '—'}）")
    for w in r["告警"]:
        lines.append(f"  ⚠ {w}")
    return "\n".join(lines)


def format_ab(r):
    lines = [f"【案例检索 A/B】样本 {r['样本']} → {r['结论']}"]
    lines.append(f"  开检索：命中 {r['开检索']['命中']}（{r['开检索']['命中率']}），平均 top1 {r['开检索']['平均top1']}")
    lines.append(f"  关检索：{r['关检索']['说明']}")
    lines.append(f"  注：{r['说明']}")
    return "\n".join(lines)
