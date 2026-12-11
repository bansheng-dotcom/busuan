# -*- coding: utf-8 -*-
"""断卦报告渲染：一份结构化断语 → Markdown + 自包含 HTML 双格式。

设计要点
--------
1. **单一数据源**：`build()` 先把 payload（duan-v1）+ 盘面 + 推理链整理成一个文档模型，
   md 与 html 都由这个模型渲染，保证两版内容不会漂移。
2. **对外降噪**：渲染前统一过 `_public()`，去掉规则编号、Det/Sto/Und、脚本命令、`文件:行号`；
   证据只留书名（可到篇名）。内部校验信息不进报告，留给 gate_report / trace。
3. **HTML 自包含**：样式内联，无外链、无 JS 依赖，可直接发人/截图/打印。

用法
----
  python scripts/report.py --payload draft.json --out report
  python scripts/report.py --payload draft.json --pan pan.json --method 小六壬 --out report
  python scripts/report.py --payload draft.json --method 梅花 --chain --out report --strict

  from util import report
  doc = report.build(payload, pan=pan, chain=chain, meta={"问事": "..."})
  report.write(doc, "report")        # -> report.md / report.html
"""
import datetime as _dt
import html as _html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
for _p in (os.path.join(ROOT, "scripts"), os.path.join(ROOT, "scripts", "libs")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# 对外正文不得出现的内部标识（与 gate/review.py 的 R-RV-08 同口径）
# 对外正文不得出现的内部标识——**替换而非删除**（删了就是丢内容）
_LEAK_PATTERNS = [
    (re.compile(r"R-[A-Z]{2,}(?:-[A-Z]{2,})*-\d{2,}"), "断法规则"),
    (re.compile(r"\bDet\b"), "事实层"),
    (re.compile(r"\bSto\b"), "随机可复现"),
    (re.compile(r"\bUnd\b"), "流派存疑"),
    (re.compile(r"cast\.py"), "起盘脚本"),
    (re.compile(r"--(?:time|json|html|review|strict|ref|no-gate)\b"), "起盘参数"),
    (re.compile(r"[\w\u4e00-\u9fa5\[\]]+\.txt[）)]?\s*:\s*\d+(?:\s*-\s*\d+)?"), "（原文定位见附录）"),
]

DISCLAIMER_DEFAULT = ("以上内容属传统术数文化研习，仅供娱乐与文化参考，"
                      "不构成医疗、法律、投资等任何专业决策依据。重大事项请咨询相应专业人士、理性判断。")


def _public(text):
    """对外降噪：把内部标识**就地替换**成可读说法（不删任何一句话），再压掉多余空白。"""
    s = str(text or "")
    for pat, rep in _LEAK_PATTERNS:
        s = pat.sub(rep, s)
    s = re.sub(r"[ \t]{2,}", " ", s)
    return s.strip()


def _book_only(ref):
    """把 evidence 的定位压成书名：`火珠林:46` / `《火珠林》:46` → 《火珠林》。"""
    s = _public(ref)
    m = re.match(r"^(.*?)[:：]\s*\d+\s*$", s)
    if m:
        s = m.group(1).strip()
    s = s.strip("《》 ")
    return f"《{s}》" if s else "—"


# 报告必须齐全的段落（缺一段即拒绝出报告；只增不减）
REQUIRED_SECTIONS = ("盘面事实", "原文依据", "应期", "趋吉避凶", "白话解读", "免责")


def _quotes(claims):
    """抽取「原文依据」：每条 evidence 的 quote + 书名。无 quote 时只留书名（诚实标注）。"""
    out, seen = [], set()
    for c in claims or []:
        if not isinstance(c, dict):
            continue
        for ev in c.get("evidence") or []:
            if not isinstance(ev, dict) or ev.get("type") != "classic":
                continue
            book = _book_only(ev.get("ref", ""))
            quote = _public(ev.get("quote", ""))
            key = (book, quote)
            if key in seen:
                continue
            seen.add(key)
            out.append({"book": book, "quote": quote})
    return out


def _evidence_text(evidence):
    """把 claim.evidence 渲染成人话：只给书名 / 规则说明 / 盘面字段名。"""
    out = []
    for ev in evidence or []:
        if not isinstance(ev, dict):
            continue
        typ, ref = ev.get("type"), str(ev.get("ref", ""))
        if typ == "classic":
            out.append(_book_only(ref))
        elif typ == "pan":
            out.append(f"盘面「{_public(ref)}」")
        elif typ == "rule":
            # 规则编号不对外，只留「依据断法规则」这一句
            out.append("断法规则")
    # 去重保序
    seen, uniq = set(), []
    for x in out:
        if x and x not in seen:
            seen.add(x)
            uniq.append(x)
    return "；".join(uniq) if uniq else "—"


def build(payload, pan=None, chain=None, meta=None, diagram=None, include_raw=True):
    """把 payload / 盘面 / 推理链整理成文档模型。payload 不合法时抛 ValueError。

    include_raw=True 时把**未降噪的原始分析**原样收进附录（一字不丢）；
    正文仍是对外可读版。
    """
    if not isinstance(payload, dict):
        raise ValueError("payload 必须是对象（duan-v1）")
    claims = payload.get("claims") or []
    if not isinstance(claims, list) or not claims:
        raise ValueError("payload 缺 claims（至少一条断语）")

    m = dict(meta or {})
    m.setdefault("方法", payload.get("method") or m.get("方法") or "—")
    m.setdefault("生成时间", _dt.datetime.now().strftime("%Y-%m-%d %H:%M"))

    facts = []
    for f in payload.get("facts") or []:
        if isinstance(f, dict):
            facts.append({"name": _public(f.get("name", "")), "value": _public(f.get("value", ""))})

    segs = []
    if isinstance(chain, dict):
        for s in chain.get("段") or []:
            segs.append({"name": _public(s.get("name", "")), "verdict": s.get("verdict", "中"),
                         "detail": _public(s.get("detail", ""))})
        if chain.get("结论"):
            m.setdefault("综合结论", chain["结论"])

    cl = []
    for c in claims:
        if not isinstance(c, dict):
            continue
        cl.append({"text": _public(c.get("text", "")),
                   "evidence": _evidence_text(c.get("evidence")),
                   "confidence": c.get("confidence", "中")})

    quotes = _quotes(claims)

    t = payload.get("timing")
    timing = _public(t.get("text", "") if isinstance(t, dict) else (t or "")) or "应期难定"
    note = _public(t.get("note", "")) if isinstance(t, dict) else ""

    a = payload.get("actions") or {}
    b = payload.get("baihua") or {}
    raw = None
    if include_raw:
        raw = {
            "facts": payload.get("facts") or [],
            "claims": payload.get("claims") or [],
            "timing": t if isinstance(t, dict) else {"text": t or ""},
            "actions": a, "baihua": b,
            "limitation": payload.get("limitation", ""),
        }
    return {
        "title": m.get("标题") or f"{m.get('方法', '')}断卦报告",
        "meta": m,
        "facts": facts,
        "quotes": quotes,
        "limitation": _public(payload.get("limitation", "")),
        "segments": segs,
        "claims": cl,
        "timing": timing,
        "timing_note": note,
        "qu": _public(a.get("qu", "")),
        "bi": _public(a.get("bi", "")),
        "step": _public(a.get("step", "")),
        "shuyu": _public(b.get("shuyu", "")),
        "wenshi": _public(b.get("wenshi", "")),
        "conflict": bool(payload.get("conflict")),
        "downgraded": bool(payload.get("downgraded")),
        "diagram": diagram if isinstance(diagram, dict) else None,
        "raw": raw,
        "disclaimer": _public(payload.get("disclaimer") or DISCLAIMER_DEFAULT) or DISCLAIMER_DEFAULT,
    }


# ==================== 盘图嵌入 ====================

# 术法 → (htmlpan 函数名, 取参函数)。只收 htmlpan 已有盘图的术；其余返回 None。
_PAN_FUNCS = {
    "梅花": ("meihua_html", lambda pan: (pan,)),
    "六爻": ("liuyao_html", lambda pan: (pan.get("装卦") or {}, pan.get("本卦"),
                                     pan.get("变卦"), pan.get("动爻") or [])),
    "奇门": ("qimen_html", lambda pan: (pan.get("時家奇門") or pan.get("时家奇门") or {},)),
    "大六壬": ("liuren_html", lambda pan: (pan,)),
    "太乙": ("taiyi_html", lambda pan: (pan,)),
    "紫微": ("zhiwei_html", lambda pan: (pan,)),
}

_MD_PAN_NOTE = "> 盘图见同目录 HTML 版（Markdown 不支持内联 SVG）。"


def _scoped_css():
    """把 htmlpan 的样式限定在 .pan-diagram 内，避免污染报告自身样式。"""
    try:
        from util import htmlpan
    except Exception:  # noqa: BLE001
        return ""
    css = htmlpan._CSS
    css = re.sub(r"\*\s*\{[^}]*\}", "", css)
    css = re.sub(r"(?:^|\n)\s*body\s*\{[^}]*\}", "\n", css)
    css = re.sub(r"(?:^|\n)\s*\.wrap\s*\{[^}]*\}", "\n", css)

    def fix(m):
        sel, body = m.group(1), m.group(2)
        parts = [".pan-diagram " + s.strip() for s in sel.split(",") if s.strip()]
        return ",\n".join(parts) + "{" + body + "}"

    return re.sub(r"([^{}]+)\{([^{}]*)\}", fix, css)


def _body_inner(html_text):
    """从 htmlpan 整页里取出 body 内容，去掉自己的标题与页脚。"""
    m = re.search(r"<body[^>]*>(.*)</body>", html_text, re.S)
    inner = m.group(1) if m else html_text
    inner = re.sub(r"<h1[^>]*>.*?</h1>", "", inner, flags=re.S)
    inner = re.sub(r'<div class="sub">本盘由.*?</div>', "", inner, flags=re.S)
    return inner.strip()


def _bazi_diagram(pan):
    """八字盘图：从盘面「元信息.公历」重建 EightChar（不重算命理，只重建图表对象）。"""
    import datetime as _d
    meta = pan.get("元信息") or {}
    gong = str(meta.get("公历") or "")
    if not gong:
        return None
    dt = _d.datetime.strptime(gong, "%Y-%m-%d %H:%M:%S")
    from lunar_python import Solar
    ec = Solar.fromYmdHms(dt.year, dt.month, dt.day, dt.hour, dt.minute,
                          dt.second).getLunar().getEightChar()
    gender = 1 if str(meta.get("性别") or "男").startswith("男") else 0
    from util import htmlpan
    import contextlib
    import io
    import tempfile
    path = os.path.join(tempfile.mkdtemp(prefix="yaohu_pan_"), "bazi.html")
    with contextlib.redirect_stdout(io.StringIO()):
        htmlpan.bazi_html(ec, gender, path)
    with open(path, encoding="utf-8") as f:
        return _body_inner(f.read())


def pan_diagram(shufa, pan):
    """生成某术的盘图片段。返回 {"html", "css"}；无对应盘图时返回 None（不臆造）。"""
    if not isinstance(pan, dict):
        return None
    if shufa == "八字":
        try:
            inner = _bazi_diagram(pan)
        except Exception:  # noqa: BLE001
            inner = None
        return {"html": inner, "css": _scoped_css()} if inner else None

    spec = _PAN_FUNCS.get(shufa)
    if not spec:
        return None
    fname, getargs = spec
    try:
        from util import htmlpan
        import contextlib
        import io
        import tempfile
        fn = getattr(htmlpan, fname)
        path = os.path.join(tempfile.mkdtemp(prefix="yaohu_pan_"), "pan.html")
        with contextlib.redirect_stdout(io.StringIO()):
            fn(*getargs(pan), path)
        with open(path, encoding="utf-8") as f:
            html_text = f.read()
        inner = _body_inner(html_text)
        if not inner:
            return None
        return {"html": inner, "css": _scoped_css()}
    except Exception:  # noqa: BLE001
        return None


# ==================== Markdown ====================

def to_md(doc):
    L = []
    L.append(f"# {doc['title']}\n")
    meta = doc["meta"]
    order = ["方法", "占期", "问事", "生成时间", "综合结论"]
    rows = [f"| {k} | {meta[k]} |" for k in order if meta.get(k)]
    if rows:
        L.append("| 项 | 内容 |\n|---|---|")
        L.extend(rows)
        L.append("")

    if doc["facts"]:
        L.append("## 一、盘面事实\n")
        L.append("| 字段 | 值 |\n|---|---|")
        for f in doc["facts"]:
            L.append(f"| {f['name']} | {f['value']} |")
        if doc.get("diagram"):
            L.append("")
            L.append(_MD_PAN_NOTE)
        L.append("")

    L.append("## 二、原文依据\n")
    if doc["quotes"]:
        for q in doc["quotes"]:
            if q["quote"]:
                L.append(f"- 「{q['quote']}」——{q['book']}")
            else:
                L.append(f"- 出处：{q['book']}（未附原句，按书名回查）")
    else:
        L.append("- 本次断语依断法规则推演，未直接引用典籍原句。")
    L.append("")

    if doc["segments"]:
        L.append("## 三、分段推理\n")
        for s in doc["segments"]:
            L.append(f"- **{s['name']}（{s['verdict']}）**：{s['detail']}")
        L.append("")

    L.append("## 四、断语与依据\n")
    for i, c in enumerate(doc["claims"], 1):
        L.append(f"{i}. {c['text']}")
        L.append(f"   - 依据：{c['evidence']}　置信度：{c['confidence']}")
    if doc["conflict"]:
        L.append("\n> ⚠ 两法结论相反，已降级为「信号冲突，仅供参考」。")
    L.append("")

    L.append("## 五、应期\n")
    L.append(doc["timing"] + (f"（{doc['timing_note']}）" if doc["timing_note"] else ""))
    L.append("")

    L.append("## 六、趋吉避凶\n")
    L.append(f"- 趋吉：{doc['qu'] or '—'}")
    L.append(f"- 避凶：{doc['bi'] or '—'}")
    L.append("")

    L.append("## 七、白话解读\n")
    L.append(f"- 术语解读：{doc['shuyu'] or '—'}")
    L.append(f"- 问事解读：{doc['wenshi'] or '—'}")
    L.append("")

    if doc.get("limitation"):
        L.append("## 八、边界（不得往哪推断）\n")
        L.append(doc["limitation"])
        L.append("")

    if doc["step"]:
        L.append("## 九、今日可行的一小步\n")
        L.append(doc["step"])
        L.append("")

    L.append("## 十、免责声明\n")
    L.append(f"> {doc['disclaimer']}")
    L.append("")

    if doc.get("raw"):
        L.append("## 附录：原始分析（校验信息）\n")
        L.append("> 本节保留**未降噪**的原始字段与证据定位，供复核；对外正文以上文为准，内容一字未删。\n")
        for f in doc["raw"].get("facts") or []:
            if isinstance(f, dict):
                L.append(f"- {f.get('name', '')}：{f.get('value', '')}")
        L.append("")
        for i, c in enumerate(doc["raw"].get("claims") or [], 1):
            if not isinstance(c, dict):
                continue
            L.append(f"{i}. {c.get('text', '')}")
            evs = []
            for ev in c.get("evidence") or []:
                if isinstance(ev, dict):
                    q = f"（quote={ev['quote']}）" if ev.get("quote") else ""
                    evs.append(f"{ev.get('type')}:{ev.get('ref')}{q}")
            if evs:
                L.append("   - 证据：" + "；".join(evs))
            L.append(f"   - 置信度：{c.get('confidence', '')}")
        L.append("")
    return "\n".join(L)


# ==================== HTML ====================

_CSS = """:root{--ink:#1F2A37;--ink2:#33424F;--muted:#66737F;--faint:#98A2AC;
--line:#E3E5E8;--line2:#C9D0D6;--accent:#C0392B;--accent-soft:#F8ECE9;
--blue:#2E6F9E;--blue-soft:#EAF2F8;--paper:#FFFFFF;--surface:#F7F6F2;
--serif:"Noto Serif SC","Source Han Serif SC","Songti SC",SimSun,serif;
--sans:"Noto Sans SC","Source Han Sans SC","PingFang SC","Microsoft YaHei",sans-serif;}
*{box-sizing:border-box}
html,body{margin:0;padding:0}
body{background:#E7E5E0;color:var(--ink);font:10pt/1.78 var(--sans);
-webkit-font-smoothing:antialiased;font-feature-settings:"tnum" 1,"pnum" 1;counter-reset:sec;}
.page{width:210mm;min-height:297mm;background:var(--paper);margin:0 auto 10mm;position:relative;
padding:20mm 18mm 20mm;box-shadow:0 12px 34px rgba(20,31,42,.10);}
@media screen and (max-width:900px){.page{width:100%;min-height:0;padding:20px 16px 32px;
box-shadow:0 6px 18px rgba(20,31,42,.08)}}
.cover{border-bottom:1.2pt solid var(--ink);padding-bottom:9mm;margin-bottom:8mm}
.cover .top{display:flex;align-items:center;justify-content:space-between}
.brand{display:flex;align-items:center;gap:3.4mm}
.brand svg{width:13mm;height:13mm;flex:0 0 13mm}
.brand .bw{font-family:var(--serif);font-size:12.5pt;font-weight:700;letter-spacing:.22em;line-height:1.1}
.brand .bs{font-size:6.6pt;color:var(--faint);letter-spacing:.24em;margin-top:1mm}
.chip{font-size:7pt;letter-spacing:.18em;color:var(--muted);border:.5pt solid var(--line2);
padding:1.6mm 3.4mm;border-radius:20mm;white-space:nowrap}
.ck{font-size:7.6pt;letter-spacing:.24em;color:var(--accent);font-weight:700;margin-top:11mm}
h1{font-family:var(--serif);font-weight:600;font-size:29pt;line-height:1.26;
margin:4mm 0 0;letter-spacing:-.02em;color:var(--ink);text-wrap:balance}
.rule{width:22mm;height:1.3mm;background:var(--accent);margin:7mm 0 5mm}
.sub{font-size:13pt;line-height:1.6;color:var(--ink2);font-weight:500}
.stand{font-size:9.6pt;line-height:1.9;color:var(--muted);margin:3mm 0 0;max-width:150mm}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:6mm;margin-top:9mm;
border-top:1pt solid var(--ink);padding-top:5mm}
.kpi .v{font-family:var(--serif);font-size:21pt;line-height:1.1;font-weight:600;
letter-spacing:-.02em;white-space:nowrap}
.kpi .l{font-size:8.2pt;color:var(--ink2);margin-top:2mm;font-weight:600}
.kpi .s{font-size:7.2pt;color:var(--faint);margin-top:.6mm}
h2{counter-increment:sec;font-family:var(--serif);font-size:15.5pt;font-weight:600;
letter-spacing:-.01em;margin:9mm 0 3.4mm;padding-top:3mm;border-top:1pt solid var(--ink);
display:flex;align-items:baseline;gap:3mm;color:var(--ink)}
h2::before{content:counter(sec,decimal-leading-zero);font-family:var(--serif);
font-size:10pt;color:var(--accent);font-weight:700;letter-spacing:.04em;
border-bottom:1.4pt solid var(--accent);padding-bottom:.6mm;flex:0 0 auto}
table{width:100%;border-collapse:collapse;font-size:9.4pt;margin:3mm 0 4mm}
th,td{border-bottom:.5pt solid var(--line);padding:2.4mm 3mm;text-align:left;vertical-align:top}
th{width:24%;color:var(--muted);font-weight:600;letter-spacing:.04em;background:var(--surface)}
tr:last-child th,tr:last-child td{border-bottom:.5pt solid var(--line2)}
ol,ul{margin:2mm 0 4mm;padding-left:6mm}
li{margin:2.4mm 0}
p{margin:0 0 3mm}
.ev{color:var(--muted);font-size:8.8pt}
.card{background:var(--surface);border-left:2.4pt solid var(--accent);
padding:3mm 4mm;margin:0 0 3.4mm;font-size:9.6pt;color:var(--ink2)}
.seg{display:flex;gap:3mm;align-items:baseline;padding:2.4mm 0;border-bottom:.4pt solid var(--line)}
.seg b{font-weight:600;color:var(--ink);min-width:26mm}
.seg .ev{flex:1}
.tag{display:inline-block;font-size:7.4pt;letter-spacing:.14em;padding:.6mm 2.4mm;
border-radius:2mm;border:.5pt solid currentColor;margin-left:2mm;vertical-align:.6mm}
.ji{color:#1E7A4C}.xiong{color:var(--accent)}.zhong{color:var(--blue)}
blockquote.quote{margin:3mm 0;padding:3mm 4mm;background:var(--surface);
border-left:1.6pt solid var(--line2);font-size:9.6pt;color:var(--ink2);font-family:var(--serif)}
blockquote.quote cite{display:block;margin-top:1.6mm;color:var(--faint);font-size:8pt;
font-style:normal;font-family:var(--sans);letter-spacing:.06em}
.warn{border:.5pt solid #E0B9B2;background:var(--accent-soft);color:#8C2F22;
padding:3mm 4mm;margin:3mm 0;font-size:9.2pt}
.step{background:var(--blue-soft);border-left:2.4pt solid var(--blue);padding:3.4mm 4mm;
margin:3mm 0;font-size:9.8pt}
details.trace{margin-top:8mm;border-top:.5pt dashed var(--line2);padding-top:3mm}
details.trace summary{cursor:pointer;color:var(--muted);font-size:8.6pt;letter-spacing:.08em}
details.trace ol{font-size:8.6pt;color:var(--muted)}
footer{margin-top:10mm;padding-top:3mm;border-top:1pt solid var(--ink);
color:var(--faint);font-size:7.6pt;line-height:1.9;letter-spacing:.04em}
.wm{position:absolute;right:18mm;bottom:10mm;color:var(--faint);font-size:6.6pt;letter-spacing:.3em}
@media print{
@page{size:A4;margin:16mm 16mm 14mm}
body{background:#fff}
.page{width:auto;min-height:0;margin:0;padding:0;box-shadow:none}
.cover{page-break-after:avoid}
h2{page-break-after:avoid;break-after:avoid}
table,.card,.seg,.step,blockquote,details{page-break-inside:avoid;break-inside:avoid}
.wm{display:none}
}
"""

# 品牌印记：罗盘环（十二地支刻点）+ 中央卦爻。内联使用，保证 HTML 单文件自包含。
LOGO_SVG = """<svg viewBox="0 0 120 120" role="img" aria-label="稽疑">
<circle cx="60" cy="60" r="52" fill="none" stroke="#1F2A37" stroke-width="2.4"/>
<circle cx="60" cy="60" r="43" fill="none" stroke="#1F2A37" stroke-width="1" stroke-dasharray="2 6"/>
<g stroke="#1F2A37" stroke-width="1.8" stroke-linecap="square">
<line x1="60" y1="6" x2="60" y2="14"/><line x1="60" y1="106" x2="60" y2="114"/>
<line x1="6" y1="60" x2="14" y2="60"/><line x1="106" y1="60" x2="114" y2="60"/>
<line x1="22" y1="22" x2="28" y2="28"/><line x1="92" y1="92" x2="98" y2="98"/>
<line x1="98" y1="22" x2="92" y2="28"/><line x1="28" y1="92" x2="22" y2="98"/></g>
<line x1="44" y1="47" x2="76" y2="47" stroke="#1F2A37" stroke-width="4.6"/>
<line x1="44" y1="60" x2="76" y2="60" stroke="#C0392B" stroke-width="4.6"/>
<line x1="44" y1="73" x2="55" y2="73" stroke="#1F2A37" stroke-width="4.6"/>
<line x1="65" y1="73" x2="76" y2="73" stroke="#1F2A37" stroke-width="4.6"/>
</svg>"""

_VERDICT_CLASS = {"吉": "ji", "凶": "xiong", "中": "zhong", "信号冲突": "xiong"}


def _e(s):
    return _html.escape(str(s or ""))


def to_html(doc):
    meta = doc["meta"]
    mrows = "".join(f"<tr><th>{_e(k)}</th><td>{_e(meta[k])}</td></tr>"
                    for k in ("方法", "占期", "问事", "生成时间", "综合结论") if meta.get(k))
    parts = []
    brand = meta.get("品牌") or "稽疑"
    brand_sub = meta.get("品牌副标") or "JIYI · 卜筮决策研究"
    conf_order = {"高": 0, "中": 1, "低": 2}
    conf = min((c.get("confidence") for c in doc["claims"] if c.get("confidence") in conf_order),
               key=lambda x: conf_order[x], default="—")
    kpis = [("落宫" if meta.get("方法", "").startswith("小六壬") else "结论",
             meta.get("综合结论") or "—", meta.get("方法") or "—"),
            ("术法", meta.get("方法") or "—", "多术互参" if "参断" in str(meta.get("方法")) else "单术"),
            ("占期", meta.get("占期") or "—", "起盘时刻"),
            ("置信", conf, "整体判断强度")]
    kpi_html = "".join(
        f'<div class="kpi"><div class="v">{_e(v)}</div>'
        f'<div class="l">{_e(l)}</div><div class="s">{_e(s)}</div></div>'
        for l, v, s in kpis)
    ask = meta.get("问事") or ""
    parts.append(f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_e(doc['title'])}</title><style>{_CSS}</style></head><body>
<div class="page">
<section class="cover">
  <div class="top">
    <div class="brand">{LOGO_SVG}
      <div><div class="bw">{_e(brand)}</div><div class="bs">{_e(brand_sub)}</div></div>
    </div>
    <div class="chip">DIVINATION BRIEF</div>
  </div>
  <div class="ck">占 断 报 告</div>
  <h1>{_e(doc['title'])}</h1>
  <div class="rule"></div>
  <div class="sub">{_e(meta.get('方法') or '')}{('　·　' + _e(meta['占期'])) if meta.get('占期') else ''}</div>
  {f'<p class="stand">问事：{_e(ask)}</p>' if ask else ''}
  <div class="kpis">{kpi_html}</div>
</section>
{f'<table>{mrows}</table>' if mrows else ''}""")

    if doc["facts"]:
        rows = "".join(f"<tr><th>{_e(f['name'])}</th><td>{_e(f['value'])}</td></tr>"
                       for f in doc["facts"])
        parts.append(f"<h2>盘面事实</h2><table>{rows}</table>")
    if doc.get("diagram"):
        dg = doc["diagram"]
        parts.append(f'<style>{dg.get("css", "")}</style>'
                     f'<div class="pan-diagram">{dg.get("html", "")}</div>')

    parts.append("<h2>原文依据</h2>")
    if doc["quotes"]:
        for q in doc["quotes"]:
            if q["quote"]:
                parts.append(f'<blockquote class="quote">「{_e(q["quote"])}」'
                             f'<cite>——{_e(q["book"])}</cite></blockquote>')
            else:
                parts.append(f'<p class="ev">出处：{_e(q["book"])}（未附原句，按书名回查）</p>')
    else:
        parts.append('<p class="ev">本次断语依断法规则推演，未直接引用典籍原句。</p>')

    if doc["segments"]:
        parts.append("<h2>分段推理</h2>")
        for s in doc["segments"]:
            cls = _VERDICT_CLASS.get(s["verdict"], "zhong")
            parts.append(f'<div class="seg"><b>{_e(s["name"])}</b>'
                         f'<span class="tag {cls}">{_e(s["verdict"])}</span><br>'
                         f'{_e(s["detail"])}</div>')

    parts.append("<h2>断语与依据</h2>")
    for i, c in enumerate(doc["claims"], 1):
        parts.append(f'<div class="card"><b>{i}.</b> {_e(c["text"])}<br>'
                     f'<span class="ev">依据：{_e(c["evidence"])}　'
                     f'置信度：{_e(c["confidence"])}</span></div>')
    if doc["conflict"]:
        parts.append('<div class="warn">⚠ 两法结论相反，已降级为「信号冲突，仅供参考」。</div>')

    parts.append(f"<h2>应期</h2><p>{_e(doc['timing'])}"
                 f"{('（' + _e(doc['timing_note']) + '）') if doc['timing_note'] else ''}</p>")

    parts.append("<h2>趋吉避凶</h2><ul>"
                 f"<li><b>趋吉</b>：{_e(doc['qu'] or '—')}</li>"
                 f"<li><b>避凶</b>：{_e(doc['bi'] or '—')}</li></ul>")

    parts.append("<h2>白话解读</h2><ul>"
                 f"<li><b>术语解读</b>：{_e(doc['shuyu'] or '—')}</li>"
                 f"<li><b>问事解读</b>：{_e(doc['wenshi'] or '—')}</li></ul>")

    if doc.get("limitation"):
        parts.append(f'<h2>边界（不得往哪推断）</h2><p class="ev">{_e(doc["limitation"])}</p>')

    if doc["step"]:
        parts.append(f'<h2>今日可行的一小步</h2><div class="step">{_e(doc["step"])}</div>')

    parts.append("<h2>免责声明</h2>")
    parts.append(f"<footer>{_e(doc['disclaimer'])}</footer>")

    if doc.get("raw"):
        parts.append('<details class="trace"><summary>附录：原始分析（校验信息）</summary>'
                     '<p class="ev">本节保留未降噪的原始字段与证据定位，供复核；'
                     '对外正文以上文为准，内容一字未删。</p><ol>')
        for c in doc["raw"].get("claims") or []:
            if not isinstance(c, dict):
                continue
            evs = "；".join(
                f'{_e(ev.get("type"))}:{_e(ev.get("ref"))}'
                + (f'（quote={_e(ev.get("quote"))}）' if ev.get("quote") else "")
                for ev in (c.get("evidence") or []) if isinstance(ev, dict))
            parts.append(f'<li>{_e(c.get("text"))}<br><span class="ev">证据：{evs}'
                         f'　置信度：{_e(c.get("confidence"))}</span></li>')
        parts.append("</ol></details>")
    parts.append('<div class="wm">传统文化研习</div>')
    parts.append("</div></body></html>")
    return "".join(parts)


def check_sections(md, html=None):
    """结构完整性：六段必须齐全（只增不减）。返回缺失列表。"""
    miss = [s for s in REQUIRED_SECTIONS if s not in md]
    if html is not None:
        miss += [f"html:{s}" for s in REQUIRED_SECTIONS if s not in html]
    return miss


def write(doc, out_prefix):
    """写出 md + html，返回 (md_path, html_path)。缺段直接拒绝（不产出残缺报告）。"""
    md_text, html_text = to_md(doc), to_html(doc)
    miss = check_sections(md_text, html_text)
    if miss:
        raise ValueError("报告缺段，拒绝产出：" + "、".join(miss))
    d = os.path.dirname(os.path.abspath(out_prefix))
    if d and not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)
    md_path, html_path = out_prefix + ".md", out_prefix + ".html"
    with open(md_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(md_text)
    with open(html_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(html_text)
    return md_path, html_path


def _strip_appendix(text):
    """附录「原始分析」是给人复核的，允许含内部标识；泄漏检查只看正文。"""
    for m in ("## 附录：原始分析", "<details class=\"trace\"", "<h2>附录：原始分析"):
        i = (text or "").find(m)
        if i >= 0:
            return text[:i]
    return text or ""


def leakage(doc):
    """渲染后自检：正文（不含附录）里不该再有内部标识。返回命中列表。"""
    from gate import review
    hits = []
    for name, text in (("md", to_md(doc)), ("html", to_html(doc))):
        for h in review.leakage(_strip_appendix(text)):
            hits.append(f"{name}:{h['kind']}「{h['match']}」")
    return hits


def _default_out_dir():
    """默认产出目录：Windows 下 `d:/卜算01/workplace/report`，其余平台 `./reports`。"""
    env = os.environ.get("YAOHU_OUT_DIR", "").strip()
    if env:
        return env
    if os.name == "nt" and os.path.isdir("d:/卜算01"):
        return "d:/卜算01/workplace/report"
    return "reports"


def _safe_name(s):
    return re.sub(r'[\\/:*?"<>|\s]+', "_", str(s or "报告")).strip("_") or "报告"


def main(argv):
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    import argparse
    ap = argparse.ArgumentParser(description="断卦报告渲染：Markdown + 自包含 HTML")
    ap.add_argument("--payload", required=True, help="duan-v1 结构化断语 JSON")
    ap.add_argument("--pan", default=None, help="盘面事实层 JSON（可选，用于回查证据）")
    ap.add_argument("--method", default=None, help="术法名（用于推理链）")
    ap.add_argument("--chain", action="store_true", help="按 --method 跑分段推理链并写入报告")
    ap.add_argument("--embed-pan", action="store_true", help="把盘图（SVG/九宫格）内联进 HTML")
    ap.add_argument("--no-raw", action="store_true",
                    help="不附「原始分析」附录（默认附，保证原始内容一字不丢）")
    ap.add_argument("--out", default=None,
                    help="输出前缀（生成 .md 与 .html）；默认写 d:/卜算01/workplace/report/<方法_时间>，"
                         "可用 YAOHU_OUT_DIR 改目录")
    ap.add_argument("--strict", action="store_true", help="先过结构化 gate，不过则不出报告")
    a = ap.parse_args(argv)

    with open(a.payload, encoding="utf-8") as f:
        payload = json.load(f)
    pan = None
    if a.pan:
        with open(a.pan, encoding="utf-8") as f:
            pan = json.load(f)

    if a.strict:
        from gate import review
        r = review.review_structured(payload, pan_json=pan)
        if not r["pass"]:
            print("质检未通过，拒绝出报告：")
            for i in r["issues"]:
                print(f"  - [{i['id']}] {i['detail']}")
            return 1

    chain = None
    if a.chain and a.method:
        from judge import reasoning_chain
        chain = reasoning_chain.run(a.method, pan or {})

    diagram = pan_diagram(a.method, pan) if (a.embed_pan and a.method) else None
    if a.embed_pan and a.method and diagram is None:
        print(f"⚠ {a.method} 暂无盘图可嵌（仅 梅花/六爻/奇门/大六壬/太乙/紫微 有）")

    doc = build(payload, pan=pan, chain=chain, diagram=diagram,
                include_raw=not a.no_raw,
                meta={"方法": a.method} if a.method else None)
    hits = leakage(doc)
    prefix = a.out
    if not prefix:
        base = _default_out_dir()
        os.makedirs(base, exist_ok=True)
        name = _safe_name(f"{doc['meta'].get('方法', '报告')}"
                          f"_{_dt.datetime.now().strftime('%Y%m%d_%H%M')}")
        prefix = os.path.join(base, name)
    md_path, html_path = write(doc, prefix)
    print(f"已生成：\n  {md_path}\n  {html_path}")
    if hits:
        print("⚠ 渲染后仍检出内部标识（应从 payload 清掉）：")
        for h in hits[:5]:
            print("  - " + h)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
