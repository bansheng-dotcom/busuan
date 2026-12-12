# -*- coding: utf-8 -*-
"""FCFV 五率验收（RULE_SPEC_盘面覆盖 v4 / 第 10 节）。

用法：
    python tests/fcfv_test.py <文案.md> [--pan <pan.json>] [--manifest <骨架.md>] [--strict]

校验六项（前五项为五率，第六项为图）：
    1 覆盖率        盘面清单字段名在文案（图/表/正文）中出现的比例
    2 影响评估率    总表每行都有「通道 + 六档程度」，且无禁止写法
    3 引用率        （决定+修正）级字段中被 `依 F##` 引用的比例
    3b 判读覆盖率   决定级字段被「读过」的比例（采信 `依 F##` 或明写「未采信」都算读过）
    3c 结论×字段矩阵 附六须有「结论｜采信｜读过未采信」表：≥1 条未采信，且不得单字段下判
    4 检索留痕率    检索表行数 ÷ （决定+修正）字段数，封顶 100%
    5 链路完整率    所有 `依 F##` 引用能回指总表编号的比例
    6 图存在        有字符画/盘图，或无图术已明写「无盘图」

`--manifest`：拿产线生成的骨架当「应到清单」，逐字段对拍总表，报「漏行」。
    漏行 = 骨架里有、文案总表里没有的字段 → 直接不合格（这类漏项最不该发生）。
    反方向（文案多出的行）只作提示：写作者可增行，不可省行。

一票否决：禁止写法、决定级引用缺失、被否分支不足、图缺失、可证伪缺失。
注意：本脚本**不校验字数**——v4 第零节明确「字数不设限」。
"""
import io
import json
import os
import re
import sys

DEGREES = ("决定", "修正", "刻度", "取象", "无影响", "不适用")
CHANNELS = ("①", "②", "③", "④", "⑤", "⑥")
BANNED = ("—", "无", "与本次无关", "无关")
# 盘面 JSON 里的容器/元数据键，不算「字段」
META_KEYS = {"schema", "limitation", "aspect", "status", "note", "确定性",
             "装卦", "分析", "六爻", "说明", "分数", "等级", "问事"}
# 字段别名（可扩展）：盘面键 -> 文案中可能的写法
ALIAS = {
    "伏爻": ["伏位", "伏于", "伏二爻", "伏三爻", "伏四爻", "伏五爻", "伏初爻", "伏上爻"],
    "六亲": ["父母", "兄弟", "子孙", "妻财", "官鬼"],
    "破": ["月破"],
    "空": ["旬空", "空亡"],
    "动": ["动爻"],
    "化": ["动变", "化出", "变爻"],
    "本卦": ["本卦"],
    "变卦": ["变卦"],
}
NOPAN_TECH = ("测字", "其他")  # 天然无盘图的术（在文案里明写即可）
# 盘面 JSON 用繁体键，文案用简体：比对前统一转简体
TRAD2SIMP = str.maketrans({
    "兌": "兑", "離": "离", "時": "时", "馬": "马", "盤": "盘", "節": "节",
    "氣": "气", "陰": "阴", "陽": "阳", "門": "门", "傷": "伤", "開": "开",
    "驚": "惊", "長": "长", "運": "运", "鶴": "鹤", "攝": "摄", "軒": "轩",
    "轅": "辕", "搖": "摇", "龍": "龙", "國": "国", "關": "关", "賊": "贼",
    "風": "风", "雲": "云", "師": "师", "輔": "辅", "沖": "冲", "宮": "宫",
    "斷": "断", "剋": "克", "應": "应", "實": "实", "義": "义", "驛": "驿",
    "蓋": "盖", "餘": "余", "衝": "冲", "歲": "岁", "曆": "历",
    "農": "农", "傳": "传", "課": "课", "將": "将", "盤": "盘",
    "臨": "临", "養": "养", "絕": "绝", "祿": "禄", "貴": "贵",
    "啟": "启", "閉": "闭", "滿": "满", "執": "执", "閏": "闰", "陣": "阵",
})


def norm(s):
    return s.translate(TRAD2SIMP)


def read(path):
    return io.open(path, encoding="utf-8").read()


def parse_table(text):
    """解析以 | F01 | 开头的总表行，返回 [{id, field, value, cluster, channel, degree, seg, note}]。"""
    rows = []
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip().strip("*").strip() for c in s.strip("|").split("|")]
        if len(cells) < 6:
            continue
        m = re.fullmatch(r"F(\d{1,3})", cells[0])
        if not m:
            continue
        rows.append({
            "id": cells[0], "field": cells[1], "value": cells[2],
            "cluster": cells[3], "channel": cells[4], "degree": cells[5],
            "seg": cells[6] if len(cells) > 6 else "",
            "note": cells[7] if len(cells) > 7 else "",
        })
    return rows


def pan_fields(pan_path):
    """从盘面 JSON 抽字段名（叶子键，去掉容器与元数据）。"""
    data = json.loads(read(pan_path))
    names = set()

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(v, (dict, list)):
                    walk(v)
                else:
                    names.add(str(k))
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(data)
    return {n for n in names if n not in META_KEYS and not n.startswith("_")}


def _parse_matrix(text):
    """解析「结论×字段」矩阵：| 结论 | 采信（依 F##） | 读过未采信 | 字段数 |"""
    out, inside = [], False
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("|") and "结论" in s and "采信" in s and "未采信" in s:
            inside = True
            continue
        if not inside:
            continue
        if not s.startswith("|"):
            break
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) < 3 or not cells[0] or set(cells[0]) <= set("-: "):
            continue
        out.append({"name": cells[0],
                    "adopted": re.findall(r"F\d{1,3}", cells[1]),
                    "skim": re.findall(r"F\d{1,3}", cells[2])})
    return out or None


def ratio(a, b):
    return 0.0 if b == 0 else 100.0 * a / b


def _field_key(name):
    """字段名归一：去修饰符与括号、去爻位前缀，用于骨架 ↔ 总表对拍。"""
    s = norm(name)
    for ch in "·・/／()（）【】[]＊* ":
        s = s.replace(ch, "")
    return re.sub(r"^(初|二|三|四|五|上)爻", "", s)


def _subseq(a, b):
    it = iter(b)
    return all(c in it for c in a)


def _same_field(a, b):
    """两个字段名是否指同一字段：包含或顺序包含都算（允许写法增减修饰词）。"""
    return a in b or b in a or _subseq(a, b) or _subseq(b, a)


def compare_manifest(text, man_text):
    """骨架字段 ↔ 文案总表字段对拍，返回（漏行, 多行）。"""
    have = {_field_key(r["field"]) for r in parse_table(text)}
    want = {_field_key(r["field"]) for r in parse_table(man_text)}
    miss = sorted(w for w in want if not any(_same_field(w, h) for h in have))
    extra = sorted(h for h in have if not any(_same_field(h, w) for w in want))
    return miss, extra


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    src = sys.argv[1]
    pan = None
    man = None
    strict = "--strict" in sys.argv
    if "--pan" in sys.argv:
        pan = sys.argv[sys.argv.index("--pan") + 1]
    if "--manifest" in sys.argv:
        man = sys.argv[sys.argv.index("--manifest") + 1]
    text = read(src)
    rows = parse_table(text)
    checks = []      # (名称, 值, 是否通过, 说明)
    fatal = []

    # --- 结构前提 ---
    if not rows:
        print("✗ 未找到盘面影响总表（应以 | F01 | 开头的八列表）")
        return 1

    ids = [r["id"] for r in rows]
    dup = {i for i in ids if ids.count(i) > 1}
    seq_ok = ids == ["F%02d" % i for i in range(1, len(ids) + 1)]
    checks.append(("总表编号", "%d 行%s%s" % (len(ids), "" if seq_ok else "（不连续）",
                                              "，重复:" + ",".join(sorted(dup)) if dup else ""),
                   seq_ok and not dup, "编号须从 F01 连续"))
    if not seq_ok or dup:
        fatal.append("总表编号不连续或重复")

    # --- 1 覆盖率 ---
    if pan:
        pf = pan_fields(pan)
        nt = norm(text)
        hit, miss = [], []
        for n in sorted(pf):
            names = [n] + ALIAS.get(n, [])
            if any(norm(x) and norm(x) in nt for x in names):
                hit.append(n)
            else:
                miss.append(n)
        cov = ratio(len(hit), len(pf))
        ok = cov >= (100.0 if strict else 90.0)
        checks.append(("覆盖率", "%.1f%%（%d/%d）" % (cov, len(hit), len(pf)), ok,
                       "未出现: " + "、".join(miss[:12]) if miss else "全部出现"))
        if not ok:
            fatal.append("覆盖率未达标（<%.0f%%）" % (100.0 if strict else 90.0))
    else:
        checks.append(("覆盖率", "跳过（未提供 --pan）", True, "建议用 --pan 传入盘面 JSON"))

    # --- 1b 骨架对拍（漏行即不合格） ---
    if man:
        missing, extra = compare_manifest(text, read(man))
        checks.append(("骨架对拍", "漏行 %d" % len(missing), not missing,
                       "漏: " + "、".join(missing[:10]) if missing
                       else ("文案另有 %d 行增补（允许）" % len(extra))))
        if missing:
            fatal.append("骨架字段漏行 %d 项（产线已给的字段不许省）" % len(missing))

    # --- 2 影响评估率 ---
    bad = []
    for r in rows:
        deg = r["degree"]
        if deg not in DEGREES:
            bad.append("%s 程度「%s」不合规" % (r["id"], deg))
        if not any(c in r["channel"] for c in CHANNELS) and not (
                r["channel"] in ("无", "—") and r["degree"] == "不适用"):
            bad.append("%s 缺通道" % r["id"])
        for cell, label in ((r["degree"], "程度"), (r["note"], "说明")):
            if cell == "":
                bad.append("%s %s为空" % (r["id"], label))
            elif cell in BANNED:
                bad.append("%s %s为禁止写法「%s」" % (r["id"], label, cell))
    ev = ratio(len(rows) - len(bad), len(rows))
    checks.append(("影响评估率", "%.1f%%（问题 %d 处）" % (ev, len(bad)), not bad,
                   "；".join(bad[:6]) if bad else "每行通道与程度齐全"))
    if bad:
        fatal.append("影响评估率不合格")

    # --- 3 引用率（采信）+ 判读覆盖率（采信 ∪ 读过未采信） ---
    cited, skimmed = set(), set()
    for line in text.splitlines():
        line_ids = set(re.findall(r"F\d{1,3}", line))
        if not line_ids:
            continue
        if "未采信" in line:
            skimmed |= line_ids
        elif re.search(r"依\s", line):
            cited |= line_ids
    key_ids = {r["id"] for r in rows if r["degree"] in ("决定", "修正")}
    dec_ids = {r["id"] for r in rows if r["degree"] == "决定"}
    cite_ratio = ratio(len(cited & key_ids), len(key_ids))
    ok3 = cite_ratio >= 80
    uncited = sorted(key_ids - cited)
    checks.append(("引用率", "%.1f%%（%d/%d）" % (cite_ratio, len(cited & key_ids), len(key_ids)), ok3,
                   "未被引用: " + "、".join(uncited[:10]) if uncited else "决定/修正级均已引用"))
    if not ok3:
        fatal.append("引用率 <80%")

    # 判读覆盖率：决定级字段必须「被读过」——采信或明写未采信，二者都算读过
    read_ids = cited | skimmed
    read_ratio = ratio(len(read_ids & dec_ids), len(dec_ids))
    ok_read = (not dec_ids) or read_ratio >= 100.0
    unread = sorted(dec_ids - read_ids)
    checks.append(("判读覆盖率", "%.1f%%（%d/%d）" % (read_ratio, len(read_ids & dec_ids), len(dec_ids)),
                   ok_read, "决定级没读过: " + "、".join(unread[:10]) if unread
                   else "决定级全部读过（含明写未采信）"))
    if not ok_read:
        fatal.append("判读覆盖率不足：决定级字段有 %d 项既没采信也没写未采信" % len(unread))

    # 结论×字段矩阵：把「哪条结论读了哪几个字段」落成表，防只看一个字段就下判断
    matrix = _parse_matrix(text)
    if matrix is None:
        checks.append(("结论×字段矩阵", "缺", False, "须有「| 结论 | 采信 | 读过未采信 |」表"))
        fatal.append("缺结论×字段矩阵（附六）")
    else:
        thin = [m for m in matrix if len(set(m["adopted"]) | set(m["skim"])) < 2]
        has_skim = any(m["skim"] for m in matrix)
        ok_m = bool(matrix) and has_skim and not thin
        checks.append(("结论×字段矩阵", "%d 条结论%s" % (
            len(matrix), "，只读一个字段就下判 %d 条" % len(thin) if thin else ""), ok_m,
            "须 ≥1 条写过未采信；每条结论至少读过 2 个字段"))
        if not ok_m:
            fatal.append("结论×字段矩阵不合格（缺未采信记录或有单字段结论）")


    # --- 4 检索留痕率 ---
    search_rows = 0
    miss_rows = 0
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("|") and re.search(r"(检索词|已查书目)", s):
            continue
        if s.startswith("|") and re.search(r"(✓|✗|未检得|命中)", s):
            search_rows += 1
            if re.search(r"(✗|未检得)", s):
                miss_rows += 1
    ok4 = search_rows >= 3 and miss_rows >= 1
    checks.append(("检索留痕", "%d 条记录（含未命中 %d 条）" % (search_rows, miss_rows), ok4,
                   "至少 3 条记录，且需有 1 条「未检得」以证明真检索"))
    if not ok4:
        fatal.append("检索留痕不足（需 ≥3 条且含未命中记录）")

    # --- 5 链路完整率 ---
    valid = ratio(len(cited & set(ids)), len(cited)) if cited else 0.0
    checks.append(("链路完整率", "%.1f%%（有效引用 %d/%d）" % (valid, len(cited & set(ids)), len(cited)),
                   cited and valid >= 100.0, "引用须全部回指总表编号"))
    if not cited or valid < 100.0:
        fatal.append("引用未全部回指总表编号")

    # --- 6 图存在 ---
    has_pic = bool(re.search(r"[━│┌┐└┘├┤┬┴┼]", text)) or "本术无盘图" in text or "无盘图" in text
    checks.append(("盘图存在", "有" if has_pic else "缺", has_pic, "字符画或无图声明"))
    if not has_pic:
        fatal.append("盘图缺失")

    # --- 一票否决附加项 ---
    branch = len(re.findall(r"若采用", text))
    ok_b = branch >= 2 or "已逐簇检查" in text or "无可否项" in text
    checks.append(("被否分支", "%d 条" % branch, ok_b, "≥2 条，或注明无可否项"))
    if not ok_b:
        fatal.append("被否分支不足且未说明")

    falsify = ("可证伪" in text) or ("算我错" in text)
    checks.append(("可证伪条件", "有" if falsify else "缺", falsify, "决定级结论须附"))
    if not falsify:
        fatal.append("缺可证伪条件")

    # --- 输出 ---
    print("[FCFV 五率验收] %s" % os.path.basename(src))
    for name, val, ok, hint in checks:
        print("  %s %-10s %s%s" % ("✓" if ok else "✗", name, val,
                                   "" if ok else "　→ " + hint))
    print("  总表行数: %d｜决定+修正: %d｜引用编号: %d" % (len(rows), len(key_ids), len(cited)))
    if fatal:
        print("\n结果: 不合格（%d 项）\n  - %s" % (len(fatal), "\n  - ".join(fatal)))
        return 1
    print("\n结果: 通过（五率 + 图 + 分支 + 可证伪）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
