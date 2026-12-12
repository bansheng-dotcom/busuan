# -*- coding: utf-8 -*-
"""盘面清单产线验收：骨架能生成、八列齐、图存在且不超宽、对拍无漏行。

用法：
    python tests/pan_manifest_test.py

校验七项：
    1 行数        六爻/奇门骨架 ≥30 行（字段组不到位即失败）
    2 编号        F01…Fn 连续、无重号
    3 八列        每条总表行都能切成 8 列，盘面值非空
    4 通道/程度   只能是「待判」或合法档位（不许出现别的写法）
    5 盘图        存在字符画框线，且每行显示宽度 ≤64（v4 §4）
    6 附录        五件齐全（簇表/被否分支/复核三问/检索留痕/五率）
    7 对拍        骨架 ↔ 两份样例总表 0 漏行；且骨架本身**不能**通过五率验收

最后一条是刻意的：骨架把通道/程度留白，若它也能过验收，说明校验器漏了口子。
"""
import os
import subprocess
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(ROOT, "scripts", "libs")
sys.path.insert(0, LIB)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from util import pan_manifest  # noqa: E402

DEGREES = ("决定", "修正", "刻度", "取象", "无影响", "不适用")
CHANNELS = ("①", "②", "③", "④", "⑤", "⑥")
MOMENT = "2026-12-12 10:00"
ART_CHARS = "━│┌┐└┘├┤┬┴┼─→●○×"


def _w(s):
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in s)


def capture(argv):
    """跑一遍术法，取回 JSON 盘面；输出里没有 JSON 则返回 None。"""
    p = subprocess.run([sys.executable, "cast.py"] + argv,
                       cwd=os.path.join(ROOT, "scripts"),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return pan_manifest.extract_pan(p.stdout)


def table_rows(doc):
    """骨架里的总表行（以 | F01 | 开头）。"""
    out = []
    for line in doc.splitlines():
        s = line.strip()
        if s.startswith("|") and s.strip("|").strip().startswith("F"):
            out.append([c.strip() for c in s.strip("|").split("|")])
    return out


def art_lines(doc):
    """取 ```text 围栏内的行（盘图）。"""
    out, inside = [], False
    for line in doc.splitlines():
        if line.strip().startswith("```text"):
            inside = True
            continue
        if inside and line.strip().startswith("```"):
            break
        if inside:
            out.append(line)
    return out


def check_case(name, argv, min_rows):
    problems = []
    pan = capture(argv)
    if not pan:
        return ["%s：拿不到盘面 JSON" % name], 0
    doc = pan_manifest.build(name, pan, question="求财", moment=MOMENT)
    rows = table_rows(doc)
    if len(rows) < min_rows:
        problems.append("%s：骨架仅 %d 行（< %d）" % (name, len(rows), min_rows))
    ids = [r[0] for r in rows]
    if ids != ["F%02d" % i for i in range(1, len(ids) + 1)]:
        problems.append("%s：编号不连续或重号" % name)
    for r in rows:
        if len(r) != 8:
            problems.append("%s：%s 不是八列（%d 列）" % (name, r[0], len(r)))
            continue
        if not r[2].strip():
            problems.append("%s：%s 盘面值为空" % (name, r[0]))
        if r[4] not in CHANNELS + ("无", "待判"):
            problems.append("%s：%s 通道「%s」不合规" % (name, r[0], r[4]))
        if r[5] not in DEGREES + ("待判",):
            problems.append("%s：%s 程度「%s」不合规" % (name, r[0], r[5]))
    art = art_lines(doc)
    if not art:
        problems.append("%s：没有盘图" % name)
    else:
        over = [ln for ln in art if _w(ln) > 64]
        if over:
            problems.append("%s：盘图有 %d 行超出 64 列（首行宽 %d）" % (
                name, len(over), _w(over[0])))
        if not any(any(c in ln for c in ART_CHARS) for ln in art):
            problems.append("%s：盘图没有框线/爻画字符" % name)
    for key in ("附一", "附二", "附三", "附四", "附五"):
        if key not in doc:
            problems.append("%s：附录缺 %s" % (name, key))
    return problems, len(rows)


def check_samples():
    """骨架 ↔ 两份样例总表对拍，要求 0 漏行。"""
    from fcfv_test import compare_manifest

    here = os.path.dirname(os.path.dirname(ROOT))
    pairs = (
        ("六爻_FCFV样例.md", ["liuyao", "求财", "--json", "--time", MOMENT]),
        ("奇门_FCFV样例.md", ["qimen", "--json", "--time", MOMENT]),
    )
    problems = []
    for fname, argv in pairs:
        path = os.path.join(here, "workplace", fname)
        if not os.path.isfile(path):
            print("  · 跳过 %s（未找到 %s）" % (fname, path))
            continue
        pan = capture(argv)
        if not pan:
            problems.append("%s：拿不到盘面 JSON" % fname)
            continue
        shufa = "六爻" if fname.startswith("六爻") else "奇门"
        doc = pan_manifest.build(shufa, pan, question="求财", moment=MOMENT)
        miss, extra = compare_manifest(open(path, encoding="utf-8").read(), doc)
        if miss:
            problems.append("%s：漏行 %s" % (fname, "、".join(miss)))
        else:
            print("  · %s：对拍 0 漏行（样例另有 %d 行增补）" % (fname, len(extra)))
    return problems


def check_skeleton_fails():
    """骨架必须过不了五率验收——否则「待判」就能冒充已完成。"""
    tmp = os.path.join(os.environ.get("TEMP", "."), "_pan_manifest_check.md")
    pan = capture(["liuyao", "求财", "--json", "--time", MOMENT])
    if not pan:
        return ["拿不到六爻盘面 JSON"]
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(pan_manifest.build("六爻", pan, question="求财", moment=MOMENT))
    p = subprocess.run([sys.executable, os.path.join("tests", "fcfv_test.py"), tmp],
                       cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if p.returncode == 0:
        return ["骨架未经人工判就能通过五率验收（校验器漏了口子）"]
    print("  · 骨架如实被判不合格（符合预期）")
    return []


def main():
    cases = (
        ("六爻", ["liuyao", "求财", "--json", "--time", MOMENT], 30),
        ("奇门", ["qimen", "--json", "--time", MOMENT], 30),
        ("小六壬", ["xiaoliuren", "--json", "--time", MOMENT], 12),
        ("八字", ["bazi", "1990", "5", "15", "14", "0", "0", "1", "--json"], 25),
        ("紫微", ["zhiwei", "1990", "5", "15", "14", "1", "--json"], 40),
        ("梅花", ["meihua-time", "--json", "--time", MOMENT], 16),
        ("大六壬", ["liuren", "--json", "--time", MOMENT], 20),
        ("择日", ["zeri", "婚嫁", "--json", "--time", MOMENT], 20),
        ("七政四余", ["qizheng", "--json", "--time", MOMENT], 30),
        ("金口诀", ["jinkoujue", "--json", "--time", MOMENT], 22),
        ("投资占验", ["touzi", "600519", "--seed", "1", "--json"], 55),
        ("风水", ["fengshui", "--json"], 40),
        ("太乙", ["taiyi", "--json", "--time", MOMENT], 140),
    )
    problems, total = [], {}
    for name, argv, min_rows in cases:
        errs, n = check_case(name, argv, min_rows)
        problems += errs
        total[name] = n

    print("[盘面清单产线] 骨架行数：" + "　".join("%s %d 行" % (k, v) for k, v in total.items()))
    problems += check_samples()
    problems += check_skeleton_fails()

    if problems:
        print("\n结果：不合格（%d 项）" % len(problems))
        for p in problems:
            print("  ✗ " + p)
        return 1
    print("\n结果：通过（行数/编号/八列/档位/盘图/附录/对拍）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
