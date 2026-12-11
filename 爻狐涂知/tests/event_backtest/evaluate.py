# -*- coding: utf-8 -*-
"""前事反推回测评估核心。

度量设计（参考阿斌「打乱标签零分布」方法）：
- 把每条盘面在扫描区间内的每一年视为一个实例；
- 真实标签 = 该年是否发生过基准集标注事件（任意类别 / 或指定类别）；
- 预测分数 = 预测器给出的该年异动分（或类别分）；
- 主指标 = 逐人 AUC 的宏平均（macro-AUC），每人等权，避免大样本人物支配；
- 零分布 = 固定每人的预测分数，随机打乱其年份标签（保持正例数），重算 macro-AUC，
  重复 B 次得到 H0 分布；p = (1 + #{null >= real}) / (1 + B)。
- 判读：real_AUC > null_mean 且 p < 0.05 → 统计显著优于随机；否则如实报告「不显著」。

本模块只做度量，不含任何术数逻辑；预测器以函数注入，便于对比 v1/v2/... 版本。
"""
import json
import os
import random
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")
DATASET = os.path.join(DATA_DIR, "dataset.v1.json")
SPLIT = os.path.join(DATA_DIR, "split.v1.json")

CATEGORIES = ["感情", "财富", "六亲", "事业", "健康"]


def load_dataset():
    with open(DATASET, encoding="utf-8") as f:
        return json.load(f)


def load_split():
    with open(SPLIT, encoding="utf-8") as f:
        return json.load(f)


def scan_years(record, end_year=None):
    """与 qianshi 一致：从 birth+6 扫描到当前年（含）。"""
    import datetime
    by = record["birth"]["year"]
    end = end_year or datetime.datetime.now().year
    return list(range(by + 6, end + 1))


def ground_truth(record, years):
    """返回 (event_years set, cat_event_years dict[cat]->set)。"""
    event_years = set()
    cat_event_years = {c: set() for c in CATEGORIES}
    for e in record["events"]:
        if e["year"] in years:
            event_years.add(e["year"])
            cat_event_years[e["category"]].add(e["year"])
    return event_years, cat_event_years


def auc(labels, scores):
    """ROC-AUC（Mann-Whitney 秩和，平局取平均秩）。全正/全负返回 None。"""
    n = len(labels)
    n_pos = sum(labels)
    n_neg = n - n_pos
    if n_pos == 0 or n_neg == 0:
        return None
    order = sorted(range(n), key=lambda i: scores[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j < n and scores[order[j]] == scores[order[i]]:
            j += 1
        avg = (i + j - 1) / 2.0 + 1.0  # 1-indexed average rank
        for k in range(i, j):
            ranks[order[k]] = avg
        i = j
    sum_pos = sum(ranks[i] for i in range(n) if labels[i] == 1)
    return (sum_pos - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)


def _person_labels_scores(years, event_years, scores_map):
    labels = [1 if y in event_years else 0 for y in years]
    scores = [scores_map.get(y, 0.0) for y in years]
    return labels, scores


def macro_auc(people):
    """people: list of (labels, scores) per person; 返回 (macro_auc, n_valid)。"""
    vals = []
    for labels, scores in people:
        a = auc(labels, scores)
        if a is not None:
            vals.append(a)
    if not vals:
        return None, 0
    return sum(vals) / len(vals), len(vals)


def permutation_null(people, n_perm, seed):
    """对每人打乱标签（保持正例数），重算 macro-AUC，返回零分布列表。"""
    rng = random.Random(seed)
    nulls = []
    for _ in range(n_perm):
        per_person = []
        for labels, scores in people:
            lab = list(labels)
            rng.shuffle(lab)
            per_person.append((lab, scores))
        m, _ = macro_auc(per_person)
        if m is not None:
            nulls.append(m)
    return nulls


def p_value(real, nulls):
    if real is None:
        return None
    ge = sum(1 for x in nulls if x >= real)
    return (1 + ge) / (1 + len(nulls))


def mean_std(xs):
    if not xs:
        return None, None
    m = sum(xs) / len(xs)
    var = sum((x - m) ** 2 for x in xs) / len(xs)
    return m, var ** 0.5


def evaluate(predictor, pool="teach", n_perm=1000, seed=20260101, end_year=None,
             verbose=False):
    """对指定池子跑评估。predictor(record)->{'scores':{year:float},'cat_scores':{cat:{year:float}}}。"""
    ds = load_dataset()
    sp = load_split()
    ids = set(sp[f"{pool}_ids"])
    records = [r for r in ds["records"] if r["person_id"] in ids]

    # overall
    overall_people = []
    cat_people = {c: [] for c in CATEGORIES}
    per_person_log = []
    for r in records:
        years = scan_years(r, end_year)
        event_years, cat_ey = ground_truth(r, years)
        pred = predictor(r)
        scores_map = pred["scores"]
        labels, scores = _person_labels_scores(years, event_years, scores_map)
        overall_people.append((labels, scores))
        for c in CATEGORIES:
            cl, cs = _person_labels_scores(years, cat_ey[c], pred["cat_scores"].get(c, {}))
            cat_people[c].append((cl, cs))
        if verbose:
            n_evt = len(event_years)
            per_person_log.append((r["person_id"], len(years), n_evt))

    real_overall, n_valid = macro_auc(overall_people)
    null_overall = permutation_null(overall_people, n_perm, seed)
    null_mean, null_std = mean_std(null_overall)
    report = {
        "pool": pool,
        "n_records": len(records),
        "n_permutations": n_perm,
        "overall": {
            "macro_auc": real_overall,
            "n_valid_persons": n_valid,
            "null_mean": null_mean,
            "null_std": null_std,
            "p_value": p_value(real_overall, null_overall),
            "n_null": len(null_overall),
        },
        "per_category": {},
    }
    for c in CATEGORIES:
        real_c, nv_c = macro_auc(cat_people[c])
        null_c = permutation_null(cat_people[c], n_perm, seed)
        nm_c, ns_c = mean_std(null_c)
        report["per_category"][c] = {
            "macro_auc": real_c,
            "n_valid_persons": nv_c,
            "null_mean": nm_c,
            "null_std": ns_c,
            "p_value": p_value(real_c, null_c),
            "n_null": len(null_c),
        }
    if verbose:
        report["_per_person"] = per_person_log
    return report


def fmt_report(rep):
    lines = []
    o = rep["overall"]
    lines.append(f"池子={rep['pool']}  样本={rep['n_records']}  置换次数={rep['n_permutations']}")
    lines.append(f"  [总体] macro-AUC={o['macro_auc']:.6f}  有效人数={o['n_valid_persons']}  "
                 f"零分布均值={o['null_mean']:.6f}  零分布标准差={o['null_std']:.6f}  "
                 f"p={o['p_value']:.6f}")
    for c, v in rep["per_category"].items():
        a = "—" if v["macro_auc"] is None else f"{v['macro_auc']:.6f}"
        nm = "—" if v["null_mean"] is None else f"{v['null_mean']:.6f}"
        p = "—" if v["p_value"] is None else f"{v['p_value']:.6f}"
        lines.append(f"  [{c}] macro-AUC={a}  有效人数={v['n_valid_persons']}  "
                     f"零均值={nm}  p={p}")
    return "\n".join(lines)


if __name__ == "__main__":
    # 自检：完美预测器 vs 随机预测器，验证度量引擎本身无误。
    ds = load_dataset()
    r0 = ds["records"][0]
    years = scan_years(r0)
    ey, _ = ground_truth(r0, years)

    def perfect(r):
        ys = scan_years(r)
        e, ce = ground_truth(r, ys)
        return {"scores": {y: (100.0 if y in e else 0.0) for y in ys},
                "cat_scores": {c: {y: (100.0 if y in ce[c] else 0.0) for y in ys} for c in CATEGORIES}}

    def rnd(r):
        ys = scan_years(r)
        import random as _r
        _r.seed(hash(r["person_id"]) & 0xffffffff)
        return {"scores": {y: _r.random() * 100 for y in ys},
                "cat_scores": {c: {y: _r.random() * 100 for y in ys} for c in CATEGORIES}}

    print("=== 自检：完美预测器（应 AUC≈1, p≈0）===")
    print(fmt_report(evaluate(perfect, pool="teach", n_perm=200, verbose=False)))
    print("\n=== 自检：随机预测器（应 AUC≈0.5, p≈0.5）===")
    print(fmt_report(evaluate(rnd, pool="teach", n_perm=200, verbose=False)))
