# -*- coding: utf-8 -*-
"""诊断线回归：错因库 / 校准曲线 / 证据链固化 / 案例检索 A/B。

对应清单：
- Q0-4 错因库：结构校验、fixed 必须挂真实回归、Top3 统计；
- Q0-7 校准：样本不足不下结论、单调性检查、只告警不改规则；
- Q1-5 证据链：三类证据回查率 100%，伪造/越界必须报；
- Q1-6 案例检索：只统计可用性，不宣称准确率增益。

运行: python tests/diagnostics_regression.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "scripts", "libs"))
sys.path.insert(0, os.path.join(ROOT, "cases"))

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

import errorlib  # noqa: E402
from judge import calibration  # noqa: E402
from gate import review  # noqa: E402

from util import corpus as _corpus_mod  # noqa: E402
CORPUS = _corpus_mod.resolve() or os.path.join(ROOT, "..", "国学czhengli")
FAILS = []


def ck(name, cond, detail=""):
    print(("  ✓ " if cond else "  ✗ ") + name + (f"  {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def main():
    print("[Q0-4] 错因库")
    rows = errorlib.load()
    ck("错因库已入库 ≥1 条", len(rows) >= 1, str(len(rows)))
    bad = []
    for r in rows:
        bad += [f"{r.get('id')}: {x}" for x in errorlib.validate(r)]
    ck("全部记录结构合格", not bad, "；".join(bad[:3]))
    ck("fixed 项回归文件均存在", not errorlib.check_regressions(rows))
    s = errorlib.stats(rows)
    ck("统计含 Top3", len(s["Top3"]) >= 1)
    ck("五类错因口径", set(errorlib.CATEGORIES) == {"盘错", "取象错", "规则错", "表述错", "信息不足"})
    try:
        errorlib.add({"category": "瞎猜", "method": "x", "case": "x",
                      "summary": "x", "evidence": "x", "fix": "x", "status": "open",
                      "regression": ""}, path=os.path.join(ROOT, "cases", "_tmp_errors.jsonl"))
        ck("非法 category 被拒", False)
    except ValueError:
        ck("非法 category 被拒", True)
    finally:
        p = os.path.join(ROOT, "cases", "_tmp_errors.jsonl")
        if os.path.exists(p):
            os.remove(p)

    print("[Q0-7] 校准曲线")
    few = calibration.curve([{"confidence": "高", "hit": True}] * 3)
    ck("样本不足不下结论", few["单调"] is None and "样本不足" in few["结论"])
    ok_data = [{"confidence": "高", "hit": True}] * 12 + [{"confidence": "中", "hit": True}] * 8 + \
              [{"confidence": "中", "hit": False}] * 4 + [{"confidence": "低", "hit": False}] * 12
    ok_r = calibration.curve(ok_data)
    ck("足样本给出单调结论", ok_r["单调"] is True)
    bad_data = [{"confidence": "高", "hit": False}] * 12 + [{"confidence": "中", "hit": True}] * 12 + \
               [{"confidence": "低", "hit": False}] * 12
    bad_r = calibration.curve(bad_data)
    ck("不单调只告警", bad_r["单调"] is False and any("不单调" in w for w in bad_r["告警"]))
    ck("非法 confidence 被记录", any("非法" in w for w in calibration.curve(
        [{"confidence": "必中", "hit": True}])["告警"]))

    print("[Q1-5] 证据链固化")
    payload = {
        "schema": "duan-v1", "method": "小六壬",
        "facts": [{"name": "落宫", "value": "大安"}],
        "claims": [{
            "text": "落大安，主安稳",
            "evidence": [
                {"type": "classic", "ref": "小六壬:6"},
                {"type": "rule", "ref": "R-XLR-01"},
                {"type": "pan", "ref": "落宫"},
            ],
            "confidence": "中",
        }],
        "baihua": {"shuyu": "大安属木", "wenshi": "事稳"},
        "timing": {"text": "近期"}, "actions": {"qu": "静守", "bi": "勿躁", "step": "先缓一天"},
        "disclaimer": "仅供娱乐参考，不构成决策依据。",
    }
    ev = review.verify_evidence(payload, pan_json={"落宫": "大安"}, corpus_dir=CORPUS)
    ck("三类证据回查率 100%", ev["回查率"] == 1.0 and ev["总数"] == 3, str(ev))
    ck("三类各计一次", all(ev["分类"][k]["命中"] == 1 for k in ("classic", "rule", "pan")))
    bad_payload = {"claims": [{"evidence": [{"type": "classic", "ref": "小六壬:99999"}]}]}
    ev2 = review.verify_evidence(bad_payload, pan_json={"落宫": "大安"}, corpus_dir=CORPUS)
    ck("伪造行号被报", ev2["回查率"] == 0.0 and ev2["issues"])
    ev3 = review.verify_evidence(
        {"claims": [{"evidence": [{"type": "rule", "ref": "R-NONE-99"}]}]}, corpus_dir=CORPUS)
    ck("不存在规则被报", ev3["回查率"] == 0.0)
    ev4 = review.verify_evidence(
        {"claims": [{"evidence": [{"type": "pan", "ref": "不存在的字段"}]}]},
        pan_json={"落宫": "大安"}, corpus_dir=CORPUS)
    ck("不存在盘面字段被报", ev4["回查率"] == 0.0)

    print("[Q1-6] 案例检索 A/B")
    r = calibration.case_ab([("求财 财运", "财"), ("婚姻 感情", "婚")])
    ck("A/B 给出开检索命中率", r["开检索"]["命中率"] is not None)
    ck("关检索基线为 0", r["关检索"]["命中"] == 0)
    ck("明确不宣称准确率增益", "非断卦准确率增益" in r["说明"])
    ck("样本 0 不崩", calibration.case_ab([])["样本"] == 0)

    print()
    if FAILS:
        print(f"结果: 失败 {len(FAILS)} 项")
        for f in FAILS:
            print("  - " + f)
        sys.exit(1)
    print("结果: 全部通过")


if __name__ == "__main__":
    main()
