# -*- coding: utf-8 -*-
"""投资占验回归：确定性起卦 / 铜钱重放 / 方向分级 / 风险信号 / 越界拦截。

投资占验的核心不是「断得多细」，而是三段可验证的纪律：
  1. 同输入必须同卦（可复现、防反复占改口）；
  2. 异标的/异时间窗必须异卦（一标的一卦，不许一卦套多票）；
  3. 输出不许越过「不给买卖点、目标价、仓位」的边界。
"""
import contextlib
import datetime as dt
import io
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "scripts", "libs"))

from pan import touzi                      # noqa: E402
from judge import touzi as tj              # noqa: E402

CHECKS = []


def _silent(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


def ok(name, cond, detail=""):
    CHECKS.append(bool(cond))
    print(("  ✓ " if cond else "  ✗ ") + name + (f"  {detail}" if detail and not cond else ""))


def main():
    t = dt.datetime(2026, 12, 11, 10, 0)
    print("[1/5] 起卦确定性")
    p1 = _silent(touzi.cast, "600519", "a", "1w", t)
    p2 = _silent(touzi.cast, "600519", "a", "1w", t)
    ok("同输入同指纹", p1["fingerprint"] == p2["fingerprint"])
    ok("同输入同六爻卦", p1["六爻"]["本卦"] == p2["六爻"]["本卦"])
    ok("同输入同梅花卦", p1["梅花"]["本卦"] == p2["梅花"]["本卦"])

    print("[2/5] 一标的一卦、一窗一卦")
    p3 = _silent(touzi.cast, "600519", "a", "1m", t)
    p4 = _silent(touzi.cast, "000001", "a", "1w", t)
    p5 = _silent(touzi.cast, "600519", "gold", "1w", t)
    ok("异时间窗异指纹", p1["fingerprint"] != p3["fingerprint"])
    ok("异标的异指纹", p1["fingerprint"] != p4["fingerprint"])
    ok("异市场异指纹", p1["fingerprint"] != p5["fingerprint"])

    print("[3/5] 铜钱模式可重放")
    c1 = _silent(touzi.cast, "600519", "a", "1w", t, mode="coin", seed=42)
    c2 = _silent(touzi.cast, "600519", "a", "1w", t, mode="coin", seed=42)
    ok("同 seed 同六爻卦", c1["六爻"]["本卦"] == c2["六爻"]["本卦"])
    ok("起卦方式标记为铜钱", "铜钱" in c1["起卦方式"])
    ok("seed 随盘面保存", c1["seed"] == 42)

    print("[4/5] 断法规则")
    ok("评分70→偏涨", tj.grade(70)["direction"] == "偏涨")
    ok("评分50→震荡", tj.grade(50)["direction"] == "震荡")
    ok("评分30→偏跌", tj.grade(30)["direction"] == "偏跌")
    ok("七级评级全覆盖", all(tj.grade(s)["grade"] for s in (0, 30, 45, 55, 65, 80, 95)))
    ok("用生体→偏涨", tj.meihua_trend("金", "土")["direction"] == "偏涨")
    ok("用克体→偏跌", tj.meihua_trend("金", "火")["direction"] == "偏跌")
    ok("体生用→偏跌", tj.meihua_trend("金", "水")["direction"] == "偏跌")
    res = _silent(tj.judge, c1)
    names = [s["signal"] for s in res["风险信号"]]
    ok("风险信号不重复", len(names) == len(set(names)))
    ok("交叉验证有结论", res["交叉验证"]["verdict"] in ("一致", "互补", "冲突"))
    ok("冲突必降级", res["交叉验证"]["verdict"] != "冲突" or res["交叉验证"]["degrade"])

    print("[5/5] 边界与契约")
    text = _silent(tj.summary, p1, _silent(tj.judge, p1))
    for w in ("建议买入", "建议卖出", "目标价", "重仓", "满仓", "梭哈"):
        ok(f"输出不含「{w}」", w not in text)
    ok("输出含免责", "不构成投资建议" in text)
    fact = tj.pan_fact(p1)
    ok("schema=touzi-panfact-v1", fact["schema"] == "touzi-panfact-v1")
    ok("内嵌六爻盘面", fact["六爻"]["schema"] == "liuyao-panfact-v1")
    ok("内嵌梅花盘面", fact["梅花"]["schema"] == "meihua-panfact-v1")
    ok("limitation 声明不给价格/仓位", "买卖点" in fact["limitation"] and "仓位" in fact["limitation"])

    passed = sum(1 for c in CHECKS if c)
    print(f"\n结果: {passed} 通过 / {len(CHECKS) - passed} 失败")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
