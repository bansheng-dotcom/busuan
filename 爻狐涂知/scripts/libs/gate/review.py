# -*- coding: utf-8 -*-
"""断卦后质检（review）：对断语文本做「盘面事实/断语分离 + claim/evidence + 免责 + 应期 + 趋避」的强制 gate。

与 precheck.py 对称：precheck 管「排盘前字段齐全」，review 管「断卦后输出合规」。
对应 SKILL.md 第六节（输出格式·确定性骨架）、免责、交叉验证/信号冲突降级。

每条检查返回结构化判定 {ok, detail}，规则 ID R-RV-XX 供追溯（与 rules.py 的证据编号同体系）。

用法（CLI）：
  python libs/review.py check --text "..."          # 直接给断语文本
  python libs/review.py check --file 案例.md         # 从文件读
  也可 import：
    from gate import review
    r = review.review(断语文本)
    print(review.format_review(r))
"""
import os
import re
import sys

# 免责关键词（SKILL.md 第十一节）
_DISCLAIMER_KEYS = ("免责", "仅供参考", "不构成")
# 盘面事实/断语分离标记（SKILL.md 第六节·确定性骨架）
_FACT_KEYS = ("盘面事实",)
_DUAN_KEYS = ("断语", "结论", "解读")
# claim/evidence 标记（断语须带证据，不再贴 [原文]/[规则推演] 标签）
_EVIDENCE_KEYS = ("原文", "出处", "行号", "《", "Det", "确定性")

# —— R-RV-08 展示层泄漏：这些内部标识只能进 gate/trace，不能出现在用户正文 ——
_LEAK_PATTERNS = (
    ("规则编号", re.compile(r"R-[A-Z]{2,}(?:-[A-Z]{2,})*-\d{2,}")),
    ("确定性标签", re.compile(r"\b(?:Det|Sto|Und)\b")),
    ("脚本/命令", re.compile(r"cast\.py|classical_search\.py|--(?:time|json|html|review|evaluator|strict|ref)\b")),
    ("文件定位", re.compile(r"[\w\u4e00-\u9fa5\[\]]+\.txt[）)]?\s*:\s*\d+(?:\s*-\s*\d+)?")),
    ("内部字段", re.compile(r"\b(?:evidence|confidence|limitation)\b\s*[:：]")),
)


def leakage(text):
    """扫描用户正文里的内部标识（R-RV-08）。返回 [{kind, match, index}]。"""
    hits = []
    for kind, pat in _LEAK_PATTERNS:
        for m in pat.finditer(text or ""):
            hits.append({"kind": kind, "match": m.group(0), "index": m.start()})
    return hits


def _check_leakage(text):
    """R-RV-08 展示层泄漏：用户正文不得出现规则编号/确定性标签/脚本命令/文件名行号/内部字段名。"""
    hits = leakage(text)
    if not hits:
        return True, "无内部标识泄漏"
    detail = "；".join(f"{h['kind']}「{h['match']}」" for h in hits[:5])
    return False, f"对外正文含内部标识：{detail}"


def _check_layers(text):
    """R-RV-01 盘面事实/断语分离：盘面事实（DET 脚本输出）与断语（解读）分开，都要有。"""
    has_fact = any(k in text for k in _FACT_KEYS)
    has_duan = any(k in text for k in _DUAN_KEYS)
    if has_fact and has_duan:
        return True, "盘面事实与断语分离齐全"
    missing = []
    if not has_fact:
        missing.append("盘面事实")
    if not has_duan:
        missing.append("断语/结论")
    return False, f"缺：{', '.join(missing)}"


def _check_annotation(text):
    """R-RV-02 claim/evidence：断语须带证据（原文/出处/行号/DET 事实），不得凭空定性。"""
    if any(k in text for k in _EVIDENCE_KEYS):
        return True, "断语带证据（原文/出处/DET 事实）"
    return False, "断语缺证据（应引原文或 DET 盘面事实，不得凭空定性）"


def _check_disclaimer(text):
    """R-RV-03 免责声明：末尾必附免责。"""
    if any(k in text for k in _DISCLAIMER_KEYS):
        return True, "已附免责"
    return False, "缺免责声明（仅供参考/不构成…）"


def _check_yingqi(text):
    """R-RV-04 应期：能断则断，断不出须明说「应期难定」。"""
    if "应期" in text:
        return True, "已给应期（或明说应期难定）"
    return False, "缺应期（应给应期，或明说「应期难定」）"


def _check_qubi(text):
    """R-RV-05 趋避：趋吉与避凶缺一不可。"""
    qu = ("趋吉" in text) or ("趋" in text)
    bi = ("避凶" in text) or ("避" in text)
    if qu and bi:
        return True, "趋吉避凶齐全"
    if not qu and not bi:
        return False, "缺趋吉避凶"
    return False, f"缺{'避凶' if qu else '趋吉'}" if (qu or bi) else "缺趋吉避凶"


def _check_conflict(text):
    """R-RV-06 信号冲突降级：出现「信号冲突」（多法/多维结论矛盾）须明说降级/仅供参考/不确定。
    只匹配专门术语「信号冲突」，不匹配「六冲主冲突」普通词义，也不匹配「无信号冲突」否定句。"""
    if "信号冲突" not in text or "无信号冲突" in text or "未见信号冲突" in text:
        return True, "无信号冲突（不适用）"
    if any(k in text for k in ("降级", "仅供参考", "不确定")):
        return True, "信号冲突已降级"
    return False, "含「信号冲突」但未降级（应明说「信号冲突，仅供参考」并降级）"


def _check_baihua(text):
    """R-RV-07 白话层：双轨输出须叠白话两层（术语解读 + 问事解读）并给「今日可行的一小步」。"""
    has_shuyu = "术语解读" in text
    has_wenshi = "问事解读" in text
    has_step = ("一小步" in text) or ("今日可行" in text)
    missing = []
    if not has_shuyu:
        missing.append("术语解读")
    if not has_wenshi:
        missing.append("问事解读")
    if not has_step:
        missing.append("今日可行的一小步")
    if not missing:
        return True, "白话两层齐全（术语解读 + 问事解读 + 一小步）"
    return False, f"白话层缺：{', '.join(missing)}"


# 必查项（按 SKILL.md 输出要求）
CHECKS = [
    ("R-RV-01", "盘面事实/断语分离", _check_layers),
    ("R-RV-02", "claim/evidence", _check_annotation),
    ("R-RV-03", "免责声明", _check_disclaimer),
    ("R-RV-04", "应期", _check_yingqi),
    ("R-RV-05", "趋吉避凶", _check_qubi),
    ("R-RV-06", "冲突降级", _check_conflict),
    ("R-RV-07", "白话层", _check_baihua),
    ("R-RV-08", "展示层泄漏", _check_leakage),
]


def review(text, method=""):
    """断卦后质检。返回 {pass, score, total, passed, checks, issues, verdict}。"""
    if not text or not text.strip():
        return {"pass": False, "score": 0, "total": len(CHECKS), "passed": 0,
                "checks": [{"id": i, "name": n, "ok": False, "detail": "空文本"} for i, n, _ in CHECKS],
                "issues": [{"id": i, "name": n, "detail": "断语为空，无法质检"} for i, n, _ in CHECKS],
                "verdict": "需补"}

    checks, issues = [], []
    passed = 0
    applicable = 0
    for cid, name, fn in CHECKS:
        ok, detail = fn(text)
        applicable += 1
        if ok:
            passed += 1
        else:
            issues.append({"id": cid, "name": name, "detail": detail})
        checks.append({"id": cid, "name": name, "ok": ok, "detail": detail})

    score = round(passed / applicable * 100) if applicable else 0
    return {
        "pass": passed == applicable,
        "score": score,
        "total": applicable,
        "passed": passed,
        "checks": checks,
        "issues": issues,
        "verdict": "通过" if passed == applicable else "需补",
        "method": method,
    }


def format_review(r):
    """把 review() 结果格式化为可读文本。"""
    if not r.get("checks"):
        return "（质检无结果）"
    m = f"（术：{r['method']}）" if r.get("method") else ""
    lines = [f"断语质检{m}：{r['verdict']} {r['passed']}/{r['total']}（{r['score']} 分）"]
    for c in r["checks"]:
        mark = "✓" if c["ok"] else "✗"
        lines.append(f"  {mark} [{c['id']}] {c['name']}: {c['detail']}")
    return "\n".join(lines)


# ==================== 结构化诊卦（DUAN_SCHEMA v1） ====================

_SCHEMA = "duan-v1"
_CONF = ("高", "中", "低", "🟢", "🟡", "🔴")


def _split_ref(ref):
    """把「书名:行号」「书名:起-止」拆成 (书名, 起, 止)。"""
    if not isinstance(ref, str) or ":" not in ref:
        return None
    book, loc = ref.rsplit(":", 1)
    m = re.match(r"^\s*(\d+)(?:\s*-\s*(\d+))?\s*$", loc)
    if not m:
        return None
    start = int(m.group(1))
    return book.strip(), start, int(m.group(2) or start)


def _corpus_index(corpus_dir=None):
    """本地语料索引：书名 -> 路径。只读本地，不触发网络。"""
    if not corpus_dir:
        env = os.environ.get("YAOHU_CORPUS", "").strip()
        corpus_dir = env or None
        if not corpus_dir:
            try:
                from util import corpus
                corpus_dir = corpus._local_corpus()
            except Exception:
                corpus_dir = None
    if not corpus_dir:
        # 本地缓存（corpus.txt_dir 的克隆位置），只读，不触发网络
        cache = os.path.join(os.path.expanduser("~"), ".cache", "yaohu-tuzhi",
                             "corpus", "国学czhengli", "txt")
        if os.path.isdir(cache):
            corpus_dir = cache
    if not corpus_dir or not os.path.isdir(corpus_dir):
        return {}
    idx = {}
    for root, _dirs, files in os.walk(corpus_dir):
        for fn in files:
            if not fn.endswith(".txt"):
                continue
            stem = fn[:-4]
            m = re.match(r"^\[[^\]]+\]\s*(.+)$", stem)
            idx.setdefault(m.group(1) if m else stem, os.path.join(root, fn))
    return idx


def _resolve_classic(ref, idx, quote=None):
    """典籍证据回查：书名必须存在、行号必须在范围内、所指行不得为空。

    若给了 quote（原文句），还要求该句确实出现在所指行内——防止「书名对、原句编」。
    """
    parsed = _split_ref(ref)
    if not parsed:
        return False, "出处格式应为「书名:行号」"
    book, start, end = parsed
    path = idx.get(book)
    if not path:
        return False, f"语料库未找到《{book}》"
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            lines = f.read().splitlines()
    except OSError as e:
        return False, f"读取失败：{e}"
    if start < 1 or end < start or end > len(lines):
        return False, f"行号越界（《{book}》共 {len(lines)} 行）"
    snippet = "".join(lines[start - 1:end]).strip()
    if not snippet:
        return False, "所指行号为空行"
    if quote:
        q = "".join(str(quote).split())
        if q and q not in "".join(snippet.split()):
            return False, f"原句不在《{book}》第 {start} 行内（疑似杜撰引文）"
        return True, f"命中《{book}》第 {start} 行且原句可核"
    return True, f"命中《{book}》第 {start} 行：{snippet[:24]}"


_RULE_IDS = None


def _rule_ids():
    """收集 judge/ 与 gate/ 里出现过的规则编号，作为规则证据白名单。"""
    global _RULE_IDS
    if _RULE_IDS is not None:
        return _RULE_IDS
    ids = set()
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    pat = re.compile(r"R-[A-Z]{2,}(?:-[A-Z]{2,})*-\d{2,}")
    for d in (os.path.join(base, "judge"), os.path.dirname(os.path.abspath(__file__))):
        if not os.path.isdir(d):
            continue
        for fn in os.listdir(d):
            if not fn.endswith(".py"):
                continue
            try:
                with open(os.path.join(d, fn), encoding="utf-8", errors="ignore") as f:
                    ids.update(pat.findall(f.read()))
            except OSError:
                pass
    _RULE_IDS = ids
    return ids


def _resolve_pan(ref, pan_json):
    """盘面证据回查：ref 为点号路径，必须能在 pan_json 里取值。"""
    if not isinstance(pan_json, dict) or not pan_json:
        return False, "未提供盘面 JSON，无法回查"
    cur = pan_json
    for part in str(ref).split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            return False, f"盘面字段「{ref}」不存在"
    return True, f"命中盘面字段「{ref}」={str(cur)[:20]}"


def _user_text(payload):
    """只收集会给用户看的字段；证据 ref 与规则编号不在此列。"""
    parts = []
    for f in payload.get("facts") or []:
        parts.append(f"{f.get('name', '')}{f.get('value', '')}" if isinstance(f, dict) else str(f))
    for c in payload.get("claims") or []:
        if isinstance(c, dict):
            parts.append(str(c.get("text", "")))
    b = payload.get("baihua") or {}
    parts.extend(str(v) for v in b.values()) if isinstance(b, dict) else parts.append(str(b))
    t = payload.get("timing")
    parts.append(str(t.get("text", "")) if isinstance(t, dict) else str(t or ""))
    a = payload.get("actions") or {}
    parts.extend(str(v) for v in a.values()) if isinstance(a, dict) else parts.append(str(a))
    parts.append(str(payload.get("disclaimer", "")))
    return "\n".join(parts)


def review_structured(payload, pan_json=None, corpus_dir=None):
    """结构化诊卦：结构必填 + 证据可回查 + 展示层无泄漏。

    与 review(text) 的区别：不再靠关键词包含，而是要求 claim 带可解析证据
    （classic=书名:行号 / rule=R 编号 / pan=盘面字段路径），并新增 R-RV-08
    扫描用户正文里的内部标识。
    """
    checks, issues = [], []
    ok_payload = isinstance(payload, dict)
    claims = payload.get("claims") if ok_payload else None
    claims = claims if isinstance(claims, list) else []
    facts = payload.get("facts") if ok_payload else None
    facts = facts if isinstance(facts, list) else []

    def add(cid, name, ok, detail):
        checks.append({"id": cid, "name": name, "ok": ok, "detail": detail})
        if not ok:
            issues.append({"id": cid, "name": name, "detail": detail})

    # R-RV-01 结构必填
    bad = []
    if not ok_payload:
        bad.append("payload 不是对象")
    elif payload.get("schema") not in (None, _SCHEMA):
        bad.append("schema 版本不匹配")
    if not facts:
        bad.append("缺 facts")
    if not claims:
        bad.append("缺 claims")
    for i, c in enumerate(claims):
        if not isinstance(c, dict):
            bad.append(f"claims[{i}] 不是对象")
            continue
        if not str(c.get("text", "")).strip():
            bad.append(f"claims[{i}] 缺 text")
        if not isinstance(c.get("evidence"), list) or not c.get("evidence"):
            bad.append(f"claims[{i}] 缺 evidence")
        if c.get("confidence") not in _CONF:
            bad.append(f"claims[{i}] confidence 非法")
    add("R-RV-01", "结构必填", not bad, "结构完整" if not bad else "；".join(bad[:5]))

    # R-RV-02 证据可回查
    idx = _corpus_index(corpus_dir)
    rules = _rule_ids()
    unresolved = []
    for i, c in enumerate(claims):
        if not isinstance(c, dict):
            continue
        for ev in c.get("evidence") or []:
            if not isinstance(ev, dict):
                unresolved.append(f"claims[{i}] 证据不是对象")
                continue
            typ, ref = ev.get("type"), ev.get("ref", "")
            if typ == "classic":
                ok, detail = (_resolve_classic(ref, idx, ev.get("quote")) if idx
                              else (False, "语料库未就位"))
            elif typ == "rule":
                ok = ref in rules
                detail = f"规则 {ref} 存在" if ok else f"规则 {ref} 不存在"
            elif typ == "pan":
                ok, detail = _resolve_pan(ref, pan_json)
            else:
                ok, detail = False, f"未知证据类型「{typ}」"
            if not ok:
                unresolved.append(f"claims[{i}] {typ}:{ref} → {detail}")
    add("R-RV-02", "证据可回查", not unresolved,
        "全部证据可回查" if not unresolved else "；".join(unresolved[:5]))

    # R-RV-03 免责
    disc = str(payload.get("disclaimer", "")) if ok_payload else ""
    ok3 = any(k in disc for k in ("免责", "不构成", "仅供参考", "娱乐"))
    add("R-RV-03", "免责声明", ok3, "有免责" if ok3 else "缺少免责声明")

    # R-RV-04 应期
    t = payload.get("timing") if ok_payload else None
    ttxt = str(t.get("text", "")) if isinstance(t, dict) else str(t or "")
    ok4 = bool(ttxt.strip())
    add("R-RV-04", "应期", ok4, ttxt[:30] if ok4 else "缺应期")

    # R-RV-05 趋吉避凶
    a = payload.get("actions") if ok_payload else None
    a = a if isinstance(a, dict) else {}
    ok5 = bool(str(a.get("qu", "")).strip()) and bool(str(a.get("bi", "")).strip())
    add("R-RV-05", "趋吉避凶", ok5, "有趋吉/避凶" if ok5 else "缺趋吉或避凶")

    # R-RV-06 冲突降级（不冲突则不适用）
    conflict = bool(payload.get("conflict")) if ok_payload else False
    downgraded = bool(payload.get("downgraded")) if ok_payload else False
    ok6 = (not conflict) or downgraded
    add("R-RV-06", "冲突降级", ok6,
        "无冲突" if not conflict else ("已降级" if downgraded else "有冲突但未降级"))

    # R-RV-07 白话层
    b = payload.get("baihua") if ok_payload else None
    b = b if isinstance(b, dict) else {}
    ok7 = (bool(str(b.get("shuyu", "")).strip()) and bool(str(b.get("wenshi", "")).strip())
           and bool(str(a.get("step", "")).strip()))
    add("R-RV-07", "白话层", ok7,
        "有术语/问事/一小步" if ok7 else "缺术语解读/问事解读/一小步")

    # R-RV-08 展示层泄漏（只扫用户可见字段）
    ok8, d8 = _check_leakage(_user_text(payload) if ok_payload else "")
    add("R-RV-08", "展示层泄漏", ok8, d8)

    passed = sum(1 for c in checks if c["ok"])
    total = len(checks)
    return {"pass": passed == total, "score": round(passed / total * 100) if total else 0,
            "total": total, "passed": passed, "checks": checks, "issues": issues,
            "verdict": "通过" if passed == total else "需补",
            "method": payload.get("method", "") if ok_payload else ""}


def verify_evidence(payload, pan_json=None, corpus_dir=None):
    """证据链固化（Q1-5）：三类证据逐条回查并给回查率。

    - classic：书名必须存在、行号在范围内、所指行非空（语料原文）
    - rule：R 编号必须在 judge/ 与 gate/ 中真实出现
    - pan：点号路径必须能在 pan_json 中取到值
    返回 {总数, 命中, 回查率, 分类{classic/rule/pan:{总,命中}}, issues[]}。
    任何一条不命中即计入 issues，回查率不足 100% 时 gate 应判失败。
    """
    idx = _corpus_index(corpus_dir)
    rules = _rule_ids()
    by = {"classic": {"总": 0, "命中": 0}, "rule": {"总": 0, "命中": 0},
          "pan": {"总": 0, "命中": 0}}
    issues = []
    for i, c in enumerate((payload or {}).get("claims") or []):
        if not isinstance(c, dict):
            continue
        for ev in c.get("evidence") or []:
            if not isinstance(ev, dict):
                issues.append(f"claims[{i}] 证据不是对象")
                continue
            typ, ref = ev.get("type"), ev.get("ref", "")
            if typ not in by:
                issues.append(f"claims[{i}] 未知证据类型「{typ}」")
                continue
            by[typ]["总"] += 1
            if typ == "classic":
                ok, detail = (_resolve_classic(ref, idx, ev.get("quote")) if idx
                              else (False, "语料库未就位"))
            elif typ == "rule":
                ok = ref in rules
                detail = f"规则 {ref} 存在" if ok else f"规则 {ref} 不存在"
            else:
                ok, detail = _resolve_pan(ref, pan_json)
            if ok:
                by[typ]["命中"] += 1
            else:
                issues.append(f"claims[{i}] {typ}:{ref} → {detail}")
    total = sum(v["总"] for v in by.values())
    hit = sum(v["命中"] for v in by.values())
    return {"总数": total, "命中": hit,
            "回查率": round(hit / total, 3) if total else None,
            "分类": by, "issues": issues}


def main(argv):
    import argparse
    import json
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", default=None)
    ap.add_argument("--file", default=None)
    ap.add_argument("--json", default=None)
    ap.add_argument("--pan", default=None)
    ap.add_argument("--corpus", default=None)
    ap.add_argument("--method", default="")
    a = ap.parse_args(argv[2:])
    if a.json:
        with open(a.json, encoding="utf-8") as f:
            payload = json.load(f)
        pan = None
        if a.pan:
            with open(a.pan, encoding="utf-8") as f:
                pan = json.load(f)
        r = review_structured(payload, pan_json=pan, corpus_dir=a.corpus)
    elif a.text:
        r = review(a.text, a.method)
    elif a.file:
        with open(a.file, encoding="utf-8") as f:
            r = review(f.read(), a.method)
    else:
        print(__doc__)
        return
    print(format_review(r))
    sys.exit(0 if r["pass"] else 1)


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    main(sys.argv)