# -*- coding: utf-8 -*-
"""报告产线·通用适配器：任何术法的终端输出 → duan-v1 payload → md/html。

为什么只有这一条产线
--------------------
报告不是某个术法的私产。`util.report` 是唯一渲染器（duan-v1 → Markdown + 自包含 HTML），
术法侧只负责「把盘面事实与断语喂进 payload」，不各写一套排版。这样 16 术的对外交付物
结构一致：盘面事实 / 原文依据 / 断语与依据 / 应期 / 趋吉避凶 / 白话解读 / 边界 / 免责。

两个入口（都不落中间文件）
--------------------------
1. `emit()`：术法终端输出直接进产线（`cast.py <术法> --out`）；
2. `emit_from_source()`：只读一份按 `docs/<术>.md`「输出格式」写好的文案文件出报告
   （`cast.py <术法> --report-from 文案.md --out <前缀>`），不重跑术法。

三档装配（按质量从高到低，报告结构不变）
----------------------------------------
1. 专用装配器：`util.touzi_report`（投资占验）。有真实盘面结构、矩阵、逐术断语。
2. 半通用：术法有 `pan_json()` 时，用结构化盘面做 facts（后续逐个补专用）。
3. 通用兜底（本模块）：从文案里取「键：值」做事实行、取断言行做 claims。
   **不伪造盘面字段**——宁可少写，不编造。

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


def emit_from_source(shufa, src_path, out_prefix, question="", moment="", title=None):
    """只读一份文案文件（按 docs 写好的文案）→ duan-v1 payload → 文档模型 → md/html。"""
    with open(src_path, encoding="utf-8") as f:
        text = f.read()
    return emit(shufa, text, out_prefix, question=question, moment=moment, title=title)


_SOURCE_HEAD_RE = re.compile(r"^(【[^】\n]{1,50}】|\[[^\]\n]{1,50}\])(.*)$")
# 文档式段头：`**① 起法/依据（盘面事实）**`（各术 docs 输出契约的样例写法）
_SOURCE_CIRCLED_RE = re.compile(
    r"^(?:\*\*)?\s*[①②③④⑤⑥⑦⑧⑨⑩]\s*([^（(：:*\n]{2,20})(?:[（(][^)）]*[)）])?\s*(?:\*\*)?\s*[：:]?\s*(.*)$")
_SOURCE_INLINE_LABELS = {"[吉]", "[凶]", "[中]", "[高]", "[低]", "[规则推演]", "[主观推断]"}
_SOURCE_CLASSIC_RE = re.compile(r"^\[(吉|凶|中)\]\s*(.+)（([^()（）]+):(\d+)）\s*$")
_SOURCE_KV_RE = re.compile(r"^([^：:]{1,24})[：:]\s*(.*)$")
_SOURCE_MATRIX_RE = re.compile(r"^(\S{1,16})[ \t]{2,}(.+)$")
_SOURCE_YAO_HEADERS = ("六神", "爻位")
_SOURCE_SUBHEAD_RE = re.compile(r"^[◈◆◇⚡⚠🔬💡]")


def _source_kv(text):
    """只把真正的短字段名解析成键值，避免时间 10:30、长断语中的冒号被拆错。"""
    m = _SOURCE_KV_RE.match(text)
    if not m or text.startswith(("http", "→", "{")):
        return None
    key = m.group(1).strip()
    if re.search(r"\d", key) or re.search(r"[（）()【】\[\]—=]", key):
        return None
    if "→" in key and "结论" not in key:
        return None
    if re.search(r"\s{2,}", key):
        return None
    key = re.sub(r"^[•·→✓]\s*", "", key)
    if not key:
        return None
    return key, m.group(2).strip()


def _source_role(title):
    if title == "盘面事实":
        return "facts"
    if "一眼摘要" in title or "结论摘要" in title:
        return "summary"
    if "应期" in title or "时间节奏" in title:
        return "timing"
    if "趋吉避凶" in title or "行动建议" in title:
        return "actions"
    if "断语编译" in title or "典籍" in title or title in ("原文", "原文依据", "原文+解读", "原文＋解读"):
        return "quotes"
    if "白话" in title:
        return "baihua"
    return "custom"


def _source_blocks(lines, role):
    """原文行 → 表格、列表、引文、专题正文；这里只组装数据，不负责 HTML 排版。"""
    blocks, i = [], 0
    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()
        if not stripped:
            i += 1
            continue

        if stripped.startswith("{") and stripped.endswith("}"):
            blocks.append({"type": "data", "text": stripped})
            i += 1
            continue

        if role == "quotes":
            q = _SOURCE_CLASSIC_RE.match(stripped)
            if q:
                blocks.append({"type": "quote", "verdict": q.group(1),
                               "text": q.group(2), "book": q.group(3), "loc": q.group(4)})
                i += 1
                continue

        m = _SOURCE_HEAD_RE.match(stripped)
        if (raw[:1].isspace() and m and m.group(1) not in _SOURCE_INLINE_LABELS) \
                or _SOURCE_SUBHEAD_RE.match(stripped):
            label = m.group(1) if m else stripped
            blocks.append({"type": "subheading", "text": label})
            tail = m.group(2).strip() if m else ""
            if tail:
                blocks.append({"type": "paragraph", "text": tail})
            i += 1
            continue

        # 六爻等术已有对齐表头，直接转换成真正的报告表格，而非等宽原文。
        if stripped.startswith(_SOURCE_YAO_HEADERS) and re.search(r"[ \t]{2,}", stripped):
            rows = [re.split(r"[ \t]{2,}", stripped)]
            i += 1
            while i < len(lines) and re.match(r"^(青龙|白虎|朱雀|玄武|勾陈|腾蛇)\s", lines[i].strip()):
                rows.append(re.split(r"[ \t]{2,}", lines[i].strip()))
                i += 1
            blocks.append({"type": "matrix", "rows": rows, "header": True})
            continue

        kv = _source_kv(stripped)
        if kv:
            if not kv[1]:
                blocks.append({"type": "subheading", "text": stripped})
                i += 1
                continue
            rows = []
            while i < len(lines):
                parsed = _source_kv(lines[i].strip())
                if not parsed or not parsed[1]:
                    break
                rows.append([parsed[0], parsed[1]])
                i += 1
            blocks.append({"type": "rows", "rows": rows})
            continue

        if stripped.startswith(("•", "·", "→", "✓")):
            items = []
            while i < len(lines) and lines[i].strip().startswith(("•", "·", "→", "✓")):
                items.append(re.sub(r"^(?:•|·|→|✓)\s*", "", lines[i].strip()))
                i += 1
            blocks.append({"type": "list", "items": items})
            continue

        # 「人物  [高]...」「旺衰  偏旺...」这类双栏数据，整理为专题表。
        if _SOURCE_MATRIX_RE.match(stripped) and not stripped.startswith(_SOURCE_YAO_HEADERS):
            rows = []
            while i < len(lines):
                m2 = _SOURCE_MATRIX_RE.match(lines[i].strip())
                if not m2 or _source_kv(lines[i].strip()):
                    break
                rows.append([m2.group(1), m2.group(2).strip()])
                i += 1
            if len(rows) >= 2:
                blocks.append({"type": "rows", "rows": rows})
                continue
            if rows:
                blocks.append({"type": "paragraph", "text": lines[i - 1].strip()})
                continue

        blocks.append({"type": "paragraph", "text": stripped})
        i += 1
    return blocks


def _clean_source_label(text):
    return re.sub(r"^[\s◈◆◇⚡⚠🔬💡🧭🎨💼🔢🎁🍵]+", "", text or "").rstrip("：:")


def _bazi_item(text):
    m = re.match(r"^(.*?)〔(大吉|吉|凶|中性|中)〕(\S*)\s+—\s+(.+)$", text)
    if m:
        return {"title": m.group(1), "verdict": m.group(2),
                "meta": m.group(3), "desc": m.group(4)}
    parts = re.split(r"\s+—\s+", text, maxsplit=1)
    return {"title": parts[0], "verdict": "", "meta": "",
            "desc": parts[1] if len(parts) > 1 else ""}


def _bazi_pan_blocks(lines):
    """八字开盘不是散文段落：编译为生辰信息、四柱、五行和分类条目。"""
    blocks, current, notice, i = [], None, None, 0
    while i < len(lines):
        raw, stripped = lines[i], lines[i].strip()
        if not stripped:
            i += 1
            continue
        meta = re.match(
            r"^公历(?P<date>\d{4}-\d{2}-\d{2})\s+(?P<time>\d{2}:\d{2}:\d{2})\s+"
            r"农历(?P<lunar>.+?)\s+性别(?P<gender>\S+)$", stripped)
        if meta:
            blocks.append({"type": "meta_grid", "items": [
                {"label": "公历", "value": f"{meta.group('date')} {meta.group('time')}"},
                {"label": "农历", "value": meta.group("lunar")},
                {"label": "性别", "value": meta.group("gender")}]})
            current = notice = None
            i += 1
            continue
        tokens = stripped.split()
        is_chart = tokens and ((tokens[0] in ("乾造", "坤造") and len(tokens) >= 5)
                               or (tokens[0].startswith("四柱:") and len(tokens) >= 5))
        if is_chart:
            hidden = {}
            if i + 1 < len(lines) and lines[i + 1].strip().startswith("藏干十神") \
                    and "藏:" in lines[i + 1]:
                hidden_text = lines[i + 1].strip().split(":", 1)[-1]
                marks = list(re.finditer(r"([子丑寅卯辰巳午未申酉戌亥])藏:", hidden_text))
                for j, mark in enumerate(marks):
                    end = marks[j + 1].start() if j + 1 < len(marks) else len(hidden_text)
                    hidden[mark.group(1)] = hidden_text[mark.end():end].strip()
                i += 1
            pillars = []
            for label, ganzi in zip(("年柱", "月柱", "日柱", "时柱"), tokens[-4:]):
                pillars.append({"label": label, "ganzi": ganzi,
                                "hidden": hidden.get(ganzi[-1], "")})
            blocks.append({"type": "bazi_chart", "kind": tokens[0].rstrip(":"),
                           "pillars": pillars, "extra_rows": []})
            current = notice = None
            i += 1
            continue
        field = re.match(r"^(十神|五行|纳音|地势|空亡):\s*(.+)$", stripped)
        if field and blocks and blocks[-1]["type"] == "bazi_chart":
            chart = blocks[-1]
            key = {"十神": "shishen", "五行": "wuxing", "纳音": "nayin",
                   "地势": "dishi", "空亡": "kongwang"}[field.group(1)]
            values = field.group(2).split()
            if len(values) == 4:
                for pillar, value in zip(chart["pillars"], values):
                    pillar[key] = value
            else:
                chart["extra_rows"].append([field.group(1), field.group(2)])
            i += 1
            continue
        extra = re.match(r"^(藏干|藏干十神|日主):\s*(.+)$", stripped)
        if extra and blocks and blocks[-1]["type"] == "bazi_chart":
            blocks[-1]["extra_rows"].append([extra.group(1), extra.group(2)])
            i += 1
            continue
        if stripped.startswith("五行力量"):
            meters = [{"label": k, "value": float(v)}
                      for k, v in re.findall(r"([金木水火土])([\d.]+)%", stripped)]
            blocks.append({"type": "meters", "title": "五行力量", "items": meters})
            current = notice = None
            i += 1
            continue
        if stripped in ("神煞:", "神煞：", "刑冲合害:", "刑冲合害："):
            current = notice = None
            i += 1
            continue
        if _SOURCE_SUBHEAD_RE.match(stripped):
            current = {"type": "card_group", "title": _clean_source_label(stripped), "items": []}
            blocks.append(current)
            notice = None
            i += 1
            continue
        inline = re.match(r"^【(综合|建议)】\s*(.*)$", stripped)
        if inline:
            notice = {"type": "notice", "title": inline.group(1),
                      "text": inline.group(2), "items": []}
            blocks.append(notice)
            current = None
            i += 1
            continue
        luck = re.match(r"^(起运|交运|起运规则):\s*(.+)$", stripped)
        if luck:
            if not blocks or blocks[-1].get("type") != "rows" or blocks[-1].get("group") != "luck":
                blocks.append({"type": "rows", "group": "luck", "rows": []})
            blocks[-1]["rows"].append([luck.group(1), luck.group(2)])
            current = notice = None
            i += 1
            continue
        if stripped.startswith("大运:"):
            blocks.append({"type": "luck_cycle", "title": "大运序列",
                           "items": [x.strip() for x in stripped.split(":", 1)[1].split("->") if x.strip()]})
            current = notice = None
            i += 1
            continue
        if notice is not None and stripped.startswith(("•", "·", "→")):
            notice["items"].append(re.sub(r"^(?:•|·|→)\s*", "", stripped))
        elif current is not None:
            current["items"].append(_bazi_item(stripped))
        else:
            blocks.extend(_source_blocks([raw], "custom"))
        i += 1
    return blocks


def _bazi_summary_blocks(lines):
    blocks = []
    for raw in lines:
        stripped = raw.strip()
        if not stripped:
            continue
        tokens = stripped.split()
        if tokens and tokens[0] in ("乾造", "坤造") and len(tokens) >= 5:
            blocks.append({"type": "summary_lead", "text": stripped})
            continue
        m = re.match(
            r"^日元\s+(\S+)\s+·\s+([^·]+?)\s+·\s+喜(.+?)\s+忌(.+?)\s+·\s+"
            r"综合\s+(\d+/100)\s+(\S+)$", stripped)
        if m:
            blocks.append({"type": "summary_cards", "items": [
                {"label": "日主", "value": m.group(1)},
                {"label": "旺衰", "value": m.group(2).strip()},
                {"label": "喜用", "value": m.group(3).strip()},
                {"label": "忌神", "value": m.group(4).strip()},
                {"label": "综合评分", "value": m.group(5)},
                {"label": "综合评级", "value": m.group(6)}]})
            continue
        blocks.extend(_source_blocks([raw], "summary"))
    return blocks


def _bazi_analysis_blocks(lines, plain_as_lead=False):
    blocks = []
    for raw in lines:
        stripped = raw.strip()
        if not stripped:
            continue
        if stripped.startswith("得令"):
            scores = []
            for part in stripped.split("；"):
                m = re.match(r"^(得令|得地|得势|得生)(\d+)分(?:\((.*)\))?$", part)
                if m:
                    scores.append({"label": m.group(1), "score": m.group(2),
                                   "hint": m.group(3) or ""})
            if scores:
                blocks.append({"type": "score_grid", "items": scores})
                continue
        if "→" in stripped:
            blocks.append({"type": "chain", "items": [x.strip() for x in stripped.split("→") if x.strip()]})
            continue
        if plain_as_lead:
            blocks.append({"type": "summary_lead", "text": stripped})
        else:
            blocks.extend(_source_blocks([raw], "custom"))
    return blocks


def _bazi_overview_blocks(lines):
    text = " ".join(x.strip() for x in lines if x.strip())
    m = re.match(r"^(\d+/100)\s+(\S+)\s+\((.*)\)$", text)
    if not m:
        return _source_blocks(lines, "custom")
    items = [{"label": "综合评分", "value": m.group(1)},
             {"label": "综合评级", "value": m.group(2)}]
    for part in m.group(3).split("；"):
        pair = re.match(r"^(.+?)\s+(\d+)$", part.strip())
        if pair:
            items.append({"label": pair.group(1), "value": pair.group(2)})
    return [{"type": "summary_cards", "items": items}]


def _bazi_preference_blocks(lines):
    text = " ".join(x.strip() for x in lines if x.strip())
    m = re.search(r"喜[：:]\s*(.+?)\s+忌[：:]\s*(.+?)\s+调候[：:]\s*(.+)$", text)
    if not m:
        return _source_blocks(lines, "custom")
    return [{"type": "summary_cards", "items": [
        {"label": "喜用五行", "value": m.group(1)},
        {"label": "忌神五行", "value": m.group(2)},
        {"label": "调候参考", "value": m.group(3)}]}]


def _bazi_chain_document_blocks(lines):
    items, blocks = [], []
    for raw in lines:
        stripped = raw.strip()
        if not stripped:
            continue
        if stripped.startswith("{") and stripped.endswith("}"):
            if items:
                blocks.append({"type": "chain", "items": items})
                items = []
            blocks.append({"type": "data", "text": stripped})
            continue
        if "→" in stripped and not re.match(r"^\S+\s{2,}", stripped):
            items.extend(x.strip() for x in stripped.split("→") if x.strip())
        else:
            items.append(re.sub(r"\s{2,}", "　｜　", stripped))
    if items:
        blocks.append({"type": "chain", "items": items})
    return blocks


def _bazi_reasoning_blocks(lines):
    verdict, items, notes = "", [], []
    for raw in lines:
        stripped = raw.strip()
        if not stripped:
            continue
        m = re.match(r"^.+?→\s*结论[：:]\s*(吉|凶|中)$", stripped)
        if m:
            verdict = m.group(1)
            continue
        m = re.match(r"^[·•]?\s*([^：:]+)[：:]\s*(吉|凶|中)｜(.+)$", stripped)
        if m:
            items.append({"label": m.group(1).strip(), "verdict": m.group(2),
                          "detail": m.group(3).strip()})
        else:
            notes.append(re.sub(r"^[·•]\s*", "", stripped))
    return [{"type": "reasoning", "verdict": verdict, "items": items, "notes": notes}]


def _doc_head(line):
    """识别段头：`【原文】…` / `[装卦]…` / `**① 起法/依据（盘面事实）**`。

    各术 docs 的输出契约样例用「圈号 + 粗体」写段头，产线必须认，不能只认【】。
    """
    m = _SOURCE_HEAD_RE.match(line)
    if m and m.group(1) not in _SOURCE_INLINE_LABELS:
        return m.group(1), m.group(2).strip()
    m = _SOURCE_CIRCLED_RE.match(line)
    if m:
        return f"【{m.group(1).strip()}】", (m.group(2) or "").strip().strip("*").strip()
    return None


def source_sections(text, shufa=""):
    """把各术原文编译成报告章节模型；原文只是输入，不作为一整块再次输出。"""
    sections, current = [], None
    for raw in full_text(text).split("\n"):
        stripped = raw.strip()
        head = _doc_head(stripped) if not raw[:1].isspace() else None
        if head:
            label, tail = head
            title = label.strip("【】[]")
            first_pan = not sections and current is None and label.startswith("[") \
                and title not in ("装卦", "旺衰量化", "格局", "合化")
            if first_pan:
                title = "盘面事实"
            current = {"title": title, "role": _source_role(title), "lines": []}
            sections.append(current)
            if tail:
                current["lines"].append(tail)
            continue
        if current is None:
            current = {"title": "盘面事实", "role": "facts", "lines": []}
            sections.append(current)
        current["lines"].append(raw.rstrip())
    for sec in sections:
        lines = sec.pop("lines")
        if shufa == "八字" and sec["role"] == "facts":
            sec["blocks"] = _bazi_pan_blocks(lines)
        elif shufa == "八字" and sec["role"] == "summary":
            sec["blocks"] = _bazi_summary_blocks(lines)
        elif shufa == "八字" and sec["title"] in ("用神分析", "旺衰量化", "格局"):
            sec["blocks"] = _bazi_analysis_blocks(lines)
        elif shufa == "八字" and sec["title"] in ("合化", "病药框架"):
            sec["blocks"] = _bazi_analysis_blocks(lines, plain_as_lead=True)
        elif shufa == "八字" and sec["title"] == "综合评分":
            sec["blocks"] = _bazi_overview_blocks(lines)
        elif shufa == "八字" and sec["title"] == "喜忌五行":
            sec["blocks"] = _bazi_preference_blocks(lines)
        elif shufa == "八字" and sec["title"] == "八字推演链":
            sec["blocks"] = _bazi_chain_document_blocks(lines)
        elif shufa == "八字" and sec["title"] == "分段推理":
            sec["blocks"] = _bazi_reasoning_blocks(lines)
        else:
            sec["blocks"] = _source_blocks(lines, sec["role"])
    return [s for s in sections if s["blocks"]]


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

    parsed_sections = source_sections(text, shufa)
    summary_sec = next((s for s in parsed_sections if s["role"] == "summary"), None)
    summary_bits = []
    for block in (summary_sec or {}).get("blocks") or []:
        if block["type"] == "paragraph":
            summary_bits.append(block["text"])
        elif block["type"] == "summary_cards":
            summary_bits.extend(f"{x['label']}：{x['value']}" for x in block["items"])
        elif block["type"] == "rows":
            summary_bits.extend(f"{r[0]}：{r[1]}" for r in block["rows"])
    term_items = find_terms(text)
    term_summary = "；".join(f"{x['词']}：{x['义']}" for x in term_items[:2]) \
        or "本盘术语与取值见「术语小抄」。"
    question_summary = "；".join(summary_bits[:2]) or "；".join(hl[:2]) \
        or f"本次{shufa}的判断见各专题章节。"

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
        "terms": term_items,
        "segments": parse_segments(text),
        "source_sections": parsed_sections,
        "facts": facts,
        "claims": claims,
        "timing": timing,
        "actions": {"qu": qu, "bi": bi,
                    "step": "今天做一件小事：把这份报告里你最在意的一条断语记下来，到观察点只核对它有没有兑现。"},
        "baihua": {
            "shuyu": term_summary,
            "wenshi": question_summary,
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


def manifest_doc(shufa, text, out_md, question="", moment="", title=None):
    """术法输出 → 盘面骨架（盘图 + 八列总表 + 附录五件）落 md，返回路径。

    与 `emit()` 分工：`emit()` 出「给人读的报告」；本函数出「给写作者写、给校验器查的
    底账骨架」——字段/盘面值/编号/盘图已全给，通道与程度留白待判。
    """
    from util import pan_manifest
    return pan_manifest.write(shufa, text, out_md, question=question,
                              moment=moment, title=title)
