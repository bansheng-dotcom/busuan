# -*- coding: utf-8 -*-
"""数据侧交叉验证回归：data_cross 三态 + summary 冲突降级标注。"""
import datetime as dt
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "scripts", "libs"))

from pan import touzi  # noqa: E402
from judge import touzi as tj  # noqa: E402

CHECKS = []


def ok(name, cond, detail=""):
    CHECKS.append(bool(cond))
    print(("  ✓ " if cond else "  ✗ ") + name + (f"  {detail}" if detail and not cond else ""))


def main():
    print("[1/3] data_cross 三态")
    ok("同向→一致+boost", tj.data_cross("偏涨", "偏涨")["verdict"] == "一致"
       and tj.data_cross("偏涨", "偏涨")["boost"] is True)
    ok("反向→冲突+degrade", tj.data_cross("偏涨", "偏跌")["verdict"] == "冲突"
       and tj.data_cross("偏涨", "偏跌")["degrade"] is True)
    ok("数据震荡→中性", tj.data_cross("偏涨", "震荡")["verdict"] == "中性")
    ok("数据未知→中性", tj.data_cross("偏跌", None)["verdict"] == "中性")
    ok("术数本身冲突→中性", tj.data_cross("冲突", "偏涨")["verdict"] == "中性"
       and tj.data_cross("冲突", "偏涨")["degrade"] is False)

    print("[2/3] _shu_direction 三态")
    fu_yi = {"verdict": "一致"}
    ok("一致→取六爻方向", tj._shu_direction(fu_yi, {"direction": "偏涨"}, {"direction": "偏涨"}) == "偏涨")
    fu_hu = {"verdict": "互补"}
    ok("互补→取有方向者", tj._shu_direction(fu_hu, {"direction": "震荡"}, {"direction": "偏跌"}) == "偏跌")
    fu_chong = {"verdict": "冲突"}
    ok("冲突→返回冲突", tj._shu_direction(fu_chong, {"direction": "偏涨"}, {"direction": "偏跌"}) == "冲突")

    print("[3/3] summary 冲突降级标注（端到端）")
    pan = touzi.cast("600519", "a", "1w", dt=dt.datetime(2026, 12, 11, 10, 0), with_data=False)
    res0 = tj.judge(pan)
    shu = tj._shu_direction(res0["交叉验证"], res0["六爻"], res0["梅花"])
    # 强制数据侧与术数侧相反（若术数为震荡/冲突则取单边，验证中性路径不报错）
    if shu in ("偏涨", "偏跌"):
        opposite = "偏跌" if shu == "偏涨" else "偏涨"
        expect_conflict = True
    else:
        opposite = "偏涨"  # 术数震荡/冲突 → 预期中性
        expect_conflict = False
    pan["行情事实"] = {
        "可用": True, "来源": "cache", "数据时间": "2026-12-11", "当前价": 100.0,
        "近5日涨跌": "-1.00%", "近20日涨跌": "-2.00%", "均线状态": "空头",
        "数据侧方向": opposite, "数据侧置信度": "高", "数据侧依据": [], "降级": False,
    }
    res = tj.judge(pan)
    s = tj.summary(pan, res)
    ok("数据侧注入 res", "数据侧" in res)
    ok("数据交叉验证存在", "数据交叉验证" in res)
    if expect_conflict:
        ok("冲突→degrade=True", res["数据交叉验证"]["degrade"] is True,
           f"shu={shu} opposite={opposite}")
        ok("summary 含冲突降级标注", "⚠ 数据与卦象冲突" in s)
        ok("summary 含数据交叉验证行", "数据交叉验证：冲突" in s)
    else:
        ok("震荡/冲突→中性不降级", res["数据交叉验证"]["degrade"] is False)
        ok("summary 含行情事实段", "行情事实（真实K线" in s)
    # 无数据侧时 summary 标注纯术数
    pan2 = touzi.cast("600519", "a", "1w", dt=dt.datetime(2026, 12, 11, 10, 0), with_data=False)
    s2 = tj.summary(pan2, tj.judge(pan2))
    ok("无数据→标注纯术数", "纯术数推演" in s2)
    ok("无数据→不出现数据交叉验证行", "数据交叉验证" not in s2)

    n = len(CHECKS)
    passed = sum(CHECKS)
    print(f"\n数据交叉验证回归：{passed}/{n} 通过")
    if passed != n:
        sys.exit(1)


if __name__ == "__main__":
    main()
