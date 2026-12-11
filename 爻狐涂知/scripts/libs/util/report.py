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
import base64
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

    for s in payload.get("segments") or []:
        if isinstance(s, dict) and s.get("name"):
            segs.append({"name": _public(s.get("name", "")),
                         "verdict": s.get("verdict", "中"),
                         "detail": _public(s.get("detail", ""))})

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
            "matrix": payload.get("matrix") or {},
            "shijia": payload.get("shijia") or [],
            "holding": payload.get("holding") or {},
            "buy": payload.get("buy") or {},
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
        "matrix": _matrix(payload.get("matrix")),
        "shijia": _shijia(payload.get("shijia")),
        "holding": _pair(payload.get("holding"), ("适配", "不宜")),
        "buy": _buy(payload.get("buy")),
        "intro": _intro(payload.get("intro")),
        "highlights": _highlights(payload.get("highlights")),
        "terms": _terms(payload.get("terms")),
        "source_sections": payload.get("source_sections") or [],
        "raw": raw,
        "disclaimer": _public(payload.get("disclaimer") or DISCLAIMER_DEFAULT) or DISCLAIMER_DEFAULT,
    }


# ==================== 时间窗矩阵 / 术法分工（投资占验专用扩展） ====================

# 矩阵列：档位 / 方向 / 评级·强度 / 置信 / 关键节点（5 列，窄屏也放得下）
_MATRIX_COLS = ("档位", "方向", "评级·强度", "置信", "关键节点")


def _matrix(m):
    """时间窗矩阵：一档一行。缺 windows 时返回 None（其它术法报告不受影响）。"""
    if not isinstance(m, dict):
        return None
    rows = []
    for w in m.get("windows") or []:
        if not isinstance(w, dict):
            continue
        rows.append({
            "档": _public(w.get("档", "")),
            "方向": _public(w.get("方向", "")),
            "评级": _public(w.get("评级", "")),
            "强度": _public(w.get("强度", "")),
            "置信": _public(w.get("置信", "")),
            "节点": _public(w.get("节点", "")),
            "降级": bool(w.get("降级")),
            "六爻": _public(w.get("六爻", "")),
            "梅花": _public(w.get("梅花", "")),
            "断": _public(w.get("断", "")),
            "白话": _public(w.get("白话", "")),
            "术断": [{"术": _public(x.get("术", "")), "方向": _public(x.get("方向", "")),
                      "依据": _public(x.get("依据", ""))}
                     for x in (w.get("术断") or []) if isinstance(x, dict)],
            "风险": [{"信号": _public(x.get("信号", "")), "级别": _public(x.get("级别", "")),
                      "说明": _public(x.get("说明", ""))}
                     for x in (w.get("风险") or []) if isinstance(x, dict)],
            "数据": _public(w.get("数据", "")),
        })
    if not rows:
        return None
    return {"note": _public(m.get("note", "")), "rows": rows}


def _shijia(sj):
    """时家四术：术 / 立盘 / 负责档 / 方向 / 断。"""
    out = []
    for x in sj or []:
        if not isinstance(x, dict):
            continue
        out.append({"术": _public(x.get("术", "")), "盘": _public(x.get("盘", "")),
                    "覆盖": _public(x.get("覆盖", "")), "方向": _public(x.get("方向", "")),
                    "断": _public(x.get("断", "")), "角色": _public(x.get("角色", ""))})
    return out


def _pair(d, keys):
    if not isinstance(d, dict):
        return None
    out = {k: _public(d.get(k, "")) for k in keys}
    return out if any(out.values()) else None


def _buy(d):
    if not isinstance(d, dict):
        return None
    can = [_public(x) for x in (d.get("能回答") or []) if str(x).strip()]
    cannot = _public(d.get("不能回答", ""))
    return {"能回答": can, "不能回答": cannot} if (can or cannot) else None


def _intro(d):
    """「投资占卜（白话版）」章节：先讲清术法逻辑，再让人看数据。"""
    if not isinstance(d, dict) or not (d.get("lead") or d.get("blocks")):
        return None
    return {
        "lead": _public(d.get("lead", "")),
        "blocks": [{"h": _public(b.get("h", "")), "p": _public(b.get("p", ""))}
                   for b in (d.get("blocks") or []) if isinstance(b, dict)],
        "table": [{"术": _public(x.get("术", "")), "白话": _public(x.get("白话", "")),
                   "档": _public(x.get("档", ""))}
                  for x in (d.get("table") or []) if isinstance(x, dict)],
        "howto": [_public(x) for x in (d.get("howto") or []) if str(x).strip()],
    }


def _highlights(lst):
    """「三句话看懂」：给不想读长文的人一个入口，但不能代替正文。"""
    out = [_public(x) for x in (lst or []) if str(x).strip()]
    return out[:5] or None


def _terms(lst):
    """术语小抄：术语 → 白话 → 盘上取值。只解释本盘真出现的术语。"""
    out = []
    for x in lst or []:
        if not isinstance(x, dict):
            continue
        t = {"词": _public(x.get("词", "")), "义": _public(x.get("义", "")),
             "盘": _public(x.get("盘", ""))}
        if t["词"] and t["义"]:
            out.append(t)
    return out or None


def _source_title(sec):
    return {"facts": "盘面事实", "summary": "一眼摘要", "timing": "应期",
            "actions": "趋吉避凶", "quotes": "原文依据", "baihua": "白话解读"}.get(
                sec.get("role"), sec.get("title") or "专题分析")


def _report_label(value):
    return re.sub(r"^[\s◈◆◇⚡⚠🔬💡🧭🎨💼🔢🎁🍵]+", "", _public(value)).rstrip("：:")


def _md_cell(value):
    return _public(value).replace("|", "\\|").replace("\n", " ")


def _source_blocks_md(blocks):
    """把适配器解析出的数据块渲染成报告组件，而不是回贴原始文本。"""
    out = []
    for b in blocks or []:
        typ = b.get("type")
        if typ == "meta_grid":
            out.extend(["| 项目 | 内容 |", "|---|---|"])
            for x in b.get("items") or []:
                out.append(f"| {_md_cell(x['label'])} | {_md_cell(x['value'])} |")
            out.append("")
        elif typ == "bazi_chart":
            pillars = b.get("pillars") or []
            out.append("| 项目 | " + " | ".join(_md_cell(p["label"]) for p in pillars) + " |")
            out.append("|---|" + "---|" * len(pillars))
            out.append("| 干支 | " + " | ".join(_md_cell(p["ganzi"]) for p in pillars) + " |")
            for key, label in (("shishen", "十神"), ("wuxing", "五行"),
                               ("hidden", "藏干十神"), ("nayin", "纳音"),
                               ("dishi", "地势"), ("kongwang", "空亡")):
                if any(p.get(key) for p in pillars):
                    out.append(f"| {label} | " + " | ".join(_md_cell(p.get(key, "")) for p in pillars) + " |")
            for key, value in b.get("extra_rows") or []:
                out.append(f"| {_md_cell(key)} | " + " | ".join([_md_cell(value)] + [""] * (len(pillars) - 1)) + " |")
            out.append("")
        elif typ == "meters":
            out.extend([f"### {_report_label(b.get('title'))}", "", "| 五行 | 力量 |", "|---|---|"])
            for x in b.get("items") or []:
                out.append(f"| {_md_cell(x['label'])} | {x['value']:.1f}% |")
            out.append("")
        elif typ == "card_group":
            out.extend([f"### {_report_label(b.get('title'))}", ""])
            for x in b.get("items") or []:
                verdict = f"〔{x['verdict']}〕" if x.get("verdict") else ""
                meta = f" {x['meta']}" if x.get("meta") else ""
                desc = f" — {x['desc']}" if x.get("desc") else ""
                out.append(f"- **{_public(x['title'])}**{verdict}{meta}{desc}")
            out.append("")
        elif typ == "notice":
            out.extend([f"### {_report_label(b.get('title'))}", ""])
            if b.get("text"):
                out.extend([_public(b["text"]), ""])
            out.extend([f"- {_public(x)}" for x in b.get("items") or []])
            out.append("")
        elif typ == "luck_cycle":
            out.extend([f"### {_report_label(b.get('title'))}", "",
                        " → ".join(_public(x) for x in b.get("items") or []), ""])
        elif typ == "reasoning":
            out.append(f"**综合结论：{_public(b.get('verdict') or '中')}**")
            out.append("")
            out.extend(["| 推理项 | 判定 | 依据 |", "|---|---|---|"])
            for x in b.get("items") or []:
                out.append(f"| {_md_cell(x['label'])} | {_md_cell(x['verdict'])} | {_md_cell(x['detail'])} |")
            out.append("")
            for note in b.get("notes") or []:
                out.extend([_public(note), ""])
        elif typ == "summary_lead":
            out.extend([f"**{_public(b.get('text'))}**", ""])
        elif typ == "summary_cards":
            out.extend(["| 摘要项 | 结论 |", "|---|---|"])
            for x in b.get("items") or []:
                out.append(f"| {_md_cell(x['label'])} | {_md_cell(x['value'])} |")
            out.append("")
        elif typ == "score_grid":
            out.extend(["| 旺衰维度 | 得分 | 依据 |", "|---|---|---|"])
            for x in b.get("items") or []:
                out.append(f"| {_md_cell(x['label'])} | {_md_cell(x['score'])} | {_md_cell(x['hint'])} |")
            out.append("")
        elif typ == "chain":
            for idx, item in enumerate(b.get("items") or [], 1):
                out.append(f"{idx}. {_public(item)}")
            out.append("")
        elif typ == "subheading":
            out.extend([f"### {_public(b.get('text'))}", ""])
        elif typ == "rows":
            out.extend(["| 项目 | 内容 |", "|---|---|"])
            for row in b.get("rows") or []:
                out.append(f"| {_md_cell(_report_label(row[0]))} | {_md_cell(row[1])} |")
            out.append("")
        elif typ == "matrix":
            rows = b.get("rows") or []
            width = max((len(r) for r in rows), default=0)
            if width:
                normalized = [list(r) + [""] * (width - len(r)) for r in rows]
                head = normalized[0] if b.get("header") else ["项目"] + [f"内容{i}" for i in range(1, width)]
                body = normalized[1:] if b.get("header") else normalized
                out.append("| " + " | ".join(_md_cell(x) for x in head) + " |")
                out.append("|" + "---|" * width)
                for row in body:
                    out.append("| " + " | ".join(_md_cell(x) for x in row) + " |")
                out.append("")
        elif typ == "list":
            out.extend([f"- {_public(x)}" for x in b.get("items") or []])
            out.append("")
        elif typ == "quote":
            out.append(f"> **【{_public(b.get('verdict'))}】**「{_public(b.get('text'))}」  ")
            out.append(f"> ——《{_public(b.get('book'))}》")
            out.append("")
        elif typ == "data":
            out.extend(["<details><summary>校验数据</summary>", "", "```text",
                        str(b.get("text") or ""), "```", "", "</details>", ""])
        else:
            out.extend([_public(b.get("text")), ""])
    return "\n".join(out).strip("\n")


def _source_blocks_html(blocks):
    """与 Markdown 共用结构化块，生成表格、列表、引文和专题正文。"""
    out = []
    for b in blocks or []:
        typ = b.get("type")
        if typ == "meta_grid":
            cells = "".join(f'<div class="meta-cell"><span class="k">{_e(_report_label(x["label"]))}</span>'
                            f'<span class="v">{_e(_public(x["value"]))}</span></div>'
                            for x in b.get("items") or [])
            out.append(f'<div class="meta-grid">{cells}</div>')
        elif typ == "bazi_chart":
            pillars = []
            for p in b.get("pillars") or []:
                shishen = f'<div class="shishen">{_e(p.get("shishen"))}</div>' if p.get("shishen") else ""
                wuxing = f'<div class="wuxing">{_e(p.get("wuxing"))}</div>' if p.get("wuxing") else ""
                hidden = f'<div class="cang">{_e(_public(p.get("hidden")))}</div>' if p.get("hidden") else ""
                details = " · ".join(_e(p.get(k)) for k in ("nayin", "dishi", "kongwang") if p.get(k))
                detail_html = f'<div class="pillar-meta">{details}</div>' if details else ""
                pillars.append(f'<div class="natal-pillar"><div class="pillar-label">{_e(p["label"])}</div>'
                               f'{shishen}<div class="ganzhi">{_e(p["ganzi"])}</div>{wuxing}{hidden}{detail_html}</div>')
            extras = "".join(f'<div class="natal-extra"><b>{_e(_report_label(k))}</b>'
                             f'<span>{_e(_public(v))}</span></div>' for k, v in b.get("extra_rows") or [])
            extra_html = f'<div class="natal-extras">{extras}</div>' if extras else ""
            out.append(f'<div class="natal-chart">{"".join(pillars)}</div>' + extra_html)
        elif typ == "meters":
            meters = []
            for x in b.get("items") or []:
                value = max(0.0, min(100.0, float(x["value"])))
                meters.append(f'<div class="meter"><div class="meter-head"><b>{_e(x["label"])}</b>'
                              f'<span>{value:.1f}%</span></div><div class="meter-track">'
                              f'<span class="meter-fill" style="width:{value:.1f}%"></span></div></div>')
            out.append(f'<div class="meter-block"><h3>{_e(_report_label(b.get("title")))}</h3>'
                       f'<div class="meter-grid">{"".join(meters)}</div></div>')
        elif typ == "card_group":
            items = []
            for x in b.get("items") or []:
                verdict = x.get("verdict") or ""
                badge = f'<span class="feature-badge {_VERDICT_CLASS.get(verdict, "zhong")}">{_e(verdict)}</span>' if verdict else ""
                meta = f'<span class="meta">{_e(x.get("meta"))}</span>' if x.get("meta") else ""
                desc = f'<p>{_e(_public(x.get("desc")))}</p>' if x.get("desc") else ""
                items.append(f'<article class="feature-item"><header><strong>{_e(_public(x["title"]))}</strong>'
                             f'{badge}{meta}</header>{desc}</article>')
            out.append(f'<section class="feature-group"><h3>{_e(_report_label(b.get("title")))}</h3>'
                       f'<div class="feature-items">{"".join(items)}</div></section>')
        elif typ == "notice":
            text = f'<p>{_e(_public(b.get("text")))}</p>' if b.get("text") else ""
            items = "".join(f"<li>{_e(_public(x))}</li>" for x in b.get("items") or [])
            list_html = f"<ul>{items}</ul>" if items else ""
            out.append(f'<aside class="notice"><h3>{_e(_report_label(b.get("title")))}</h3>'
                       f'{text}{list_html}</aside>')
        elif typ == "luck_cycle":
            items = "".join(f"<span>{_e(_public(x))}</span>" for x in b.get("items") or [])
            out.append(f'<div class="luck-block"><h3>{_e(_report_label(b.get("title")))}</h3>'
                       f'<div class="luck-cycle">{items}</div></div>')
        elif typ == "reasoning":
            verdict = b.get("verdict") or "中"
            items = "".join(f'<article class="reasoning-item"><header><b>{_e(_public(x["label"]))}</b>'
                            f'<span class="tag {_VERDICT_CLASS.get(x["verdict"], "zhong")}">{_e(x["verdict"])}</span>'
                            f'</header><p>{_e(_public(x["detail"]))}</p></article>'
                            for x in b.get("items") or [])
            notes = "".join(f'<p>{_e(_public(x))}</p>' for x in b.get("notes") or [])
            out.append(f'<section class="reasoning-panel"><div class="reasoning-head"><b>综合结论</b>'
                       f'<span>{_e(verdict)}</span></div><div class="reasoning-items">{items}</div>'
                       f'<div class="reasoning-notes">{notes}</div></section>')
        elif typ == "summary_lead":
            out.append(f'<div class="summary-lead">{_e(_public(b.get("text")))}</div>')
        elif typ == "summary_cards":
            cards = "".join(f'<div class="summary-card"><span class="k">{_e(_report_label(x["label"]))}</span>'
                            f'<span class="v">{_e(_public(x["value"]))}</span></div>'
                            for x in b.get("items") or [])
            out.append(f'<div class="summary-grid">{cards}</div>')
        elif typ == "score_grid":
            cards = "".join(f'<div class="score-card"><header><b>{_e(x["label"])}</b>'
                            f'<span>{_e(x["score"])}</span></header><p>{_e(_public(x["hint"]))}</p></div>'
                            for x in b.get("items") or [])
            out.append(f'<div class="score-grid">{cards}</div>')
        elif typ == "chain":
            steps = "".join(f'<div class="chain-step"><span class="chain-index">{idx:02d}</span>'
                            f'<span class="chain-text">{_e(_public(item))}</span></div>'
                            for idx, item in enumerate(b.get("items") or [], 1))
            out.append(f'<div class="chain-flow">{steps}</div>')
        elif typ == "subheading":
            out.append(f'<h3 class="source-sub">{_e(_report_label(b.get("text")))}</h3>')
        elif typ == "rows":
            rows = "".join(f"<tr><th>{_e(_report_label(r[0]))}</th><td>{_e(_public(r[1]))}</td></tr>"
                           for r in b.get("rows") or [])
            out.append(f'<table class="source-table">{rows}</table>')
        elif typ == "matrix":
            rows = b.get("rows") or []
            width = max((len(r) for r in rows), default=0)
            normalized = [list(r) + [""] * (width - len(r)) for r in rows]
            if not width:
                continue
            head = normalized[0] if b.get("header") else ["项目"] + [f"内容{i}" for i in range(1, width)]
            body = normalized[1:] if b.get("header") else normalized
            thead = "<thead><tr>" + "".join(f"<th>{_e(_report_label(x))}</th>" for x in head) + "</tr></thead>"
            tbody = "<tbody>" + "".join(
                "<tr>" + "".join(f"<td>{_e(_public(x))}</td>" for x in row) + "</tr>"
                for row in body) + "</tbody>"
            out.append(f'<table class="source-table">{thead}{tbody}</table>')
        elif typ == "list":
            items = "".join(f"<li>{_e(_public(x))}</li>" for x in b.get("items") or [])
            out.append(f"<ul>{items}</ul>")
        elif typ == "quote":
            verdict = _e(_public(b.get("verdict")))
            out.append(f'<blockquote class="quote"><b>【{verdict}】</b> '
                       f'「{_e(_public(b.get("text")))}」'
                       f'<cite>——《{_e(_public(b.get("book")))}》</cite></blockquote>')
        elif typ == "data":
            out.append(f'<details class="source-data"><summary>校验数据</summary>'
                       f'<pre>{_e(b.get("text"))}</pre></details>')
        else:
            out.append(f'<p class="source-p">{_e(_public(b.get("text")))}</p>')
    return "".join(out)



# ==================== 盘图嵌入 ====================

# 术法 → (htmlpan 函数名, 取参函数)。只收 htmlpan 已有盘图的术；其余返回 None。
_PAN_FUNCS = {
    "梅花": ("meihua_html", lambda pan: (pan,)),
    "六爻": ("liuyao_html", lambda pan: (pan.get("装卦") or {}, pan.get("本卦"),
                                     pan.get("变卦"), pan.get("动爻") or [])),
    "奇门": ("qimen_html", lambda pan: (pan.get("時家奇門") or pan.get("时家奇门") or {},)),
    "大六壬": ("liuren_html", lambda pan: (pan,)),
    "小六壬": ("xiaoliuren_html", lambda pan: (pan,)),
    "金口诀": ("jinkoujue_html", lambda pan: (pan,)),
    "七政四余": ("qizheng_html", lambda pan: (pan,)),
    "择日": ("zeri_html", lambda pan: (pan,)),
    "风水": ("fengshui_html", lambda pan: (pan,)),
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

_CN_NUM = ["一", "二", "三", "四", "五", "六", "七", "八", "九", "十",
           "十一", "十二", "十三", "十四", "十五", "十六", "十七", "十八",
           "十九", "二十", "二十一", "二十二"]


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

    n = [0]

    def sec(title):
        """段落序号自增：新增投资占验的矩阵/逐窗/术法段后，后面的序号自动顺延。"""
        n[0] += 1
        cn = _CN_NUM[n[0] - 1] if n[0] <= len(_CN_NUM) else str(n[0])
        L.append(f"## {cn}、{title}\n")

    it = doc.get("intro")
    source = doc.get("source_sections") or []
    source_roles = {s.get("role") for s in source}
    if it:
        sec("投资占卜（白话版）")
        if it["lead"]:
            L.append(it["lead"] + "\n")
        for b in it["blocks"]:
            L.append(f"### {b['h']}\n")
            L.append(b["p"] + "\n")
        if it["table"]:
            L.append("| 术法 | 它像什么 | 管哪几档 |")
            L.append("|---|---|---|")
            for x in it["table"]:
                L.append(f"| {x['术']} | {x['白话']} | {x['档']} |")
            L.append("")
        if it["howto"]:
            L.append("**怎么读这份报告**\n")
            for i, x in enumerate(it["howto"], 1):
                L.append(f"{i}. {x}")
            L.append("")

    if doc["facts"] and not source:
        sec("盘面事实")
        L.append("| 字段 | 值 |\n|---|---|")
        for f in doc["facts"]:
            L.append(f"| {f['name']} | {f['value']} |")
        if doc.get("diagram"):
            L.append("")
            L.append(_MD_PAN_NOTE)
        L.append("")

    if doc.get("highlights") and not source:
        sec("三句话看懂")
        for i, x in enumerate(doc["highlights"], 1):
            L.append(f"{i}. {x}")
        L.append("")

    for source_sec in source:
        sec(_source_title(source_sec))
        L.append(_source_blocks_md(source_sec.get("blocks")))
        if source_sec.get("role") == "facts" and doc.get("diagram"):
            L.extend(["", _MD_PAN_NOTE])
        L.append("")

    mt = doc.get("matrix")
    if mt:
        sec("时间窗矩阵")
        if mt["note"]:
            L.append(mt["note"] + "\n")
        L.append("| " + " | ".join(_MATRIX_COLS) + " |")
        L.append("|" + "---|" * len(_MATRIX_COLS))
        for r in mt["rows"]:
            d = r["方向"] + ("（降级）" if r["降级"] else "")
            L.append(f"| {r['档']} | {d} | {r['评级']}·{r['强度']} | {r['置信']} | {r['节点']} |")
        L.append("")
        sec("逐窗解读")
        for r in mt["rows"]:
            L.append(f"### {r['档']}：{r['方向']}（{r['评级']} · 强度{r['强度']} · 置信{r['置信']}）")
            L.append("")
            if r["断"]:
                L.append(r["断"])
                L.append("")
            for x in r["术断"]:
                L.append(f"- **{x['术']}**（{x['方向']}）：{x['依据']}")
            if r["六爻"] or r["梅花"]:
                L.append(f"- 卦象：六爻 {r['六爻']}；梅花 {r['梅花']}")
            if r["数据"]:
                L.append(f"- 事实对照：{r['数据']}")
            if r["白话"]:
                L.append(f"- 白话：{r['白话']}")
            L.append("")

    if doc.get("shijia"):
        sec("时家五术（分工与断语）")
        L.append("| 术法 | 负责档位 | 盘 | 方向 | 断语 |")
        L.append("|---|---|---|---|---|")
        for s in doc["shijia"]:
            L.append(f"| {s['术']} | {s['覆盖']} | {s['盘']} | {s['方向']} | {s['断']} |")
        L.append("")
        for s in doc["shijia"]:
            if s["角色"]:
                L.append(f"- **{s['术']}**：{s['角色']}")
        L.append("")

    if doc.get("terms"):
        sec("术语小抄")
        L.append("| 术语 | 白话解释 | 本盘取值 |")
        L.append("|---|---|---|")
        for t in doc["terms"]:
            L.append(f"| {t['词']} | {t['义']} | {t['盘'] or '—'} |")
        L.append("")

    if "quotes" not in source_roles:
        sec("原文依据")
        if doc["quotes"]:
            for q in doc["quotes"]:
                if q["quote"]:
                    L.append(f"- 「{q['quote']}」——{q['book']}")
                else:
                    L.append(f"- 出处：{q['book']}（未附原句，按书名回查）")
        else:
            L.append("- 本次断语依断法规则推演，未直接引用典籍原句。")
        L.append("")

    if doc["segments"] and not source:
        sec("分段推理")
        for s in doc["segments"]:
            L.append(f"- **{s['name']}（{s['verdict']}）**：{s['detail']}")
        L.append("")

    if not source:
        sec("断语与依据")
        for i, c in enumerate(doc["claims"], 1):
            L.append(f"{i}. {c['text']}")
            L.append(f"   - 依据：{c['evidence']}　置信度：{c['confidence']}")
        if doc["conflict"]:
            L.append("\n> ⚠ 两法结论相反，已降级为「信号冲突，仅供参考」。")
        L.append("")

    if "timing" not in source_roles:
        sec("应期")
        L.append(doc["timing"] + (f"（{doc['timing_note']}）" if doc["timing_note"] else ""))
        L.append("")

    if doc.get("buy") or doc.get("holding"):
        sec("该不该买（口径拆解）")
        if doc.get("buy"):
            L.append("术数能回答的：\n")
            for x in doc["buy"]["能回答"]:
                L.append(f"- {x}")
            L.append("")
            if doc["buy"]["不能回答"]:
                L.append(f"> ⚠ 术数不能回答的：{doc['buy']['不能回答']}\n")
        if doc.get("holding"):
            L.append(f"- **适配持有期**：{doc['holding'].get('适配', '—')}")
            L.append(f"- **不宜**：{doc['holding'].get('不宜', '—')}")
            L.append("")

    if "actions" not in source_roles:
        sec("趋吉避凶")
        L.append(f"- 趋吉：{doc['qu'] or '—'}")
        L.append(f"- 避凶：{doc['bi'] or '—'}")
        L.append("")

    if "baihua" not in source_roles:
        sec("白话解读")
        L.append(f"- 术语解读：{doc['shuyu'] or '—'}")
        L.append(f"- 问事解读：{doc['wenshi'] or '—'}")
        L.append("")

    if doc.get("limitation"):
        sec("边界（不得往哪推断）")
        L.append(doc["limitation"])
        L.append("")

    if doc["step"]:
        sec("今日可行的一小步")
        L.append(doc["step"])
        L.append("")

    sec("免责声明")
    L.append(f"> {doc['disclaimer']}")
    L.append("")

    if doc.get("raw") and not source:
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
        mx = doc["raw"].get("matrix") or {}
        if isinstance(mx, dict) and mx.get("windows"):
            L.append("### 附录·时间窗矩阵原始字段\n")
            for w in mx["windows"]:
                if not isinstance(w, dict):
                    continue
                L.append(f"- {w.get('档', '')}：方向 {w.get('方向', '')}｜评级 {w.get('评级', '')}"
                         f"｜强度 {w.get('强度', '')}｜置信 {w.get('置信', '')}"
                         f"｜节点 {w.get('节点', '')}")
            L.append("")
    return "\n".join(L)



# ==================== HTML ====================

_CSS = """:root{--ink:#1F2A37;--ink2:#3A4753;--muted:#6B7885;--faint:#9AA3AC;
--line:#E6DFD0;--line2:#D3C9B6;--fox:#E8833A;--fox-deep:#C9641E;--fox-soft:#FBEBDD;
--jade:#9DD3BE;--jade-deep:#2F7F6B;--jade-soft:#EEF7F2;--cinnabar:#C0392B;
--paper:#FDFBF6;--card:#FFFFFF;--drop:#EFE6D6;
--serif:"Source Han Serif SC","Noto Serif SC","Songti SC","STSong",SimSun,serif;
--sans:"Source Han Sans SC","Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif;
--num:"JetBrains Mono","SF Mono",ui-monospace,Consolas,monospace;}
*{box-sizing:border-box}
html,body{margin:0;padding:0}
body{background:#EDE7DB;color:var(--ink);font:10pt/1.9 var(--sans);
-webkit-font-smoothing:antialiased;font-feature-settings:"tnum" 1,"pnum" 1;counter-reset:sec;}
.page{width:210mm;min-height:297mm;margin:0 auto 10mm;position:relative;padding:18mm 17mm 20mm;
background:var(--paper);
background-image:radial-gradient(rgba(31,42,55,.032) 1px,transparent 1px);
background-size:3.6mm 3.6mm;
box-shadow:0 14px 38px rgba(20,31,42,.12);}
@media screen and (max-width:900px){.page{width:100%;min-height:0;padding:20px 16px 32px;
background-size:3mm 3mm;box-shadow:0 6px 18px rgba(20,31,42,.10)}}
.cover{border-bottom:1.4pt dotted var(--line2);padding-bottom:9mm;margin-bottom:8mm}
.cover .top{display:flex;align-items:center;justify-content:space-between;gap:6mm}
.logo{display:flex;align-items:center;gap:3mm}
.logo-mark{width:28mm;height:28mm;flex:0 0 28mm;overflow:visible;background:transparent}
.logo-mark img{display:block;width:100%;height:100%;object-fit:contain;mix-blend-mode:multiply}
.logo-word .bw{font-family:var(--serif);font-size:15.5pt;font-weight:700;letter-spacing:.22em;line-height:1.05}
.logo-word .bs{font-size:6.4pt;color:var(--fox-deep);letter-spacing:.3em;margin-top:1.4mm;font-weight:600}
.logo-seal{width:7.6mm;height:7.6mm;flex:0 0 7.6mm;margin-left:1mm}
.chip{font-size:7.2pt;letter-spacing:.2em;color:var(--ink2);border:1pt solid var(--ink);
background:#fff;padding:1.6mm 4mm;border-radius:20mm;white-space:nowrap;
box-shadow:1mm 1mm 0 var(--drop);font-weight:600}
.ck{display:inline-block;font-size:7.4pt;letter-spacing:.34em;color:var(--fox-deep);
font-weight:700;margin-top:11mm;background:var(--fox-soft);padding:1.2mm 3.2mm;border-radius:20mm}
h1{font-family:var(--serif);font-weight:700;font-size:29pt;line-height:1.26;
margin:5mm 0 0;letter-spacing:-.01em;color:var(--ink);text-wrap:balance}
.rule{width:36mm;height:3.4mm;margin:4.6mm 0 4.2mm;
background:url("data:image/svg+xml;charset=utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 200 12' preserveAspectRatio='none'%3E%3Cpath d='M3 8.5 Q 21 2.5 39 7.5 T 75 7.5 T 111 7.5 T 147 7.5 T 183 7.5' fill='none' stroke='%23E8833A' stroke-width='4' stroke-linecap='round'/%3E%3C/svg%3E")
left center/100% 100% no-repeat}
.sub{font-size:12.5pt;line-height:1.65;color:var(--ink2);font-weight:600;
font-family:var(--serif)}
.stand{font-size:9.4pt;line-height:1.95;color:var(--muted);margin:3.4mm 0 0;max-width:150mm}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:3.6mm;margin-top:9mm}
.kpi{background:var(--card);border:1pt solid var(--ink);border-radius:3mm;
padding:3.6mm 3.8mm 3.2mm;box-shadow:1.4mm 1.4mm 0 var(--drop)}
.kpi .v{font-family:var(--serif);font-size:14.5pt;font-weight:700;line-height:1.25;
letter-spacing:-.01em}
.kpi:first-child .v{color:var(--fox-deep)}
.kpi .l{font-size:7.4pt;color:var(--fox-deep);letter-spacing:.14em;margin-top:2.2mm;font-weight:700}
.kpi .s{font-size:6.8pt;color:var(--faint);margin-top:.9mm;line-height:1.5}
h2{counter-increment:sec;display:flex;align-items:center;gap:3mm;margin:10mm 0 4mm;
font-family:var(--serif);font-size:14.5pt;font-weight:700;letter-spacing:.02em;color:var(--ink)}
h2::before{content:counter(sec,decimal-leading-zero);display:inline-flex;align-items:center;
justify-content:center;width:8.4mm;height:8.4mm;flex:0 0 8.4mm;border-radius:50%;
background:var(--fox);color:#fff;font-family:var(--serif);font-size:8.6pt;font-weight:700;
letter-spacing:.02em;box-shadow:1mm 1mm 0 rgba(232,131,58,.22)}
h2::after{content:"";flex:1 1 auto;border-top:1.4pt dotted var(--line2);margin-left:1mm}
table{width:100%;border-collapse:separate;border-spacing:0;font-size:9.2pt;margin:2mm 0 4mm;
background:var(--card);border:1pt solid var(--line2);border-radius:2.6mm;overflow:hidden;
box-shadow:1.4mm 1.4mm 0 var(--drop)}
th,td{padding:2.5mm 3.4mm;text-align:left;vertical-align:top;border-bottom:1pt dotted var(--line2)}
th{width:22%;color:var(--fox-deep);font-weight:700;letter-spacing:.06em;background:var(--fox-soft)}
tr:last-child th,tr:last-child td{border-bottom:0}
ol,ul{margin:2mm 0 4mm;padding-left:6mm}
li{margin:2.6mm 0}
p{margin:0 0 3mm}
.ev{color:var(--muted);font-size:8.6pt}
.card{position:relative;background:var(--card);border:1pt solid var(--line2);
border-radius:2.6mm;padding:3.6mm 4.2mm 3.2mm 13mm;margin:0 0 3.4mm;font-size:9.6pt;
line-height:1.9;color:var(--ink);box-shadow:1.4mm 1.4mm 0 var(--drop)}
.card>b:first-child{position:absolute;left:3.6mm;top:3.4mm;width:6.6mm;height:6.6mm;
border-radius:50%;background:var(--jade);color:var(--ink);font-family:var(--serif);
font-size:9pt;font-weight:700;line-height:1;display:flex;align-items:center;justify-content:center}
.card .ev{display:block;margin-top:1.4mm}
.seg{padding:3mm 0;border-bottom:1pt dotted var(--line2);color:var(--ink2);
font-size:9.6pt;line-height:1.9}
.seg b{font-family:var(--serif);font-size:10.6pt;font-weight:700;color:var(--ink);
margin-right:2.4mm}
.seg .ev{display:block;margin-top:1.2mm}
.tag{display:inline-block;font-size:7.2pt;letter-spacing:.12em;padding:.7mm 2.6mm;
border-radius:10mm;border:.8pt solid currentColor;background:#fff;vertical-align:.5mm}
.ji{color:var(--jade-deep)}.xiong{color:var(--cinnabar)}.zhong{color:var(--muted)}
blockquote.quote{margin:3.6mm 0;padding:4mm 5.4mm;background:var(--card);
border:1pt solid var(--line2);border-left:3.4pt solid var(--fox);border-radius:0 2.6mm 2.6mm 0;
font-size:10.4pt;line-height:2;color:var(--ink);font-family:var(--serif);
box-shadow:1.4mm 1.4mm 0 var(--drop)}
blockquote.quote cite{display:block;margin-top:2.2mm;color:var(--faint);font-size:7.8pt;
font-style:normal;font-family:var(--sans);letter-spacing:.08em;text-align:right}
.warn{border:1pt solid #E3BAB1;background:#FDF1EE;color:#8C2F22;padding:3.2mm 4mm;
margin:3mm 0;font-size:9.2pt;border-radius:2mm}
.step{background:var(--jade-soft);border:1pt dashed var(--jade-deep);border-radius:2.6mm;
padding:3.6mm 4.2mm;margin:3mm 0;font-size:9.8pt;line-height:1.95}
.pan-diagram{margin:2mm 0 4mm}
/* —— 时间窗矩阵 / 逐窗解读（投资占验）——
   5 列表格用固定布局 + 百分比列宽，窄屏只收字号不横滑；逐窗卡片不拆结构。 */
table.matrix{table-layout:fixed}
table.matrix thead th{width:auto;background:var(--fox-soft);color:var(--fox-deep);
font-size:8.2pt;padding:2mm 2.4mm;text-align:left;letter-spacing:.04em}
table.matrix thead th:first-child{width:21%}
table.matrix thead th:nth-child(2){width:25%}
table.matrix thead th:nth-child(3){width:23%}
table.matrix thead th:nth-child(4){width:12%}
table.matrix thead th:nth-child(5){width:19%}
table.matrix tbody th{width:21%;background:var(--card);color:var(--ink);
font-family:var(--serif);font-size:10pt;font-weight:700}
table.matrix td{font-size:9pt;padding:2.2mm 2.4mm}
table.matrix .tag{margin:0}
/* 窄屏两行式清单：宽屏不显示，≤760px 时顶替表格 */
.matrix-m{display:none}
.matrix-m .mrow{display:flex;flex-wrap:wrap;align-items:center;gap:1.6mm;
padding:2.4mm 0;border-top:1pt solid var(--line2)}
.matrix-m .mrow:first-child{border-top:0}
.matrix-m b{font-family:var(--serif);font-size:11pt;min-width:17mm}
.matrix-m .meta{flex:1 0 100%;color:var(--ink2);font-size:8.2pt;line-height:1.7}
.win{background:var(--card);border:1pt solid var(--line2);border-radius:2.6mm;
padding:3.4mm 4mm;margin:0 0 3mm;box-shadow:1.4mm 1.4mm 0 var(--drop);
font-size:9.6pt;line-height:1.9}
.win-h{display:flex;flex-wrap:wrap;align-items:center;gap:2mm;margin-bottom:1.6mm}
.win-h b{font-family:var(--serif);font-size:12pt;font-weight:700}
.win-h .ev{margin-left:auto;font-size:8pt}
.win p{margin:0 0 1.6mm}
.win-l{margin:1mm 0 0;padding-left:4.6mm}
.win-l li{margin:1.4mm 0;color:var(--ink2)}
.win .bh{margin:2mm 0 0;padding-top:2mm;border-top:1pt dotted var(--line2);
color:var(--fox-deep);font-size:9.2pt}
.buy-ok{margin:1mm 0 3mm}
/* 「三句话看懂」：与白话章引导句同一套视觉语言，但更紧凑 */
.hl{background:var(--fox-soft);border:1pt solid var(--line2);border-left:2.4mm solid var(--fox);
border-radius:1.6mm;padding:2mm 4mm;box-shadow:1.4mm 1.4mm 0 var(--drop)}
.hl .buy-ok{margin:0;padding-left:5mm}
.hl li{margin:1.6mm 0;font-size:9.8pt;line-height:1.9}
/* 原术解析后的报告章节：所有表格沿用统一报告组件 */
.source-table th{width:24%}
.source-table td{line-height:1.85;overflow-wrap:anywhere}
.source-sub{margin:3.4mm 0 1.4mm;color:var(--fox-deep);font-family:var(--serif);
font-size:10pt;line-height:1.7}
.source-p{font-size:9.6pt;line-height:1.95;color:var(--ink2)}
.source-data{margin:2mm 0 4mm}
.source-data pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:7.8pt;line-height:1.7}
/* 语义报告组件：同一类信息拥有自己的信息层级，而非统一退化为段落 */
.meta-grid{display:grid;grid-template-columns:2fr 1.4fr .6fr;gap:2mm;margin:2mm 0 4mm}
.meta-cell{padding:2.6mm 3mm;background:var(--paper-deep);border-top:1.5pt solid var(--fox)}
.meta-cell .k,.summary-card .k{display:block;font-size:7.2pt;letter-spacing:.12em;color:var(--muted);margin-bottom:1mm}
.meta-cell .v{font-size:9.2pt;line-height:1.6;color:var(--ink)}
.natal-chart{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));margin:3mm 0 5mm;
border:1px solid var(--ink);background:var(--ink);box-shadow:1.6mm 1.6mm 0 var(--drop)}
.natal-pillar{min-width:0;padding:3mm 2mm;background:var(--paper);text-align:center}
.natal-pillar+.natal-pillar{border-left:1px solid var(--line)}
.natal-pillar .pillar-label{font-size:7.2pt;letter-spacing:.18em;color:var(--muted)}
.natal-pillar .ganzhi{font-family:var(--serif);font-size:20pt;line-height:1.4;color:var(--fox-deep);margin:1.5mm 0}
.natal-pillar .cang{font-size:7.2pt;line-height:1.65;color:var(--ink2);overflow-wrap:anywhere}
.natal-pillar .shishen{font-size:8pt;color:var(--jade-deep);margin-top:1mm}
.natal-pillar .wuxing{font-size:7.2pt;letter-spacing:.08em;color:var(--muted)}
.natal-pillar .pillar-meta{margin-top:1.5mm;padding-top:1.5mm;border-top:1px dotted var(--line2);
font-size:6.8pt;line-height:1.6;color:var(--muted)}
.natal-extras{margin:-3mm 0 5mm;border:1px solid var(--line);border-top:0;background:var(--paper-deep)}
.natal-extra{display:grid;grid-template-columns:24mm 1fr;gap:2mm;padding:1.8mm 2.4mm;font-size:7.6pt;line-height:1.7}
.natal-extra+.natal-extra{border-top:1px dotted var(--line2)}
.natal-extra b{color:var(--ink)}.natal-extra span{color:var(--ink2)}
.meter-block{margin:3mm 0 5mm;padding:3mm 3.4mm;background:var(--paper-deep);border:1px solid var(--line)}
.meter-block>h3{margin:0 0 2.5mm;font-size:9.5pt;color:var(--ink)}
.meter-grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:3mm}
.meter-head{display:flex;justify-content:space-between;align-items:baseline;font-size:8.4pt;margin-bottom:1.2mm}
.meter-head b{font-family:var(--serif);font-size:11pt;color:var(--ink)}
.meter-head span{font-variant-numeric:tabular-nums;color:var(--fox-deep)}
.meter-track{height:1.8mm;background:var(--line);overflow:hidden}
.meter-fill{display:block;height:100%;background:var(--jade)}
.feature-group{margin:4mm 0 5mm;break-inside:avoid}
.feature-group>h3{margin:0 0 2.2mm;padding-bottom:1.4mm;border-bottom:1px solid var(--line);
font-family:var(--serif);font-size:11pt;color:var(--ink)}
.feature-items{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:2mm}
.feature-item{padding:2.6mm 3mm;background:var(--paper);border:1px solid var(--line);border-left:2pt solid var(--jade)}
.feature-item header{display:flex;align-items:center;gap:1.6mm;flex-wrap:wrap}
.feature-item strong{font-size:9pt;color:var(--ink)}
.feature-item .meta{font-size:7.2pt;color:var(--muted)}
.feature-item p{margin:1.4mm 0 0;font-size:8.3pt;line-height:1.75;color:var(--ink2)}
.feature-badge{font-size:6.8pt;padding:.3mm 1.2mm;border:1px solid currentColor}
.feature-badge.ji{color:var(--good)}.feature-badge.xiong{color:var(--bad)}
.summary-lead{padding:2.4mm 3mm;border-left:2pt solid var(--fox);background:var(--fox-soft);
font-family:var(--serif);font-size:13pt;letter-spacing:.08em;color:var(--fox-deep)}
.summary-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:2mm;margin:3mm 0 5mm}
.summary-card{padding:3mm;background:var(--paper);border:1px solid var(--line)}
.summary-card .v{font-family:var(--serif);font-size:13pt;line-height:1.5;color:var(--ink)}
.summary-card:nth-child(3) .v{color:var(--good)}.summary-card:nth-child(4) .v{color:var(--bad)}
.score-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:2mm;margin:3mm 0 5mm}
.score-card{padding:2.8mm;background:var(--paper-deep);border-top:2pt solid var(--jade)}
.score-card header{display:flex;justify-content:space-between;align-items:baseline;gap:2mm}
.score-card header b{font-size:9pt}.score-card header span{font-family:var(--serif);font-size:15pt;color:var(--jade-deep)}
.score-card p{margin:1.5mm 0 0;font-size:7.3pt;line-height:1.65;color:var(--ink2)}
.chain-flow{margin:2.5mm 0 5mm;border-left:1px solid var(--fox);padding-left:3mm}
.chain-step{position:relative;display:grid;grid-template-columns:8mm 1fr;gap:2mm;padding:2.4mm 2.8mm;
margin-bottom:2mm;background:var(--paper);border:1px solid var(--line);break-inside:avoid}
.chain-step:before{content:"";position:absolute;left:-4.6mm;top:5mm;width:2.4mm;height:2.4mm;background:var(--fox)}
.chain-index{font-family:var(--serif);font-size:11pt;color:var(--fox);font-variant-numeric:tabular-nums}
.chain-text{font-size:8.8pt;line-height:1.8;color:var(--ink2)}
.notice{margin:3mm 0;padding:3mm 3.4mm;background:var(--jade-soft);border-left:2pt solid var(--jade)}
.notice h3{margin:0 0 1.2mm;font-family:var(--serif);font-size:10pt;color:var(--jade-deep)}
.notice p,.notice li{font-size:8.5pt;line-height:1.8;color:var(--ink2)}
.notice ul{margin:1mm 0 0}
.luck-block{margin:3mm 0 5mm}.luck-block h3{font-size:9.5pt;margin:0 0 2mm}
.luck-cycle{display:flex;flex-wrap:wrap;gap:1.6mm}
.luck-cycle span{padding:1.4mm 2.2mm;border:1px solid var(--line);background:var(--paper-deep);
font-family:var(--serif);font-size:9pt;color:var(--fox-deep)}
.reasoning-panel{margin:3mm 0 5mm;border:1px solid var(--ink);background:var(--paper)}
.reasoning-head{display:flex;justify-content:space-between;align-items:center;padding:2.6mm 3.4mm;background:var(--ink);color:var(--paper)}
.reasoning-head b{font-family:var(--serif);font-size:11pt;letter-spacing:.08em}
.reasoning-head span{font-size:10pt;padding:.5mm 2mm;border:1px solid currentColor}
.reasoning-items{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:2mm;padding:3mm}
.reasoning-item{padding:2.4mm;border:1px solid var(--line);background:var(--paper-deep)}
.reasoning-item header{display:flex;justify-content:space-between;gap:2mm;align-items:center}
.reasoning-item p{margin:1.2mm 0 0;font-size:8pt;line-height:1.75;color:var(--ink2)}
.reasoning-notes{padding:0 3mm 3mm;font-size:8pt;line-height:1.8;color:var(--ink2)}
/* 白话章引导句：比正文重一点，但不抢标题 */
.intro-lead{font-size:10.4pt;line-height:2;color:var(--ink);background:var(--fox-soft);
border-left:2.4mm solid var(--fox);border-radius:1.6mm;padding:3mm 4mm;margin:0 0 3mm}
h3{font-family:var(--serif);font-size:11pt;margin:3.6mm 0 1.4mm;color:var(--ink)}
details.trace{margin-top:9mm;border-top:1.4pt dotted var(--line2);padding-top:3.4mm}
details.trace summary{cursor:pointer;color:var(--muted);font-size:8.6pt;letter-spacing:.08em}
details.trace ol{font-size:8.6pt;color:var(--muted)}
footer{margin-top:10mm;padding-top:3.4mm;border-top:1.4pt dotted var(--line2);
color:var(--faint);font-size:7.6pt;line-height:1.95;letter-spacing:.04em}
.wm{position:absolute;right:17mm;bottom:9mm;color:var(--faint);font-size:6.6pt;letter-spacing:.3em}
/* —— 移动端排版约定（≤760px）——
   1) 结构不拆：梅花仍三卦横排、紫微/奇门仍多列，禁止改成竖排（竖排会把页面拉长数倍）；
   2) 图元随屏宽流体缩放：爻线 SVG 用 viewBox + width:100% 跟着列宽变窄，表格用
      table-layout:fixed + 百分比列宽，图与表都自然贴合屏宽，不做整体 transform/zoom；
   3) 文字保可读：只收敛盘图内部单格尺寸（爻线、标签、内边距），正文不改字号层级；
   4) 不横滑、不撑破：任何元素不得超出 body 宽度（报告不依赖 JS，保持自包含静态页）。 */
@media screen and (max-width:760px){
body{font-size:10.5pt}
.cover .top{flex-wrap:wrap;gap:3mm}
.logo-mark{width:23mm;height:23mm;flex:0 0 23mm}
.logo-word .bw{font-size:13pt;letter-spacing:.16em}
.ck{margin-top:8mm}
h1{font-size:21pt;margin-top:4mm;letter-spacing:0}
.sub{font-size:11pt}
.kpis{grid-template-columns:repeat(2,1fr);gap:2.4mm;margin-top:6mm}
.kpi{padding:2.8mm 3mm 2.6mm;box-shadow:1mm 1mm 0 var(--drop)}
.kpi:first-child{grid-column:1 / -1}
.kpi .v{font-size:11.5pt}
.kpi:first-child .v{font-size:12.5pt}
h2{font-size:13pt;margin:8mm 0 3.4mm}
h2::before{width:7.2mm;height:7.2mm;flex:0 0 7.2mm;font-size:8pt}
.meta-grid,.summary-grid{grid-template-columns:1fr 1fr}
.score-grid,.feature-items,.reasoning-items{grid-template-columns:1fr}
.meter-grid{grid-template-columns:repeat(3,minmax(0,1fr))}
.natal-pillar{padding:2mm 1mm}.natal-pillar .ganzhi{font-size:16pt}
.natal-pillar .cang{font-size:6.4pt}
table{font-size:8.6pt}
th{width:32%}
th,td{padding:2mm 2.4mm;word-break:break-word}
.card{padding:3mm 3.4mm 3mm 11mm;font-size:9.2pt}
blockquote.quote{padding:3.4mm 4mm;font-size:9.8pt}
.wm{right:16px;bottom:12px}
/* 梅花三卦：保持横排，爻线随列宽流体收窄（不加 transform/zoom，页面不被拉长） */
body .pan-diagram .mh,
body .pan-diagram .pb{padding:4mm 3.4mm 3.6mm}
body .pan-diagram .mh-flow{flex-direction:row}
body .pan-diagram .mh-col{padding:0 1.2mm}
body .pan-diagram .mh-col + .mh-col{border-left:1px dashed #EAECEF;border-top:0;
margin-top:0;padding-top:0}
body .pan-diagram .mh-body{flex-direction:column;gap:1.6mm;align-items:stretch}
body .pan-diagram .mh-lines{flex:0 0 auto;min-width:0}
body .pan-diagram .mh-side{flex:0 0 auto;width:auto;flex-direction:row;justify-content:center;
gap:2mm;padding:0}
body .pan-diagram .mh-side > div{flex:0 0 auto}
body .pan-diagram .mh-yao{gap:.8mm}
body .pan-diagram .mh-yao svg{display:block;flex:1 1 auto;min-width:0;width:100%;max-width:126px;height:auto}
body .pan-diagram .mh-yao .no{width:2.4mm;flex:0 0 2.4mm;font-size:5.8pt}
body .pan-diagram .mh-yao .mk{width:2.8mm;flex:0 0 2.8mm;font-size:6.4pt}
body .pan-diagram .mh-sep{margin-left:2.4mm}
body .pan-diagram .mh-tag{font-size:5.8pt;padding:.4mm .7mm;border-left-width:1.2pt}
body .pan-diagram .mh-tag small{font-size:5.2pt;margin-left:.5mm}
body .pan-diagram .mh-cap{gap:1mm;white-space:nowrap;margin-bottom:2.4mm}
body .pan-diagram .mh-cap strong{font-size:9pt}
body .pan-diagram .mh-cap i{font-size:6pt}
body .pan-diagram .mh-h b{font-size:8.4pt}
body .pan-diagram .mh-top span{font-size:7.4pt}
body .pan-diagram .mh-foot{gap:1.6mm 2.6mm;margin-top:3.4mm;padding-top:2.6mm}
body .pan-diagram .mh-pill{font-size:7pt;padding:.8mm 1.8mm}
body .pan-diagram .mh-note{font-size:6.8pt}
/* 盘内表格：固定表宽 + 百分比列宽，爻线 SVG 随单元格缩放 */
body .pan-diagram table{table-layout:fixed}
body .pan-diagram table tr>*:first-child{width:16%}
body .pan-diagram table tr>*:nth-child(2){width:35%}
body .pan-diagram table tr>*:nth-child(3){width:35%}
body .pan-diagram table tr>*:last-child{width:14%}
body .pan-diagram td svg{display:block;width:100%;max-width:112px;height:auto;margin:0 auto}
body .pan-diagram th,body .pan-diagram td{padding:3px 4px;font-size:7.8pt;word-break:break-word}
body .pan-diagram .card{padding:10px 8px}
body .pan-diagram .palace{min-width:0}
/* 时间窗矩阵：窄屏改两行式清单（表格隐藏），只收字号不横滑 */
body table.matrix{display:none}
body .matrix-m{display:block}
body .matrix-m .mrow{padding:2.6mm 0}
body .win{padding:3mm 3.2mm;font-size:9.2pt;box-shadow:1mm 1mm 0 var(--drop)}
body .win-h b{font-size:11pt}
body .win-h .ev{margin-left:0;flex:1 0 100%;font-size:7.6pt}
body .win-l{padding-left:4mm}
}
@media screen and (max-width:360px){
.kpis{grid-template-columns:1fr}
.kpi:first-child{grid-column:auto}
.kpi .v,.kpi:first-child .v{font-size:12pt}
h1{font-size:19pt}
}
@media print{
@page{size:A4;margin:15mm 15mm 13mm}
body{background:#fff}
.page{width:auto;min-height:0;margin:0;padding:0;box-shadow:none;background-size:3mm 3mm}
.cover{page-break-after:avoid}
h2{page-break-after:avoid;break-after:avoid}
table,.card,.seg,.step,blockquote,details{page-break-inside:avoid;break-inside:avoid}
.wm{display:none}
}
"""

# 旧版小头像仅在独立分发、工作区品牌主标不可用时兜底。
_MASCOT_FALLBACK_B64 = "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"

# 品牌主标：用户确认的「灵狐主标·青玉」完整形象，内联后报告仍为自包含单文件。
def _load_mascot_b64():
    mascot_paths = [
        os.path.join(ROOT, "assets", "brand", "yaohu-tuzhi-fox-jade.jpg"),
        os.path.join(os.path.dirname(os.path.dirname(ROOT)),
                     "brand", "assets", "yaohu-tuzhi-fox-jade.jpg"),
    ]
    for mascot_path in mascot_paths:
        try:
            with open(mascot_path, "rb") as f:
                data = f.read()
        except OSError:
            continue
        if data:
            return base64.b64encode(data).decode("ascii")
    return _MASCOT_FALLBACK_B64


MASCOT_B64 = _load_mascot_b64()

_VERDICT_CLASS = {"吉": "ji", "大吉": "ji", "凶": "xiong", "中": "zhong", "中性": "zhong", "信号冲突": "xiong"}
_DIR_CLASS = {"偏涨": "ji", "震荡偏强": "ji", "震荡": "zhong",
              "震荡偏弱": "xiong", "偏跌": "xiong"}


def _e(s):
    return _html.escape(str(s or ""))


def to_html(doc):
    meta = doc["meta"]
    mrows = "".join(f"<tr><th>{_e(k)}</th><td>{_e(meta[k])}</td></tr>"
                    for k in ("方法", "占期", "问事", "生成时间", "综合结论") if meta.get(k))
    parts = []
    brand = meta.get("品牌") or "爻狐涂知"
    brand_sub = meta.get("品牌副标") or "YAOHU TUZHI"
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
    <div class="logo">
      <div class="logo-mark"><img src="data:image/jpeg;base64,{MASCOT_B64}" alt="涂青玉·完整灵狐主标"></div>
      <div class="logo-word"><div class="bw">{_e(brand)}</div><div class="bs">{_e(brand_sub)}</div></div>
      <div class="logo-seal">
        <svg viewBox="0 0 64 64" aria-hidden="true"><rect x="1" y="1" width="62" height="62" rx="9" fill="#C0392B"/><g fill="none" stroke="#FDFBF6" stroke-width="4.4" stroke-linecap="round"><line x1="21" y1="12" x2="43" y2="29"/><line x1="43" y1="12" x2="21" y2="29"/><line x1="21" y1="35" x2="43" y2="52"/><line x1="43" y1="35" x2="21" y2="52"/></g></svg>
      </div>
    </div>
    <div class="chip">占断报告</div>
  </div>
  <div class="ck">一 爻 知 几</div>
  <h1>{_e(doc['title'])}</h1>
  <div class="rule"></div>
  <div class="sub">{_e(meta.get('方法') or '')}{('　·　' + _e(meta['占期'])) if meta.get('占期') else ''}</div>
  {f'<p class="stand">问事：{_e(ask)}</p>' if ask else ''}
  <div class="kpis">{kpi_html}</div>
</section>
{f'<table>{mrows}</table>' if mrows else ''}""")

    it = doc.get("intro")
    source = doc.get("source_sections") or []
    source_roles = {s.get("role") for s in source}
    if it:
        parts.append("<h2>投资占卜（白话版）</h2>")
        if it["lead"]:
            parts.append(f'<p class="intro-lead">{_e(it["lead"])}</p>')
        for b in it["blocks"]:
            parts.append(f'<h3>{_e(b["h"])}</h3><p>{_e(b["p"])}</p>')
        if it["table"]:
            rows = "".join(f'<tr><th>{_e(x["术"])}</th><td>{_e(x["白话"])}'
                           f'<span class="ev">（管 {_e(x["档"])}）</span></td></tr>'
                           for x in it["table"])
            parts.append(f"<table>{rows}</table>")
        if it["howto"]:
            parts.append('<p class="ev">怎么读这份报告：</p><ol class="buy-ok">'
                         + "".join(f"<li>{_e(x)}</li>" for x in it["howto"]) + "</ol>")

    if doc["facts"] and not source:
        rows = "".join(f"<tr><th>{_e(f['name'])}</th><td>{_e(f['value'])}</td></tr>"
                       for f in doc["facts"])
        parts.append(f"<h2>盘面事实</h2><table>{rows}</table>")
    if doc.get("diagram") and not source:
        dg = doc["diagram"]
        parts.append(f'<style>{dg.get("css", "")}</style>'
                     f'<div class="pan-diagram">{dg.get("html", "")}</div>')

    if doc.get("highlights") and not source:
        lis = "".join(f"<li>{_e(x)}</li>" for x in doc["highlights"])
        parts.append(f"<h2>三句话看懂</h2><div class=\"hl\"><ol class=\"buy-ok\">{lis}</ol></div>")

    for source_sec in source:
        parts.append(f'<h2>{_e(_source_title(source_sec))}</h2>')
        parts.append(_source_blocks_html(source_sec.get("blocks")))
        if source_sec.get("role") == "facts" and doc.get("diagram"):
            dg = doc["diagram"]
            parts.append(f'<style>{dg.get("css", "")}</style>'
                         f'<div class="pan-diagram">{dg.get("html", "")}</div>')

    mt = doc.get("matrix")
    if mt:
        parts.append("<h2>时间窗矩阵</h2>")
        if mt["note"]:
            parts.append(f'<p class="ev">{_e(mt["note"])}</p>')
        head = "".join(f"<th>{_e(c)}</th>" for c in _MATRIX_COLS)
        body = ""
        mob = ""
        for r in mt["rows"]:
            cls = _DIR_CLASS.get(r["方向"], "zhong")
            deg = '<span class="tag xiong">降级</span>' if r["降级"] else ""
            body += (f'<tr><th>{_e(r["档"])}</th>'
                     f'<td><span class="tag {cls}">{_e(r["方向"])}</span>{deg}</td>'
                     f'<td>{_e(r["评级"])}·{_e(r["强度"])}</td>'
                     f'<td>{_e(r["置信"])}</td><td>{_e(r["节点"])}</td></tr>')
            # 窄屏形态：两行式清单。5 列硬塞进 320px 会把表头竖排断字、节点数字拆行，
            # 故窄屏不显示表格，改用「档位＋方向」一行、「评级/强度/置信/节点」一行的清单。
            mob += (f'<div class="mrow"><b>{_e(r["档"])}</b>'
                    f'<span class="tag {cls}">{_e(r["方向"])}</span>{deg}'
                    f'<span class="meta">{_e(r["评级"])}·{_e(r["强度"])}　'
                    f'置信{_e(r["置信"])}　{_e(r["节点"])}</span></div>')
        parts.append(f'<table class="matrix"><thead><tr>{head}</tr></thead>'
                     f'<tbody>{body}</tbody></table>'
                     f'<div class="matrix-m">{mob}</div>')

        parts.append("<h2>逐窗解读</h2>")
        for r in mt["rows"]:
            cls = _DIR_CLASS.get(r["方向"], "zhong")
            ev = (f'<span class="ev">{_e(r["评级"])} · 强度{_e(r["强度"])} · '
                  f'置信{_e(r["置信"])} · 关键节点 {_e(r["节点"])}</span>')
            items = "".join(
                f'<li><b>{_e(x["术"])}</b>（{_e(x["方向"])}）：{_e(x["依据"])}</li>'
                for x in r["术断"])
            gua = (f'<li><b>卦象</b>：六爻 {_e(r["六爻"])}；梅花 {_e(r["梅花"])}</li>'
                   if (r["六爻"] or r["梅花"]) else "")
            dat = f'<li><b>事实对照</b>：{_e(r["数据"])}</li>' if r["数据"] else ""
            bh = f'<p class="bh">白话：{_e(r["白话"])}</p>' if r["白话"] else ""
            txt = f'<p>{_e(r["断"])}</p>' if r["断"] else ""
            parts.append(
                f'<div class="win"><div class="win-h"><b>{_e(r["档"])}</b>'
                f'<span class="tag {cls}">{_e(r["方向"])}</span>{ev}</div>'
                f'{txt}<ul class="win-l">{items}{gua}{dat}</ul>{bh}</div>')

    if doc.get("shijia"):
        parts.append("<h2>时家五术（分工与断语）</h2>")
        parts.append('<p class="ev">这四术都以「占时」立盘、不含标的与周期：同一占时必然同盘，'
                     '故各起一盘，再按取象分工对应到各自负责的档位——改时重起等于篡改起课时刻，不做。</p>')
        rows = "".join(
            f'<tr><th>{_e(s["术"])}</th>'
            f'<td><span class="ev">负责 {_e(s["覆盖"])}</span><br>{_e(s["盘"])}<br>'
            f'<span class="tag {_DIR_CLASS.get(s["方向"], "zhong")}">{_e(s["方向"])}</span> '
            f'{_e(s["断"])}</td></tr>'
            for s in doc["shijia"])
        parts.append(f"<table>{rows}</table>")

    if doc.get("terms"):
        rows = "".join(
            f'<tr><th>{_e(t["词"])}</th><td>{_e(t["义"])}'
            f'<span class="ev">本盘：{_e(t["盘"] or "—")}</span></td></tr>'
            for t in doc["terms"])
        parts.append(f"<h2>术语小抄</h2><table>{rows}</table>")

    if "quotes" not in source_roles:
        parts.append("<h2>原文依据</h2>")

    if doc["quotes"] and not source:
        for q in doc["quotes"]:
            if q["quote"]:
                parts.append(f'<blockquote class="quote">「{_e(q["quote"])}」'
                             f'<cite>——{_e(q["book"])}</cite></blockquote>')
            else:
                parts.append(f'<p class="ev">出处：{_e(q["book"])}（未附原句，按书名回查）</p>')
    elif "quotes" not in source_roles:
        parts.append('<p class="ev">本次断语依断法规则推演，未直接引用典籍原句。</p>')

    if doc["segments"] and not source:
        parts.append("<h2>分段推理</h2>")
        for s in doc["segments"]:
            cls = _VERDICT_CLASS.get(s["verdict"], "zhong")
            parts.append(f'<div class="seg"><b>{_e(s["name"])}</b>'
                         f'<span class="tag {cls}">{_e(s["verdict"])}</span><br>'
                         f'{_e(s["detail"])}</div>')

    if not source:
        parts.append("<h2>断语与依据</h2>")
    for i, c in enumerate(doc["claims"] if not source else [], 1):
        parts.append(f'<div class="card"><b>{i}.</b> {_e(c["text"])}<br>'
                     f'<span class="ev">依据：{_e(c["evidence"])}　'
                     f'置信度：{_e(c["confidence"])}</span></div>')
    if doc["conflict"] and not source:
        parts.append('<div class="warn">⚠ 两法结论相反，已降级为「信号冲突，仅供参考」。</div>')

    if "timing" not in source_roles:
        parts.append(f"<h2>应期</h2><p>{_e(doc['timing'])}"
                     f"{('（' + _e(doc['timing_note']) + '）') if doc['timing_note'] else ''}</p>")

    if doc.get("buy") or doc.get("holding"):
        parts.append("<h2>该不该买（口径拆解）</h2>")
        if doc.get("buy"):
            if doc["buy"]["能回答"]:
                lis = "".join(f"<li>{_e(x)}</li>" for x in doc["buy"]["能回答"])
                parts.append(f'<p class="ev">术数能回答的：</p><ul class="buy-ok">{lis}</ul>')
            if doc["buy"]["不能回答"]:
                parts.append(f'<div class="warn">⚠ 术数不能回答的：{_e(doc["buy"]["不能回答"])}</div>')
        if doc.get("holding"):
            parts.append(f'<div class="step"><b>适配持有期</b>：{_e(doc["holding"].get("适配", "—"))}'
                         f'<br><b>不宜</b>：{_e(doc["holding"].get("不宜", "—"))}</div>')

    if "actions" not in source_roles:
        parts.append("<h2>趋吉避凶</h2><ul>"
                     f"<li><b>趋吉</b>：{_e(doc['qu'] or '—')}</li>"
                     f"<li><b>避凶</b>：{_e(doc['bi'] or '—')}</li></ul>")

    if "baihua" not in source_roles:
        parts.append("<h2>白话解读</h2><ul>"
                     f"<li><b>术语解读</b>：{_e(doc['shuyu'] or '—')}</li>"
                     f"<li><b>问事解读</b>：{_e(doc['wenshi'] or '—')}</li></ul>")

    if doc.get("limitation"):
        parts.append(f'<h2>边界（不得往哪推断）</h2><p class="ev">{_e(doc["limitation"])}</p>')

    if doc["step"]:
        parts.append(f'<h2>今日可行的一小步</h2><div class="step">{_e(doc["step"])}</div>')

    parts.append("<h2>免责声明</h2>")
    parts.append(f"<footer>{_e(doc['disclaimer'])}</footer>")

    if doc.get("raw") and not source:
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
