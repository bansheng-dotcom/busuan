# -*- coding: utf-8 -*-
"""Q1-3 应期 / Q1-4 多面取象 / Q1-7 多术互参 / Q0-3 盘诊值域 / Q0-6 对抗扩术 联合回归。

验收：
1. 应期：20 例金标中可计算率 ≥50%，算不出必须给「缘故」；
2. 取象：每信号 ≥2 面且每面带 source/counterexample；只给 1 面必须判失败；
3. 互参：5 例冲突盘 5/5 自动降级并标「信号冲突」；
4. 盘诊：11 术值域校验全通过；构造越界值必须被抓；
5. 对抗：六爻/奇门/大六壬/紫微各一条独立链跑通，分歧自动降级。

运行: python tests/judge_modules_regression.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(ROOT, "scripts", "libs")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, LIB)
sys.path.insert(0, os.path.join(ROOT, "tests"))

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

import gold_regression as G  # noqa: E402  复用金标起盘
from judge import yingqi, xiang, cross, adversarial  # noqa: E402
from gate import precheck  # noqa: E402

FAILS = []
METHOD2SHUFA = {
    "xiaoliuren": "小六壬", "meihua_time": "梅花", "meihua_num": "梅花",
    "liuyao": "六爻", "liuren": "大六壬", "jinkoujue": "金口诀", "qimen": "奇门",
    "taiyi": "太乙", "bazi": "八字", "zhiwei": "紫微", "qizheng": "七政四余",
    "fengshui": "风水", "zeri": "择日",
}


def ck(name, cond, detail=""):
    print(("  ✓ " if cond else "  ✗ ") + name + (f"  {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def build_all():
    import json
    with open(G.GOLD, encoding="utf-8") as f:
        cases = json.load(f)["cases"]
    out = []
    for c in cases:
        try:
            pan = G.build_pan(c)
        except Exception as e:  # noqa: BLE001
            print(f"  ! {c['id']} 起盘失败：{e}")
            continue
        out.append((c["id"], METHOD2SHUFA[c["method"]], pan))
    return out


def main():
    pans = build_all()
    ck("金标起盘成功 ≥20 例", len(pans) >= 20, str(len(pans)))

    # 风水金标只断言命卦，坐向传的是地支（未起宅型/游年）；盘诊用完整坐向另起一盘
    from pan import fengshui
    pans = [(c, s, fengshui.pan_json(fengshui.fengshui_pan(1990, "坐北朝南", "男"))
             if s == "风水" else p) for c, s, p in pans]

    print("[Q1-3] 应期可计算率")
    ok, reasons = 0, []
    for cid, sf, pan in pans:
        r = yingqi.compute(sf, pan)
        if r["可断"]:
            ok += 1
        else:
            if not r.get("缘故"):
                reasons.append(f"{cid} {sf} 判不可断但无缘故")
    rate = ok / len(pans) if pans else 0
    ck(f"应期可计算率 {ok}/{len(pans)} = {round(rate * 100)}% ≥50%", rate >= 0.5)
    ck("不可断项均已写缘故", not reasons, "；".join(reasons[:3]))
    r = yingqi.compute("六爻", next(p for _c, s, p in pans if s == "六爻"))
    ck("六爻应期带典籍依据", any(e["type"] == "classic" for e in r["依据"]))
    ck("未收录术法不臆造", yingqi.compute("相术", {})["可断"] is False)

    print("[Q1-4] 多面取象结构化")
    allok, oneface = True, True
    for sig in ("乾", "离", "坎", "木", "火", "青龙", "玄武"):
        f = xiang.faces(sig)
        if not f["ok"] or len(f["faces"]) < 2:
            allok = False
            print(f"    {sig} 面数不足")
        chk = xiang.check(f["faces"])
        if not chk["ok"]:
            allok = False
            print(f"    {sig} 校验失败：{chk['issues']}")
    ck("7 个信号均 ≥2 面且校验通过", allok)
    single = [{"face": "象", "content": "天", "source": "x", "confidence": "中", "counterexample": "y"}]
    ck("只给 1 面判失败", not xiang.check(single)["ok"])
    noce = [dict(single[0]), dict(single[0], face="性", counterexample="")]
    ck("缺反例判失败", not xiang.check(noce)["ok"])
    ck("未收录信号不臆造", not xiang.faces("外星")["ok"])

    print("[Q1-7] 多术互参降级")
    conflicts = [
        [{"术": "六爻", "吉凶": "吉"}, {"术": "梅花", "吉凶": "凶"}],
        [{"术": "奇门", "吉凶": "吉"}, {"术": "大六壬", "吉凶": "凶"}],
        [{"术": "六爻", "吉凶": "吉"}, {"术": "小六壬", "吉凶": "凶"}],
        [{"术": "奇门", "吉凶": "吉"}, {"术": "太乙", "吉凶": "凶"}],
        [{"术": "六爻", "吉凶": "凶"}, {"术": "梅花", "吉凶": "吉"}, {"术": "小六壬", "吉凶": "凶"}],
    ]
    down = 0
    for vs in conflicts:
        r = cross.merge(vs)
        if r["downgrade"] and r["verdict"] == "信号冲突":
            down += 1
    ck(f"冲突盘 {down}/5 自动降级", down == 5)
    agree = cross.merge([{"术": "六爻", "吉凶": "吉"}, {"术": "梅花", "吉凶": "吉"}])
    ck("同向不降级", (not agree["downgrade"]) and agree["verdict"] == "吉")
    ck("空输入不下断", cross.merge([])["verdict"] == "无信号")
    ck("降级只降一级", cross.downgrade("高") == "中" and cross.downgrade("低") == "低")

    print("[Q0-3] 盘诊值域校验")
    by_sf = {}
    for _cid, sf, pan in pans:
        by_sf.setdefault(sf, pan)
    bad = []
    for sf, pan in by_sf.items():
        r = precheck.validate(sf, pan)
        if not r["通过"]:
            bad.append(f"{sf}: {'；'.join(r['issues'][:2])}")
    ck(f"11 术值域校验通过（{len(by_sf)} 术）", not bad and len(by_sf) >= 11, "；".join(bad[:4]))

    # 构造越界值必须被抓
    mh = dict(by_sf["梅花"], 动爻=9)
    ck("梅花动爻越界被抓", not precheck.validate("梅花", mh)["通过"])
    xlr = dict(by_sf["小六壬"], 落宫="大吉")
    ck("小六壬落宫非法被抓", not precheck.validate("小六壬", xlr)["通过"])
    zr = dict(by_sf["择日"], 综合评分=180)
    ck("择日评分越界被抓", not precheck.validate("择日", zr)["通过"])
    lr = dict(by_sf["大六壬"], 日馬="甲")
    ck("六壬日马非法被抓", not precheck.validate("大六壬", lr)["通过"])

    print("[Q0-6] 对抗评审扩术")
    for sf in ("六爻", "奇门", "大六壬", "紫微"):
        r = adversarial.review(sf, by_sf[sf])
        ck(f"{sf} 独立链可跑通", r.get("术") == sf and "verdict" in r)
        ck(f"{sf} 分歧带替代解释", (not r["矛盾"]) or (r.get("替代解释") and r.get("反证条件")))
    ck("未收录术法不假装复核", adversarial.review("风水", {})["降级"] is False)

    print("[Phase 1-4B] 原局取象 / 事件规则 / 共振裁决 / 取象层 / 三术通道")
    import io as _io
    import contextlib as _cl
    try:
        from judge import yuanqu, event_rules, adjudicator, refiner, channel  # noqa: E402
        with _cl.redirect_stdout(_io.StringIO()):
            event_rules._selftest()
            adjudicator._selftest()
            refiner._selftest()
            channel._selftest()
        ck("新模块导入与自检全过", True)
    except Exception as e:  # noqa: BLE001
        ck("新模块导入与自检全过", False, str(e))

    print()
    if FAILS:
        print(f"结果: 失败 {len(FAILS)} 项")
        for f in FAILS:
            print("  - " + f)
        sys.exit(1)
    print("结果: 全部通过")


if __name__ == "__main__":
    main()
