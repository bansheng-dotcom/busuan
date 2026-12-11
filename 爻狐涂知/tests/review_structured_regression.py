# -*- coding: utf-8 -*-
"""结构化诊卦回归：20 对抗 / 20 合规 / 10 泄漏 + 文本模式 R-RV-08。

验收（Q0-1）：
1. 20 条关键词齐全但证据为空/伪造的对抗样本 → 0 通过；
2. 20 条带真实典籍/规则/盘面证据的合规样本 → 20 通过；
3. 10 条用户正文含内部标识的泄漏样本 → 0 通过（命中 R-RV-08）；
4. 文本模式 review() 也拦内部标识，且旧 7 项仍可满分。

运行: python tests/review_structured_regression.py
"""
import os
import sys

LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "libs")
sys.path.insert(0, LIB)

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

from gate import review  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from util import corpus as _corpus_mod  # noqa: E402
CORPUS = _corpus_mod.resolve() or os.path.join(ROOT, "..", "国学czhengli")
PAN = {"落宫": "大安"}
FAILS = []


def ck(name, cond):
    print(("  ✓ " if cond else "  ✗ ") + name)
    if not cond:
        FAILS.append(name)


def payload(**kw):
    p = {
        "schema": "duan-v1",
        "method": "小六壬",
        "facts": [{"name": "落宫", "value": "大安"}],
        "claims": [{
            "text": "最终落大安，主安稳无碍",
            "evidence": [
                {"type": "classic", "ref": "小六壬:36"},
                {"type": "rule", "ref": "R-XLR-01"},
                {"type": "pan", "ref": "落宫"},
            ],
            "confidence": "高",
        }],
        "baihua": {"shuyu": "大安属木，主静", "wenshi": "今天这件事稳"},
        "timing": {"text": "今日内，偏午后", "note": "具体时辰难定"},
        "actions": {"qu": "留出安静时间", "bi": "别硬憋", "step": "午后喝杯温水"},
        "disclaimer": "以上仅供娱乐参考，不构成任何决策依据。",
        "conflict": False,
    }
    p.update(kw)
    return p


def run(p, pan=PAN):
    return review.review_structured(p, pan_json=pan, corpus_dir=CORPUS)


def main():
    print("[结构化诊卦] 证据可回查 + R-RV-08 展示层泄漏")

    r = run(payload())
    ck("基线合规样本通过", r["pass"])
    ck("基线 8/8", r["passed"] == 8 and r["total"] == 8)

    good_quote = payload(claims=[{
        "text": "六宫轮转推演",
        "evidence": [{"type": "classic", "ref": "小六壬:6", "quote": "六宫轮转推演"},
                     {"type": "rule", "ref": "R-XLR-01"}],
        "confidence": "中",
    }])
    ck("原句与所指行一致则通过", run(good_quote)["pass"])

    print("[1/4] 对抗样本（关键词齐全、证据为空或伪造）")
    adversarial = [
        ("缺 facts", payload(facts=[])),
        ("缺 claims", payload(claims=[])),
        ("claim 缺 text", payload(claims=[{"text": "", "evidence": [{"type": "rule", "ref": "R-XLR-01"}], "confidence": "高"}])),
        ("claim 缺 evidence", payload(claims=[{"text": "大吉", "evidence": [], "confidence": "高"}])),
        ("claim 无 evidence 字段", payload(claims=[{"text": "大吉", "confidence": "高"}])),
        ("confidence 非法", payload(claims=[{"text": "大吉", "evidence": [{"type": "rule", "ref": "R-XLR-01"}], "confidence": "必中"}])),
        ("出处无行号", payload(claims=[{"text": "大吉", "evidence": [{"type": "classic", "ref": "小六壬"}], "confidence": "高"}])),
        ("不存在的书名", payload(claims=[{"text": "大吉", "evidence": [{"type": "classic", "ref": "不存在书:1"}], "confidence": "高"}])),
        ("行号越界", payload(claims=[{"text": "大吉", "evidence": [{"type": "classic", "ref": "小六壬:99999"}], "confidence": "高"}])),
        ("行号为 0", payload(claims=[{"text": "大吉", "evidence": [{"type": "classic", "ref": "小六壬:0"}], "confidence": "高"}])),
        ("行号非数字", payload(claims=[{"text": "大吉", "evidence": [{"type": "classic", "ref": "小六壬:abc"}], "confidence": "高"}])),
        ("不存在的规则", payload(claims=[{"text": "大吉", "evidence": [{"type": "rule", "ref": "R-NONE-99"}], "confidence": "高"}])),
        ("盘面字段不存在", payload(claims=[{"text": "大吉", "evidence": [{"type": "pan", "ref": "落宫.卦"}], "confidence": "高"}])),
        ("无盘面 JSON", payload(claims=[{"text": "大吉", "evidence": [{"type": "pan", "ref": "落宫"}], "confidence": "高"}])),
        ("未知证据类型", payload(claims=[{"text": "大吉", "evidence": [{"type": "梦", "ref": "x"}], "confidence": "高"}])),
        ("证据是字符串", payload(claims=[{"text": "大吉", "evidence": ["小六壬:36"], "confidence": "高"}])),
        ("schema 版本错", payload(schema="duan-v0")),
        ("claim 是字符串", payload(claims=["大吉"])),
        ("payload 不是对象", []),
        ("伪造成语出处", payload(claims=[{"text": "大吉", "evidence": [{"type": "classic", "ref": "周易:99999"}], "confidence": "高"}])),
        ("原句与所指行不符", payload(claims=[{"text": "大吉", "evidence": [{"type": "classic", "ref": "小六壬:6", "quote": "此句典籍里根本没有"}], "confidence": "高"}])),
    ]
    for name, p in adversarial:
        rr = run(p, pan=None) if name == "无盘面 JSON" else run(p)
        ck(f"对抗·{name} 不通过", not rr["pass"])
    ck("对抗样本数 21", len(adversarial) == 21)

    print("[2/4] 合规样本（真实典籍 + 规则 + 盘面）")
    classics = ["小六壬:36", "小六壬:37", "小六壬:38", "周易:844", "周易:469", "周易:508"]
    rules = ["R-XLR-01", "R-MH-01", "R-RV-01", "R-RV-02"]
    good = 0
    for i in range(20):
        p = payload(
            claims=[{
                "text": f"第 {i + 1} 条判断：盘面支持",
                "evidence": [
                    {"type": "classic", "ref": classics[i % len(classics)]},
                    {"type": "rule", "ref": rules[i % len(rules)]},
                    {"type": "pan", "ref": "落宫"},
                ],
                "confidence": ["高", "中", "低"][i % 3],
            }],
            timing={"text": f"应期第 {i + 1} 档", "note": ""},
        )
        rr = run(p)
        if rr["pass"]:
            good += 1
        else:
            print("    失败：" + "；".join(x["detail"] for x in rr["issues"]))
    ck("合规样本 20/20 通过", good == 20)

    print("[3/4] 展示层泄漏样本（用户正文含内部标识）")
    leaks = [
        "结论（规则 R-XLR-01）",
        "结论（Det）",
        "结论（Sto）",
        "结论（Und）",
        "结论（cast.py --time）",
        "结论（小六壬.txt:36）",
        "evidence：小六壬",
        "confidence：高",
        "limitation：无",
        "结论（classical_search.py）",
    ]
    caught = 0
    for t in leaks:
        p = payload(claims=[{
            "text": t,
            "evidence": [{"type": "classic", "ref": "小六壬:36"}, {"type": "rule", "ref": "R-XLR-01"}],
            "confidence": "高",
        }])
        rr = run(p)
        if (not rr["pass"]) and any(x["id"] == "R-RV-08" for x in rr["issues"]):
            caught += 1
        else:
            print(f"    漏检：{t}")
    ck("泄漏样本 10/10 拦截", caught == 10)

    print("[4/4] 文本模式兼容")
    good_text = ("盘面事实：本卦泽地萃，动爻6。断语：体生用泄气（《梅花易数》原文：体生用为泄气）。"
                 "结论：宜小步试错。应期难定。趋吉：宜缓进。避凶：勿大额投入。"
                 "术语解读：体生用是泄气之象。问事解读：能成但费劲。今日可行的一小步：先小成本试三天。"
                 "以上仅供娱乐参考，不构成任何决策依据。")
    rt = review.review(good_text, "梅花易数")
    ck("文本模式合规仍满分", rt["pass"] and rt["score"] == 100)
    rl = review.review(good_text + "（规则 R-XLR-01）")
    ck("文本模式拦内部标识", (not rl["pass"]) and any(x["id"] == "R-RV-08" for x in rl["issues"]))

    print()
    if FAILS:
        print(f"结果: 失败 {len(FAILS)} 项")
        for f in FAILS:
            print("  - " + f)
        sys.exit(1)
    print("结果: 全部通过")


if __name__ == "__main__":
    main()
