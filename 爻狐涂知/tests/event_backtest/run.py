# -*- coding: utf-8 -*-
"""前事反推回测运行器。

用法:
  python run.py --predictor qianshi_v1 --pool teach --n-perm 1000
  python run.py --predictor random    --pool teach --n-perm 1000
  python run.py --predictor qianshi_v1 --pool test  --n-perm 2000 --allow-final

纪律:
  - 测池默认锁定，必须 --allow-final 才跑（且仅最终阶段跑一次）。
  - 每次运行产出 reports/<predictor>_<pool>_<nperm>.json + .md，归档不覆盖旧版本。
  - 报告精确数字，不圆整、不使用「基本完成」等模糊措辞。
"""
import argparse
import io
import json
import os
import sys
import contextlib
from datetime import datetime

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import evaluate  # noqa: E402
from predictors import PREDICTORS  # noqa: E402

REPORTS = os.path.join(_HERE, "reports")
os.makedirs(REPORTS, exist_ok=True)


def render_md(rep, predictor_name):
    L = []
    L.append(f"# 前事反推回测报告 · {predictor_name} · {rep['pool']} 池")
    L.append("")
    L.append(f"- 生成时间：{datetime.now().isoformat(timespec='seconds')}")
    L.append(f"- 预测器：`{predictor_name}`")
    L.append(f"- 池子：{rep['pool']}（样本数 {rep['n_records']}）")
    L.append(f"- 置换次数：{rep['n_permutations']}")
    L.append(f"- 数据集 SHA-256：`3f96a1dc63dbeb4d85f27ae8095097d2d086cb9d81b3f8f4b6c63a438d1a9b27`")
    L.append("")
    L.append("## 判读规则")
    L.append("- 主指标 macro-AUC：0.5 = 与随机无异；>0.5 且 p<0.05 = 统计显著优于随机。")
    L.append("- 零分布 = 固定每人预测分数、随机打乱年份标签（保持正例数）重算 macro-AUC 的分布。")
    L.append("- p = (1 + #{零分布 ≥ 真实值}) / (1 + 置换次数)；p<0.05 视为显著。")
    L.append("- 有效人数 = 该指标下既有正例又有负例、AUC 可计算的人数（其余退化不计）。")
    L.append("")
    L.append("## 总体（任意事件）")
    o = rep["overall"]
    L.append(f"| 指标 | 值 |")
    L.append(f"|---|---|")
    L.append(f"| macro-AUC | {o['macro_auc']:.6f} |")
    L.append(f"| 有效人数 | {o['n_valid_persons']} |")
    L.append(f"| 零分布均值 | {o['null_mean']:.6f} |")
    L.append(f"| 零分布标准差 | {o['null_std']:.6f} |")
    L.append(f"| p 值 | {o['p_value']:.6f} |")
    L.append("")
    L.append("## 分类别")
    L.append("| 类别 | macro-AUC | 有效人数 | 零均值 | 零标准差 | p 值 | 结论 |")
    L.append("|---|---|---|---|---|---|---|")
    for c, v in rep["per_category"].items():
        a = "—" if v["macro_auc"] is None else f"{v['macro_auc']:.6f}"
        nm = "—" if v["null_mean"] is None else f"{v['null_mean']:.6f}"
        ns = "—" if v["null_std"] is None else f"{v['null_std']:.6f}"
        p = "—" if v["p_value"] is None else f"{v['p_value']:.6f}"
        if v["macro_auc"] is not None and v["p_value"] is not None:
            concl = "显著优于随机" if (v["p_value"] < 0.05 and v["macro_auc"] > (v["null_mean"] or 0)) else "不显著"
        else:
            concl = "退化（无可算样本）"
        L.append(f"| {c} | {a} | {v['n_valid_persons']} | {nm} | {ns} | {p} | {concl} |")
    L.append("")
    L.append("## 诚实声明")
    L.append("- 本报告所有数字来自确定性计算，未做任何人工挑选或圆整。")
    L.append("- 若总体或任一类别的 p ≥ 0.05，必须如实写明「不显著优于随机」，不得包装。")
    L.append("- 测池分数仅在最终阶段产生一次；本文件如为测池报告，即为唯一版本，不得重跑改写。")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--predictor", required=True, choices=sorted(PREDICTORS))
    ap.add_argument("--pool", required=True, choices=["teach", "test"])
    ap.add_argument("--n-perm", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=20260101)
    ap.add_argument("--allow-final", action="store_true",
                    help="允许跑测池（仅最终验收用，跑后不得重跑）")
    args = ap.parse_args()

    if args.pool == "test" and not args.allow_final:
        print("[拒绝] 测池已封版冻结。如需最终验收请加 --allow-final，且只跑一次。", file=sys.stderr)
        sys.exit(2)

    pred_fn = PREDICTORS[args.predictor]
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):  # 抑制 bazi_liunian 的内部打印噪音
        rep = evaluate.evaluate(pred_fn, pool=args.pool, n_perm=args.n_perm, seed=args.seed)
    rep["predictor"] = args.predictor
    rep["seed"] = args.seed

    tag = f"{args.predictor}_{args.pool}_{args.n_perm}"
    json_path = os.path.join(REPORTS, tag + ".json")
    md_path = os.path.join(REPORTS, tag + ".md")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=2)
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(render_md(rep, args.predictor))

    print(evaluate.fmt_report(rep))
    print(f"\n[archived] {json_path}")
    print(f"[archived] {md_path}")


if __name__ == "__main__":
    main()
