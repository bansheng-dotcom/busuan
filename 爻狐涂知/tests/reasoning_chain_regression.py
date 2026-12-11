# -*- coding: utf-8 -*-
"""分段推理链回归：六壬/紫微/梅花各 ≥3 条复合规则 + 三段链路。

验收：
1. 三术各 ≥4 条复合规则（≥3 要求），每条正例命中、反例不命中；
2. 分段固定为三段（六壬 课体→三传→类神；紫微 格局→宫位→四化；梅花 本卦→互卦→变卦）；
3. 缺字段时该段降级并写明「降级」，结论不静默；
4. 用金标真实盘跑得通、结论可复现；
5. 复合规则编号能被 gate/review 的规则白名单扫到（证据可回查）；
6. 未收录术法如实返回「未建链」，不以单条规则冒充推理。

运行: python tests/reasoning_chain_regression.py
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "scripts", "libs"))
sys.path.insert(0, os.path.join(ROOT, "tests"))

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

import gold_regression as G  # noqa: E402
from judge import reasoning_chain as C  # noqa: E402
from gate import review  # noqa: E402

FAILS = []
SEG = {
    "大六壬": ("课体", "三传", "类神"), "紫微": ("格局", "宫位", "四化"),
    "梅花": ("本卦体用", "互卦", "变卦"), "六爻": ("用神", "世应", "动变"),
    "奇门": ("值符", "值使", "三吉门"), "小六壬": ("落宫", "快慢", "断语"),
    "金口诀": ("贵神", "生克", "地分"), "太乙": ("主算", "客算", "落宫"),
    "八字": ("旺衰", "格局", "调候"), "七政四余": ("命宫", "庙旺", "格局"),
    "风水": ("宅命", "游年", "流年"), "择日": ("建除", "黄道", "评分"),
}
METHOD2SHUFA = {"liuren": "大六壬", "zhiwei": "紫微", "meihua_time": "梅花",
                "meihua_num": "梅花", "liuyao": "六爻", "qimen": "奇门",
                "xiaoliuren": "小六壬", "jinkoujue": "金口诀", "taiyi": "太乙",
                "bazi": "八字", "qizheng": "七政四余", "fengshui": "风水",
                "zeri": "择日"}
TOTAL_RULES = 39


def ck(name, cond, detail=""):
    print(("  ✓ " if cond else "  ✗ ") + name + (f"  {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def main():
    print("[规则数] 12 术各 ≥3 条复合规则")
    by = C.by_shufa()
    for sf in SEG:
        n = len(by.get(sf, []))
        ck(f"{sf} 复合规则 {n} 条（≥3）", n >= 3)
    ck("覆盖 12 术", len(by) == 12, str(sorted(by)))
    ck(f"总规则数 {TOTAL_RULES}", len(C.all_rules()) == TOTAL_RULES)

    print("[正反例] 正例命中、反例不命中")
    bad = [r["id"] for r in C.all_rules() if not C.run_rule(r)["pass"]]
    ck(f"{TOTAL_RULES} 条复合规则全部正反例通过", not bad, "；".join(bad))

    print("[分段] 三段结构")
    for sf, names in SEG.items():
        pan = next(r["ok"] for r in C.all_rules() if r["术"] == sf)
        out = C.run(sf, pan)
        got = tuple(s["name"] for s in out["段"])
        ck(f"{sf} 段名为 {'→'.join(names)}", got == names, str(got))
        ck(f"{sf} 结论在合法集合", out["结论"] in ("吉", "中", "凶", "信号冲突"))

    print("[降级] 缺字段如实说明")
    for sf in SEG:
        out = C.run(sf, {})
        txt = "".join(s["detail"] for s in out["段"])
        ck(f"{sf} 空盘有降级说明", "降级" in txt, txt[:40])
        ck(f"{sf} 空盘不崩", len(out["段"]) == 3)

    print("[真实盘] 金标盘可跑通")
    with open(G.GOLD, encoding="utf-8") as f:
        cases = json.load(f)["cases"]
    seen, covered = 0, set()
    for case in cases:
        sf = METHOD2SHUFA.get(case["method"])
        if not sf:
            continue
        pan = G.build_pan(case)
        a = C.run(sf, pan)
        b = C.run(sf, pan)
        ck(f"{case['id']} {sf} 链路可跑且可复现", a["段"] == b["段"] and a["结论"] == b["结论"])
        seen += 1
        covered.add(sf)
    ck("至少覆盖 10 个真实盘", seen >= 10, str(seen))
    ck("真实盘覆盖 12 术", len(covered) == 12, str(sorted(covered)))

    print("[编号] 可被证据白名单扫到")
    wl = review._rule_ids()
    miss = [r["id"] for r in C.all_rules() if r["id"] not in wl]
    ck("复合规则编号全部可扫到", not miss, "；".join(miss))

    print("[边界] 未收录术法不冒充")
    r = C.run("相术", {})
    ck("未建链有说明", "未建分段推理链" in r.get("说明", ""))
    ck("未建链不返回段", r["段"] == [])

    print()
    if FAILS:
        print(f"结果: 失败 {len(FAILS)} 项")
        for f in FAILS:
            print("  - " + f)
        sys.exit(1)
    print("结果: 全部通过")


if __name__ == "__main__":
    main()
