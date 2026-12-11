# -*- coding: utf-8 -*-
"""用神表覆盖率 + 出处可回查回归（Q1-2）。

验收：
1. 11 个有盘术全部有用神表，且 10 个高频问事命中率 ≥80%；
2. 不适用组合必须写明缘由（不得静默缺项）；
3. 每条出自典籍的用神映射，书名能定位、行号在范围内、所指行非空（出处可回查）；
4. 未收录术法/问事返回 None，不臆造。

运行: python tests/yongshen_coverage_regression.py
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

from judge import rules  # noqa: E402

from util import corpus as _corpus_mod  # noqa: E402
CORPUS = _corpus_mod.resolve() or os.path.join(ROOT, "..", "国学czhengli")
FAILS = []


def ck(name, cond, detail=""):
    print(("  ✓ " if cond else "  ✗ ") + name + (f"  {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def corpus_index():
    idx = {}
    for root, _d, files in os.walk(CORPUS):
        for fn in files:
            if not fn.endswith(".txt"):
                continue
            stem = fn[:-4]
            m = re.match(r"^\[[^\]]+\]\s*(.+)$", stem)
            idx.setdefault(m.group(1) if m else stem, os.path.join(root, fn))
    return idx


def main():
    print("[用神表] 覆盖率 + 出处可回查")
    text, ok = rules.yongshen_summary()
    print(text)
    ck("11 术覆盖率均 ≥80% 且无静默缺项", ok)

    cov = rules.yongshen_coverage()
    ck("覆盖 11 个有盘术", len(cov) == 11, str(len(cov)))

    print("[出处] 每条典籍引用可回查")
    idx = corpus_index()
    ck("语料库就位", bool(idx), CORPUS)
    bad, cited = [], 0
    for sf, table in rules._YONGSHEN_TABLE.items():
        for wenshi, (_ys, src) in table.items():
            for book, start in re.findall(r"《([^》]+)》:(\d+)", src):
                cited += 1
                path = idx.get(book)
                if not path:
                    bad.append(f"{sf}/{wenshi}：《{book}》不在语料库")
                    continue
                with open(path, encoding="utf-8", errors="ignore") as f:
                    lines = f.read().splitlines()
                n = int(start)
                if n < 1 or n > len(lines):
                    bad.append(f"{sf}/{wenshi}：《{book}》:{n} 越界（共 {len(lines)} 行）")
                elif not lines[n - 1].strip():
                    bad.append(f"{sf}/{wenshi}：《{book}》:{n} 为空行")
    ck(f"典籍引用 {cited} 条全部可回查", not bad, "；".join(bad[:5]))
    ck("典籍引用数 ≥40", cited >= 40, str(cited))

    print("[边界] 未收录不臆造")
    ck("未知术法返回 None", rules.yongshen("相术", "求财") is None)
    ck("未知问事返回 None", rules.yongshen("六爻", "外星殖民") is None)
    ck("空问事返回 None", rules.yongshen("六爻", "") is None)
    ck("命中带 limitation", bool(rules.yongshen("六爻", "求财")["limitation"]))

    print()
    if FAILS:
        print(f"结果: 失败 {len(FAILS)} 项")
        for f in FAILS:
            print("  - " + f)
        sys.exit(1)
    print("结果: 全部通过")


if __name__ == "__main__":
    main()
