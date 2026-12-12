# -*- coding: utf-8 -*-
"""双格式报告回归：Markdown + 自包含 HTML，同源渲染、对外降噪、12 术可渲染。

验收：
1. payload 不合法（非对象 / 缺 claims）必须拒绝；
2. Markdown 七段齐全（盘面事实/分段推理/断语/应期/趋吉避凶/白话/一小步）；
3. HTML 自包含：无外链、无脚本、含内联样式，可离线打开；
4. 两格式内容一致（关键句子两边都在）；
5. 对外降噪：塞入 R 编号 / Det / 脚本名 / `文件:行号` 后，渲染结果 0 泄漏；
6. 证据只留书名（`《火珠林》:46` → `《火珠林》`）；
7. 12 术盘面 + 推理链都能渲染，且 md/html 均非空；
8. `--strict` 下质检不过拒绝出报告。

运行: python tests/report_regression.py
"""
import json
import os
import subprocess
import sys
import tempfile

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
from util import report  # noqa: E402
from judge import reasoning_chain  # noqa: E402

FAILS = []
SHUFA = {"xiaoliuren": "小六壬", "meihua_time": "梅花", "meihua_num": "梅花",
         "liuyao": "六爻", "liuren": "大六壬", "jinkoujue": "金口诀", "qimen": "奇门",
         "taiyi": "太乙", "bazi": "八字", "zhiwei": "紫微", "qizheng": "七政四余",
         "fengshui": "风水", "zeri": "择日"}


def ck(name, cond, detail=""):
    print(("  ✓ " if cond else "  ✗ ") + name + (f"  {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def payload(**kw):
    p = {
        "schema": "duan-v1", "method": "小六壬",
        "facts": [{"name": "落宫", "value": "速喜"}, {"name": "吉凶", "value": "吉"}],
        "claims": [{
            "text": "落速喜，事快而有喜",
            "evidence": [{"type": "classic", "ref": "《小六壬》:6"},
                         {"type": "rule", "ref": "R-XLR-11"},
                         {"type": "pan", "ref": "落宫"}],
            "confidence": "中",
        }],
        "timing": {"text": "数日内见分晓", "note": "六宫只给快慢"},
        "actions": {"qu": "宜速行、宜主动", "bi": "勿拖延", "step": "今天就把事约上"},
        "baihua": {"shuyu": "速喜属火，主快速喜庆", "wenshi": "这事会来得比较快"},
        "disclaimer": "仅供传统文化研习参考，不构成任何决策依据。",
    }
    p.update(kw)
    return p


def main():
    print("[校验] 不合法 payload")
    for bad in ([], {"claims": []}, {"facts": []}):
        try:
            report.build(bad)
            ck(f"拒绝 {str(bad)[:20]}", False)
        except ValueError:
            ck(f"拒绝 {str(bad)[:20]}", True)

    doc = report.build(payload())
    md, htm = report.to_md(doc), report.to_html(doc)

    print("[结构] 六段齐全（只增不减）")
    ck("必查段落清单", report.REQUIRED_SECTIONS ==
       ("盘面事实", "原文依据", "应期", "趋吉避凶", "白话解读", "免责"))
    ck("md 六段齐全", not report.check_sections(md), str(report.check_sections(md)))
    ck("html 六段齐全", not report.check_sections(htm), str(report.check_sections(htm)))
    ck("缺段即拒绝产出", bool(report.check_sections("# 只有标题")))

    print("[原文依据] 原句与出处都保留")
    q_payload = payload(claims=[{
        "text": "六宫轮转推演，据月日时落宫断吉凶",
        "evidence": [{"type": "classic", "ref": "小六壬:6",
                      "quote": "六宫轮转推演"},
                     {"type": "pan", "ref": "落宫"}],
        "confidence": "中"}], limitation="盘面事实只记录落宫，不得由宫名推断具体日期与人名。")
    dq = report.build(q_payload)
    mdq, htmq = report.to_md(dq), report.to_html(dq)
    ck("md 含原句", "六宫轮转推演" in mdq)
    ck("md 含出处书名", "《小六壬》" in mdq)
    ck("html 含 blockquote", 'class="quote"' in htmq and "六宫轮转推演" in htmq)
    ck("边界段已渲染", "边界" in mdq and "不得由宫名推断" in mdq)
    ck("有原文时仍六段齐全", not report.check_sections(mdq, htmq))

    print("[Markdown] 七段齐全")
    for sec in ("盘面事实", "分段推理", "断语与依据", "应期", "趋吉避凶", "白话解读", "一小步"):
        if sec == "分段推理":
            continue  # 无 chain 时不出现，单独测
        ck(f"含「{sec}」", sec in md, sec)
    ck("含免责", "仅供传统文化研习参考" in md)

    print("[HTML] 自包含")
    ck("有内联 style", "<style>" in htm and "color" in htm)
    ck("无 script 标签", "<script" not in htm.lower())
    ck("无外链资源", 'src="http' not in htm and 'href="http' not in htm
       and "url(http" not in htm)
    ck("声明 UTF-8", 'charset="utf-8"' in htm)
    ck("有打印样式", "@media print" in htm)
    ck("含完整灵狐主标（非旧头像）", 'class="logo-mark"' in htm
       and 'alt="涂青玉·完整灵狐主标"' in htm and "object-fit:contain" in htm
       and report.MASCOT_B64 != report._MASCOT_FALLBACK_B64)
    ck("含品牌名", "爻狐涂知" in htm and "YAOHU TUZHI" in htm)

    print("[一致性] 两格式同源")
    for key in ("落速喜，事快而有喜", "数日内见分晓", "宜速行、宜主动", "速喜属火"):
        ck(f"md 含「{key[:8]}」", key in md)
        ck(f"html 含「{key[:8]}」", key in htm)

    print("[降噪] 对外不泄漏内部标识")
    noisy = payload(claims=[{
        "text": "结论（规则 R-XLR-01）cast.py --time 参见 小六壬.txt:36（Det）",
        "evidence": [{"type": "classic", "ref": "《小六壬》:6"},
                     {"type": "rule", "ref": "R-XLR-11"}],
        "confidence": "高",
    }])
    d2 = report.build(noisy)
    ck("渲染后 0 泄漏", not report.leakage(d2), str(report.leakage(d2)[:3]))
    body2 = report._strip_appendix(report.to_md(d2))
    ck("正文已剔除 R 编号", "R-XLR" not in body2)
    ck("正文已剔除 Det", "Det" not in body2)
    ck("正文已剔除脚本名", "cast.py" not in body2)
    ck("正文已剔除文件名行号", ".txt:36" not in body2)
    ck("剔除后仍是完整句子", "结论" in body2 and "断法规则" in body2)

    print("[证据] 只留书名")
    ck("书名保留", "《小六壬》" in doc["claims"][0]["evidence"], doc["claims"][0]["evidence"])
    ck("行号已去掉", ":6" not in doc["claims"][0]["evidence"])
    ck("规则证据转人话", "断法规则" in doc["claims"][0]["evidence"])
    ck("盘面证据保留字段名", "落宫" in doc["claims"][0]["evidence"])

    print("[12 术] 盘面 + 推理链都能渲染")
    with open(G.GOLD, encoding="utf-8") as f:
        cases = json.load(f)["cases"]
    covered, bad = set(), []
    for case in cases:
        sf = SHUFA[case["method"]]
        pan = G.build_pan(case)
        chain = reasoning_chain.run(sf, pan)
        d = report.build(payload(method=sf), pan=pan, chain=chain,
                         meta={"方法": sf, "占期": case["input"].get("time", "—")})
        a, b = report.to_md(d), report.to_html(d)
        if not a.strip() or not b.strip() or report.leakage(d):
            bad.append(case["id"])
        if "分段推理" not in a:
            bad.append(case["id"] + ":缺分段")
        covered.add(sf)
    ck("12 术全部可渲染且无泄漏", not bad, "；".join(bad[:4]))
    ck("覆盖 12 术", len(covered) == 12, str(sorted(covered)))

    print("[盘图] 内联 SVG / 九宫格")
    with open(G.GOLD, encoding="utf-8") as f:
        cases2 = json.load(f)["cases"]
    have, none = {}, set()
    for case in cases2:
        sf = SHUFA[case["method"]]
        if sf in have or sf in none:
            continue
        pan = G.build_pan(case)
        d = report.pan_diagram(sf, pan)
        if d:
            have[sf] = d
        else:
            none.add(sf)
    ck("有盘图的术 ≥7", len(have) >= 7, str(sorted(have)))
    ck("梅花/六爻 含 SVG", "<svg" in have["梅花"]["html"] and "<svg" in have["六爻"]["html"])
    ck("大六壬/太乙/紫微/八字 有结构图", all(
        len(have[k]["html"]) > 500 for k in ("大六壬", "太乙", "紫微", "八字")))
    ck("金口诀/七政四余/择日 已补盘图",
       all(k in have for k in ("金口诀", "七政四余", "择日")), str(sorted(have)))
    ck("十二术均有盘图（不再有无图术）", not none, str(sorted(none)))

    dg = report.build(payload(method="梅花"), pan=None, diagram=have["梅花"])
    md3, htm3 = report.to_md(dg), report.to_html(dg)
    ck("HTML 含 pan-diagram 容器", 'class="pan-diagram"' in htm3)
    ck("盘图 CSS 已作用域隔离", ".pan-diagram .card" in htm3 or ".pan-diagram .gua-col" in htm3)
    ck("嵌图后仍无 script", "<script" not in htm3.lower())
    ck("嵌图后仍无外链资源", 'src="http' not in htm3 and 'href="http' not in htm3
       and "url(http" not in htm3)
    ck("嵌图后 0 泄漏", not report.leakage(dg), str(report.leakage(dg)[:2]))
    ck("Markdown 提示盘图见 HTML", "盘图见同目录 HTML 版" in md3)

    print("[不丢内容] 原始分析进附录，正文降噪只替换不删除")
    long_text = "这一条断语很长，包含全部判断依据与推演过程" * 6
    keep_payload = payload(claims=[{
        "text": long_text + "（依据 R-MHC-02，Det 事实层，cast.py --time 起盘）",
        "evidence": [{"type": "classic", "ref": "梅花易数:269",
                      "quote": "克应之期看自己之动静"},
                     {"type": "rule", "ref": "R-MHC-02"},
                     {"type": "pan", "ref": "体用关系"}],
        "confidence": "中"}])
    dk = report.build(keep_payload)
    mdk, htmk = report.to_md(dk), report.to_html(dk)
    ck("附录存在（md）", "附录：原始分析" in mdk)
    ck("附录存在（html）", "details" in htmk and "附录：原始分析" in htmk)
    ck("原句一字不丢", long_text in mdk and long_text in htmk)
    ck("附录保留原始 R 编号", "R-MHC-02" in mdk)
    ck("附录保留文件行号", "梅花易数:269" in mdk)
    ck("附录保留 quote", "quote=克应之期看自己之动静" in mdk)
    ck("正文把 R 编号换成可读说法", "断法规则" in mdk)
    ck("正文不出现 R 编号", "R-MHC-02" not in report._strip_appendix(mdk))
    ck("正文无内部标识泄漏", not report.leakage(dk), str(report.leakage(dk)[:2]))
    dk2 = report.build(keep_payload, include_raw=False)
    ck("--no-raw 时无附录", "附录：原始分析" not in report.to_md(dk2))

    print("[原输出] cast 原有段落一个没少")
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    pc = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "cast.py"),
                         "liuyao", "--time", "2026-10-07 10:00"],
                        capture_output=True, text=True, encoding="utf-8",
                        errors="replace", env=env, cwd=ROOT)
    for seg in ("六爻·铜钱卦", "本卦", "占时", "装卦", "一眼摘要", "分段推理"):
        ck(f"cast 输出含「{seg}」", seg in pc.stdout, seg)
    ck("cast 默认仍附 gate 行", "[gate]" in pc.stderr)

    print("[写出] md + html 落盘")
    tmp = tempfile.mkdtemp(prefix="yaohu_report_")
    prefix = os.path.join(tmp, "sub", "rpt")
    md_p, html_p = report.write(doc, prefix)
    ck("md 已写", os.path.exists(md_p) and os.path.getsize(md_p) > 200)
    ck("html 已写", os.path.exists(html_p) and os.path.getsize(html_p) > 800)
    ck("目录自动创建", os.path.isdir(os.path.dirname(md_p)))

    print("[通用产线] 任何术法的 --out 都走同一条报告产线")
    from util import report_adapter
    sample = """[小六壬] 农历2026年冬月初三 亥时
月->小吉  日->大安  时->空亡
落宫: 空亡
【排盘分类】
  ◈ 贵人吉神：
      太极贵人〔吉〕巳 — 好学上进，喜神秘事物
【一眼摘要】小六壬 · 落宫：空亡
吉凶：凶 · 落空，劳而无功
应期：数日内见分晓，主迟
"""
    pl = report_adapter.payload_from_text("小六壬", sample)
    dgen = report.build(pl)
    mdg, htmg = report.to_md(dgen), report.to_html(dgen)
    ck("通用 payload 有 facts", bool(pl["facts"]))
    ck("通用 payload 有 claims", bool(pl["claims"]))
    ck("通用报告六段齐全", not report.check_sections(mdg, htmg),
       str(report.check_sections(mdg, htmg)))
    ck("通用报告无 script", "<script" not in htmg.lower())
    ck("通用报告 0 泄漏", not report.leakage(dgen), str(report.leakage(dgen)[:2]))
    ck("通用报告不吐 gate/JSON 噪声",
       "[gate]" not in mdg and "schema=" not in mdg)
    ck("原文已编译为结构化章节", bool(pl["source_sections"])
       and {"facts", "summary", "custom"}.issubset({s["role"] for s in pl["source_sections"]}))
    ck("盘面内容归位为报告表格", "| 落宫 | 空亡 |" in mdg and "月->小吉" in mdg)
    ck("原术摘要归位为独立报告章节", "、一眼摘要" in mdg)
    ck("分类内容使用报告子标题与正文",
       "### ◈ 贵人吉神：" in mdg and "太极贵人〔吉〕巳" in mdg)
    ck("HTML 使用真正的报告表格与章节",
       'class="source-table"' in htmg and "<h2>一眼摘要</h2>" in htmg)
    ck("报告不再附原文副本或重复抽取断语",
       "原术输出（原文保留）" not in mdg and "原术输出（原文保留）" not in htmg
       and "断语与依据" not in mdg and mdg.count("太极贵人〔吉〕巳") == 1)
    qsample = """[六爻] 公历2026-10-09 10:30 农历八月廿九
【用神断语编译】典籍断语逐条判定
  [吉] 生用神之神旺相者则以吉断（增删卜易:445）
"""
    qpl = report_adapter.payload_from_text("六爻", qsample)
    qdoc = report.build(qpl)
    qmd, qhtml = report.to_md(qdoc), report.to_html(qdoc)
    ck("时间中的冒号不被误拆成字段",
       "公历2026-10-09 10:30 农历八月廿九" in qmd and "| 公历2026-10-09 10 |" not in qmd)
    ck("典籍断语归位为引文组件",
       "、原文依据" in qmd and "「生用神之神旺相者则以吉断」" in qmd
       and "——《增删卜易》" in qmd and '<blockquote class="quote">' in qhtml)

    bsample = """[八字] 公历1990-01-01 12:00:00 农历一九八九年腊月初五 性别男
乾造 己巳 丙子 丙寅 甲午
藏干十神:巳藏:丙(比肩) 戊(食神) 庚(偏财)  子藏:癸(正官)  寅藏:甲(偏印) 丙(比肩) 戊(食神)  午藏:丁(劫财) 己(伤官)
五行力量: 木66.0% 火80.0% 土35.2% 金12.0% 水32.0%
神煞:
  ◈ 文星学业：
  学堂〔吉〕巳 — 学业有成，才华出众
刑冲合害:
  ◆ 六冲（变动之象）：
  子午相冲（月-时） — 子午冲：水火相冲，主变动、冲突、情绪波动
【一眼摘要】乾造 己巳 丙子 丙寅 甲午
日元 丙(火) · 弱(36分) · 喜木、火 忌土、水、金 · 综合 65/100 中上
【用神分析】日主丙寅(火) 得分 36 分 → 弱 连续ratio 0.50 → 偏旺
得令0分(月支本气正官(官杀))；得地23分(四支比劫根)；得势5分(天干比劫)；得生8分(印)
【格局】正官（月支本气癸(正官)）→ 破格有救：见破格十神(伤官)，但有救应(印)
【趋吉避凶】按喜用（木、火）增润，忌神（土、水、金）减耗
🧭 吉利方位：东方（木）、南方（火）
"""
    bpl = report_adapter.payload_from_text("八字", bsample)
    bdoc = report.build(bpl)
    bhtml = report.to_html(bdoc)
    btypes = {b["type"] for s in bpl["source_sections"] for b in s["blocks"]}
    ck("八字原文编译为语义组件而非通用段落",
       {"meta_grid", "bazi_chart", "meters", "card_group", "summary_cards",
        "score_grid", "chain"}.issubset(btypes))
    ck("命盘、分类卡、量化条与推理链均有独立版式",
       all(x in bhtml for x in ('class="natal-chart"', 'class="feature-group"',
                                'class="meter-grid"', 'class="summary-grid"',
                                'class="score-grid"', 'class="chain-flow"')))
    ck("选中的生辰与神煞不再退化为 source-p/source-sub",
       '<p class="source-p">公历1990' not in bhtml
       and '<h3 class="source-sub">神煞' not in bhtml
       and '<p class="source-p">学堂' not in bhtml)
    ck("表头移除装饰 Emoji", "<th>🧭" not in bhtml and "<th>吉利方位</th>" in bhtml)
    ck("命令名映射到术法名", report_adapter.shufa_of("liuyao") == "六爻"
       and report_adapter.shufa_of("touzi") == "投资占验")
    _pg = os.path.join(tmp, "gen_report")
    _m, _h = report_adapter.emit("小六壬", sample, _pg)
    ck("通用产线可落盘", os.path.exists(_m) and os.path.exists(_h))

    print("[文案] 按 docs 写好的文案文件可直接出报告（不重跑术法）")
    _src = os.path.join(tmp, "wenan.md")
    with open(_src, "w", encoding="utf-8") as f:
        f.write(sample)
    _m2, _h2 = report_adapter.emit_from_source("小六壬", _src, os.path.join(tmp, "wy_report"))
    ck("只读文案即可出报告", os.path.exists(_m2) and os.path.exists(_h2))
    ck("从文案出的报告保留原术结构",
       "、一眼摘要" in open(_m2, encoding="utf-8").read())

    _rrp = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "cast.py"),
                           "xiaoliuren", "--report-from", _src,
                           "--out", os.path.join(tmp, "cli_rpt")],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, cwd=ROOT)
    ck("--report-from 只读文案出报告",
       _rrp.returncode == 0 and os.path.exists(os.path.join(tmp, "cli_rpt.md")))

    print("[strict] 质检不过拒绝出报告")
    bad_payload = payload(claims=[{"text": "大吉", "evidence": [], "confidence": "高"}])
    pj = os.path.join(tmp, "bad.json")
    with open(pj, "w", encoding="utf-8") as f:
        json.dump(bad_payload, f, ensure_ascii=False)
    rp = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "libs", "util", "report.py"),
                         "--payload", pj, "--out", os.path.join(tmp, "x"), "--strict"],
                        capture_output=True, text=True, encoding="utf-8")
    ck("strict 拒绝并退出 1", rp.returncode == 1)
    ck("拒绝时不出文件", not os.path.exists(os.path.join(tmp, "x.md")))

    print()
    if FAILS:
        print(f"结果: 失败 {len(FAILS)} 项")
        for f in FAILS:
            print("  - " + f)
        sys.exit(1)
    print("结果: 全部通过")


if __name__ == "__main__":
    main()
