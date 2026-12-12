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

    print("[6/8] 短线五分档：一档一卦")
    m = _silent(touzi.cast_multi, "600519", "a", None, t)
    ws = [p["input"]["时间窗"] for p in m["窗口"]]
    ok("默认五分档", ws == ["3d", "1w", "2w", "1m", "3m"], str(ws))
    ok("五窗指纹互异", len({p["fingerprint"] for p in m["窗口"]}) == 5)
    ok("五窗卦不全同", len({p["六爻"]["本卦"] for p in m["窗口"]}) >= 3)
    ok("中文窗名可解析",
       touzi.normalize_windows("3天,1周,一个月") == ["3d", "1w", "1m"])
    try:
        touzi.normalize_windows("2年")
        ok("非法窗口被拒", False)
    except ValueError:
        ok("非法窗口被拒", True)

    print("[7/8] 时家四术：只按占时立盘")
    sj1 = _silent(touzi.cast_shijia, t)
    sj2 = _silent(touzi.cast_shijia, t)
    ok("五术齐全", all(k in sj1 for k in ("小六壬", "大六壬", "奇门", "金口诀", "择日")))
    ok("择日逐日五日", len(sj1["择日"]) == 5
       and all(x.get("建除") and x.get("黄道") for x in sj1["择日"]))
    ok("同占时同盘（不按窗重起）",
       sj1["大六壬"]["三傳"] == sj2["大六壬"]["三傳"]
       and sj1["小六壬"]["落宫"] == sj2["小六壬"]["落宫"]
       and sj1["奇门"]["時家奇門"]["排局"] == sj2["奇门"]["時家奇門"]["排局"])

    print("[8/8] 多窗判定与报告")
    mr = tj.judge_multi(m)
    ok("逐窗五行", len(mr["窗口"]) == 5)
    ok("每窗都有方向与置信",
       all(r["方向"] and r["置信"] in ("高", "中", "低") for r in mr["窗口"]))
    ok("降级窗置信必为低",
       all(r["置信"] == "低" for r in mr["窗口"] if r["降级"]))
    cov = {r["时间窗"]: {v["术"] for v in r["术法"]} for r in mr["窗口"]}
    ok("3日档含小六壬与金口诀", {"小六壬", "金口诀"} <= cov["3d"], str(cov["3d"]))
    ok("3日档含择日", "择日" in cov["3d"], str(cov["3d"]))
    ok("1月档含大六壬与奇门", {"大六壬", "奇门"} <= cov["1m"], str(cov["1m"]))
    ok("3月档有大六壬末段", "大六壬" in cov["3m"], str(cov["3m"]))
    ok("每窗都含六爻与梅花", all({"六爻", "梅花"} <= c for c in cov.values()))
    hold = mr["适配持有期"]
    ok("适配持有期三件套", all(k in hold for k in ("适配", "不宜", "最优窗")))
    ok("该不该买只留口径", "不能回答" in mr["该不该买"] and "能回答" in mr["该不该买"])
    text_m = _silent(tj.summary_multi, m, mr)
    for w in ("建议买入", "建议卖出", "目标价", "满仓", "梭哈"):
        ok(f"多窗输出不含「{w}」", w not in text_m)
    ok("多窗输出含免责", "不构成投资建议" in text_m)
    mf = tj.pan_fact_multi(m)
    ok("schema=touzi-multi-panfact-v1", mf["schema"] == "touzi-multi-panfact-v1")
    ok("多窗盘面含 5 档", len(mf["窗口"]) == 5)

    from util import report as rp
    from util import touzi_report
    payload = touzi_report.build_payload(m, mr)
    doc = rp.build(payload)
    md_r, html_r = rp.to_md(doc), rp.to_html(doc)
    ok("报告含时间窗矩阵", "时间窗矩阵" in md_r and 'class="matrix"' in html_r)
    ok("报告含逐窗解读", "逐窗解读" in md_r and 'class="win"' in html_r)
    ok("报告含术法分工", "时家四术" in md_r or "时家五术" in md_r)
    ok("报告含投资占卜白话章", "投资占卜（白话版）" in md_r and 'class="intro-lead"' in html_r)
    ok("白话章含七术分工", all(k in md_r for k in ("六爻", "梅花", "小六壬", "金口诀", "大六壬", "奇门", "择日")))
    ok("报告含该不该买", "该不该买" in md_r and "适配持有期" in md_r)
    ok("报告六段齐全", not rp.check_sections(md_r, html_r), str(rp.check_sections(md_r, html_r)))
    ok("报告无 script", "<script" not in html_r.lower())
    ok("报告 0 泄漏", not rp.leakage(doc), str(rp.leakage(doc)[:2]))

    print("[5/5] 专用装配器：结构化盘面直接出矩阵报告")
    import tempfile
    tmp2 = tempfile.mkdtemp(prefix="touzi_report_")
    md_r2, _, hits2 = touzi_report.emit(m, mr, "", os.path.join(tmp2, "rpt"))
    ok("专用装配器可落盘", os.path.exists(md_r2) and os.path.getsize(md_r2) > 2000)
    ok("报告是矩阵版式", "时间窗矩阵" in open(md_r2, encoding="utf-8").read())
    ok("报告 0 泄漏", not hits2, str(hits2[:2]))

    passed = sum(1 for c in CHECKS if c)
    print(f"\n结果: {passed} 通过 / {len(CHECKS) - passed} 失败")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
