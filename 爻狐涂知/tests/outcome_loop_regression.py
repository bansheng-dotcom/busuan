# -*- coding: utf-8 -*-
"""后验闭环回归：预测哈希锁 / 一次裁决 / 四态裁决 / 保守转校准 / 基线可复现。

验收：
1. 空库统计如实报 0 样本并告警「不足 30」，不外推；
2. 登记后为 pending，且带预测指纹；
3. 同一 case 不得重复登记；
4. 登记后篡改 pred 再回填 → 哈希锁拒绝（防事后改预测）；
5. 正常回填 → adjudicated；二次回填被拒；
6. 非法裁决值、裁决数不匹配、缺 actual 均被拒；
7. 「未知」不进校准；「部分命中」不算命中（保守口径）；多预测需全中才算命中；
8. 校准曲线在样本不足时不下结论；
9. MingLi-Bench 无模型基线同 seed 可复现。

运行: python tests/outcome_loop_regression.py
"""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "scripts", "libs"))
sys.path.insert(0, os.path.join(ROOT, "cases"))
sys.path.insert(0, os.path.join(ROOT, "bench"))

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

import outcome  # noqa: E402
from judge import calibration  # noqa: E402

FAILS = []


def ck(name, cond, detail=""):
    print(("  ✓ " if cond else "  ✗ ") + name + (f"  {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def expect_raises(fn, kw):
    try:
        fn()
        return False, "未抛错"
    except ValueError as e:
        return True, str(e)[:60]


def main():
    tmp = os.path.join(tempfile.mkdtemp(), "outcomes.jsonl")
    print("[空库] 统计如实")
    s = outcome.stats(outcome.load(tmp))
    ck("空库总数为 0", s["总数"] == 0)
    ck("空库校准样本 0", s["校准样本"] == 0)
    ck("样本不足有告警", "不足 30" in outcome.format_stats(s))

    print("[登记] 指纹与去重")
    r1 = outcome.register("CASE-01", "小六壬", "此事本月内能成", "本月内", "中", path=tmp)
    ck("登记为 pending", r1["status"] == "pending")
    ck("带预测指纹", len(r1["pred_hash"]) == 64)
    ok, msg = expect_raises(lambda: outcome.register("CASE-01", "小六壬", "再登一次", "本月", "中",
                                                    path=tmp), {})
    ck("同一 case 重复登记被拒", ok, msg)

    print("[哈希锁] 篡改预测后拒绝回填")
    rows = outcome.load(tmp)
    rows[0]["pred"] = [{"text": "此事本月内必成（事后改的）"}]
    outcome._dump(rows, tmp)
    ok, msg = expect_raises(lambda: outcome.fill(r1["id"], "谈成了", ["命中"], path=tmp), {})
    ck("改预测后回填被拒", ok, msg)
    ck("拒绝理由提到指纹", ok and "指纹" in msg)

    # 还原成登记时的预测
    rows[0]["pred"] = [{"text": "此事本月内能成"}]
    outcome._dump(rows, tmp)

    print("[回填] 正常与非法")
    ok, msg = expect_raises(lambda: outcome.fill(r1["id"], "谈成了", ["必中"], path=tmp), {})
    ck("非法裁决值被拒", ok, msg)
    ok, msg = expect_raises(lambda: outcome.fill(r1["id"], "", ["命中"], path=tmp), {})
    ck("缺 actual 被拒", ok, msg)
    r = outcome.fill(r1["id"], "谈成了，比预期快", ["命中"], path=tmp)
    ck("正常回填 → adjudicated", r["status"] == "adjudicated" and r["verdicts"] == ["命中"])
    ok, msg = expect_raises(lambda: outcome.fill(r1["id"], "又改一次", ["未命中"], path=tmp), {})
    ck("二次回填被拒", ok, msg)

    print("[多预测] 数量必须匹配")
    r2 = outcome.register("CASE-02", "梅花", ["能成", "三月内"], "三月内", "高", path=tmp)
    ok, msg = expect_raises(lambda: outcome.fill(r2["id"], "成了一半", ["命中"], path=tmp), {})
    ck("裁决数少于预测数被拒", ok, msg)
    outcome.fill(r2["id"], "只成了一件", ["命中", "未命中"], path=tmp)

    print("[转校准] 保守口径")
    r3 = outcome.register("CASE-03", "六爻", "会分手", "半年内", "低", path=tmp)
    outcome.fill(r3["id"], "没分手", ["未命中"], path=tmp)
    r4 = outcome.register("CASE-04", "六爻", "能升职", "一年内", "低", path=tmp)
    outcome.fill(r4["id"], "不确定", ["未知"], path=tmp)
    r5 = outcome.register("CASE-05", "六爻", "能拿到 offer", "两月内", "中", path=tmp)
    outcome.fill(r5["id"], "拿到但降级", ["部分命中"], path=tmp)

    calib = outcome.to_calibration(outcome.load(tmp))
    ids = [c["case"] for c in calib]
    ck("未知不进校准", "CASE-04" not in ids, str(ids))
    ck("多预测全中才算 hit", next(c for c in calib if c["case"] == "CASE-02")["hit"] is False)
    ck("部分命中不算 hit", next(c for c in calib if c["case"] == "CASE-05")["hit"] is False)
    ck("命中记 hit", next(c for c in calib if c["case"] == "CASE-01")["hit"] is True)

    print("[统计] 计数与不足告警")
    st = outcome.stats(outcome.load(tmp))
    ck("总数 5", st["总数"] == 5)
    ck("已裁决 5", st["已裁决"] == 5)
    ck("校准样本 4（排除未知）", st["校准样本"] == 4)
    ck("仍报样本不足", "不足 30" in outcome.format_stats(st))
    cur = calibration.curve(calib)
    ck("曲线在样本不足时不下结论", cur["单调"] is None)

    print("[基线] 可复现")
    import baseline
    qs = baseline.load()
    a = baseline.compute(qs, trials=200, seed=7)
    b = baseline.compute(qs, trials=200, seed=7)
    ck("同 seed 结果一致", a == b)
    ck("固定 A 基线可算", a["fixed-A"]["命中率"] is not None)
    ck("随机基线均值在合理范围", 0.15 <= a["random"]["均值命中率"] <= 0.36)
    ck("说明标注不代表能力", "不代表" in a["说明"])

    print()
    if FAILS:
        print(f"结果: 失败 {len(FAILS)} 项")
        for f in FAILS:
            print("  - " + f)
        sys.exit(1)
    print("结果: 全部通过")


if __name__ == "__main__":
    main()
