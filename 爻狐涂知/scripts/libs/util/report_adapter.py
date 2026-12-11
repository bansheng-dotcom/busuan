# -*- coding: utf-8 -*-
"""报告产线·通用适配器：任何术法的终端输出 → duan-v1 payload → md/html。

为什么只有这一条产线
--------------------
报告不是某个术法的私产。`util.report` 是唯一渲染器（duan-v1 → Markdown + 自包含 HTML），
术法侧只负责「把盘面事实与断语喂进 payload」，不各写一套排版。这样 16 术的对外交付物
结构一致：盘面事实 / 原文依据 / 断语与依据 / 应期 / 趋吉避凶 / 白话解读 / 边界 / 免责。

三档装配（按质量从高到低，报告结构不变）
----------------------------------------
1. 专用装配器：`util.touzi_report`（投资占验）。有真实盘面结构、矩阵、逐术断语。
2. 半通用：术法有 `pan_json()` 时，用结构化盘面做 facts（后续逐个补专用）。
3. 通用兜底（本模块）：直接从终端摘要（`cast.py <术法> --out`）里取「键：值」做事实行、
   取断言行做 claims。**不伪造盘面字段**——宁可少写，不编造。

口径（与 SKILL.md「输出规范」一致，不得放宽）
---------------------------------------------
只写本术能断的范围；不出现内部编号、脚本信息、价格/数额/买卖指令；应期只作观察刻度；
免责与边界每次必附。
"""
import datetime as _dt
import re

# cast.py 子命令 → 术法名
CLI_SHUAFA = {
    "meihua-time": "梅花", "meihua": "梅花", "meihua-num": "梅花",
    "meihua-guanwu": "梅花", "meihua-shengyin": "梅花", "meihua-zishu": "梅花",
    "meihua-duanfa": "梅花", "xiaoliuren": "小六壬", "liuyao": "六爻",
    "liuren": "大六壬", "jinkoujue": "金口诀", "qimen": "奇门", "taiyi": "太乙神数",
    "bazi": "八字", "bazi-liunian": "八字", "liuyue": "八字", "zhiwei": "紫微斗数",
    "qizheng": "七政四余", "fengshui": "风水", "zeri": "择日", "hehun": "八字合婚",
    "touzi": "投资占验", "shefu": "射覆", "shiwu": "失物寻人",
}

_JSON_BANNER = ("【盘面事实层 JSON】", "【多窗盘面事实层 JSON】", "schema=")
_NOISE = ("[gate]", "[小六壬]", "警告：")

# 通用边界：不碰价格/数额/买卖，不替代专业判断
LIMITATION = ("本报告只呈现该术在本次盘面能断的范围（倾向、关系、应期提示）；"
              "不得由卦象推断具体价格、金额、点位、买卖指令或替代医疗/法律/投资等专业判断。")

DISCLAIMER = ("以上内容属传统术数文化研习，仅供娱乐与文化参考，不构成医疗、法律、投资、"
              "婚姻等任何专业决策依据。重大事项请咨询相应专业人士、理性判断。")


def shufa_of(cmd):
    return CLI_SHUAFA.get(cmd, cmd or "占卜")


def _clean(ln):
    """去掉行首缩进与项目符号，保留原句（一字不删）。"""
    return ln.strip().lstrip(" 　·-—*#").strip()


def _split(text):
    """把终端输出切成（键值对, 断句行）。跳过 JSON 段与 gate/警告噪声。"""
    kv, prose, skip_json = [], [], False
    for raw in (text or "").splitlines():
        ln = _clean(raw)
        if not ln:
            continue
        if any(ln.startswith(b) for b in _NOISE):
            continue
        if any(b in ln for b in _JSON_BANNER):
            skip_json = True
            continue
        if skip_json:
            continue
        # 标题行（【xxx】）作段落名，同时也是一句可读断语
        if ln.startswith("【") and ln.endswith("】"):
            prose.append(ln.strip("【】"))
            continue
        m = re.match(r"^([^：:]{2,16})[：:](.+)$", ln)
        if m and not ln.startswith(("http", "→")):
            k = re.sub(r"[【】\[\]［］]", "", m.group(1)).strip()
            kv.append((k, m.group(2).strip()))
        elif len(ln) >= 12 and not ln.startswith(("+", "-", "|", "=")):
            prose.append(ln)
    return kv, prose


# 哪些「键：值」行本身是断语（该进 claims，而不是只当事实）
_CLAIM_KEYS = ("断语", "结论", "吉凶", "判", "断法", "综合")


def payload_from_text(shufa, text, question="", moment="", title=None):
    """终端摘要 → duan-v1 payload。facts 取键值行，claims 取断语行，二者不重复。"""
    kv, prose = _split(text)

    facts = [{"name": k, "value": v} for k, v in kv[:20]]
    claims, seen = [], set()
    for k, v in kv:
        if any(x in k for x in _CLAIM_KEYS):
            t = f"{k}：{v}" if len(k) > 2 else v
            if t not in seen:
                seen.add(t)
                claims.append({"text": t,
                               "evidence": [{"type": "rule", "ref": f"{shufa}.{k}"}],
                               "confidence": "中"})
    for p in prose:
        if p in seen:
            continue
        seen.add(p)
        claims.append({
            "text": p,
            "evidence": [{"type": "rule", "ref": f"{shufa}.断法"}],
            "confidence": "中",
        })
    claims = claims[:10]
    if not claims:
        claims = [{"text": f"{shufa}：本次盘中未见可独立成条的断语，仅列盘面事实。",
                   "evidence": [{"type": "rule", "ref": f"{shufa}.断法"}],
                   "confidence": "低"}]

    def _pick(*keys):
        for k, v in kv:
            if any(x in k for x in keys):
                return v
        return ""

    timing_text = _pick("应期", "节点", "时间窗")
    timing = {
        "text": timing_text or f"{shufa}本术未给应期刻度：到点只看断语里的信号是否兑现。",
        "note": "应期是观察刻度、不是承诺日期；到点只核对信号，不据此替换专业判断。",
    }
    qu = _pick("趋吉", "宜", "吉法") or "按上文断语里「顺」的那一侧安排节奏"
    bi = _pick("避凶", "忌", "凶法") or "按上文断语里「滞/克」的那一侧留出退路"
    baihua_last = prose[-1] if prose else ""
    return {
        "schema": "duan-v1",
        "method": title or f"{shufa}（通用报告产线）",
        "meta": {
            "方法": f"{shufa}（通用报告产线）",
            "占期": moment or _dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "问事": question or "本次所问之事",
            "综合结论": kv[0][1] if kv else f"{shufa}盘面见下",
        },
        "facts": facts,
        "claims": claims,
        "timing": timing,
        "actions": {"qu": qu, "bi": bi,
                    "step": "今天做一件小事：把这份报告里你最在意的一条断语记下来，到观察点只核对它有没有兑现。"},
        "baihua": {
            "shuyu": f"本报告是「{shufa}」终端摘要的排版版：事实行与断语行逐条对应，未改写、未增删。"
                     f"术语解释见上文断语；如需典籍原句与行号（考据层），请用该术法的专用装配器。",
            "wenshi": baihua_last or f"本次{shufa}的结论见「断语与依据」，先看方向，再看应期。",
        },
        "limitation": LIMITATION,
        "disclaimer": DISCLAIMER,
    }


def emit(shufa, text, out_prefix, question="", moment="", title=None):
    """跑完整产线：payload → 文档模型 → md/html。返回 (md 路径, html 路径)。"""
    from util import report
    payload = payload_from_text(shufa, text, question=question, moment=moment, title=title)
    doc = report.build(payload)
    return report.write(doc, out_prefix)
