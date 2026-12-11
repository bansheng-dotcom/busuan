# -*- coding: utf-8 -*-
"""MingLi-Bench 无模型基线（可复现的对照锚）。

为什么需要基线
--------------
「命中 68%」这种数字没有基线就是废话。160 题四选一，随机线 25%，但选项位置、
答案分布都会影响固定策略的得分。本脚本给出三条**不依赖任何模型**的可复现基线：

  fixed-A   ：每题都选 A（测位置偏置）
  majority  ：每题都选出现最多的答案字母（测答案分布偏置）
  random    ：以 seed 固定抽样 N 次，给均值与 95% 区间（测运气下限）

输出 `bench/baseline.json`，作为以后跑真实模型时的对照锚。
**不代表本技能能力**——它测的是「闭着眼睛能拿多少分」。

用法：
  python bench/baseline.py
  python bench/baseline.py --trials 2000 --seed 42
"""
import json
import os
import random
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mingli_bench_data.json")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "baseline.json")

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass


def load():
    with open(DATA, encoding="utf-8") as f:
        return [q for q in json.load(f)["questions"] if q.get("has_answer")]


def compute(qs, trials=2000, seed=42):
    gold = [str(q["answer"]).upper() for q in qs]
    n = len(gold)
    letters = Counter(gold)

    fixed_a = sum(1 for g in gold if g == "A")
    maj_letter, maj_cnt = letters.most_common(1)[0]

    rng = random.Random(seed)
    hits = []
    for _ in range(trials):
        hits.append(sum(1 for g in gold if rng.choice("ABCD") == g))
    mean = sum(hits) / len(hits)
    hits.sort()
    lo = hits[int(len(hits) * 0.025)]
    hi = hits[int(len(hits) * 0.975) - 1]

    return {
        "样本": n,
        "答案分布": dict(sorted(letters.items())),
        "fixed-A": {"命中": fixed_a, "命中率": round(fixed_a / n, 4)},
        "majority": {"字母": maj_letter, "命中": maj_cnt, "命中率": round(maj_cnt / n, 4)},
        "random": {"trials": trials, "seed": seed,
                   "均值命中": round(mean, 2), "均值命中率": round(mean / n, 4),
                   "95%区间": [lo, hi],
                   "95%区间率": [round(lo / n, 4), round(hi / n, 4)]},
        "说明": "无模型基线，仅作对照锚，不代表本技能断卦能力",
    }


def format_report(r):
    lines = [f"【MingLi-Bench 无模型基线】样本 {r['样本']} 题（四选一）"]
    lines.append("  答案分布：" + "、".join(f"{k} {v}" for k, v in r["答案分布"].items()))
    lines.append(f"  fixed-A ：{r['fixed-A']['命中']} 命中（{r['fixed-A']['命中率']:.1%}）")
    lines.append(f"  majority：全选 {r['majority']['字母']} → {r['majority']['命中']} 命中"
                 f"（{r['majority']['命中率']:.1%}）")
    rm = r["random"]
    lines.append(f"  random  ：{rm['trials']} 次，均值 {rm['均值命中']} 命中"
                 f"（{rm['均值命中率']:.1%}），95% 区间 {rm['95%区间']} 命中"
                 f"（{rm['95%区间率'][0]:.1%}–{rm['95%区间率'][1]:.1%}）")
    lines.append(f"  注：{r['说明']}")
    return "\n".join(lines)


def main():
    trials = 2000
    seed = 42
    if "--trials" in sys.argv:
        trials = int(sys.argv[sys.argv.index("--trials") + 1])
    if "--seed" in sys.argv:
        seed = int(sys.argv[sys.argv.index("--seed") + 1])
    r = compute(load(), trials=trials, seed=seed)
    print(format_report(r))
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(r, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"\n已写入 {OUT}")


if __name__ == "__main__":
    main()
