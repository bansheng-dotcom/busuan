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
# 程序性噪声：命令行、seed、重放提示，一概不进报告
_NOISE = ("[gate]", "[小六壬]", "警告：", "seed=", "重放", "python scripts", "--json", "--out")
# 盘面表格行（六神爻表、爻画）属于事实，不该被当成断语
_NOISE_ANY = ("seed=", "重放", "铜钱摇", "自下而上", "━", "六神 爻位", "schema=",
              "六神", "爻位", "爻画")
_YAO_ROW = re.compile(r"^(青龙|白虎|朱雀|玄武|勾陈|腾蛇)\s*(初|二|三|四|五|上)爻")
# 这些「键：值」不是盘面字段，而是断语/应期，归到 claims
_CLAIM_KEYS = ("断语", "结论", "吉凶", "判", "断法", "综合", "用神", "世应", "评分", "分段推理")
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
        if any(b in ln for b in _NOISE_ANY) or _YAO_ROW.match(ln):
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
            v = m.group(2).strip()
            # 断语类不占盘面事实的位置；同名键只留最后一次（如「用神」会在多处出现）
            if any(x in k for x in _CLAIM_KEYS):
                prose.append(f"{k}：{v}" if len(k) > 2 else v)
            else:
                kv.append((k, v))
        elif len(ln) >= 12 and not ln.startswith(("+", "-", "|", "=")):
            prose.append(ln)
    # 事实去重：同名键以后出现的为准（后面的读数更完整）
    merged, order = {}, []
    for k, v in kv:
        if k not in order:
            order.append(k)
        merged[k] = v
    return [(k, merged[k]) for k in order], prose


# 哪些「键：值」行本身是断语（该进 claims，而不是只当事实）


# 术语小抄：只解释本盘真出现的词，避免堆词典
TERMS = {
    "用神": "六爻里代表所问之事的那个六亲（问财看妻财、问事业看官鬼、问文书看父母）",
    "妻财": "代表钱、财物、收益的那一爻",
    "官鬼": "代表压力、约束、疾病、政策的那一爻",
    "兄弟": "代表劫财、竞争、同辈",
    "子孙": "代表生财之源、福气、解忧之物",
    "父母": "代表文书、房子、消息、长辈",
    "世爻": "代表你自己（或你这一方）",
    "应爻": "代表对方、市场、外部环境",
    "旬空": "这一爻暂时落空：事情虚而未实，出了这旬才填实",
    "月破": "被月令冲掉，力量受损，像被戳破的气球",
    "动爻": "会变的爻，一动就生变，事情往往由它起",
    "旺衰": "用神在这段时间的力量（旺/相/休/囚/死）",
    "六冲": "六爻的冲卦，波动大、来得快去得也快",
    "体用": "梅花里「体」是你与持仓，「用」是对方与外部反馈，看两者谁生谁克",
    "体卦": "梅花里代表自己一方的卦",
    "用卦": "梅花里代表对方一方的卦",
    "互卦": "过程：事情中间会怎么走",
    "变卦": "结果：事情最后变成什么",
    "落宫": "小六壬掐到的宫位，定快慢吉凶（大安/留连/速喜/赤口/小吉/空亡）",
    "三传": "大六壬的初传/中传/末传，对应开头/中段/结尾",
    "格局": "某术法里成型的组合名（如「八专」「稼穑」），代表一类特征",
    "值使": "奇门当值的门，代表事情推进的通道；门吉则路通",
    "生门": "奇门八门之一，主生机与财路",
    "甲子戊": "奇门里的财神（戊为钱财之象）",
    "四位": "金口诀的人元/贵神/将神/地分，对应天时/外力/财/地",
    "五动": "金口诀的财动/贼动/妻动/鬼动/官动，是四位生克的成型判断",
    "建除": "择日十二神（建除满平定执破危成收开闭），配黄道黑道判当日宜忌",
    "黄道": "吉日；对立面是黑道（凶日）",
    "日主": "八字里代表你自己的那个天干",
    "命宫": "紫微/七政里代表这盘核心的宫位",
    "大限": "十年一步的运势段落",
    "流年": "当年的运势",
    "岁运": "八字里的流年与大运",
}

_SEG_RE = re.compile(r"^(.{1,12}?)[（(]([^)）]{1,8})[)）][：:]\s*(.+)$")


def find_terms(text):
    """从终端输出里挑出真出现的术语，并尽量带出它在盘上的取值。"""
    kv, _ = _split(text)
    out = []
    for term, mean in TERMS.items():
        if term not in text:
            continue
        hit = ""
        for k, v in kv:
            if term in k:
                hit = v[:40]
                break
        out.append({"词": term, "义": mean, "盘": hit})
    # 有盘上取值的排前面（读起来才有对照）；无取值的只留 2 条补充
    out.sort(key=lambda x: (not x["盘"],))
    withv = [x for x in out if x["盘"]]
    nov = [x for x in out if not x["盘"]][:2] if withv else [x for x in out if not x["盘"]][:4]
    return (withv + nov)[:6]


def parse_segments(text):
    """解析【分段推理】区块：段名（吉/凶/中）：说明。"""
    out, inside = [], False
    for raw in (text or "").splitlines():
        ln = _clean(raw)
        if ln.startswith("【分段推理】") or "分段推理" in ln[:8]:
            inside = True
            continue
        if inside and ln.startswith("【"):
            inside = False
        if not inside:
            continue
        m = _SEG_RE.match(ln)
        if m:
            v = m.group(2)
            out.append({"name": m.group(1).strip(),
                        "verdict": "吉" if "吉" in v else ("凶" if "凶" in v else "中"),
                        "detail": m.group(3).strip()})
    return out[:8]


def full_text(text):
    """原术输出全文：除了 gate 行与 JSON 段，一个字都不删。

    报告第一原则是「原文全留」——抽取式摘要可以加，不能替代原有的输出结构。
    """
    out, skip_json = [], False
    for raw in (text or "").replace("\r\n", "\n").split("\n"):
        ln = raw.rstrip()
        if ln.strip().startswith("[gate]"):
            continue
        if any(b in ln for b in _JSON_BANNER):
            skip_json = True
            continue
        if skip_json:
            continue
        out.append(ln)
    return "\n".join(out).strip("\n")


def payload_from_text(shufa, text, question="", moment="", title=None):
    """终端摘要 → duan-v1 payload。facts 取键值行，claims 取断语行，二者不重复。"""
    kv, prose = _split(text)

    facts = [{"name": k, "value": v} for k, v in kv[:18]]
    claims, seen = [], set()
    for p in prose:
        if p in seen or len(p) < 8:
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

    # 三句话看懂：一句结论 + 一条最具体的断语 + 应期。给不读长文的人一个入口。
    def _is_key(p):
        return any(w in p for w in ("结论", "评分", "吉凶", "综合", "旺衰", "世应", "断：", "判"))

    hl = []
    for p in prose:
        if _is_key(p) and len(p) <= 60:
            hl.append(p)
            break
    if not hl and kv:
        hl.append(f"{kv[0][0]}：{kv[0][1]}")
    for p in prose:
        if p not in hl and 12 <= len(p) <= 70:
            hl.append(p)
            break
    hl.append(f"应期：{timing_text}" if timing_text
              else "应期：本术未给刻度，到点只看断语里的信号是否兑现。")

    return {
        "schema": "duan-v1",
        "method": title or f"{shufa}（通用报告产线）",
        "meta": {
            "方法": f"{shufa}（通用报告产线）",
            "占期": moment or _pick("占时", "时间", "干支") or
                    _dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "问事": question or _pick("问事", "所问") or "本次所问之事",
            "综合结论": kv[0][1] if kv else f"{shufa}盘面见下",
        },
        "highlights": hl[:3],
        "terms": find_terms(text),
        "segments": parse_segments(text),
        "raw_text": full_text(text),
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
