# -*- coding: utf-8 -*-
"""案例检索 A/B 基线（Q1-6）：只统计检索可用性，不改任何规则。

做法：取金标 20 例的问事关键词，开/关案例检索各跑一遍，
统计「开检索能否返回同类案例」。关检索＝纯关键词兜底（无返回），基线恒 0。

重要：本脚本**不测断卦准确率增益**——没有可跑模型时，任何「有增益」的结论都是编的。
本脚本只回答「检索层是否可用」，增益结论留待有模型/人工判分后另测。

用法:
  python bench/case_ab.py
  python bench/case_ab.py --k 3
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "scripts", "libs"))

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

from judge import calibration  # noqa: E402

GOLD = os.path.join(ROOT, "cases", "_gold", "gold_cases.json")

# 金标 method → 检索用问事关键词（与用神表口径一致）
PROBES = [
    ("求财 财运 投资", "财"),
    ("婚姻 感情 对方心意", "婚"),
    ("事业 求职 升迁", "官"),
    ("考试 升学 面试", "考"),
    ("官司 诉讼 纠纷", "讼"),
    ("健康 疾病 病势", "病"),
    ("出行 搬家 迁移", "行"),
    ("失物 寻物 找东西", "失"),
    ("求财 生意 合伙", "财"),
    ("婚姻 合婚 姻缘", "婚"),
]


def main():
    k = 5
    if "--k" in sys.argv:
        k = int(sys.argv[sys.argv.index("--k") + 1])
    if not os.path.exists(GOLD):
        print(f"缺金标题集：{GOLD}")
        sys.exit(1)
    with open(GOLD, encoding="utf-8") as f:
        cases = json.load(f).get("cases") or []
    print(f"金标题集 {len(cases)} 例；检索 A/B 用 {len(PROBES)} 条问事（k={k}）")
    r = calibration.case_ab(PROBES, k=k)
    print(calibration.format_ab(r))
    print("\n明细：")
    for d in r["明细"]:
        print(f"  {d['问事']}: 返回 {d.get('返回')} 条，同类={d.get('同类')}")


if __name__ == "__main__":
    main()
