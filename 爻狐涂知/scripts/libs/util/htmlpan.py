# -*- coding: utf-8 -*-
"""排盘结果 -> 自包含 HTML 可视化（水墨·古籍风，无外部依赖）"""
import datetime
import shensha
import xingchong
from judge.qimen_angan import angan_from_sj

_CSS = """
:root{--ink:#1F2A37;--ink2:#3A4753;--muted:#6B7885;--faint:#9AA3AC;
--line:#E6DFD0;--line2:#D3C9B6;--fox:#E8833A;--fox-deep:#C9641E;--fox-soft:#FBEBDD;
--jade:#9DD3BE;--jade-deep:#2F7F6B;--jade-soft:#EEF7F2;--cin:#C0392B;
--paper:#FDFBF6;--card:#FFFFFF;--drop:#EFE6D6;
--serif:"Source Han Serif SC","Noto Serif SC","Songti SC","STSong",SimSun,serif;
--sans:"Source Han Sans SC","Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif;}
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: var(--sans); background:#EDE7DB; color:var(--ink); padding:28px;
line-height:1.9; font-size:10pt; -webkit-font-smoothing:antialiased;
font-feature-settings:"tnum" 1,"pnum" 1; }
.wrap { max-width: 760px; margin: 0 auto; }
h1 { font-family:var(--serif); font-size:23pt; line-height:1.3; letter-spacing:.01em;
color:var(--ink); padding-bottom:8px; margin-bottom:6px;
border-bottom:1.4pt dotted var(--line2); }
.sub { color:var(--muted); font-size:8.8pt; margin-bottom:18px; }
.card { background:var(--card); border:1pt solid var(--line2); border-radius:2.6mm;
padding:14px 16px; margin-bottom:14px; box-shadow:1.4mm 1.4mm 0 var(--drop); }
.card h2 { font-family:var(--serif); font-size:11.5pt; font-weight:700; color:var(--fox-deep);
letter-spacing:.06em; margin-bottom:9px; display:flex; align-items:center; gap:6px; }
.card h2::before { content:""; width:3.2mm; height:3.2mm; border-radius:50%;
background:var(--fox); flex:0 0 3.2mm; }
table { width:100%; border-collapse:separate; border-spacing:0; }
th, td { padding:6px 8px; text-align:center; font-size:9.2pt; border-bottom:1pt dotted var(--line2); }
th { color:var(--fox-deep); font-weight:700; background:var(--fox-soft); letter-spacing:.04em; }
tr:last-child th, tr:last-child td { border-bottom:0; }
.pillar { font-family:var(--serif); font-size:19pt; letter-spacing:.08em; font-weight:700; }
.small { font-size:7.8pt; color:var(--faint); }
.grid { display:grid; grid-template-columns: repeat(3, 1fr); gap:8px; }
.palace { border:1pt solid var(--line2); border-radius:2.4mm; padding:10px 8px;
background:var(--card); min-height:96px; box-shadow:1mm 1mm 0 var(--drop); }
.palace.ming { border:1.4pt solid var(--fox); background:var(--fox-soft);
box-shadow:1mm 1mm 0 rgba(232,131,58,.25); }
.palace .name { font-family:var(--serif); color:var(--fox-deep); font-weight:700;
font-size:10pt; margin-bottom:4px; }
.palace .gz { font-size:9pt; color:var(--ink2); margin-bottom:4px; }
.palace .stars { font-size:9pt; color:var(--ink); }
.palace .fu { font-size:7.8pt; color:var(--muted); margin-top:3px; }
.palace .dx { font-size:7.8pt; color:var(--cin); margin-top:3px; }
.tag { display:inline-block; background:var(--jade); color:var(--ink); font-size:7.2pt;
font-weight:700; padding:0 5px; border-radius:10mm; margin-right:3px; }
.warn { color:#8C2F22; font-size:8.8pt; background:#FDF1EE; border:1pt solid #E3BAB1;
border-radius:2mm; padding:8px 10px; margin-top:8px; }
/* —— 梅花易数 · 三卦板 —— */
.mh { background:#fff; border:1pt solid #D3C9B6; border-radius:2.6mm; padding:6mm 6.4mm 5mm;
margin:4mm 0 0; box-shadow:1.4mm 1.4mm 0 #EFE6D6; }
.mh-h { display:flex; align-items:baseline; gap:3mm; margin-bottom:4mm; }
.mh-h b { font-family:'Noto Serif SC','STSong','SimSun',serif; font-size:9.4pt; font-weight:600; letter-spacing:.2em; color:#1F2A37; }
.mh-h em { font-style:normal; font-size:7pt; letter-spacing:.18em; color:#98A2AC; }
.mh-top { display:flex; flex-wrap:wrap; align-items:baseline; gap:1mm 6mm; padding-bottom:3mm; border-bottom:1px solid #E3E5E8; margin-bottom:5mm; }
.mh-top span { font-size:8.2pt; color:#66737F; letter-spacing:.04em; }
.mh-top b { font-family:'Noto Serif SC','STSong','SimSun',serif; color:#1F2A37; font-weight:600; letter-spacing:.06em; margin-left:1.4mm; }
.mh-flow { display:flex; align-items:stretch; gap:0; }
.mh-col { flex:1 1 0; min-width:0; padding:0 3.4mm; }
.mh-col:first-child { padding-left:0; }
.mh-col:last-child { padding-right:0; }
.mh-col + .mh-col { border-left:1px dashed #EAECEF; }
.mh-cap { display:flex; align-items:baseline; gap:2mm; margin-bottom:3.2mm; white-space:nowrap; }
.mh-cap i { font-style:normal; font-size:7pt; letter-spacing:.16em; color:#98A2AC; }
.mh-cap strong { font-family:'Noto Serif SC','STSong','SimSun',serif; font-size:11pt; font-weight:600; letter-spacing:.08em; color:#1F2A37; }
.mh-col.is-main .mh-cap strong { color:#C0392B; }
.mh-body { display:flex; gap:2mm; }
.mh-lines { flex:0 0 auto; }
.mh-yao { height:5.4mm; display:flex; align-items:center; gap:1.4mm; }
.mh-yao svg { display:block; flex:0 0 126px; width:126px; height:12px; }
.mh-yao .no { width:3.2mm; flex:0 0 3.2mm; font-size:6.4pt; color:#C2C8CE; text-align:center; }
.mh-yao .mk { width:4mm; flex:0 0 4mm; font-size:7.2pt; line-height:1; color:#C9641E; }
.mh-sep { border-top:1px dashed #D6DADE; margin:1.1mm 0 1.1mm 3.2mm; }
.mh-side { flex:0 0 17mm; width:17mm; display:flex; flex-direction:column; padding:.6mm 0 1.4mm; }
.mh-side > div { flex:1 1 50%; display:flex; align-items:center; }
.mh-tag { font-size:6.8pt; line-height:1.25; letter-spacing:.06em; padding:.7mm 1.4mm; border-left:1.6pt solid currentColor; white-space:nowrap; }
.mh-tag small { display:inline; font-size:6.4pt; opacity:.82; letter-spacing:.02em; margin-left:1mm; }
.mh-tag.ti { color:#2F7F6B; }
.mh-tag.yong { color:#C9641E; }
.mh-foot { display:flex; flex-wrap:wrap; align-items:center; gap:2.6mm 4mm; margin-top:5mm; padding-top:3.4mm; border-top:1px solid #E3E5E8; }
.mh-pill { display:inline-flex; align-items:baseline; gap:1.4mm; font-size:8.2pt; padding:1.1mm 2.6mm; border-radius:1.2mm; border:.5pt solid currentColor; }
.mh-pill b { font-family:'Noto Serif SC','STSong','SimSun',serif; font-weight:600; letter-spacing:.06em; }
.mh-pill small { font-size:7pt; letter-spacing:.04em; }
.mh-pill.ti { color:#2F7F6B; background:#EEF7F2; }
.mh-pill.yong { color:#C9641E; background:#FBEBDD; }
.mh-op { font-size:8.4pt; color:#1F2A37; letter-spacing:.04em; }
.mh-note { flex:1 1 100%; font-size:7.6pt; color:#98A2AC; letter-spacing:.02em; }
/* —— 盘面板通用（小六壬 / 大六壬 / 风水） —— */
.pb { background:#fff; border:1pt solid #D3C9B6; border-radius:2.6mm; padding:6mm 6.4mm 5mm;
margin:4mm 0 0; box-shadow:1.4mm 1.4mm 0 #EFE6D6; }
.pb-h { display:flex; align-items:baseline; gap:3mm; margin-bottom:3.8mm; }
.pb-h b { font-family:var(--serif,serif); font-size:9.4pt; font-weight:600; letter-spacing:.2em; color:#1F2A37; }
.pb-h em { font-style:normal; font-size:7pt; letter-spacing:.18em; color:#98A2AC; }
.pb-meta { display:flex; flex-wrap:wrap; gap:1.4mm 4.6mm; align-items:baseline;
padding-bottom:3mm; border-bottom:1pt dotted #D3C9B6; margin-bottom:4mm;
font-size:8.2pt; color:#6B7885; }
.pb-meta b { font-family:var(--serif,serif); color:#1F2A37; font-weight:600; margin-left:1.2mm; }
.pb-grid { display:grid; gap:2.6mm; }
.pb-g3 { grid-template-columns:repeat(3,1fr); }
.pb-g2 { grid-template-columns:repeat(2,1fr); }
.pb-cell { border:1pt solid #D3C9B6; border-radius:2.2mm; padding:2.8mm 3mm; background:#fff;
box-shadow:.9mm .9mm 0 #EFE6D6; min-height:15mm; }
.pb-cell .n { font-family:var(--serif,serif); font-size:10.5pt; font-weight:700;
color:#1F2A37; letter-spacing:.06em; }
.pb-cell .n i { font-style:normal; font-size:7.2pt; font-weight:400; color:#98A2AC; margin-left:1.2mm; }
.pb-cell .s { font-size:7.4pt; color:#6B7885; margin-top:1.2mm; line-height:1.55; }
.pb-cell .t { display:inline-block; font-size:6.8pt; letter-spacing:.1em;
padding:.2mm 2mm; border-radius:10mm; border:.6pt solid currentColor; margin-top:1.4mm; }
.pb-cell.on { border:1.4pt solid #E8833A; background:#FBEBDD;
box-shadow:1mm 1mm 0 rgba(232,131,58,.22); }
.pb-cell.on .n { color:#C9641E; }
.pb-cell.center { display:flex; flex-direction:column; justify-content:center; align-items:center;
text-align:center; }
.pb-ok { color:#2F7F6B; }
.pb-bad { color:#C0392B; }
.pb-mid { color:#6B7885; }
.pb-t12 { width:100%; border-collapse:separate; border-spacing:0; border:1pt solid #D3C9B6;
border-radius:2.2mm; overflow:hidden; table-layout:fixed; margin-top:2.6mm; }
.pb-t12 td { text-align:center; padding:1.7mm 0; border-left:1pt dotted #E6DFD0;
font-size:7.2pt; color:#6B7885; }
.pb-t12 td:first-child { border-left:0; }
.pb-t12 tr + tr td { border-top:1pt dotted #E6DFD0; }
.pb-t12 tr:nth-child(2) td { font-family:var(--serif,serif); font-size:9.4pt;
color:#1F2A37; font-weight:600; }
.pb-t12 tr:last-child td { background:#FBEBDD; color:#C9641E; font-weight:700; font-size:8.2pt; }
.pb-sec { margin-top:4.2mm; font-size:7.4pt; letter-spacing:.16em; color:#98A2AC; }
.pb-two { display:grid; grid-template-columns:1fr 1fr; gap:3.4mm 5mm; margin-top:1.6mm; }
.pb-list { margin:0; padding-left:4mm; font-size:7.6pt; color:#6B7885; line-height:1.7; }
.pb-foot { display:flex; flex-wrap:wrap; gap:2.2mm 3.6mm; align-items:center;
margin-top:4.4mm; padding-top:3mm; border-top:1pt dotted #D3C9B6; }
.pb-pill { display:inline-flex; align-items:baseline; gap:1.2mm; font-size:8pt;
padding:1mm 2.4mm; border-radius:10mm; border:.7pt solid currentColor; background:#fff; }
.pb-pill b { font-family:var(--serif,serif); font-weight:600; letter-spacing:.04em; }
.pb-pill small { font-size:6.8pt; letter-spacing:.06em; }
.pb-note { flex:1 1 100%; font-size:7.4pt; color:#9AA3AC; letter-spacing:.02em; }
"""


def _esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _shensha_html(result):
    cats = [("贵人吉神", "贵人吉神"), ("文星学业", "文星学业"), ("禄财", "禄财"),
            ("婚姻感情", "婚姻感情"), ("动迁出行", "动迁出行"),
            ("特殊格局", "特殊格局"), ("凶煞", "凶煞")]
    out = []
    for key, label in cats:
        items = result.get(key, [])
        if not items:
            continue
        parts = []
        for it in items:
            loc = "".join(it.get("所在", [])) if isinstance(it.get("所在"), list) else it.get("所在", "")
            parts.append(f"{it['神煞']}（{it['吉凶']}）{loc}")
        out.append(f"<div class='small' style='margin:4px 0'><b>{_esc(label)}</b>：{_esc('　'.join(parts))}</div>")
    return "".join(out) if out else "—"


def _xingchong_html(result):
    labels = [("六合", "六合"), ("六冲", "六冲"), ("三合", "三合"), ("半三合", "半三合"),
              ("三刑", "三刑"), ("六害", "六害"), ("相破", "相破")]
    out = []
    for key, label in labels:
        for it in result.get(key, []):
            out.append(f"<div class='small' style='margin:2px 0'>【{_esc(label)}】{_esc(it['关系'])}"
                       f"（{_esc(it.get('位置', ''))}）— {_esc(it['含义'])}</div>")
    if not out:
        out.append("<div class='small'>四柱地支无明显刑冲合害，命局平和。</div>")
    out.append(f"<div class='warn' style='margin-top:6px'>{_esc(result['综合判断'])}</div>")
    return "".join(out)


def save(path, title, body):
    html = f"""<!DOCTYPE html>
<html lang="zh"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_esc(title)}</title><style>{_CSS}</style></head>
<body><div class="wrap">
<h1>{_esc(title)}</h1>
{body}
<div class="sub">本盘由 scripts/cast.py 确定性排盘生成，仅供传统文化研习与娱乐参考。</div>
</div></body></html>"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"[已生成] {path}")


def bazi_html(b, gender, path):
    """八字 -> HTML"""
    lunar = b.getLunar()
    solar = lunar.getSolar()
    cols = [("年柱", b.getYear(), b.getYearShiShenGan(), b.getYearWuXing(), b.getYearNaYin()),
            ("月柱", b.getMonth(), b.getMonthShiShenGan(), b.getMonthWuXing(), b.getMonthNaYin()),
            ("日柱", b.getDay(), b.getDayShiShenGan(), b.getDayWuXing(), b.getDayNaYin()),
            ("时柱", b.getTime(), b.getTimeShiShenGan(), b.getTimeWuXing(), b.getTimeNaYin())]
    rows = "".join(
        f"<tr><th>{n}</th><td class='pillar'>{gz}</td><td>{ss}</td><td>{wx}</td><td class='small'>{ny}</td></tr>"
        for n, gz, ss, wx, ny in cols)
    ss_res = shensha.analyze(b, "男" if gender else "女")
    xc_res = xingchong.analyze(xingchong.from_eightchar(b))
    sub = f"公历 {solar.toYmdHms()}　农历 {lunar.toString()}　{'男' if gender else '女'}"
    body = f"""
<div class="sub">{_esc(sub)}</div>
<div class="card"><h2>四柱</h2><table>
<tr><th></th><th>干支</th><th>十神</th><th>五行</th><th>纳音</th></tr>{rows}</table></div>
<div class="card"><h2>日主</h2>
<p>日主 <b>{b.getDayGan()}{b.getDayZhi()}</b>　长生 {b.getDayDiShi()}　旬空 {b.getDayXunKong()}　命宫 {b.getMingGong()}　胎元 {b.getTaiYuan()}</p></div>
<div class="card"><h2>神煞</h2>{_shensha_html(ss_res)}</div>
<div class="card"><h2>刑冲合害</h2>{_xingchong_html(xc_res)}</div>"""
    save(path, f"八字命盘 · {b.getYear()}", body)


def zhiwei_html(r, path):
    """紫微斗数 -> HTML"""
    cells = []
    for p in r["十二宫"]:
        mains = " ".join(f"{n}({b}{s})" if s else f"{n}({b})" for n, b, s in p["主星"]) or "—"
        fus = " ".join(p["辅星"]) or "—"
        dx = f"{p['大限'][0]}-{p['大限'][1]}岁" if p["大限"] else "—"
        tag = '<span class="tag">命</span>' if p["命"] else ('<span class="tag">身</span>' if p["身"] else "")
        cls = "palace ming" if p["命"] or p["身"] else "palace"
        cells.append(
            f"<div class='{cls}'><div class='name'>{tag}{p['宫']}</div>"
            f"<div class='gz'>{p['干']}{p['支']}</div><div class='stars'>{_esc(mains)}</div>"
            f"<div class='fu'>{_esc(fus)}</div><div class='dx'>{dx}</div></div>")
    body = f"""
<div class="sub">{_esc(r['农历'])}　四柱 {_esc(r['四柱'])}</div>
<div class="card"><h2>命宫身宫</h2>
<p>命宫 <b>{r['命宫']}</b>　身宫 <b>{r['身宫']}</b>　五行局 <b>{r['五行局']}</b>　紫微在{r['紫微']}　天府在{r['天府']}</p>
<p>四化：{_esc(r['四化'])}</p></div>
<div class="card"><h2>十二宫</h2><div class="grid">{''.join(cells)}</div></div>"""
    save(path, f"紫微斗数命盘 · {r['四柱']}", body)


# —— 六爻卦图 ——
def _yao_svg(yang, dong=False):
    """单爻 SVG：阳=实线，阴=两短横；动爻转狐橙并加 ○（老阳）/×（老阴）标记。"""
    color = "#C9641E" if dong else "#2B2723"
    w = 6.2 if dong else 5.2
    if yang:
        line = (f'<line x1="4" y1="9" x2="92" y2="9" stroke="{color}" '
                f'stroke-width="{w}" stroke-linecap="round"/>')
        mark = ('<text x="104" y="13" font-size="12" fill="#C9641E" '
                'text-anchor="middle">○</text>') if dong else ''
    else:
        line = (f'<line x1="4" y1="9" x2="40" y2="9" stroke="{color}" '
                f'stroke-width="{w}" stroke-linecap="round"/>'
                f'<line x1="56" y1="9" x2="92" y2="9" stroke="{color}" '
                f'stroke-width="{w}" stroke-linecap="round"/>')
        mark = ('<text x="104" y="13" font-size="12" fill="#C9641E" '
                'text-anchor="middle">×</text>') if dong else ''
    return f'<svg width="112" height="18" viewBox="0 0 112 18">{line}{mark}</svg>'


def _hexagram_lines(name):
    """卦名 -> 6 爻阴阳（自下而上，1 阳 0 阴）。"""
    from gua import GUA64, YAO
    for (u, d), n in GUA64.items():
        if n == name:
            return YAO[d] + YAO[u]
    return [0] * 6


def liuyao_html(r, ben, bian, dong, path):
    """六爻卦图 -> HTML（本卦/变卦爻画 + 六亲干支 + 六神 + 世应动空）。"""
    bl = _hexagram_lines(ben)
    vl = _hexagram_lines(bian)
    dong_set = set(dong or [])
    rows = []
    for i in range(5, -1, -1):  # 上爻 → 初爻
        x = r["六爻"][i]
        tag = " ".join(filter(None, [x["世应"], x["动"], x["空"]]))
        ben_cell = (f'{_yao_svg(bl[i] == 1, (i + 1) in dong_set)}'
                    f'<div class="small">{_esc(x["本卦"])}</div>')
        bian_cell = (f'{_yao_svg(vl[i] == 1, False)}'
                     f'<div class="small">{_esc(x["变卦"] or "—")}</div>')
        rows.append(
            f"<tr><td class='small'>{_esc(x['六神'])}</td><td>{ben_cell}</td>"
            f"<td>{bian_cell}</td><td class='small'>{_esc(tag) or '—'}</td></tr>")
    body = f"""
<div class="sub">占时 {_esc(r.get('日辰', ''))}　月建 {_esc(r.get('月建', ''))}　旬空 {_esc(r.get('旬空', ''))}</div>
<div class="card"><h2>卦</h2>
<p>本卦 <b>{_esc(ben)}</b>　变卦 <b>{_esc(bian)}</b>　动爻 {_esc('、'.join(str(x) for x in (dong or [])) or '无(静卦)')}　{_esc(r.get('宫', ''))}　世爻第{r.get('世爻')}　应爻第{r.get('应爻')}</p></div>
<div class="card"><h2>爻（上→下）</h2><table>
<tr><th>六神</th><th>本卦（六亲 干支）</th><th>变卦（六亲 干支）</th><th>标</th></tr>{''.join(rows)}</table></div>"""
    save(path, f"六爻卦图 · {ben}", body)


# —— 流年趋势曲线 ——
def liunian_trend_html(t, path):
    """八字流年趋势 -> SVG 折线图（扶抑·得令简化模型）。"""
    data = t["data"]
    n = len(data)
    w, h = 760, 240
    pad_l, pad_r, pad_t, pad_b = 46, 18, 22, 34
    pw, ph = w - pad_l - pad_r, h - pad_t - pad_b

    def px(i):
        return pad_l + pw * i / (n - 1) if n > 1 else pad_l + pw / 2

    def py(score):
        return pad_t + ph * (1 - (score - 10) / 80)  # 10→底 90→顶

    # 网格线 + Y 轴标签
    grid = []
    for s in (10, 30, 50, 70, 90):
        y = py(s)
        color = "#8c2f1f" if s >= 70 else ("#2b2723" if s == 50 else "#b3a68c")
        grid.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{w - pad_r}" y2="{y:.1f}" '
                    f'stroke="#e3d9c4" stroke-width="1"/>'
                    f'<text x="{pad_l - 6}" y="{y + 4:.1f}" font-size="11" fill="{color}" '
                    f'text-anchor="end">{s}</text>')
    # 数据点 + 折线
    pts = [(px(i), py(d["score"])) for i, d in enumerate(data)]
    poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    dots = []
    labels = []
    for i, d in enumerate(data):
        x, y = pts[i]
        c = "#8c2f1f" if d["score"] >= 70 else ("#8a8172" if d["score"] <= 30 else "#5a5247")
        dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{c}"/>')
        labels.append(f'<text x="{x:.1f}" y="{y - 8:.1f}" font-size="11" fill="{c}" '
                      f'text-anchor="middle">{d["score"]}</text>')
    # X 轴年份标签（每 N 年标一个）
    step = max(1, n // 12)
    xlabs = []
    for i in range(0, n, step):
        x, y = pts[i]
        xlabs.append(f'<text x="{x:.1f}" y="{h - 10}" font-size="11" fill="#7a7266" '
                     f'text-anchor="middle">{data[i]["year"]}</text>')
    svg = (f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
           f'{"" .join(grid)}'
           f'<polyline points="{poly}" fill="none" stroke="#8c2f1f" stroke-width="2"/>'
           f'{"" .join(dots)}{"" .join(labels)}{"" .join(xlabs)}</svg>')
    body = f"""
<div class="sub">日主 <b>{_esc(t['day_gan'])}{_esc(t['day_zhi'])}</b>（{_esc(t['wang'])}）
{_esc(t['start'])}~{_esc(t['start'] + t['n'] - 1)} 年　喜用按扶抑（旺喜克泄耗 / 弱喜生扶）</div>
<div class="card"><h2>流年趋势（喜忌得分）</h2>{svg}</div>
<div class="warn">本曲线为扶抑·得令简化模型（[规则推演/HEURISTIC]），只示喜忌起伏大方向，非精确吉凶；精确年份类问题按「不确定+低置信度」处理。</div>"""
    save(path, f"八字流年趋势 · {t['day_gan']}{t['day_zhi']}", body)


# —— 梅花易数三卦板 ——
_GUA_WX = {"乾": "金", "兌": "金", "兑": "金", "離": "火", "离": "火",
           "震": "木", "巽": "木", "坎": "水", "艮": "土", "坤": "土"}
_YAO_NO = ["初", "二", "三", "四", "五", "上"]


def _mh_bar(yang, dong=False):
    """单爻横画：阳=一整条，阴=断作两段；动爻转为朱色并加粗。"""
    color = "#C9641E" if dong else "#2B2723"
    w = 6.4 if dong else 5
    if yang:
        bar = (f'<line x1="0" y1="6" x2="126" y2="6" stroke="{color}" '
               f'stroke-width="{w}" stroke-linecap="round"/>')
    else:
        bar = (f'<line x1="0" y1="6" x2="55" y2="6" stroke="{color}" '
               f'stroke-width="{w}" stroke-linecap="round"/>'
               f'<line x1="71" y1="6" x2="126" y2="6" stroke="{color}" '
               f'stroke-width="{w}" stroke-linecap="round"/>')
    return f'<svg width="126" height="12" viewBox="0 0 126 12">{bar}</svg>'


def meihua_html(r, path):
    """梅花易数 -> HTML（本卦/互卦/变卦三卦板；动爻高亮；体用标在对应上下卦侧）。"""
    ben, hu, bian = r["本卦"], r["互卦"], r["变卦"]
    dong = r.get("动爻")
    up, low = r.get("上卦", ""), r.get("下卦", "")
    ti, yong = r.get("体卦", ""), r.get("用卦", "")
    ti_wx, yong_wx = r.get("体五行", ""), r.get("用五行", "")

    def tag(kind, gua, wx):
        return (f'<div class="mh-tag {kind}">{"体" if kind == "ti" else "用"}'
                f'<small>{_esc(gua)}·{_esc(wx)}</small></div>')

    def col(label, name, main=False, dong_yao=None, side=""):
        lines = _hexagram_lines(name)
        rows = []
        for i in range(5, -1, -1):  # 上爻 → 初爻
            is_dong = dong_yao is not None and (i + 1) == dong_yao
            mark = (("○" if lines[i] == 1 else "×") if is_dong else "")
            rows.append(f'<div class="mh-yao"><span class="no">{_YAO_NO[i]}</span>'
                        f'{_mh_bar(lines[i] == 1, is_dong)}'
                        f'<span class="mk">{mark}</span></div>')
            if i == 3:  # 四爻与三爻之间断开，分上卦 / 下卦
                rows.append('<div class="mh-sep"></div>')
        cls = "mh-col is-main" if main else "mh-col"
        return (f'<div class="{cls}"><div class="mh-cap"><i>{label}</i>'
                f'<strong>{_esc(name)}</strong></div>'
                f'<div class="mh-body"><div class="mh-lines">{"".join(rows)}</div>'
                f'{side}</div></div>')

    # 体用定位：动爻所在之卦为「用」，另一卦为「体」
    if ti and up and ti == up:
        top_tag, bot_tag = tag("ti", ti, ti_wx), tag("yong", yong, yong_wx)
    elif ti and low and ti == low:
        top_tag, bot_tag = tag("yong", yong, yong_wx), tag("ti", ti, ti_wx)
    else:
        top_tag = bot_tag = ""
    side_html = (f'<div class="mh-side"><div>{top_tag}</div><div>{bot_tag}</div></div>'
                 if (top_tag or bot_tag) else "")

    # 占期：公历 / 农历分栏排，原文一字不删
    note = r.get("note", "")
    if "农历" in note:
        g, l = note.split("农历", 1)
        top = (f'<span><b>{_esc(g.strip())}</b></span>'
               f'<span>农历<b>{_esc(l.strip())}</b></span>')
    else:
        top = f'<span><b>{_esc(note)}</b></span>'

    foot = (f'<div class="mh-foot">'
            f'<span class="mh-pill ti"><small>体卦</small><b>{_esc(ti)}</b>'
            f'<small>（{_esc(ti_wx)}）</small></span>'
            f'<span class="mh-op">→　{_esc(r.get("体用关系", ""))}</span>'
            f'<span class="mh-pill yong"><small>用卦</small><b>{_esc(yong)}</b>'
            f'<small>（{_esc(yong_wx)}）</small></span>'
            f'<div class="mh-note">动爻：第 {_esc(dong)} 爻（○/× 标记）　'
            f'上卦 {_esc(up)}　下卦 {_esc(low)}</div>'
            f'</div>')

    body = f"""
<div class="mh">
  <div class="mh-h"><b>卦象</b><em>本卦 · 互卦 · 变卦</em></div>
  <div class="mh-top">{top}</div>
  <div class="mh-flow">
    {col("本卦", ben, main=True, dong_yao=dong, side=side_html)}
    {col("互卦", hu)}
    {col("变卦", bian)}
  </div>
  {foot}
</div>"""
    save(path, f"梅花易数 · {ben}", body)


# —— 奇门遁甲九宫格 ——
_QIMEN_SHEN = {"符": "值符", "蛇": "螣蛇", "陰": "太阴", "合": "六合",
               "虎": "白虎", "玄": "玄武", "地": "九地", "天": "九天"}


def qimen_html(sj, path):
    """奇门遁甲 -> HTML（洛书九宫格：门/星/神/天盘干/地盘干）"""
    _fanti = {"離": "离", "兌": "兑"}
    def norm(d):
        return {_fanti.get(k, k): v for k, v in d.items()}
    men = norm(sj.get("門", {}) or {})
    xing = norm(sj.get("星", {}) or {})
    shen = norm(sj.get("神", {}) or {})
    tian = norm(sj.get("天盤", {}) or {})
    di = norm(sj.get("地盤", {}) or {})
    # 暗干（飞干）：值使加时干，阳顺阴逆飞九宫
    ag = angan_from_sj(sj)
    angan = {k: v for k, v in (ag[0] if ag else {}).items()}
    order = ["巽", "离", "坤", "震", "中", "兑", "艮", "坎", "乾"]  # 洛书，上南下北
    cells = []
    for g in order:
        if g == "中":
            cells.append(f'<div class="palace"><div class="name">中宫</div>'
                         f'<div class="gz">天盘 {_esc(tian.get("中", "—"))}　地盘 {_esc(di.get("中", "—"))}　暗干 {_esc(angan.get(5, "—"))}</div></div>')
            continue
        m = men.get(g, "—")
        x = xing.get(g, "—")
        if x == "禽":
            x = "芮·禽"
        s = _QIMEN_SHEN.get(shen.get(g, ""), shen.get(g, "—"))
        _gid = {"坎": 1, "坤": 2, "震": 3, "巽": 4, "乾": 6, "兑": 7, "艮": 8, "离": 9}.get(g)
        cells.append(f'<div class="palace"><div class="name">{_esc(g)}宫</div>'
                     f'<div class="stars">门 {_esc(m)} · 星 {_esc(x)} · 神 {_esc(s)}</div>'
                     f'<div class="gz">天盘 {_esc(tian.get(g, "—"))} / 地盘 {_esc(di.get(g, "—"))} / 暗干 {_esc(angan.get(_gid, "—"))}</div></div>')
    body = f"""
<div class="sub">{_esc(sj.get('干支', ''))}　{_esc(sj.get('排局', ''))}　{_esc(sj.get('節氣', ''))}　旬空 {_esc(str(sj.get('旬空', '')))}</div>
<div class="card"><h2>九宫（上南下北）</h2><div class="grid">{''.join(cells)}</div></div>"""
    save(path, f"奇门遁甲 · {sj.get('排局', '')}", body)


# —— 大六壬四课三传图 ——
_TIANJIANG_FULL = {"貴": "贵人", "蛇": "螣蛇", "雀": "朱雀", "合": "六合", "勾": "勾陈",
                   "龍": "青龙", "空": "天空", "虎": "白虎", "常": "太常", "玄": "玄武",
                   "陰": "太阴", "后": "天后"}
# 三传六亲简称 -> 全称
_LIUQIN_FULL = {"父": "父母", "財": "妻财", "财": "妻财", "官": "官鬼", "子": "子孙", "兄": "兄弟"}


def liuren_html(r, path):
    """大六壬 -> HTML（课体格局 + 三传六亲 + 四课 + 天地盘十二宫）"""
    def jiang_full(j):
        return _TIANJIANG_FULL.get(j, j)

    ju = r.get("格局", []) or []
    ju_tags = "".join(f'<span class="tag">{_esc(j)}</span>' for j in ju) or "—"

    chuan = r.get("三傳", {}) or {}
    chuan_cells = []
    for label, key in (("初传", "初傳"), ("中传", "中傳"), ("末传", "末傳")):
        item = chuan.get(key)
        if not item:
            continue
        liuqin = _LIUQIN_FULL.get(item[2], item[2]) if len(item) > 2 else ""
        extra = item[3] if len(item) > 3 else ""
        extra_label = "旬空" if extra == "空" else (f"遁{extra}" if extra else "")
        stars = f"{_esc(jiang_full(item[1]))} · {_esc(liuqin)}"
        if extra_label:
            stars += f" · <span class='dx'>{_esc(extra_label)}</span>"
        chuan_cells.append(f'<div class="palace"><div class="name">{label}</div>'
                           f'<div class="gz">{_esc(item[0])}</div>'
                           f'<div class="stars">{stars}</div></div>')

    ke = r.get("四課", {}) or {}
    ke_cells = []
    for label, key in (("四课", "四課"), ("三课", "三課"), ("二课", "二課"), ("一课", "一課")):
        item = ke.get(key)
        if not item:
            continue
        ke_cells.append(f'<div class="palace"><div class="name">{label}</div>'
                        f'<div class="gz">{_esc(item[0])}</div>'
                        f'<div class="stars">{_esc(jiang_full(item[1]))}</div></div>')

    dz = "子丑寅卯辰巳午未申酉戌亥"
    ztp = r.get("地轉天盤", {}) or {}
    ztj = r.get("地轉天將", {}) or {}
    pan = []
    for z in dz:
        pan.append(f'<div class="palace"><div class="name">{z}</div>'
                   f'<div class="gz">天 {_esc(ztp.get(z, "—"))}</div>'
                   f'<div class="stars">{_esc(jiang_full(ztj.get(z, ""))) or "—"}</div></div>')

    body = f"""
<div class="sub">{_esc(r.get('日期', ''))}　{_esc(r.get('節氣', ''))}　日马 {_esc(r.get('日馬', ''))}</div>
<div class="card" style="text-align:center"><h2>课体格局</h2><div style="font-size:22px;letter-spacing:4px;color:#8c2f1f">{ju_tags}</div></div>
<div class="card"><h2>三传（天将 · 六亲）</h2><div class="grid">{''.join(chuan_cells)}</div></div>
<div class="card"><h2>四课（上神 · 下神 · 天将）</h2><div class="grid">{''.join(ke_cells)}</div></div>
<div class="card"><h2>天地盘（地盘十二宫 · 天盘 · 天将）</h2><div class="grid">{''.join(pan)}</div></div>"""
    save(path, f"大六壬 · {r.get('日期', '')}", body)


# —— 太乙神数 ——
_TAIYI_GONG = {1: "乾", 2: "午", 3: "艮", 4: "卯", 5: "中", 6: "酉", 7: "坤", 8: "子", 9: "巽"}


def _ty_suan(v):
    """主算/客算/定算 list -> 短串"""
    if isinstance(v, list) and v:
        n = v[0]
        tags = [str(t) for t in (v[1] if len(v) > 1 and isinstance(v[1], list) else [])]
        return f"{n}" + ("（" + "、".join(tags) + "）" if tags else "")
    return str(v) if v not in (None, "", []) else "—"


def taiyi_html(r, path):
    """太乙神数 -> HTML（主客算胜负 + 太乙九宫格 + 主星三才 + 二十八宿灾异）"""
    ju = r.get("局式", {}) or {}
    ju_wen = ju.get("文", "")
    gz = "　".join(r.get("干支", []) or [])
    sub = f"{_esc(r.get('太乙計', ''))} / {_esc(r.get('太乙公式類別', ''))}　{_esc(ju_wen)}　积年 {_esc(ju.get('積年數', ''))}　干支 {_esc(gz)}"

    # 主客算对比表
    def row(label, val):
        return f"<tr><th>{label}</th><td>{_esc(_ty_suan(val))}</td></tr>"
    zhuke = "".join([
        row("主算", r.get("主算")), row("主将", r.get("主將")), row("主参", r.get("主參")),
        row("客算", r.get("客算")), row("客将", r.get("客將")), row("客参", r.get("客參")),
        row("定算", r.get("定算")),
    ])
    shengfu = _esc(r.get("推多少以占勝負", "") or r.get("推主客相闗法", ""))
    wujiang = _esc(r.get("推五將發不發", "") or "")

    # 太乙九宫格（太乙宫序，非洛书）
    men = r.get("八門分佈", {}) or {}
    wang = r.get("八宮旺衰", {}) or {}
    lg = r.get("太乙落宮")
    cells = []
    for n in range(1, 10):
        name = _TAIYI_GONG[n]
        cls = "palace ming" if n == lg else "palace"
        mark = "<div class='dx'>★太乙</div>" if n == lg else ""
        cells.append(f'<div class="{cls}"><div class="name">{name}宫({n})</div>'
                     f'<div class="stars">门 {_esc(men.get(n, "—"))} · {_esc(wang.get(n, "—"))}</div>{mark}</div>')

    # 主星
    def star(label, key):
        v = r.get(key)
        if isinstance(v, list):
            v = "、".join(str(x) for x in v)
        return f"<tr><th>{label}</th><td>{_esc(v if v not in (None, '', []) else '—')}</td></tr>" if (v not in (None, "", [])) else ""
    zhuxing = "".join([
        star("太乙落宫", "太乙"), star("天乙", "天乙"), star("地乙", "地乙"), star("直符", "直符"),
        star("四神", "四神"), star("文昌", "文昌"), star("始击", "始擊"), star("计神", "計神"),
        star("合神", "合神"), star("太尊", "太尊"), star("定目", "定目"), star("帝符", "帝符"),
    ])

    # 三才五福
    sancai = "".join([
        star("君基", "君基"), star("臣基", "臣基"), star("民基", "民基"), star("五福", "五福"),
        star("大游", "大游"), star("小游", "小游"), star("飞鸟", "飛鳥"),
    ])

    # 二十八宿 + 灾异
    xiu = []
    for label, key in (("二十八宿值日", "二十八宿值日"), ("太岁宿", "太歲二十八宿"), ("太岁值宿断事", "太歲值宿斷事"),
                       ("始击宿", "始擊二十八宿"), ("始击值宿断事", "始擊值宿斷事")):
        v = r.get(key)
        if v:
            xiu.append(f"<div class='small'><b>{label}</b>：{_esc(v)}</div>")
    zaiyi = []
    for label, key in (("阳九", "陽九"), ("百六", "百六"), ("岁中灾发", "歲中災發")):
        v = r.get(key)
        if v not in (None, "", []):
            zaiyi.append(f"<div class='small'><b>{label}</b>：{_esc(_ty_suan(v) if isinstance(v, (list, dict)) else v)}</div>")

    body = f"""
<div class="sub">{sub}</div>
<div class="card"><h2>主客算（胜负）</h2>
<table>{zhuke}</table>
<div class="warn" style="margin-top:8px">{shengfu}</div>
<div class="small" style="margin-top:4px">{wujiang}</div>
</div>
<div class="card"><h2>太乙九宫（太乙宫序 · 门/旺衰）</h2><div class="grid">{''.join(cells)}</div></div>
<div class="card"><h2>主星</h2><table>{zhuxing}</table></div>
<div class="card"><h2>三才五福</h2><table>{sancai}</table></div>
<div class="card"><h2>二十八宿</h2>{''.join(xiu) or '—'}</div>
<div class="card"><h2>灾异</h2>{''.join(zaiyi) or '—'}</div>"""
    save(path, f"太乙神数 · {ju_wen}", body)

# —— 小六壬 · 六宫掌诀 ——
_XLR_GONG = ["大安", "留连", "速喜", "赤口", "小吉", "空亡"]


def xiaoliuren_html(r, path):
    """小六壬 -> HTML（六宫掌诀格，落宫高亮）。"""
    gong = r.get("落宫", "")
    jx = r.get("吉凶", "")
    cls = "pb-ok" if "吉" in str(jx) else ("pb-bad" if "凶" in str(jx) else "pb-mid")
    cells = []
    for g in _XLR_GONG:
        on = " on" if g == gong else ""
        tip = "落宫" if g == gong else "掌诀"
        cells.append(f'<div class="pb-cell center{on}"><div class="n">{_esc(g)}</div>'
                     f'<div class="s">{tip}</div></div>')
    body = f"""
<div class="pb">
  <div class="pb-h"><b>六宫掌诀</b><em>月 · 日 · 时 顺数落宫</em></div>
  <div class="pb-grid pb-g3">{''.join(cells)}</div>
  <div class="pb-foot">
    <span class="pb-pill {cls}"><small>落宫</small><b>{_esc(gong)}</b></span>
    <span class="pb-pill {cls}"><small>吉凶</small><b>{_esc(jx)}</b></span>
    <span class="pb-note">断：{_esc(r.get("断", ""))}</span>
  </div>
</div>"""
    save(path, f"小六壬 · {gong}", body)


# —— 大六壬 · 三传 / 四课 / 天地盘 ——
_LL_SAN = [("初傳", "初传"), ("中傳", "中传"), ("末傳", "末传")]
_LL_SI = ["一課", "二課", "三課", "四課"]


def liuren_html(r, path):
    """大六壬 -> HTML（三传卡 + 四课格 + 天地盘十二宫条）。"""
    sc = r.get("三傳") or {}
    san = []
    for key, label in _LL_SAN:
        v = sc.get(key) or []
        zhi = v[0] if len(v) > 0 else "—"
        ext = "　".join(x for x in (v[1] if len(v) > 1 else "",
                                    v[2] if len(v) > 2 else "",
                                    v[3] if len(v) > 3 else "") if x)
        san.append(f'<div class="pb-cell"><div class="s">{label}</div>'
                   f'<div class="n">{_esc(zhi)}</div>'
                   f'<div class="s">{_esc(ext)}</div></div>')

    sk = r.get("四課") or {}
    si = []
    for key in _LL_SI:
        v = sk.get(key) or []
        pair = v[0] if len(v) > 0 else "—"
        jiang = v[1] if len(v) > 1 else ""
        si.append(f'<div class="pb-cell center"><div class="s">{_esc(key[0])}课</div>'
                  f'<div class="n">{_esc(pair)}</div>'
                  f'<div class="s">{_esc(jiang)}</div></div>')

    tp = r.get("天地盤") or {}
    tian = tp.get("天盤") or []
    di = tp.get("地盤") or []
    jiang = tp.get("天將") or []
    t12 = ""
    if tian and di:
        rows = []
        for data in (jiang, tian, di):
            if data:
                rows.append("<tr>" + "".join(f"<td>{_esc(x)}</td>" for x in data) + "</tr>")
        t12 = f'<table class="pb-t12">{"".join(rows)}</table>'

    ge = r.get("格局") or []
    ge_html = "".join(f'<span class="pb-pill">{_esc(g)}</span>' for g in ge)
    meta = (f'<span>节气<b>{_esc(r.get("節氣") or "—")}</b></span>'
            f'<span>农历月<b>{_esc(r.get("農曆月") or "—")}</b></span>'
            f'<span>日期<b>{_esc(r.get("日期") or "—")}</b></span>')

    body = f"""
<div class="pb">
  <div class="pb-h"><b>四课三传</b><em>天地盘 · 十二宫</em></div>
  <div class="pb-meta">{meta}</div>
  <div class="pb-grid pb-g3">{''.join(san)}</div>
  <div class="pb-sec">四 课</div>
  <div class="pb-grid pb-g2" style="margin-top:1.8mm">{''.join(si)}</div>
  {t12}
  <div class="pb-foot">{ge_html}</div>
</div>"""
    save(path, f"大六壬 · {r.get('日期') or ''}", body)


# —— 风水（八宅） · 洛书九宫 ——
_FS_ORDER = [["巽", "离", "坤"], ["震", None, "兑"], ["艮", "坎", "乾"]]
_FS_FANG = {"巽": "东南", "离": "正南", "坤": "西南", "震": "正东",
            "兑": "正西", "艮": "东北", "坎": "正北", "乾": "西北"}


def _fs_cls(jx):
    jx = str(jx)
    if "吉" in jx:
        return "pb-ok"
    if "凶" in jx:
        return "pb-bad"
    return "pb-mid"


def fengshui_html(r, path):
    """风水（八宅） -> HTML（洛书九宫格 + 游年九星 + 煞气化解）。"""
    yy = r.get("游年九星") or {}
    cells = []
    for row in _FS_ORDER:
        for gua in row:
            if gua is None:
                cells.append(f'<div class="pb-cell on center"><div class="n">中宫</div>'
                             f'<div class="s">命卦 {_esc(r.get("命卦") or "—")}</div>'
                             f'<div class="s">{_esc(r.get("宅型") or "")}</div></div>')
                continue
            info = yy.get(gua) or {}
            cells.append(f'<div class="pb-cell"><div class="n">{_esc(gua)}'
                         f'<i>{_esc(_FS_FANG.get(gua, ""))}</i></div>'
                         f'<div class="s">{_esc(info.get("九星") or "—")}</div>'
                         f'<span class="t {_fs_cls(info.get("吉凶"))}">'
                         f'{_esc(info.get("吉凶") or "")}</span>'
                         f'<div class="s">{_esc(info.get("含义") or "")}</div></div>')

    meta = (f'<span>命卦<b>{_esc(r.get("命卦") or "—")}</b>'
            f'（{_esc(r.get("东西命") or "")}）</span>'
            f'<span>宅型<b>{_esc(r.get("宅型") or "—")}</b>'
            f'（{_esc(r.get("东西宅") or "")}）</span>'
            f'<span>坐向<b>{_esc(r.get("坐向") or "—")}</b></span>'
            f'<span>宅命<b>{_esc(r.get("宅命相配") or "—")}</b></span>')

    sha = r.get("煞气") or {}
    li_sha = sha.get("理煞") or []
    hua = sha.get("化解") or []
    two = ""
    if li_sha or hua:
        a = "".join(f"<li>{_esc(x)}</li>" for x in li_sha)
        b = "".join(f"<li>{_esc(x)}</li>" for x in hua)
        two = (f'<div class="pb-two">'
               f'<div><div class="pb-sec">理 煞</div><ul class="pb-list">{a}</ul></div>'
               f'<div><div class="pb-sec">化 解</div><ul class="pb-list">{b}</ul></div>'
               f'</div>')

    body = f"""
<div class="pb">
  <div class="pb-h"><b>八宅游年</b><em>九宫 · 游年九星</em></div>
  <div class="pb-meta">{meta}</div>
  <div class="pb-grid pb-g3">{''.join(cells)}</div>
  {two}
</div>"""
    save(path, f"风水 · {r.get('宅型') or r.get('命卦') or ''}", body)


# —— 金口诀 · 四位课式 ——
_JK_ORDER = ["人元", "贵神", "将神", "地分"]


def _jk_cell(label, v):
    if not isinstance(v, dict):
        return (f'<div class="pb-cell center"><div class="s">{_esc(label)}</div>'
                f'<div class="n">{_esc(v)}</div></div>')
    sym = v.get("符号") or v.get("名") or "—"
    nm = v.get("名") if (v.get("符号") and v.get("名") != v.get("符号")) else ""
    extra = "　".join(str(x) for x in (nm, v.get("五行") or "") if x)
    return (f'<div class="pb-cell center"><div class="s">{_esc(label)}</div>'
            f'<div class="n">{_esc(sym)}</div>'
            f'<div class="s">{_esc(extra)}</div></div>')


def jinkoujue_html(r, path):
    """金口诀 -> HTML（人元/贵神/将神/地分 四位竖课 + 用爻 + 五动三动）。"""
    sw = r.get("四位") or {}
    keys = [k for k in _JK_ORDER if k in sw] + [k for k in sw if k not in _JK_ORDER]
    cells = "".join(_jk_cell(k, sw[k]) for k in keys)

    wx = r.get("旺相休囚") or {}
    wx_html = "".join(f'<span class="pb-pill"><small>{_esc(k)}</small>'
                      f'<b>{_esc(v)}</b></span>' for k, v in wx.items())

    dong = []
    for tag, name in (("五动", r.get("五动") or []), ("三动", r.get("三动") or [])):
        for item in name:
            if isinstance(item, (list, tuple)) and item:
                dong.append(f'<div class="pb-cell"><div class="n">{_esc(item[0])}</div>'
                            f'<div class="s">{_esc(item[1] if len(item) > 1 else "")}</div>'
                            f'<div class="s">{_esc(item[2] if len(item) > 2 else "")}</div></div>')
    dong_html = (f'<div class="pb-sec">五 动 · 三 动</div>'
                 f'<div class="pb-grid pb-g2" style="margin-top:1.8mm">{"".join(dong)}</div>'
                 ) if dong else ""

    sk = r.get("生克断") or []
    sk_html = ""
    if sk:
        sk_html = ('<div class="pb-sec">生 克 断</div><ul class="pb-list">'
                   + "".join(f"<li>{_esc(x)}</li>" for x in sk) + "</ul>")

    meta = (f'<span>节气<b>{_esc(r.get("节气") or "—")}</b></span>'
            f'<span>月将<b>{_esc(r.get("月将") or "—")}</b></span>'
            f'<span>日干支<b>{_esc(r.get("日干支") or "—")}</b></span>'
            f'<span>时干支<b>{_esc(r.get("时干支") or "—")}</b></span>'
            f'<span>昼夜<b>{_esc(r.get("昼夜") or "—")}</b></span>'
            f'<span>贵人顺逆<b>{_esc(r.get("顺逆") or "—")}</b></span>')

    yong = r.get("用爻") or ""
    zong = r.get("总断") or ""

    body = f"""
<div class="pb">
  <div class="pb-h"><b>四位课式</b><em>人元 · 贵神 · 将神 · 地分</em></div>
  <div class="pb-meta">{meta}</div>
  <div class="pb-two" style="grid-template-columns:34mm 1fr">
    <div class="pb-grid" style="grid-template-columns:1fr">{cells}</div>
    <div>
      <div class="pb-sec">用 爻</div>
      <div class="s" style="font-size:8.6pt;color:#1F2A37;line-height:1.8">{_esc(yong)}</div>
      <div class="pb-sec">旺 相 休 囚</div>
      <div class="pb-foot" style="border-top:0;margin-top:1.4mm;padding-top:0">{wx_html}</div>
      {dong_html}
      {sk_html}
    </div>
  </div>
  {f'<div class="pb-foot"><span class="pb-note">总断：{_esc(zong)}</span></div>' if zong else ''}
</div>"""
    save(path, f"金口诀 · {r.get('日干支') or ''}", body)


# —— 七政四余 · 十二宫星盘 ——
def qizheng_html(r, path):
    """七政四余 -> HTML（十二宫星盘 + 七政四余落宫 + 相位）。"""
    gong = r.get("十二宫") or []
    srcs = (r.get("七政") or {}, r.get("四余") or {})
    by_idx = {}
    for src in srcs:
        for name, info in src.items():
            if not isinstance(info, dict):
                continue
            idx = info.get("宫位")
            by_idx.setdefault(idx, []).append((name, info))

    cells = []
    for i, g in enumerate(gong):
        stars = by_idx.get(i) or []
        chips = "".join(
            f'<span class="t {"pb-ok" if "吉" in str(inf.get("吉凶", "")) else "pb-bad"}">'
            f'{_esc(n)}{("·" + str(inf.get("庙旺"))) if inf.get("庙旺") else ""}</span>'
            for n, inf in stars)
        on = " on" if g.get("宫名") == "命宫" else ""
        cells.append(f'<div class="pb-cell{on}"><div class="n">{_esc(g.get("宫名", ""))}'
                     f'<i>{_esc(g.get("地支", ""))} {_esc(g.get("星座", ""))}</i></div>'
                     f'<div>{chips or "<span class=pb-mid>—</span>"}</div></div>')

    ph = (r.get("相位分析") or {}).get("重要相位") or []
    ph_html = "".join(
        f'<li>{_esc(p.get("星曜", ""))}　{_esc(p.get("相位", ""))}　'
        f'{_esc(p.get("角度", ""))}°　<span class='
        f'"{"pb-ok" if "吉" in str(p.get("吉凶", "")) else "pb-bad"}">{_esc(p.get("吉凶", ""))}</span></li>'
        for p in ph)

    meta = (f'<span>公历<b>{_esc(r.get("公历时间") or "—")}</b></span>'
            f'<span>四柱<b>{_esc(r.get("农历四柱") or "—")}</b></span>'
            f'<span>地点<b>{_esc(r.get("地点") or "—")}</b></span>')

    jus = r.get("断语") or []

    body = f"""
<div class="pb">
  <div class="pb-h"><b>十二宫星盘</b><em>七政 · 四余</em></div>
  <div class="pb-meta">{meta}</div>
  <div class="pb-grid pb-g3">{''.join(cells)}</div>
  {f'<div class="pb-two"><div><div class="pb-sec">重 要 相 位</div><ul class="pb-list">{"".join(ph_html)}</ul></div><div><div class="pb-sec">断 语</div><ul class="pb-list">{"".join(f"<li>{_esc(x)}</li>" for x in jus) or "<li>—</li>"}</ul></div></div>' if (ph_html or jus) else ''}
</div>"""
    save(path, f"七政四余 · {r.get('公历时间') or ''}", body)


# —— 择日 · 建除黄道 ——
def zeri_html(r, path):
    """择日 -> HTML（择日评分 + 建除/黄道/二十八宿 + 十二时辰吉凶）。"""
    grade = str(r.get("等级") or "")
    gcls = "pb-bad" if "凶" in grade else ("pb-ok" if "吉" in grade else "pb-mid")
    hours = r.get("时辰") or []
    cur = (r.get("当前时辰") or {}).get("时辰")

    cells = []
    for h in hours:
        jx = str(h.get("吉凶") or "")
        cls = "pb-ok" if "吉" in jx else ("pb-bad" if "凶" in jx else "pb-mid")
        on = " on" if h.get("时辰") == cur else ""
        cells.append(f'<div class="pb-cell center{on}"><div class="n">{_esc(h.get("时辰", ""))}</div>'
                     f'<div class="s">{_esc(h.get("干支", ""))}　{_esc(h.get("时间", ""))}</div>'
                     f'<span class="t {cls}">{_esc(jx)}</span></div>')

    sha = r.get("神煞") or {}
    ji = sha.get("吉神") or []
    xiong = sha.get("凶煞") or []
    rec = r.get("推荐时辰") or []
    rec_txt = "、".join(x.get("时辰", "") if isinstance(x, dict) else str(x)
                       for x in rec) or "—"

    meta = (f'<span>日期<b>{_esc(r.get("日期") or "—")}</b></span>'
            f'<span>日干支<b>{_esc(r.get("干支") or "—")}</b></span>'
            f'<span>建除<b>{_esc(r.get("建除") or "—")}</b>'
            f'（{_esc(r.get("建除吉凶") or "")}）</span>'
            f'<span>黄道<b>{_esc(r.get("黄道") or "—")}</b>'
            f'（{_esc(r.get("黄道吉凶") or "")}）</span>'
            f'<span>二十八宿<b>{_esc(r.get("二十八宿") or "—")}</b>'
            f'（{_esc(r.get("宿吉凶") or "")}）</span>')

    body = f"""
<div class="pb">
  <div class="pb-h"><b>择日课盘</b><em>建除 · 黄道 · 二十八宿</em></div>
  <div class="pb-meta">{meta}</div>
  <div class="pb-grid pb-g3">{''.join(cells)}</div>
  <div class="pb-foot">
    <span class="pb-pill {gcls}"><small>等级</small><b>{_esc(grade)}</b></span>
    <span class="pb-pill {gcls}"><small>综合评分</small><b>{_esc(r.get("综合评分", "—"))}</b></span>
    <span class="pb-pill pb-ok"><small>吉神</small><b>{_esc("、".join(ji) or "—")}</b></span>
    <span class="pb-pill pb-bad"><small>凶煞</small><b>{_esc("、".join(xiong) or "—")}</b></span>
    <span class="pb-note">推荐时辰：{_esc(rec_txt)}</span>
  </div>
</div>"""
    save(path, f"择日 · {r.get('日期') or ''}", body)
