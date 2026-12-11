# -*- coding: utf-8 -*-
"""七术断语规则化回归（Q1-1）。

验收：
1. 七术各 ≥10 条规则（共 70 条），每条 1 正 1 反、正反结论不同；
2. 规则编号能被 gate/review 的规则白名单扫到（否则 evidence 回查会失败）；
3. 每条规则带出处（书名:行号 或 书名·篇名）；
4. docs/RULE_SPEC_七术.md 与代码同步（每条 R 编号都要在文档里出现）。

运行: python tests/duanyu_regression.py
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(ROOT, "scripts", "libs")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, LIB)

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

from judge import duanyu_extra as D  # noqa: E402
from gate import review  # noqa: E402

SPEC = os.path.join(ROOT, "docs", "RULE_SPEC_七术.md")
SEVEN = ("梅花", "小六壬", "金口诀", "太乙", "择日", "七政四余", "风水")
FAILS = []


def ck(name, cond, detail=""):
    print(("  ✓ " if cond else "  ✗ ") + name + (f"  {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def main():
    print("[规则集] 七术 × 10")
    r = D.run_all()
    print(f"  总 {r['总数']} 条，通过 {r['通过']} 条")
    for x in r["失败"]:
        print(f"    ✗ {x['id']} {x['术']} {x['name']}：正「{x['正例']}」反「{x['反例']}」期望未命中")
    ck("70 条规则全部通过", r["通过"] == r["总数"] == 70)

    by = D.by_shufa()
    ck("覆盖七术", set(by) == set(SEVEN), str(sorted(by)))
    short = {k: len(v) for k, v in by.items() if len(v) < 10}
    ck("每术 ≥10 条", not short, str(short))

    print("[正反例] 正反必须不同结论")
    same = [x["id"] for x in (D.run_rule(rr) for rr in D.RULES) if x["正例"] == x["反例"]]
    ck("正反例结论均不同", not same, "；".join(same[:5]))

    print("[编号] 可被证据白名单扫到")
    whitelist = review._rule_ids()
    missing = [i for i in D.rule_ids() if i not in whitelist]
    ck("全部 R 编号在 judge/ 源码可扫到", not missing, "；".join(missing[:5]))
    dup = [i for i in set(D.rule_ids()) if D.rule_ids().count(i) > 1]
    ck("编号无重复", not dup, "；".join(dup))

    print("[出处] 每条带典籍指针")
    badsrc = []
    for rr in D.RULES:
        src = str(rr["出处"])
        if not (re.search(r":\d+", src) or "·" in src):
            badsrc.append(f"{rr['id']}「{src}」")
    ck("出处格式合法", not badsrc, "；".join(badsrc[:5]))

    print("[文档] RULE_SPEC 与代码同步")
    ck("RULE_SPEC_七术.md 存在", os.path.exists(SPEC))
    if os.path.exists(SPEC):
        with open(SPEC, encoding="utf-8") as f:
            doc = f.read()
        lost = [i for i in D.rule_ids() if i not in doc]
        ck("文档含全部 R 编号", not lost, "；".join(lost[:5]))

    print()
    if FAILS:
        print(f"结果: 失败 {len(FAILS)} 项")
        for f in FAILS:
            print("  - " + f)
        sys.exit(1)
    print("结果: 全部通过")


if __name__ == "__main__":
    main()
