# -*- coding: utf-8 -*-
"""盘面清单产线：pan JSON → F 编号骨架 + 字符画盘图 + 附录五件。

为什么要有这一层
----------------
`RULE_SPEC_盘面覆盖 v4` 要求每份报告都有一张「盘面影响总表」（八列）和一个盘图。
手工从盘面 JSON 抄 40 行表：慢、易漏字段、编号易乱。本模块把**可机械化的那部分**交出去：

    pan JSON  →  字段行（编号/字段/盘面值/簇）  +  字符画盘图  +  附录骨架

**不可机械化的那部分原样留白**：通道、程度、落段、说明的后半句（如何影响/为何无影响）
必须由写作者逐行判——填「待判」交不了差，`tests/fcfv_test.py` 会判不合格。
这就是本模块的边界：产线负责「一个字段都不许丢」，写作者负责「一条影响都不许空」。

一张表八列（v4 §1）
-------------------
| 编号 | 字段 | 盘面值 | 簇 | 通道 | 程度 | 落段 | 说明 |

- 编号：按簇序生成 F01…Fn，簇内按传统读序，全局连续；
- 字段/盘面值/簇：由本模块填；
- 通道/程度/落段/说明：留「待判」，或对「盘面没输出的字段」直接写明缺参数。

字符画（v4 §4）
---------------
六爻 → 爻画（自下而上六爻 + 六神/世应/空破动 + 变卦）
奇门 → 九宫格（宫·门 / 星·神 / 天盘干/地盘干）
其余术 → 盘面分区图（字段不丢，图型待补），无盘之术明写「无盘图」。
图后附「对照」一行，把图上各层指回 F 编号，形成「看图 → 查表 → 引结论」。

口径
----
不写脚本名、不写规则编号、不写 Det/Sto/Und——落盘的是给人看的底账。
"""
import datetime
import json
import os
import re
import unicodedata

# 盘面 JSON 用繁体（兑/离/时/门/星…），底账用简体
_SIMP = str.maketrans({
    "兌": "兑", "離": "离", "時": "时", "馬": "马", "盤": "盘", "節": "节",
    "氣": "气", "陰": "阴", "陽": "阳", "門": "门", "傷": "伤", "開": "开",
    "驚": "惊", "長": "长", "運": "运", "鶴": "鹤", "攝": "摄", "軒": "轩",
    "轅": "辕", "搖": "摇", "龍": "龙", "國": "国", "關": "关", "賊": "贼",
    "風": "风", "雲": "云", "師": "师", "輔": "辅", "沖": "冲", "宮": "宫",
    "斷": "断", "剋": "克", "應": "应", "實": "实", "義": "义", "驛": "驿",
    "蓋": "盖", "餘": "余", "衝": "冲", "歲": "岁", "曆": "历", "籥": "籥",
    "臨": "临", "養": "养", "絕": "绝", "祿": "禄", "貴": "贵", "將": "将",
    "陣": "阵", "啟": "启", "閉": "闭", "滿": "满", "執": "执", "閏": "闰",
    "傳": "传", "課": "课", "將": "将", "盤": "盘", "龍": "龙",
})

CHANNEL_TODO = "待判"
DEGREE_TODO = "待判"
NOTE_TODO = "待判：如何影响／为何无影响"

# 盘面 JSON 里的元数据键，不进总表
_META = ("schema", "limitation", "确定性")


def _s(x):
    return str(x).translate(_SIMP)


def _cell(x):
    """表格单元格：去换行、去竖线，避免把八列表撑破。"""
    return _s(x or "").replace("\n", " ").replace("|", "／").strip()


# ---------------------------------------------------------------- 取值格式化

def fmt_value(v):
    """盘面值 → 一行可读文本（不丢值，只压格式）。

    值域型（九宫八门、天盘干…）压成「坤景·离杜·…」；同值多位压成「六位皆巽」。
    """
    if v is None:
        return ""
    if isinstance(v, str):
        return _s(v)
    if isinstance(v, bool):
        return "是" if v else "否"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, list):
        items, out = [], []
        for x in v:
            t = fmt_value(x)
            if t:
                items.append(t)
        if not items:
            return ""
        if len(items) > 2 and len(set(items)) == 1:
            return "%d 位皆%s" % (len(items), items[0])
        out = "、".join(items)
        return out
    if isinstance(v, dict):
        parts = []
        for k, x in v.items():
            t = fmt_value(x)
            parts.append("%s%s" % (_s(k), t if t else "（空）"))
        return "·".join(parts)
    return _s(v)


def extract_pan(text):
    """从术法终端输出里取盘面事实层 JSON；取不到返回 None。"""
    if not text:
        return None
    i = text.find('"schema"')
    if i < 0:
        return None
    j = text.rfind("{", 0, i)
    if j < 0:
        return None
    try:
        obj, _ = json.JSONDecoder().raw_decode(text[j:])
    except ValueError:
        return None
    return obj if isinstance(obj, dict) else None


# ---------------------------------------------------------------- 六爻：卦与爻

_YAO_YANG = "━━━"
_YAO_YIN = "━　━"
# 八卦三爻，自下而上：1 阳 0 阴
_GUA8 = {
    "乾": (1, 1, 1), "兑": (1, 1, 0), "离": (1, 0, 1), "震": (1, 0, 0),
    "巽": (0, 1, 1), "坎": (0, 1, 0), "艮": (0, 0, 1), "坤": (0, 0, 0),
}
_NAT2GUA = {"天": "乾", "泽": "兑", "火": "离", "雷": "震",
            "风": "巽", "水": "坎", "山": "艮", "地": "坤"}
_CHUN = {"乾为天": "乾", "坤为地": "坤", "震为雷": "震", "巽为风": "巽",
         "坎为水": "坎", "离为火": "离", "艮为山": "艮", "兑为泽": "兑"}
_LIUCHONG = {"乾为天", "坤为地", "震为雷", "巽为风", "坎为水", "离为火",
             "艮为山", "兑为泽", "天雷无妄", "雷天大壮"}
_LIUHE = {"地天泰", "天地否", "雷地豫", "地雷复", "山火贲", "火山旅",
          "水泽节", "泽水困"}
_CHONG = {"子": "午", "午": "子", "丑": "未", "未": "丑", "寅": "申",
          "申": "寅", "卯": "酉", "酉": "卯", "辰": "戌", "戌": "辰",
          "巳": "亥", "亥": "巳"}
# 六亲生克（A 生 B / A 克 B）
_SHENG = {"父母": "兄弟", "兄弟": "子孙", "子孙": "妻财", "妻财": "官鬼",
          "官鬼": "父母"}
_KE = {"父母": "子孙", "子孙": "官鬼", "官鬼": "兄弟", "兄弟": "妻财",
       "妻财": "父母"}

_YAO_POS = ("初爻", "二爻", "三爻", "四爻", "五爻", "上爻")


def _gua_two(name):
    """卦名 → (下卦, 上卦)。六十四卦名上卦在前；八纯卦写作「乾为天」。"""
    name = (name or "").strip()
    if name in _CHUN:
        return _CHUN[name], _CHUN[name]
    if len(name) >= 2:
        lo, up = _NAT2GUA.get(name[1]), _NAT2GUA.get(name[0])
        if lo and up:
            return lo, up
    return None, None


def _gua_lines(name):
    """卦名 → 六爻阴阳序列（自下而上，1 阳 0 阴）；解析不出返回 None。"""
    lo, up = _gua_two(name)
    if not lo:
        return None
    return tuple(_GUA8[lo]) + tuple(_GUA8[up])


def _split_yao(text):
    """「妻财 辛丑」→ ("妻财", "辛丑")；容错缺干支。"""
    parts = (text or "").split()
    if not parts:
        return "", ""
    return parts[0], (parts[1] if len(parts) > 1 else "")


def _yaos(pan):
    return (pan.get("装卦") or {}).get("六爻") or []


def _zhi(ganzhi):
    """「辛丑」→ 「丑」。"""
    gz = (ganzhi or "").strip()
    return gz[-1] if gz else ""


# ---------------------------------------------------------------- 六爻：派生字段

def _inv(d, target):
    for k, v in d.items():
        if v == target:
            return k
    return ""


def _liuqin_where(pan, qin):
    """某六亲落在哪几爻（不上卦则写「不上卦」，伏神另注）。"""
    hits = []
    for r in _yaos(pan):
        name, gz = _split_yao(r.get("本卦"))
        if name == qin:
            hits.append("%s%s" % (r.get("爻", ""), gz))
    for f in (pan.get("装卦") or {}).get("伏神") or []:
        if f.get("六亲") == qin:
            hits.append("%s%s（伏%s）" % (f.get("六亲", ""), f.get("干支", ""),
                                        f.get("伏爻", "")))
    return " / ".join(hits) if hits else "不上卦"


def _liuqin_count(pan):
    order = ("父母", "兄弟", "子孙", "妻财", "官鬼")
    cnt = {k: 0 for k in order}
    for r in _yaos(pan):
        name, _gz = _split_yao(r.get("本卦"))
        if name in cnt:
            cnt[name] += 1
    return "·".join("%s%d" % (k, cnt[k]) for k in order)


def _sixqin_rows(pan):
    """原神／忌神／仇神：按六亲生克从用神推，不靠人工填。"""
    yong = _s((pan.get("分析") or {}).get("用神") or "")
    yuan = _inv(_SHENG, yong)
    ji = _inv(_KE, yong)
    chou = _KE.get(yuan, "")
    out = []
    if yuan:
        out.append(("原神", "%s（生%s者）｜落%s" % (yuan, yong, _liuqin_where(pan, yuan))))
    if ji:
        out.append(("忌神", "%s（克%s者）｜落%s" % (ji, yong, _liuqin_where(pan, ji))))
    if chou:
        out.append(("仇神", "%s（克%s者）｜落%s" % (chou, yuan, _liuqin_where(pan, chou))))
    return out


def _dongbian_rows(pan):
    """动而化者，一爻一行：本卦六亲干支 → 变卦六亲干支（盘面标了进退/回头者随行带出）。"""
    rows = []
    dong = set(pan.get("动爻") or [])
    for i, r in enumerate(_yaos(pan), start=1):
        if i not in dong:
            continue
        if not (r.get("变卦") or "").strip():
            continue
        hua = (r.get("化") or "").strip()
        rows.append(("%s动变" % r.get("爻", _YAO_POS[i - 1]),
                     "%s → %s%s" % (r.get("本卦", "").strip(),
                                    r.get("变卦", "").strip(),
                                    "（%s）" % hua if hua else "")))
    return rows


def _hua_flags(pan):
    """盘面给的「化」标注（进神/退神/回头生克…）：只转述，不替写作者定性。"""
    out = []
    for r in _yaos(pan):
        hua = (r.get("化") or "").strip()
        if hua:
            out.append("%s%s" % (r.get("爻", ""), hua))
    return out


def _shiying(pan, which):
    z = pan.get("装卦") or {}
    idx = z.get(which)
    try:
        idx = int(idx)
    except (TypeError, ValueError):
        return ""
    if not 1 <= idx <= 6:
        return ""
    r = _yaos(pan)[idx - 1] if idx <= len(_yaos(pan)) else {}
    return "%s %s（%s）" % (_YAO_POS[idx - 1], (r.get("本卦") or "").strip(),
                           r.get("六神", "") or "六神未标")


def _shiying_rel(val):
    """「世应」三元组 → 「世克应（小吉）；我制彼，费力可成」。"""
    parts = [_s(x) for x in (val or []) if _s(x)]
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    head = "%s（%s）" % (parts[0], parts[1]) if len(parts) > 1 else parts[0]
    tail = "；".join(parts[2:]) if len(parts) > 2 else ""
    return "%s：%s" % (head, tail) if tail else head


def _an_dong(pan):
    """暗动候选：日辰冲静爻。真假须旺衰定，这里只给盘面事实。"""
    z = pan.get("装卦") or {}
    day = _zhi(z.get("日辰"))
    if not day:
        return ""
    tgt = _CHONG.get(day, "")
    if not tgt:
        return ""
    hits = []
    for r in _yaos(pan):
        _name, gz = _split_yao(r.get("本卦"))
        if _zhi(gz) == tgt and not (r.get("动") or "").strip():
            hits.append(r.get("爻", ""))
    if hits:
        return "日辰%s冲%s，卦中有%s（%s，静而受冲：须以旺衰定真假）" % (
            day, tgt, tgt, "、".join(hits))
    return "日辰%s冲%s，卦中无%s → 无暗动" % (day, tgt, tgt)


def _yue_po(pan):
    hits = []
    for r in _yaos(pan):
        if (r.get("破") or "").strip():
            hits.append("%s%s" % (r.get("爻", ""), _split_yao(r.get("本卦"))[1]))
    return "；".join(hits) if hits else "未检出（无爻落月破）"


# ---------------------------------------------------------------- 奇门

_GONG_WX = {"坎": "水", "艮": "土", "震": "木", "巽": "木", "中": "土",
            "乾": "金", "兑": "金", "坤": "土", "离": "火"}
_MEN_WX = {"休": "水", "生": "土", "伤": "木", "杜": "木", "景": "火",
           "死": "土", "惊": "金", "开": "金"}
_GAN_WX = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
           "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}
_ZHI_GONG = {"子": "坎", "丑": "艮", "寅": "艮", "卯": "震", "辰": "巽",
             "巳": "巽", "午": "离", "未": "坤", "申": "坤", "酉": "兑",
             "戌": "乾", "亥": "乾"}
_WX_KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}
_JIXIANG = {"开": "吉", "休": "吉", "生": "吉"}
# 常用问事 → 用神门（只给起手式，最终取哪门仍由写作者按问事定）
_WENSHI_MEN = (("财", "生门"), ("钱", "生门"), ("工作", "开门"), ("事业", "开门"),
               ("求职", "开门"), ("文书", "景门"), ("考试", "景门"),
               ("病", "天心/乙奇"), ("婚", "六合"), ("官", "开门"))


def _qm(pan):
    return pan.get("時家奇門") or {}


def _gmap(section, key):
    """九宫映射：繁体键与繁体值统一转简体。"""
    m = (section or {}).get(key) or {}
    return {_s(k): _s(v) for k, v in m.items()}


def _gz_parts(gz):
    """「丙午年庚子月庚申日辛巳时」→ {年: 丙午, 月: …, 日: …, 时: …}。"""
    out = {}
    for g, z, u in re.findall(r"([甲乙丙丁戊己庚辛壬癸])([子丑寅卯辰巳午未申酉戌亥])([年月日时])", _s(gz)):
        out[u] = g + z
    return out


def _sanji_men(pan):
    t = _qm(pan)
    men = _gmap(t, "門")
    hits = ["%s（%s）" % (v + "门" if v else "", k) for k, v in men.items()
            if v in _JIXIANG]
    return "、".join(hits) if hits else "三吉门不齐"


def _men_po(pan):
    t = _qm(pan)
    men = _gmap(t, "門")
    hits = []
    for gang, m in men.items():
        gw, mw = _GONG_WX.get(gang), _MEN_WX.get(m)
        if gw and mw and _WX_KE[gw] == mw:
            hits.append("%s门（%s）落%s（%s）" % (m, mw, gang, gw))
    return "；".join(hits) if hits else "未检出（无宫克门）"


def _wubuyu(pan):
    p = _gz_parts(_qm(pan).get("干支"))
    day, hour = p.get("日", ""), p.get("时", "")
    if not day or not hour:
        return "干支不全，未判"
    dg, hg = day[0], hour[0]
    dw, hw = _GAN_WX.get(dg), _GAN_WX.get(hg)
    if dw and hw and _WX_KE.get(hw) == dw:
        return "成立（时干%s克日干%s）" % (hg, dg)
    return "未检出（时干%s不克日干%s）" % (hg, dg)


def _yuns_of(pan):
    t = _qm(pan)
    vs = (t.get("值符值使") or {})
    return vs


def _yushoumen(pan):
    """玉女守门：值使门与地盘/天盘丁奇同宫。"""
    t = _qm(pan)
    vs = t.get("值符值使") or {}
    mg = [_s(x) for x in (vs.get("值使門宮") or [])]
    if len(mg) < 2:
        return "值使门宫不全，未判"
    men, gang = mg[0], mg[1]
    tian = _gmap(t, "天盤")
    if tian.get(gang) == "丁":
        return "成立（值使%s门在%s，%s宫天盘丁）" % (men, gang, gang)
    return "未成立（值使%s门在%s，%s宫天盘为%s）" % (men, gang, gang, tian.get(gang, "—"))


def _sanqi_deshi(pan):
    """三奇得使：乙丙丁与三吉门同宫。"""
    t = _qm(pan)
    men = _gmap(t, "門")
    tian = _gmap(t, "天盤")
    hits = []
    for gang, gan in tian.items():
        if gan in ("乙", "丙", "丁") and men.get(gang) in _JIXIANG:
            hits.append("%s奇+%s门（%s）" % (gan, men[gang], gang))
    return "；".join(hits) if hits else "未备（三奇未与三吉门同宫）"


def _kong_gong(pan):
    t = _qm(pan)
    kong = t.get("旬空") or {}
    out = []
    for label, zhis in (("日空", kong.get("日空")), ("时空", kong.get("時空"))):
        zs = _s(zhis or "")
        if not zs:
            continue
        gongs = ["%s（%s）" % (_ZHI_GONG.get(z, ""), z) for z in zs[:2] if _ZHI_GONG.get(z)]
        out.append("%s%s → %s" % (label, zs, "、".join(gongs)))
    return "；".join(out) if out else "盘面无旬空"


def _yong_shen(pan, question):
    """奇门用神：问财取生门、问事业取开门…；问事不定则只留起手式。"""
    q = question or pan.get("问事") or ""
    for word, men in _WENSHI_MEN:
        if word in q:
            men_map = _gmap(_qm(pan), "門")
            where = [g for g, m in men_map.items() if men.replace("门", "") == m]
            return "%s（问事「%s」）" % (men, q), ("、".join(where) if where else "落宫待核")
    return "按问事定（问财取生门、问事业取开门、问文书取景门）", ""


def _kejia(pan):
    k = pan.get("刻家奇門") or {}
    if not k:
        return ""
    vs = k.get("值符值使") or {}
    parts = ["另起一盘"]
    if k.get("旬首"):
        parts.append("旬首%s" % _s(k["旬首"]))
    kong = k.get("旬空") or {}
    if kong.get("日空") or kong.get("時空"):
        parts.append("日空%s·时空%s" % (_s(kong.get("日空", "")), _s(kong.get("時空", ""))))
    if vs.get("值符星宮"):
        parts.append("值符%s%s" % tuple(_s(x) for x in vs["值符星宮"][:2]))
    if vs.get("值使門宮"):
        parts.append("值使%s%s" % tuple(_s(x) for x in vs["值使門宮"][:2]))
    return "（%s）" % "、".join(parts)


# ---------------------------------------------------------------- 字段组（17 术按需补）

def _r(field, value, cluster="—", channel=CHANNEL_TODO, degree=DEGREE_TODO,
       seg="", note=NOTE_TODO, must=False):
    return {"f": field, "value": _cell(value), "cluster": cluster,
            "channel": channel, "degree": degree, "seg": seg, "note": note,
            "must": must}


def _r_missing(field, cluster="—", why=""):
    """盘面没输出这个字段：直接写缺参数，让人一眼看到「不是漏了，是没有」。"""
    return _r(field, "—", cluster, "无", "不适用", "",
              "缺参数：%s；本盘不判此层" % (why or "盘面未输出%s" % field))


def _r_manual(field, cluster, how):
    """规则层/义理层的行：盘面直出不了，必须人工判，故留「待判」并写明怎么判。"""
    return _r(field, "（规则层判定，须逐条核）", cluster, CHANNEL_TODO, DEGREE_TODO,
              "", how)


def _liuyao_rows(pan, question=""):
    rowz = []

    def add(x):
        rowz.append(x)

    z = pan.get("装卦") or {}
    ana = pan.get("分析") or {}
    # 簇1 用神存取
    add(_r("用神", ana.get("用神", ""), "簇1", must=True,
           note="待判：定所问之事（拿掉它，全盘无的放矢）"))
    add(_r("落爻", ana.get("落爻", ""), "簇1", must=True))
    fu = z.get("伏神") or []
    add(_r("伏神", "；".join("%s%s（伏%s）" % (f.get("六亲", ""), f.get("干支", ""),
                                             f.get("伏爻", "")) for f in fu)
           or "本卦无伏神（六亲皆上卦）", "簇1", must=True,
           note="待判：有伏则断伏神，无伏须写明「不上卦者无伏可引」"))
    add(_r("飞神", "；".join((f.get("飞神") or "").strip() for f in fu if f.get("飞神"))
           or "无伏神则无飞神", "簇1", must=True))
    add(_r("月破", _yue_po(pan), "簇1", must=True))
    ws = ana.get("旺衰") or {}
    add(_r("用神旺衰", "%s（分%s：%s）" % (ws.get("等级", ""), ws.get("分数", ""),
                                        "、".join(ws.get("说明") or [])), "簇1", must=True))
    add(_r_manual("伏神可用条件", "簇1",
                  "待判：按〈伏神有用六条〉逐条核对（得日月生／旺相／得飞神生／得动爻生／日月动爻冲克飞神／飞神空破休囚墓绝）"))
    # 簇2 财力
    add(_r("月建", z.get("月建", ""), "簇2", must=True))
    add(_r("日辰", z.get("日辰", ""), "簇2", must=True))
    for name, val in _sixqin_rows(pan):
        add(_r(name, val, "簇2", must=True))
    add(_r("旬空", z.get("旬空", ""), "簇2", must=True))
    add(_r_manual("空亡真假", "簇2",
                  "待判：与月建同气多判假空（出旬即用），休囚受克而空判真空（源断）"))
    # 簇3 阻力
    dong = set(pan.get("动爻") or [])
    add(_r("动爻", "、".join(_YAO_POS[i - 1] for i in sorted(dong) if 1 <= i <= 6)
           or "无动爻", "簇3", must=True))
    for name, val in _dongbian_rows(pan):
        add(_r(name, val, "簇3", must=True))
    hua = _hua_flags(pan)
    add(_r("进退", ("盘面标（化）：%s" % "、".join(hua)) if hua
           else ("盘面未标进退（化出见上列动变行）" if dong
                 else "无动爻，无化可判（化与进退皆不适用）"),
           "簇3",
           note="待判：进退须按「同气顺进」核；盘面标了也要核，不同气者不取进神"))
    # 簇4 我方
    add(_r("世爻", _shiying(pan, "世爻"), "簇4", must=True))
    add(_r("应爻", _shiying(pan, "应爻"), "簇4", must=True))
    add(_r("世应关系", _shiying_rel(ana.get("世应")), "簇4", must=True))
    add(_r("六神", "·".join("%s%s" % (_YAO_POS[i - 1][0], r.get("六神", ""))
                            for i, r in enumerate(_yaos(pan), start=1)), "簇4"))
    try:
        si = int(z.get("世爻"))
        sn = _yaos(pan)[si - 1].get("六神", "") if 1 <= si <= 6 else ""
    except (TypeError, ValueError):
        sn = ""
    add(_r("世临六神", sn, "簇4"))
    # 簇5 卦体
    ben, bian = pan.get("本卦", ""), pan.get("变卦", "")
    add(_r("本卦", ben, "簇5", must=True))
    add(_r("变卦", bian, "簇5", must=True))
    add(_r("动爻数", len(dong), "簇5"))
    lo_b, up_b = _gua_two(ben)
    add(_r("卦名象义", "%s（%s下%s上）→ %s" % (ben, lo_b or "?", up_b or "?", bian),
           "簇5", note="待判：须补卦名象义（如「蹇＝难行」「坤＝顺承」）"))
    add(_r("宫", z.get("宫", ""), "簇5"))
    add(_r("宫五行", z.get("宫五行", ""), "簇5"))
    chong = "六冲" if ben in _LIUCHONG else ""
    he = "六合" if ben in _LIUHE else ""
    add(_r("六冲六合", "%s%s" % (chong, he) if (chong or he)
           else "非六冲、非六合", "簇5",
           note="待判：若为六冲主散、六合主缓，须在结论里交代"))
    add(_r("暗动", _an_dong(pan), "簇5"))
    # 兜底：评分与不适用项
    add(_r("吉凶评分", ana.get("评分", ""), "—",
           note="待判：只作参考档，不得当结论依据（须写明这一条）"))
    add(_r("评分分项", "；".join("%s%+d" % (k, v) for k, v in (ana.get("分项") or {}).items()),
           "—", note="待判：分项须能解释总分怎么来的"))
    add(_r("引擎吉凶", ana.get("吉凶", ""), "—",
           note="待判：仅作校对；与盘面事实不一致时以盘面为准"))
    add(_r_missing("神煞", "—", "盘面未输出神煞"))
    add(_r("纳音", "本术不取", "—", "无", "不适用", "", "六爻不取纳音，不作象"))
    add(_r("六亲分布", _liuqin_count(pan), "簇1"))
    return rowz


def _qimen_rows(pan, question=""):
    rowz = []
    t = _qm(pan)
    vs = _yuns_of(pan)
    add = rowz.append
    # 盘局
    add(_r("排盘方式", t.get("排盤方式", ""), "盘局",
           note="待判：换拆补/茅山会改局，故须记名，并说明本盘用哪种"))
    add(_r("干支", _fmt_gz(t.get("干支", "")), "盘局", must=True,
           note="待判：定日干（我）与时干（事）"))
    add(_r("旬首", t.get("旬首", ""), "盘局"))
    add(_r("局日", t.get("局日", ""), "盘局", note="待判：日家起例用，时家只作参证"))
    add(_r("排局", t.get("排局", ""), "盘局", must=True))
    add(_r("节气", t.get("節氣", ""), "盘局", note="待判：定局数来源，节气差一日则局不同"))
    kong = t.get("旬空") or {}
    add(_r("旬空·日空", kong.get("日空", ""), "盘局"))
    add(_r("旬空·时空", kong.get("時空", ""), "盘局", must=True,
           note="待判：时空所落之宫为「虚」，值符值使落此则上层与执行皆空"))
    # 值符值使
    zf = vs.get("值符天干") or []
    add(_r("值符天干", "".join(_s(x) for x in zf), "簇3", must=True))
    xg = vs.get("值符星宮") or []
    add(_r("值符星宫", " · ".join(_s(x) for x in xg), "簇3", must=True,
           note="待判：大势所归；落宫生克定这一局的底色"))
    mg = vs.get("值使門宮") or []
    add(_r("值使门宫", " · ".join(_s(x) for x in mg), "簇3", must=True))
    add(_r("天乙", t.get("天乙", ""), "簇3"))
    # 九宫
    add(_r("门（九宫）", fmt_value(_gmap(t, "門")), "簇1", must=True))
    add(_r("星（九宫）", fmt_value(_gmap(t, "星")), "簇1"))
    add(_r("神（九宫）", fmt_value(_gmap(t, "神")), "簇1"))
    add(_r("天盘干（九宫）", fmt_value(_gmap(t, "天盤")), "簇5", must=True))
    add(_r("地盘干（九宫）", fmt_value(_gmap(t, "地盤")), "簇5", must=True))
    add(_r("马星", fmt_value(t.get("馬星")), "簇4"))
    cx = t.get("長生運") or {}
    add(_r("长生运·天盘", fmt_value(cx.get("天盤")), "簇4"))
    add(_r("长生运·地盘", fmt_value(cx.get("地盤")), "簇4"))
    # 格局
    add(_r_manual("十干克应", "簇5",
                  "待判：逐宫对「天盘干+地盘干」查十干克应表，只记成格者"))
    add(_r("门迫", _men_po(pan), "簇2",
           note="待判：宫克门为迫，一票否决项，须明写成立与否"))
    add(_r("五不遇时", _wubuyu(pan), "簇2"))
    add(_r_manual("六仪击刑", "簇2", "待判：核六仪所落之宫是否犯刑位"))
    add(_r_manual("三奇入墓", "簇2", "待判：核乙丙丁所落之宫是否入墓库"))
    add(_r("玉女守门", _yushoumen(pan), "簇2"))
    add(_r("三奇得使", _sanqi_deshi(pan), "簇2"))
    # 用神
    ys, where = _yong_shen(pan, question)
    add(_r("用神", ys, "簇1", must=True))
    add(_r("用神落宫", where or "待判（取定用神后查宫）", "簇1", must=True))
    p = _gz_parts(t.get("干支"))
    add(_r("日干落宫", _gan_of(pan, p.get("日", "")), "簇4"))
    add(_r("时干落宫", _gan_of(pan, p.get("时", "")), "簇4"))
    add(_r("三吉门", _sanji_men(pan), "簇1"))
    add(_r("空亡落宫", _kong_gong(pan), "簇4"))
    add(_r_missing("暗干", "簇5", "盘面 JSON 未含暗干（散文层可抄）"))
    # 日家与刻家
    day = pan.get("金函玉鏡(日家奇門)") or {}
    add(_r("日家奇门·局", day.get("局", ""), "日家",
           note="待判：日家只断方位吉凶，别与时家混断"))
    add(_r("日家·鹤神", fmt_value(day.get("鶴神")), "日家"))
    add(_r("日家·九星", fmt_value(_gmap(day, "星")), "日家"))
    add(_r("日家·八门", fmt_value(_gmap(day, "門")), "日家"))
    add(_r("日家·十二神", fmt_value(day.get("神")), "日家"))
    ke = _kejia(pan)
    if ke:
        add(_r("刻家奇门", ke, "刻家", "无", "不适用", "",
               "仅供研究、不参与断卦；与主盘局式不一致"))
    add(_r_missing("内外盘", "—", "盘面未输出内外盘分层"))
    add(_r_missing("引擎结论", "—", "盘面 JSON 未含；散文层有档位与说明，须抄录"))
    add(_r_missing("参考评分", "—", "盘面 JSON 未含；散文层有分数，须抄录"))
    return rowz


def _gan_of(pan, ganzhi):
    """某柱天干在九宫的落点：天盘为主、地盘为辅。"""
    g = (_s(ganzhi) or "")[:1]
    if not g:
        return ""
    t = _qm(pan)
    tian = _gmap(t, "天盤")
    di = _gmap(t, "地盤")
    tw = [k for k, v in tian.items() if v == g]
    dw = [k for k, v in di.items() if v == g]
    if not tw and not dw:
        return "未落宫"
    return "天盘%s%s／地盘%s%s" % (g, "、".join(tw) or "—", g, "、".join(dw) or "—")


def _fmt_gz(gz):
    """「丙午年庚子月庚申日辛巳时」→「丙午年 庚子月 庚申日 辛巳时」（便于断句）。"""
    s = _s(gz or "")
    return re.sub(r"([年月日时])", r"\1 ", s).strip()


# 通用兜底：没有专用字段组的术，把盘面递归展开到叶子，一字段一行
# （值域型映射压成一行，如「八门：坎休·坤死·…」；簇未细化，故不编簇）
def _leaves(node, cap=13):
    """数叶子（超过 cap 即停）：用于判断「一个子结构该压成一行，还是该展开」。"""
    n = 0
    stack = [node]
    while stack and n <= cap:
        cur = stack.pop()
        if isinstance(cur, dict):
            for v in cur.values():
                if isinstance(v, (dict, list)):
                    stack.append(v)
                else:
                    n += 1
        elif isinstance(cur, list):
            stack.extend(cur)
            if not cur:
                n += 1
        else:
            n += 1
    return n


def _generic_rows(pan):
    rows = []

    def item_value(d):
        """列表里的一项：把字段并成一行（含嵌套子项与空值，字段名一个不丢）。"""
        return "·".join("%s%s" % (_s(k), fmt_value(x) or "（空）") for k, x in d.items()
                        if not str(k).startswith("_"))

    def walk(node, path, depth):
        for k, v in node.items():
            if str(k).startswith("_") or k in _META:
                continue
            key = "·".join(path + [_s(k)])
            if isinstance(v, dict):
                # 叶子多（条文库、48 条四化之类）→ 压成一行；否则展开一层
                if depth >= 2 or _leaves(v) > 12:
                    rows.append(_r(key, fmt_value(v) or "（空）"))
                else:
                    walk(v, path + [_s(k)], depth + 1)
            elif isinstance(v, list):
                if v and all(isinstance(x, dict) for x in v):
                    for i, it in enumerate(v):
                        rows.append(_r("%s#%d" % (key, i + 1), item_value(it)))
                else:
                    rows.append(_r(key, fmt_value(v) or "（空）"))
            else:
                rows.append(_r(key, fmt_value(v) or "（空）"))

    walk(pan, [], 0)
    return [r for r in rows if r["value"]]


def _prose_rows(text):
    """没有盘面 JSON 的术：从散文的「键：值」行抽字段（明确标来源，不冒充盘面）。

    只做兜底：能抽到多少列多少，抽不到的字段由写作者按 docs 补——总比"整份不出"好。
    """
    rows, seen = [], {}
    for raw in (text or "").splitlines():
        ln = raw.strip().lstrip(" 　·-—*#")
        if not ln or ln.startswith(("【", "[", "```", "{", "}", "+", "|")):
            continue
        # 画像行：`失物  [高] 方位东方；去不远…`（射覆/失物这类速断的输出形状）
        m2 = re.match(r"^(\S{2,8})\s+\[(高|中|低)\]\s*(.+)$", ln)
        if m2:
            key, val = m2.group(1), "[%s] %s" % (m2.group(2), m2.group(3))
            if key in seen:
                rows[seen[key]]["value"] = _cell(val)
            else:
                seen[key] = len(rows)
                rows.append(_r(key, val, "—",
                               note="待判：本术暂无盘面 JSON，此行取自散文层，须核全量"))
            continue
        m = re.match(r"^([^：:]{2,16})[：:]\s*(.+)$", ln)
        if not m:
            continue
        key, val = m.group(1).strip(), m.group(2).strip()
        if re.search(r"\d", key) or any(x in key for x in "（）()【】[]"):
            continue
        if key in seen:
            rows[seen[key]]["value"] = _cell(val)
        else:
            seen[key] = len(rows)
            rows.append(_r(key, val, "—",
                           note="待判：本术暂无盘面 JSON，此行取自散文层，须核全量")) 
    return rows


def _xiaoliuren_rows(pan, question=""):
    """小六壬：三宫（月/日/时/最终）｜落宫属性（五行/配神方位/谋事数/主事）｜落点（快慢/可否定方）。"""
    rowz = []
    san = pan.get("三宫") or {}
    attr = pan.get("落宫属性") or {}
    dian = pan.get("落点") or {}
    add = rowz.append
    add(_r("农历", pan.get("农历", ""), "簇1"))
    add(_r("时辰", pan.get("时辰", ""), "簇1"))
    if san:
        add(_r("月宫", san.get("月宫", ""), "簇1", must=True))
        add(_r("日宫", san.get("日宫", ""), "簇1", must=True))
        add(_r("时宫", san.get("时宫", ""), "簇1", must=True))
        add(_r("最终落宫", san.get("落宫") or pan.get("落宫", ""), "簇1", must=True,
               note="待判：以时宫为断；三宫各自吉凶须各交代，不许只看最终"))
    else:
        for f in ("月宫", "日宫", "时宫", "最终落宫"):
            add(_r_missing(f, "簇1", "盘面未输出三宫（旧调用只给落宫）"))
    add(_r("落宫五行", attr.get("五行", ""), "簇2"))
    add(_r("配神方位", attr.get("配神方位", ""), "簇2",
           note="待判：四定二不定——留连／小吉／空亡不给硬方，别硬指"))
    add(_r("谋事数", attr.get("谋事数", ""), "簇2"))
    add(_r("主事", attr.get("主事", ""), "簇2"))
    add(_r("快慢", dian.get("快慢", ""), "簇3"))
    add(_r("可定方", dian.get("可定方", ""), "簇3"))
    add(_r("吉凶", pan.get("吉凶", ""), "—",
           note="待判：口诀吉凶属传承层，须与盘面事实分开标来源"))
    add(_r("断", pan.get("断", ""), "—"))
    return rowz


def _zh(v):
    """列表 → 「土、金」；单值原样；空 → 「无」。"""
    if isinstance(v, list):
        return "、".join(_s(x) for x in v) or "无"
    return _s(v) or "无"


# ---------------------------------------------------------------- 八字

def _dayun_now(dy):
    """当前所行大运：起始年 ≤ 今年 < 下一步起始年。"""
    year = datetime.datetime.now().year
    cur = None
    for d in dy:
        try:
            y = int(d.get("起始年"))
        except (TypeError, ValueError):
            continue
        if y <= year:
            cur = d
        else:
            break
    return cur


def _bazi_rows(pan, question=""):
    """八字：元局（历法/命宫胎元）｜四柱（干支/十神/藏干/纳音/地势/空亡）｜旺衰（两法并列）｜格局用神｜运。"""
    rowz = []
    add = rowz.append
    meta = pan.get("元信息") or {}
    zhu = pan.get("四柱") or {}
    ana = pan.get("分析") or {}
    ws = ana.get("旺衰") or {}

    # 簇 元局
    add(_r("公历", meta.get("公历", ""), "元局"))
    add(_r("农历", meta.get("农历", ""), "元局"))
    add(_r("性别", meta.get("性别", ""), "元局"))
    jz = meta.get("校正后")
    if jz or meta.get("校正说明"):
        add(_r("真太阳时校正", "%s（校正后%s；校正说明：%s）" % (
            "已校正" if jz else "未改", _s(jz) if jz else "—",
            "；".join(_s(x) for x in (meta.get("校正说明") or [])) or "无"),
            "元局", note="待判：校不校正会改时柱，须交代"))
    else:
        add(_r("真太阳时校正", "未校正（校正后：无；经度%s）" % (
            meta.get("经度") if meta.get("经度") is not None else "未给"), "元局",
            note="待判：未校正则时柱只作参考，经度近边界时更要说明"))
    add(_r("命宫", pan.get("命宫", ""), "元局"))
    add(_r("胎元", pan.get("胎元", ""), "元局"))

    # 簇 四柱
    for pos in ("年", "月", "日", "时"):
        z = zhu.get(pos) or {}
        if not z:
            add(_r_missing("%s柱" % pos, "四柱", "盘面未输出%s柱" % pos))
            continue
        add(_r("%s柱" % pos, "%s｜十神%s｜五行%s｜纳音%s｜地势%s｜空亡%s" % (
            _s(z.get("干支", "")), _s(z.get("十神", "")), _s(z.get("五行", "")),
            _s(z.get("纳音", "")), _s(z.get("地势", "")), _s(z.get("空亡", ""))),
            "四柱", must=(pos == "日"),
            note="待判：本柱管什么（年祖上／月父母事业／日自身配偶／时子女晚运）"))
        add(_r("%s柱·藏干" % pos, "藏干%s（藏干十神%s）" % (
            _zh(z.get("藏干")), _zh(z.get("藏干十神"))), "四柱",
            note="待判：藏干透不透决定这一支起不起作用"))
    dm = pan.get("日主") or {}
    add(_r("日主", "%s（%s）" % (_s(dm.get("干支", "")), _s(dm.get("五行", ""))), "四柱",
           must=True, note="待判：日主五行是全盘生克的秤心，先定它再谈喜忌"))

    # 簇 旺衰
    mp = ws.get("主路径") or {}
    dp = ws.get("独立评估") or {}
    add(_r("旺衰·主路径", "得分%s／判定%s" % (_s(mp.get("得分", "")), _s(mp.get("判定", ""))),
           "旺衰", must=True, note="待判：旺衰定用神，这一档变了结论全变"))
    if dp:
        add(_r("旺衰·独立评估", "得分%s／判定%s／旺相休囚死%s" % (
            _s(dp.get("得分", "")), _s(dp.get("判定", "")), _s(dp.get("旺相休囚死", ""))),
            "旺衰", must=True, note="待判：与主路径不一致须写取舍，不许平均"))
        if mp.get("判定") and dp.get("判定") and mp["判定"] != dp["判定"]:
            add(_r("旺衰两法分歧", "主路径判%s vs 独立评估判%s" % (
                _s(mp.get("判定")), _s(dp.get("判定"))), "旺衰",
                note="待判：两法不一致——写取哪一法、为何；另一法成立时结论怎么变"))
    add(_r_manual("得令得地得生得助", "旺衰",
                  "待判：四项逐条核（月令／通根／印比生扶／禄刃），各写成立与否"))

    # 簇 格局用神
    add(_r("格局", ana.get("格局", ""), "格局用神", must=True))
    xj = ana.get("喜忌") or {}
    add(_r("喜用五行", "喜%s／忌%s" % (_zh(xj.get("喜")), _zh(xj.get("忌"))),
           "格局用神", must=True))
    if xj.get("独立喜") or xj.get("独立忌"):
        add(_r("喜忌·独立评估", "独立喜%s／独立忌%s" % (
            _zh(xj.get("独立喜")), _zh(xj.get("独立忌"))), "格局用神",
            note="待判：与主路径不一致时写取舍"))
    add(_r_missing("调候", "格局用神",
                   "盘面未输出调候（须按《穷通宝鉴》补，寒暖燥湿另论）"))
    add(_r_manual("用神五法", "格局用神",
                  "待判：扶抑／调候／通关／病药／专旺，五法各取一，写取舍不许平均"))
    add(_r_manual("格局三关", "格局用神",
                  "待判：成格／破格／救应三关逐关核；破格无救则格局不用"))

    # 簇 运
    qi = pan.get("起运") or {}
    if qi:
        add(_r("起运", "%s｜交运%s｜起运岁%s" % (
            _s(qi.get("起运", "")), _s(qi.get("交运", "")),
            round(float(qi.get("起运岁") or 0), 2)), "运"))
    dy = pan.get("大运") or []
    if dy:
        add(_r("大运八步", "、".join("%s（%s岁起／起始年%s）" % (
            _s(d.get("干支", "")), _s(d.get("起始岁", "")), _s(d.get("起始年", "")))
            for d in dy), "运", must=True,
            note="待判：八步逐运看与本命喜忌的关系，不许只看当前一步"))
        cur = _dayun_now(dy)
        if cur:
            add(_r("当前大运", "%s（%s岁起，%s年入）" % (
                _s(cur.get("干支", "")), _s(cur.get("起始岁", "")),
                _s(cur.get("起始年", ""))), "运", must=True,
                note="待判：当前运补还是冲本命用神，写清"))
    add(_r_missing("流年", "运", "盘面未含流年（须另跑 bazi-liunian；岁运并临另核）"))
    score = ana.get("综合评分") or {}
    add(_r("综合评分", "总分%s／等级%s" % (_s(score.get("总分", "")),
                                         _s(score.get("等级", ""))), "—",
           note="待判：只作参考档，不得当结论依据（须写明这一条）"))
    return rowz


# ---------------------------------------------------------------- 紫微

# 十二宫方盘：按地支定位（命宫在何支由盘面定，故不写死宫名）
_ZIWEI_GRID = (("巳", "午", "未", "申"), ("辰", None, None, "酉"),
               ("卯", None, None, "戌"), ("寅", "丑", "子", "亥"))


def _ziwei_rows(pan, question=""):
    """紫微：元局｜十二宫（干支/主星亮度/辅星/大限/空宫）｜骨架（三方四正）｜四化（生年/飞星/宫干）｜运限。"""
    rowz = []
    add = rowz.append
    gongs = pan.get("十二宫") or []
    add(_r("四柱", pan.get("四柱", ""), "元局"))
    add(_r("年干", pan.get("年干", ""), "元局"))
    add(_r("性别", pan.get("性别", ""), "元局"))
    add(_r("农历", pan.get("农历", ""), "元局"))
    add(_r("命宫", pan.get("命宫", ""), "元局", must=True))
    add(_r("身宫", pan.get("身宫", ""), "元局", must=True))
    add(_r("五行局", pan.get("五行局", ""), "元局"))
    add(_r("局数", pan.get("局数", ""), "元局"))
    add(_r("紫微", pan.get("紫微", ""), "元局", note="待判：紫微落宫定全盘骨架"))
    add(_r("天府", pan.get("天府", ""), "元局"))
    add(_r("空亡", "、".join(_s(x) for x in (pan.get("空亡") or [])) or "无", "元局"))

    # 簇 十二宫
    for g in gongs:
        stars = "、".join("%s%s" % (_s(s[0]), ("·" + _s(s[1])) if len(s) > 1 and s[1] else "")
                          for s in (g.get("主星") or []))
        fu = "、".join(_s(x) for x in (g.get("辅星") or []))
        dx = g.get("大限") or []
        tag = "".join(x for x, k in (("命", g.get("命")), ("身", g.get("身"))) if k)
        add(_r("%s%s" % (_s(g.get("宫", "")), ("【%s】" % tag) if tag else ""),
               "干%s支%s｜主星%s｜辅星%s｜大限%s%s" % (
                   _s(g.get("干", "")), _s(g.get("支", "")),
                   stars or "无主星（空宫）", fu or "无",
                   "%s–%s" % (dx[0], dx[1]) if len(dx) >= 2 else "—",
                   "｜空宫" if g.get("空宫") else ""),
               "十二宫", must=True,
               note="待判：本宫主星庙旺利陷 + 辅星 + 大限，缺一条即断不实"))
    # 簇 骨架
    add(_r("命宫三方四正", "、".join(_s(x) for x in (pan.get("命宫三方四正") or [])) or "—",
           "骨架", must=True))
    add(_r_manual("格局三关", "骨架",
                  "待判：成格／破格／救应三关逐关核；空宫须借对宫，借了要说明"))
    # 簇 四化
    add(_r("生年四化", pan.get("四化", ""), "四化", must=True))
    for f in (pan.get("四化飞星") or []):
        add(_r("四化飞星·%s" % _s(f.get("四化", "")), "%s → %s（%s）" % (
            _s(f.get("星", "")), _s(f.get("宫", "")), _s(f.get("支", ""))), "四化",
            note="待判：飞入之宫即事落之处；禄权科忌各管什么须分别交代"))
    fs = pan.get("辅星四化") or {}
    add(_r("辅星四化", fmt_value(fs) if fs else "盘面未输出辅星四化", "四化"))
    by = {}
    for h in (pan.get("宫干四化") or []):
        by.setdefault(_s(h.get("宫", "")), []).append(h)
    for gname, hs in by.items():
        add(_r("%s·宫干四化" % gname, "、".join("%s%s 飞入 %s（%s）" % (
            _s(h.get("四化", "")), _s(h.get("星", "")),
            _s(h.get("飞入", "")), _s(h.get("支", ""))) for h in hs), "四化",
            note="待判：宫干本是自化／化出，与生年四化叠冲须写取舍"))
    # 簇 运限
    dx_all = ["%s%d–%d" % (_s(g.get("宫", "")), g["大限"][0], g["大限"][1])
              for g in gongs if len(g.get("大限") or []) >= 2]
    if dx_all:
        add(_r("大限十二限", "、".join(dx_all), "运限", must=True,
               note="待判：按今年年龄定当前大限，写在结论里"))
    xl = pan.get("小限") or []
    if xl:
        add(_r("小限", "、".join("%s岁%s" % (x[0], _s(x[1]))
                                for x in xl if isinstance(x, list) and len(x) >= 2), "运限"))
    add(_r_missing("流年", "运限", "盘面未含流年（须另跑 zhiwei-liunian）"))
    add(_r_missing("流曜", "运限", "盘面未含流曜（流昌流曲流魁流钺）"))
    return rowz


# ---------------------------------------------------------------- 梅花

def _meihua_rows(pan, question=""):
    """梅花：卦体（本/互/动）｜体用｜卦气｜外应与应期｜变卦与错综复。"""
    rowz = []
    add = rowz.append
    ana = pan.get("分析") or {}
    add(_r("本卦", "%s（上卦%s·上卦数%s／下卦%s·下卦数%s）" % (
        _s(pan.get("本卦", "")), _s(pan.get("上卦", "")), _s(pan.get("上卦数", "")),
        _s(pan.get("下卦", "")), _s(pan.get("下卦数", ""))), "卦体", must=True,
        note="待判：卦名象义 + 上下卦象，先定这一卦在说什么"))
    add(_r("动爻", "第%s爻动" % _s(pan.get("动爻", "")), "卦体", must=True,
           note="待判：动爻是全卦变眼，位置不同断法不同"))
    add(_r("互卦", pan.get("互卦", ""), "卦体", note="待判：互卦说中段过程"))
    add(_r("体卦", "%s（体五行%s）" % (_s(pan.get("体卦", "")), _s(pan.get("体五行", ""))),
           "体用", must=True))
    add(_r("用卦", "%s（用五行%s）" % (_s(pan.get("用卦", "")), _s(pan.get("用五行", ""))),
           "体用", must=True))
    add(_r("体用关系", "%s（体用生克：%s）" % (_s(pan.get("体用关系", "")),
                                            _s(ana.get("体用生克", ""))), "体用", must=True,
           note="待判：体用生克定吉凶主轴，须写「谁生谁、谁克谁」"))
    add(_r("月令", pan.get("月令", ""), "卦气", must=True))
    add(_r("卦气旺衰", "%s（概率：%s）" % (_s(ana.get("卦气旺衰", "")),
                                        _s(ana.get("概率", ""))), "卦气", must=True,
           note="待判：旺衰压概率，旺而克轻、衰而生亦无力"))
    add(_r_missing("旺相休囚死", "卦气", "盘面只给「旺／衰」二档，未出五档细判"))
    add(_r("应期", ana.get("应期", ""), "外应与应期", must=True,
           note="待判：三法（卦数／后天卦位／成卦之数）并列，写取哪一法、为何"))
    add(_r_manual("三要十应", "外应与应期",
                  "待判：三要（说时／动静／写画）与十应须按当时外应补；无外应则明写「无外应可参」"))
    add(_r("变卦", pan.get("变卦", ""), "变卦错综", must=True,
           note="待判：变卦说终局，与本卦相反处最要交代"))
    add(_r("错卦", pan.get("错卦", ""), "变卦错综"))
    add(_r("综卦", pan.get("综卦", ""), "变卦错综"))
    add(_r("复卦上", pan.get("复卦上", ""), "变卦错综"))
    add(_r("复卦下", pan.get("复卦下", ""), "变卦错综"))
    add(_r("评分", ana.get("评分", ""), "—",
           note="待判：只作参考档，不得当结论依据（须写明这一条）"))
    add(_r("引擎吉凶", ana.get("吉凶", ""), "—",
           note="待判：仅作校对；与体用生克不一致时以盘面生克为准"))
    return rowz


# ---------------------------------------------------------------- 大六壬

def _liuren_rows(pan, question=""):
    """大六壬：四课｜三传（支·天将·六亲·遁干）｜天将神煞｜课体长生。"""
    rowz = []
    add = rowz.append
    sk = pan.get("四課") or {}
    sc = pan.get("三傳") or {}
    add(_r("日期", pan.get("日期", ""), "课体长生", must=True))
    add(_r("农历月", pan.get("農曆月", ""), "课体长生"))
    add(_r("节气", pan.get("節氣", ""), "课体长生",
           note="待判：节气定月将，月将错则天地盘全错"))
    add(_r("日马", pan.get("日馬", ""), "天将神煞"))
    add(_r("课体", "、".join(_s(x) for x in (pan.get("格局") or [])) or "盘面未出课体",
           "课体长生", must=True, note="待判：课体即格局，先定课体再论三传"))

    # 簇 四课
    for k in ("四課", "三課", "二課", "一課"):
        v = sk.get(k) or []
        if not v:
            add(_r_missing("%s课" % _s(k[0]), "四课", "盘面未输出%s" % k))
            continue
        add(_r("%s课" % _s(k[0]), "上下%s｜天将%s" % (
            _s(v[0]) if v else "—", _s(v[1]) if len(v) > 1 else "—"), "四课", must=True,
            note="待判：下神为地盘、上神为天盘；克贼在此课生"))
    # 簇 三传
    for k in ("初傳", "中傳", "末傳"):
        v = sc.get(k) or []
        if not v:
            add(_r_missing("%s" % _s(k), "三传", "盘面未输出%s" % k))
            continue
        add(_r("%s" % _s(k), "支%s｜天将%s｜六亲%s｜遁干%s" % (
            _s(v[0]), _s(v[1]) if len(v) > 1 else "—",
            _s(v[2]) if len(v) > 2 else "—", _s(v[3]) if len(v) > 3 else "—"),
            "三传", must=True,
            note="待判：初传事发端、中传过程、末传结果，三传须串成一条线"))
    fix = pan.get("_三传修正") or {}
    if fix:
        add(_r("三传修正", "原三传%s → 修正为%s（依据%s）" % (
            _zh(fix.get("原三传")), _zh(fix.get("修正为")), _s(fix.get("依据", ""))),
            "三传", must=True,
            note="待判：修正与否直接改结论，须写取原传还是修正传、为何"))
    add(_r_manual("传不离课", "三传", "待判：核三传是否出四课之外；出课者事有变数"))
    # 簇 天将神煞
    tt = pan.get("天地盤") or {}
    add(_r("天盘", fmt_value(tt.get("天盤")), "天将神煞"))
    add(_r("地盘", fmt_value(tt.get("地盤")), "天将神煞"))
    add(_r("天将", fmt_value(tt.get("天將")), "天将神煞"))
    tl = pan.get("_天将") or {}
    for k in ("初傳", "中傳", "末傳"):
        v = tl.get(k) or {}
        if not v:
            continue
        add(_r("天将主事·%s" % _s(k), "吉凶%s｜主事%s｜出处%s" % (
            _s(v.get("吉凶", "")), _s(v.get("主事", "")),
            _s(v.get("出处", ""))[:24]), "天将神煞",
            note="待判：天将吉凶只作旁证，须与三传六亲合看"))
    ss = pan.get("_神煞") or {}
    for name, v in ss.items():
        add(_r("神煞·%s" % _s(name), "地支%s｜吉凶%s｜出处%s" % (
            _s(v.get("地支", "")), _s(v.get("吉凶", "")),
            _s(v.get("出处", ""))[:24]), "天将神煞"))
    add(_r_missing("类神", "天将神煞", "盘面未输出类神（须按所问之事取类神）"))
    # 簇 课体长生
    add(_r_missing("旬空", "课体长生", "盘面未输出旬空（四课三传落空另核）"))
    add(_r_manual("五行长生", "课体长生",
                  "待判：逐传核长生十二宫（长生／沐浴／冠带…），以定气之盛衰"))
    return rowz


# ---------------------------------------------------------------- 应用型（合婚／射覆／失物）

def _hehun_rows(pan, question=""):
    """合婚：男方｜女方｜比对（生肖/日主/夫妻宫/纳音/四柱全盘/用神互补）。"""
    rowz = []
    add = rowz.append
    for side in ("男方", "女方"):
        p = pan.get(side) or {}
        if not p:
            add(_r_missing(side, side, "盘面未输出%s" % side))
            continue
        cz = p.get("四柱") or {}
        add(_r("%s四柱" % side, "年%s 月%s 日%s 时%s" % tuple(
            _s(cz.get(k, "")) for k in ("年", "月", "日", "时")), side, must=True,
            note="待判：本造四柱各柱管什么，缺时柱者整盘降一档"))
        add(_r("%s日主" % side, "%s（日主五行%s）｜身强弱%s｜旺衰得分%s" % (
            _s(p.get("日主", "")), _s(p.get("日主五行", "")),
            _s(p.get("身强弱", "")), _s(p.get("旺衰得分", ""))), side, must=True))
        add(_r("%s喜忌" % side, "喜%s／忌%s" % (_zh(p.get("喜")), _zh(p.get("忌"))), side))
        add(_r("%s纳音生肖" % side, "纳音%s｜生肖%s" % (
            _s(p.get("纳音", "")), _s(p.get("生肖", ""))), side))
    d = pan.get("维度") or {}
    for key in ("生肖", "日主五行", "夫妻宫", "纳音"):
        v = d.get(key) or {}
        if not v:
            continue
        add(_r(key, "关系%s（%s分）" % (_s(v.get("关系", "")), _s(v.get("分", ""))),
               "比对", must=True))
    zp = d.get("四柱全盘") or {}
    for it in (zp.get("明细") or []):
        add(_r("%s柱比对" % _s(it.get("柱", "")), "男%s vs 女%s → 关系%s（%+d分）" % (
            _s(it.get("男", "")), _s(it.get("女", "")), _s(it.get("关系", "")),
            it.get("分", 0)), "比对", must=True,
            note="待判：本柱的合／冲／刑害落到生活哪一面，须各写一句"))
    if zp:
        add(_r("四柱全盘合计", "%s 分" % _s(zp.get("分", "")), "比对"))
    yh = d.get("用神互补") or {}
    if yh:
        add(_r("用神互补", "%s（%s分）" % (
            "；".join(_s(x) for x in (yh.get("说明") or [])) or "无互补说明",
            _s(yh.get("分", ""))), "比对", must=True,
            note="待判：补与忌要分开说，补是加分、忌是隐患"))
    add(_r("总分", pan.get("总分", ""), "—",
           note="待判：分值只作方向，不得当结论依据"))
    add(_r("等级", pan.get("等级", ""), "—",
           note="待判：等级须能由六维逐项解释出来"))
    return rowz


def _shefu_rows(pan, question=""):
    """射覆：起式与信号｜特征维度（值/置信/权重）｜盲区。"""
    rowz = []
    add = rowz.append
    add(_r("起式", pan.get("起式", ""), "—"))
    add(_r("信号", "、".join(_s(x) for x in (pan.get("信号") or [])) or "—", "—",
           must=True, note="待判：信号取得对不对，决定整份画像成不成立"))
    add(_r("命中信号数", pan.get("命中信号数", ""), "—"))
    dims = pan.get("维度") or {}
    if not dims:
        add(_r("维度", "未命中（信号须用全名，如「青龙」「天后」）", "—",
               note="待判：未命中即无像可取，须明写「本盘不成像」"))
    for name, vals in dims.items():
        add(_r(name, "、".join("%s（%s·权重%s）" % (
            _s(v.get("值", "")), _s(v.get("置信", "")), _s(v.get("权重", "")))
            for v in vals), "特征", must=(name == "五行"),
            note="待判：本维取哪个值、置信几档，写清为何取它"))
    for k, v in (pan.get("盲区") or {}).items():
        add(_r("盲区·%s" % _s(k), "；".join(_s(x) for x in v) if isinstance(v, list)
               else _s(v), "盲区", note="待判：盲区即「缺≠非」，不得当否定证据"))
    return rowz


def _shiwu_rows(pan, question=""):
    """失物寻人：各路速断分维（结论/置信/依据/规则）。"""
    rowz = []
    add = rowz.append
    add(_r("术", pan.get("术", ""), "—"))
    for k, v in pan.items():
        if k in _META or k in ("术", "schema") or str(k).startswith("_"):
            continue
        if isinstance(v, dict):
            add(_r(_s(k), "%s（置信%s）｜依据%s｜规则%s" % (
                _s(v.get("结论", "")), _s(v.get("置信", "")),
                _s(v.get("依据", "")), _s(v.get("规则", ""))), "断",
                must=(k in ("综合断", "失物")),
                note="待判：置信高／低要分开看，低置信项不得当主判"))
        elif v:
            add(_r(_s(k), fmt_value(v), "断"))
    return rowz


# ---------------------------------------------------------------- 择日

def _zeri_rows(pan, question=""):
    """择日：日课（干支/建除）｜黄道与宿｜神煞｜时空（十二时辰/推荐时辰）。"""
    rowz = []
    add = rowz.append
    add(_r("日期", pan.get("日期", ""), "日课", must=True))
    add(_r("干支", pan.get("干支", ""), "日课", must=True))
    add(_r("建除", "%s（建除吉凶：%s）" % (_s(pan.get("建除", "")),
                                      _s(pan.get("建除吉凶", ""))), "日课", must=True,
           note="待判：建除十二神各主一事，须写「此日宜什么、忌什么」"))
    add(_r("黄道", "%s（黄道吉凶：%s）" % (_s(pan.get("黄道", "")),
                                      _s(pan.get("黄道吉凶", ""))), "黄道与宿", must=True,
           note="待判：黄道黑道十二神，与建除同吉或同凶时取舍要写"))
    add(_r("二十八宿", "%s（宿吉凶%s）" % (_s(pan.get("二十八宿", "")),
                                        _s(pan.get("宿吉凶", ""))), "黄道与宿", must=True,
           note="待判：值宿主事各异，须配所问事项"))
    ss = pan.get("神煞") or {}
    add(_r("吉神", _zh(ss.get("吉神")), "神煞"))
    add(_r("凶煞", _zh(ss.get("凶煞")), "神煞",
           note="待判：凶煞落空或受制可解，须写可不可解"))
    add(_r("综合评分", pan.get("综合评分", ""), "—",
           note="待判：只作参考档，不得当结论依据"))
    add(_r("等级", pan.get("等级", ""), "—"))
    shi = pan.get("时辰") or []
    for it in shi:
        add(_r("时辰·%s" % _s(it.get("时辰", "")), "%s｜干支%s｜吉凶%s" % (
            _s(it.get("时间", "")), _s(it.get("干支", "")), _s(it.get("吉凶", ""))),
            "时空", must=True, note="待判：十二时辰逐条看，不许只推一个"))
    rec = pan.get("推荐时辰") or []
    add(_r("推荐时辰", "、".join(_s(x) if not isinstance(x, dict) else fmt_value(x)
                                for x in rec) or "本日无推荐时辰", "时空"))
    cur = pan.get("当前时辰")
    add(_r("当前时辰", fmt_value(cur) if cur else "（空：非当日当前时刻，不标）", "时空"))
    return rowz


# ---------------------------------------------------------------- 七政四余

def _qizheng_rows(pan, question=""):
    """七政四余：元（时间/四柱/地点/命宫）｜十二宫｜七政｜四余｜相位。"""
    rowz = []
    add = rowz.append
    add(_r("公历时间", pan.get("公历时间", ""), "元"))
    add(_r("农历四柱", pan.get("农历四柱", ""), "元", must=True))
    add(_r("地点", pan.get("地点", ""), "元"))
    mj = pan.get("命宫") or {}
    add(_r("命宫", "%s（地支%s，星座%s）" % (_s(mj.get("宫名", "")),
                                          _s(mj.get("地支", "")),
                                          _s(mj.get("星座", ""))), "元", must=True))
    for g in (pan.get("十二宫") or []):
        add(_r("十二宫·%s" % _s(g.get("宫名", "")), "地支%s｜星座%s" % (
            _s(g.get("地支", "")), _s(g.get("星座", ""))), "十二宫", must=True))
    for name, v in (pan.get("七政") or {}).items():
        add(_r("七政·%s" % _s(name), "黄经%s｜恒星黄经%s｜宫%s（%s）｜地支%s｜星座%s｜宿%s｜庙旺%s｜五行%s｜吉凶%s" % (
            _s(v.get("黄经", "")), _s(v.get("恒星黄经", "")), _s(v.get("宫位", "")),
            _s(v.get("宫名", "")), _s(v.get("地支", "")), _s(v.get("星座", "")),
            _s(v.get("宿", "")), _s(v.get("庙旺", "")), _s(v.get("五行", "")),
            _s(v.get("吉凶", ""))), "七政", must=True,
            note="待判：庙旺落陷 + 所落宫位，缺一条即断不实"))
    for name, v in (pan.get("四余") or {}).items():
        add(_r("四余·%s" % _s(name), "黄经%s｜恒星黄经%s｜宫%s（%s）｜地支%s｜星座%s｜宿%s｜五行%s｜吉凶%s" % (
            _s(v.get("黄经", "")), _s(v.get("恒星黄经", "")), _s(v.get("宫位", "")),
            _s(v.get("宫名", "")), _s(v.get("地支", "")), _s(v.get("星座", "")),
            _s(v.get("宿", "")), _s(v.get("五行", "")), _s(v.get("吉凶", ""))), "四余"))
    ph = pan.get("相位分析") or {}
    add(_r("相位总数", "%s（吉相数量%s／凶相数量%s）" % (
        _s(ph.get("相位总数", "")), _s(ph.get("吉相数量", "")),
        _s(ph.get("凶相数量", ""))), "相位"))
    for it in (ph.get("重要相位") or []):
        add(_r("相位·%s" % _s(it.get("星曜", "")), "%s（%s°｜%s）" % (
            _s(it.get("相位", "")), _s(it.get("角度", "")), _s(it.get("吉凶", ""))),
            "相位", must=True, note="待判：相位角度与容许度都要看，越界不算"))
    for it in (ph.get("相位详解") or []):
        add(_r("相位详解·%s" % _s(str(it)[:6]), _s(it), "相位"))
    add(_r("相位综合判断", ph.get("综合判断", ""), "相位",
           note="待判：吉凶相数相当时须写取舍，不许各说一半"))
    add(_r("格局", "、".join(_s(x) for x in (pan.get("格局") or [])) or "盘面未出格局",
           "相位", note="待判：有格局则逐格核成破，无则明写无格"))
    add(_r("断语", "；".join(_s(x) for x in (pan.get("断语") or [])) or "—", "—",
           note="待判：引擎断语只作校对，与星盘事实冲突时以事实为准"))
    return rowz


# ---------------------------------------------------------------- 金口诀

def _jinkoujue_rows(pan, question=""):
    """金口诀：元（时间/节气/月将/昼夜）｜四位（干/神/将/方）｜生克与动｜用爻与旺衰。"""
    rowz = []
    add = rowz.append
    add(_r("时间", pan.get("时间", ""), "元"))
    add(_r("农历", pan.get("农历", ""), "元"))
    add(_r("节气", pan.get("节气", ""), "元"))
    add(_r("日干支", pan.get("日干支", ""), "元", must=True))
    add(_r("时干支", pan.get("时干支", ""), "元", must=True))
    add(_r("月将", pan.get("月将", ""), "元", must=True,
           note="待判：月将定将神，月将错则四位全错"))
    add(_r("昼夜", pan.get("昼夜", ""), "元"))
    add(_r("贵人支", pan.get("贵人支", ""), "元"))
    add(_r("顺逆", pan.get("顺逆", ""), "元",
           note="待判：昼夜贵人与顺逆布十二将，方向错则全盘错"))
    four = pan.get("四位") or {}
    for pos in ("人元", "贵神", "将神", "地分"):
        v = four.get(pos) or {}
        if not v:
            add(_r_missing(pos, "四位", "盘面未输出%s" % pos))
            continue
        extra = "｜吉凶%s｜主事%s" % (_s(v.get("吉凶", "")), _s(v.get("主事", ""))) \
            if v.get("吉凶") else ""
        add(_r("%s" % pos, "符号%s（名%s｜五行%s｜阴阳%s）%s" % (
            _s(v.get("符号", "")), _s(v.get("名", "")), _s(v.get("五行", "")),
            _s(v.get("阴阳", "")), extra), "四位", must=True,
            note="待判：本位管什么（人元尊长/贵神官贵/将神妻财/地分小口）"))
    for it in (pan.get("生克断") or []):
        add(_r("生克断·%s" % _s(str(it)[:6]), _s(it), "生克与动", must=True,
               note="待判：克的方向决定伤哪一位，须写清谁克谁"))
    add(_r("总断", pan.get("总断", ""), "生克与动", must=True))
    for it in (pan.get("五动") or []):
        if isinstance(it, list) and len(it) >= 3:
            add(_r("五动·%s" % _s(it[0]), "%s｜%s" % (_s(it[1]), _s(it[2])),
                   "生克与动", must=True,
                   note="待判：动有真假，须结合旺衰与空亡定"))
    if not (pan.get("五动") or []):
        add(_r("五动", "本盘无五动", "生克与动"))
    add(_r("三动", "、".join(_s(x) for x in (pan.get("三动") or [])) or "本盘无三动",
           "生克与动"))
    add(_r("用爻", pan.get("用爻", ""), "用爻与旺衰", must=True,
           note="待判：用爻取谁决定全盘落点，须写取法与理由"))
    add(_r("季节", pan.get("季节", ""), "用爻与旺衰"))
    for wx, st in (pan.get("旺相休囚") or {}).items():
        add(_r("旺相休囚·%s" % _s(wx), _s(st), "用爻与旺衰", must=True,
               note="待判：用爻所属五行的旺衰档决定力大小"))
    add(_r("聚管", fmt_value(pan.get("聚管")) if pan.get("聚管") else "（空：本盘无聚管）",
           "用爻与旺衰"))
    return rowz


# ---------------------------------------------------------------- 投资占验

def _touzi_rows(pan, question=""):
    """投资占验：标的与盘（输入/指纹/起卦）｜梅花｜六爻｜数据。"""
    rowz = []
    add = rowz.append
    inp = pan.get("输入") or {}
    for k in ("标的", "市场名", "市场", "时间窗名", "时间窗", "交易日数", "占时", "模式"):
        if k in inp:
            add(_r(k, inp.get(k, ""), "标的与盘", must=(k in ("标的", "时间窗名"))))
    add(_r("指纹", pan.get("指纹", ""), "标的与盘"))
    add(_r("起卦方式", pan.get("起卦方式", ""), "标的与盘", must=True))
    add(_r("seed", pan.get("seed", ""), "标的与盘",
           note="待判：同 seed 可重放；换 seed 即换卦，须写明"))
    # 两术各用本术专用字段组，加「梅花·」「六爻·」前缀——字段一个不丢，
    # 也不另写一份（同一术在单术与多术编排下必须是同一张表）。
    for tag, sub, fn in (("梅花", pan.get("梅花"), _meihua_rows),
                         ("六爻", pan.get("六爻"), _liuyao_rows)):
        if not sub:
            add(_r_missing(tag, tag, "本盘未起%s" % tag))
            continue
        for r in fn(sub, question):
            r["f"] = "%s·%s" % (tag, r["f"])
            r["cluster"] = tag
            rowz.append(r)
    if pan.get("数据"):
        add(_r("数据", fmt_value(pan.get("数据")), "数据", must=True))
    else:
        add(_r_missing("数据", "数据", "本盘未接行情（--with-data 才有）；无数据不得谈幅度"))
    return rowz


# ---------------------------------------------------------------- 风水

def _fengshui_rows(pan, question=""):
    """风水：命卦｜宅（游年九星）｜飞星（流年九宫/方位）｜形理煞。"""
    rowz = []
    add = rowz.append
    add(_r("命卦", pan.get("命卦", ""), "命卦", must=True))
    add(_r("东西命", pan.get("东西命", ""), "命卦", must=True,
           note="待判：东西四命定宅向吉凶，宅命不合须写化解"))
    for gua, v in (pan.get("游年九星") or {}).items():
        add(_r("游年·%s" % _s(gua), "%s（%s｜五行%s）｜含义：%s" % (
            _s(v.get("九星", "")), _s(v.get("吉凶", "")), _s(v.get("五行", "")),
            _s(v.get("含义", ""))), "宅", must=True,
            note="待判：八方九星逐方看，吉方宜门主灶，凶方宜压"))
    for gong, v in (pan.get("流年飞星") or {}).items():
        add(_r("飞星·%s宫" % _s(gong), "%s（%s）名称%s｜五行%s｜方位%s｜卦%s｜含义：%s" % (
            _s(v.get("飞星", "")), _s(v.get("吉凶", "")), _s(v.get("名称", "")),
            _s(v.get("五行", "")), _s(v.get("方位", "")), _s(v.get("卦", "")),
            _s(v.get("含义", ""))), "飞星", must=True,
            note="待判：流年飞星逐年变，须写今年哪宫宜动哪宫宜静"))
    fw = pan.get("流年方位") or {}
    add(_r("吉方", _zh(fw.get("吉方")), "飞星"))
    add(_r("凶方", _zh(fw.get("凶方")), "飞星"))
    add(_r("五黄方", fw.get("五黄方", ""), "飞星", must=True,
           note="待判：五黄宜静不宜动，动则须写化解"))
    add(_r("二黑方", fw.get("二黑方", ""), "飞星"))
    sha = pan.get("煞气") or {}
    add(_r("形煞", _zh(sha.get("形煞")), "形理煞",
           note="待判：形煞须实地勘察，未勘不得断言"))
    for it in (sha.get("理煞") or []):
        add(_r("理煞·%s" % _s(str(it)[:6]), _s(it), "形理煞", must=True))
    for it in (sha.get("化解") or []):
        add(_r("化解·%s" % _s(str(it)[:6]), _s(it), "形理煞", must=True,
               note="待判：化解物须写位置与时机，不许只报物件名"))
    add(_r("形煞说明", sha.get("形煞说明", ""), "形理煞"))
    for name, v in (sha.get("形煞类型") or {}).items():
        add(_r("形煞类型·%s" % _s(name), _s(v), "形理煞"))
    lay = pan.get("布局建议") or {}
    rooms = lay.get("房间布局") or {}
    for room, v in rooms.items():
        add(_r("房间布局·%s" % _s(room), _s(v), "布局",
               must=(room in ("主卧", "大门")),
               note="待判：按命卦与飞星定房，吉方宜门主灶、凶方宜压"))
    if lay.get("今年吉方"):
        add(_r("今年吉方", "、".join(_s(x) for x in lay["今年吉方"]), "布局"))
    if lay.get("今年凶方"):
        add(_r("今年凶方", "、".join(_s(x) for x in lay["今年凶方"]), "布局"))
    for it in (lay.get("注意事项") or []):
        add(_r("注意事项·%s" % _s(str(it)[:8]), _s(it), "布局", must=True))
    return rowz


# ---------------------------------------------------------------- 太乙

_TAIYI_CLUSTER = {}


def _taiyi_cluster(top):
    """太乙 111 个顶层键归 4 簇（局式／落宫与诸神／算／门宫与格局）。"""
    if top in ("太乙計", "太乙公式類別", "公元日期", "入轉日", "入轉餘", "朓胸定數",
               "定朔大餘進退", "定朔小餘", "朓胸明細", "干支", "農曆", "年號", "紀元",
               "太歲", "局式", "五子元局", "陽九", "百六", "二十八宿值日",
               "太歲二十八宿", "太歲值宿斷事"):
        return "局式"
    if top in ("太乙落宮", "太乙", "天乙", "地乙", "四神", "直符", "文昌", "始擊",
               "合神", "計神", "定目", "君基", "臣基", "民基", "五福", "帝符",
               "太尊", "飛鳥", "三風", "五風", "八風", "大游", "小游", "三旗行宮",
               "九宮貴神", "太乙九星", "文昌九星", "始擊二十八宿", "始擊值宿斷事",
               "始擊加臨二十八舍所主", "十天干歲始擊落宮預測", "神將所主", "文昌變化",
               "始擊變化", "厄會行限"):
        return "落宫与诸神"
    if top in ("主算", "主將", "主參", "客算", "客將", "客參", "定算",
               "推多少以占勝負", "推孤單以占成敗", "推陰陽以占厄會",
               "推主客相闗法", "推三門具不具", "推五將發不發", "推太乙當時法"):
        return "算"
    return "门宫与格局"


def _taiyi_rows(pan, question=""):
    """太乙：局式｜落宫与诸神｜算（主客定）｜门宫与格局（八门/十六宫/五运六气/卷一至十八）。

    111 个顶层键、近 500 个叶子字段，逐条手写会漂移；故按簇归位后复用通用展开，
    字段仍逐个出行（空值写「（空）」），簇号由顶层键决定。
    """
    rows = _generic_rows(pan)
    for r in rows:
        top = r["f"].split("·")[0].split("#")[0]
        r["cluster"] = _taiyi_cluster(top)
    return rows


FIELD_GROUPS = {
    "六爻": _liuyao_rows,
    "奇门": _qimen_rows,
    "小六壬": _xiaoliuren_rows,
    "八字": _bazi_rows,
    "紫微": _ziwei_rows,
    "紫微斗数": _ziwei_rows,
    "梅花": _meihua_rows,
    "大六壬": _liuren_rows,
    "八字合婚": _hehun_rows,
    "合婚": _hehun_rows,
    "射覆": _shefu_rows,
    "失物寻人": _shiwu_rows,
    "择日": _zeri_rows,
    "七政四余": _qizheng_rows,
    "金口诀": _jinkoujue_rows,
    "投资占验": _touzi_rows,
    "风水": _fengshui_rows,
    "太乙": _taiyi_rows,
    "太乙神数": _taiyi_rows,
}


def manifest(shufa, pan, question=""):
    """pan → F 编号骨架（字段/值/簇已填；通道/程度留待判）。"""
    if not pan:
        return []
    fn = FIELD_GROUPS.get(shufa)
    rows = fn(pan, question) if fn else _generic_rows(pan)
    for i, row in enumerate(rows, start=1):
        row["id"] = "F%02d" % i
    return rows


# ---------------------------------------------------------------- 字符画

def _w(s):
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in s)


def _pad(s, w):
    n = w - _w(s)
    return s + " " * n if n > 0 else s


def _wrap(text, w):
    out, cur = [], ""
    for ch in text:
        if _w(cur) + _w(ch) > w:
            out.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        out.append(cur)
    return out


def _clamp(lines, width=64):
    """盘图整体控宽（v4 §4：md 字符画宽 ≤64）——超宽的行折行，不删字。"""
    out = []
    for ln in lines:
        out.extend(_wrap(ln, width))
    return out


def _art_liuyao(pan):
    ben, bian = pan.get("本卦", ""), pan.get("变卦", "")
    bl, vl = _gua_lines(ben), _gua_lines(bian)
    dong = set(pan.get("动爻") or [])
    yaos = _yaos(pan)
    if not bl:
        return None
    head = ("六神", "爻位", "爻画", "本卦", "动变后", "标")
    widths = (5, 6, 6, 14, 14, 8)
    rows = ["  ".join(_pad(h, w) for h, w in zip(head, widths)).rstrip()]
    for i in range(6, 0, -1):
        y = yaos[i - 1] if i - 1 < len(yaos) else {}
        line = _YAO_YANG if bl[i - 1] else _YAO_YIN
        if i in dong:
            line += "○" if bl[i - 1] else "×"
        mark = []
        if (y.get("世应") or "").strip():
            mark.append(y["世应"].strip())
        if (y.get("动") or "").strip():
            mark.append("动")
        for k in ("空", "破", "冲"):
            if (y.get(k) or "").strip():
                mark.append(k)
        after = (y.get("变卦") or "").strip() or ("─" if i in dong else "")
        cells = (y.get("六神", ""), _YAO_POS[i - 1], line,
                 (y.get("本卦") or "").strip(), after, "".join(mark))
        rows.append("  ".join(_pad(c, w) for c, w in zip(cells, widths)).rstrip())
    z = pan.get("装卦") or {}
    fu = z.get("伏神") or []
    gong = z.get("宫", "—")
    gong_wx = z.get("宫五行", "")
    if gong_wx and ("(%s)" % gong_wx) not in gong and ("（%s）" % gong_wx) not in gong:
        gong = "%s（%s）" % (gong, gong_wx)
    tail = [
        "图例：━━━ 阳爻　━　━ 阴爻　○ 阳动　× 阴动",
        "　　　「标」列＝世应／空破冲／动",
        "　　　六亲后两字＝纳甲干支（如戊子、丙午）",
        "宫：%s　本卦：%s　变卦：%s　动爻：%s" % (
            gong, ben, bian,
            "、".join(_YAO_POS[i - 1] for i in sorted(dong)) or "无"),
    ]
    if fu:
        tail.append("伏神：%s" % "；".join(
            "%s%s（伏%s，飞%s）" % (f.get("六亲", ""), f.get("干支", ""),
                                   f.get("伏爻", ""), (f.get("飞神") or "").strip())
            for f in fu))
    return "\n".join(_clamp(rows + tail))


_GRID = (("巽", "离", "坤"), ("震", "中", "兑"), ("艮", "坎", "乾"))


def _art_qimen(pan):
    t = _qm(pan)
    if not t:
        return None
    men = _gmap(t, "門")
    xing = _gmap(t, "星")
    shen = _gmap(t, "神")
    tian = _gmap(t, "天盤")
    di = _gmap(t, "地盤")

    def cell(g):
        m = men.get(g) or ""
        l1 = "%s %s门" % (g, m) if m else ("%s 宫" % g)
        star = xing.get(g) or ""
        if len(star) == 1:
            star = "天" + star
        l2 = "%s·%s" % (star or "─", shen.get(g) or "─")
        l3 = "%s/%s" % (tian.get(g) or "─", di.get(g) or "─")
        return (l1, l2, l3)

    grid = [[cell(g) for g in row] for row in _GRID]
    w = max(max(_w(x) for x in c) for row in grid for c in row) + 2
    sep = "┌" + "┬".join("─" * w for _ in _GRID[0]) + "┐"
    mid = "├" + "┼".join("─" * w for _ in _GRID[0]) + "┤"
    end = "└" + "┴".join("─" * w for _ in _GRID[0]) + "┘"
    out = [sep]
    for ri, row in enumerate(grid):
        for li in range(3):
            out.append("│" + "│".join(" " + _pad(c[li], w - 2) + " " for c in row) + "│")
        out.append(mid if ri < 2 else end)
    vs = t.get("值符值使") or {}
    kong = t.get("旬空") or {}
    zf = [_s(x) for x in (vs.get("值符星宮") or [])]
    zs = [_s(x) for x in (vs.get("值使門宮") or [])]
    out.append("图例：格内三行＝宫·门／星·八神／天盘干/地盘干")
    out.append("　　　神名取简称（符/蛇/阴/合/虎/玄/地/天）")
    out.append("值符：%s　值使：%s" % (
        "天%s·%s" % (zf[0], zf[1]) if len(zf) >= 2 else "".join(zf) or "—",
        "%s门·%s" % (zs[0], zs[1]) if len(zs) >= 2 else "".join(zs) or "—"))
    out.append("三吉门：%s" % _sanji_men(pan))
    out.append("日空：%s　时空：%s" % (kong.get("日空", "—"), kong.get("時空", "—")))
    return "\n".join(_clamp(out))


def _clip(text, w):
    """按显示宽度截断（超出加省略号），用于「分区索引图」里的值。"""
    out, cur = "", 0
    for ch in text:
        cw = _w(ch)
        if cur + cw > w:
            return out + "…"
        out += ch
        cur += cw
    return out


def _art_generic(shufa, pan, idmap=None):
    """无专用图型的术：盘面分区**索引**图（一行一字段组 + 首值 + F 编号），值详见下表。

    不把整盘压成一段长文——图是指路牌，不是数据仓库。
    """
    idmap = idmap or {}
    items = [(_s(k), fmt_value(v)) for k, v in pan.items() if k not in _META]
    items = [(k, v) for k, v in items if v]
    if not items:
        return "本术无盘图，盘面即输入事实表。"
    name_w = min(16, max(_w(k) for k, _ in items) + 2)
    out = []
    for k, v in items:
        head = _pad(k, name_w) + (idmap.get(k) or "   ")
        line = head + "  " + _clip(v, 64 - _w(head) - 3)
        if _w(line) > 64:                 # 单字段组一行，宁截不折（图是索引，不是正文）
            line = _clip(line, 64)
        out.append(line.rstrip())
    out.append("说明：%s盘面分区索引，值见下表（F 号即索引）。" % shufa)
    return "\n".join(_clamp(out))


def _art_xiaoliuren(pan):
    """六宫环：大安→留连→速喜→赤口→小吉→空亡；●＝最终落宫，①②③＝月/日/时。"""
    gong = pan.get("落宫") or ""
    san = pan.get("三宫") or {}
    mark = {}
    for key, sym in (("月宫", "①"), ("日宫", "②"), ("时宫", "③")):
        g = san.get(key)
        if g:
            mark[g] = mark.get(g, "") + sym

    def cell(g):
        return g + ("●" if g == gong else "") + mark.get(g, "")

    head = " " * 4
    ring = [
        head + cell("大安"),
        _pad(cell("空亡"), 14) + cell("留连"),
        _pad(cell("小吉"), 14) + cell("速喜"),
        head + cell("赤口"),
    ]
    w = max(_w(x) for x in ring) + 2
    lines = ["┌" + "─" * w + "┐"]
    for x in ring:
        lines.append("│" + _pad(x, w) + "│")
    lines.append("└" + "─" * w + "┘")
    lines += [
        "环：大安→留连→速喜→赤口→小吉→空亡（一环续数，非各数各的）",
        "三宫：月%s／日%s／时%s → 断%s" % (san.get("月宫", "—"), san.get("日宫", "—"),
                                          san.get("时宫", "—"), gong or "—"),
        "图例：● 最终落宫　①②③ 月/日/时落点　六宫顺数不跳数",
    ]
    return "\n".join(_clamp(lines))


def _art_bazi(pan):
    """四柱竖列 + 大运条（起始岁对齐）。"""
    zhu = pan.get("四柱") or {}
    cols = [p for p in ("年", "月", "日", "时") if zhu.get(p)]
    if not cols:
        return None
    cw = 13
    lw = 6
    top = "┌" + "─" * lw + "┬" + "┬".join("─" * cw for _ in cols) + "┐"
    mid = "├" + "─" * lw + "┼" + "┼".join("─" * cw for _ in cols) + "┤"
    bot = "└" + "─" * lw + "┴" + "┴".join("─" * cw for _ in cols) + "┘"

    def line(label, cells):
        return ("│" + _pad(label, lw) + "│"
                + "│".join(_pad(_clip(c, cw - 1), cw) for c in cells) + "│")

    out = [top, line("", ["%s柱" % p for p in cols]), mid]
    for label, key in (("干支", "干支"), ("十神", "十神"), ("藏干", "藏干"),
                       ("五行", "五行"), ("纳音", "纳音"), ("地势", "地势"),
                       ("空亡", "空亡")):
        cells = [fmt_value((zhu[p] or {}).get(key)) for p in cols]
        out.append(line(label, cells))
    out.append(bot)
    qi = pan.get("起运") or {}
    if qi:
        out.append("起运：%s　交运：%s" % (_s(qi.get("起运", "")), _s(qi.get("交运", ""))))
    dy = pan.get("大运") or []
    if dy:
        cur = _dayun_now(dy)
        out.append("大运条（起始岁）：")
        out.append("  " + "→".join("%s%s" % (_s(d.get("干支", "")),
                                            _s(d.get("起始岁", ""))) for d in dy))
        if cur:
            out.append("  ▲当前：%s（%s岁起，%s年入）" % (
                _s(cur.get("干支", "")), _s(cur.get("起始岁", "")),
                _s(cur.get("起始年", ""))))
    out.append("图例：四柱横读＝年→时；大运条数字＝该步起始虚岁")
    return "\n".join(_clamp(out))


def _art_ziwei(pan):
    """十二宫方盘（4×4 外圈，地支定位）+ 中央骨架。"""
    gongs = pan.get("十二宫") or []
    if not gongs:
        return None
    by = {_s(g.get("支")): g for g in gongs}
    cw = 12                      # 每格显示宽；总宽 5×12+4 = 64
    inner = cw - 2

    def cell(zhi):
        g = by.get(zhi)
        if not g:
            return ("", "", "")
        dx = g.get("大限") or []
        tag = "".join(x for x, k in (("◎", g.get("命")), ("●", g.get("身"))) if k)
        l1 = _clip("%s%s%s" % (zhi, _s(g.get("宫", "")), tag), inner)
        stars = "、".join(_s(s[0]) for s in (g.get("主星") or [])) or "空宫"
        l2 = _clip(stars, inner)
        l3 = "%s–%s" % (dx[0], dx[1]) if len(dx) >= 2 else "—"
        return (l1, l2, _clip(l3, inner))

    grid = [[cell(z) if z else None for z in row] for row in _ZIWEI_GRID]
    top = "┌" + "┬".join("─" * cw for _ in range(4)) + "┐"
    mid = "├" + "┼".join("─" * cw for _ in range(4)) + "┤"
    bot = "└" + "┴".join("─" * cw for _ in range(4)) + "┘"
    center = [
        "紫微%s　天府%s" % (_s(pan.get("紫微", "")), _s(pan.get("天府", ""))),
        "五行局%s（局数%s）" % (_s(pan.get("五行局", "")), _s(pan.get("局数", ""))),
        "命宫%s　身宫%s" % (_s(pan.get("命宫", "")), _s(pan.get("身宫", ""))),
        "四化：%s" % _s(pan.get("四化", "")),
        "空亡：%s" % ("、".join(_s(x) for x in (pan.get("空亡") or [])) or "无"),
        "三方四正：%s" % "、".join(_s(x) for x in (pan.get("命宫三方四正") or [])),
    ]
    cw_c = 2 * cw                # 中央跨两列（对齐外框：2×12＝24）
    out = [top]
    for ri, row in enumerate(grid):
        if ri in (0, 3):         # 上下两行：四格满排
            for li in range(3):
                out.append("│" + "│".join(
                    " " + _pad(c[li], inner) + " " for c in row) + "│")
        else:                    # 中间两行：左右各一格 + 中央
            left, right = row[0], row[3]
            for li in range(3):
                c = center[(ri - 1) * 3 + li] if (ri - 1) * 3 + li < len(center) else ""
                out.append("│" + " " + _pad(left[li], inner) + " "
                           + "│" + " " + _pad(_clip(c, cw_c - 2), cw_c - 2) + " "
                           + "│" + " " + _pad(right[li], inner) + " " + "│")
        out.append(bot if ri == 3 else mid)
    out.append("图例：格内三行＝支·宫名（◎命 ●身）／主星（亮度）／大限岁段")
    out.append("　　　中央＝紫微天府落宫、五行局、命身宫")
    out.append("四化：%s" % _s(pan.get("四化", "")))
    out.append("命宫三方四正：%s" % "、".join(_s(x) for x in (pan.get("命宫三方四正") or [])))
    return "\n".join(_clamp(out))


def _art_meihua(pan):
    """三卦并排（本／互／变），本卦动爻标 ○×。"""
    names = [("本卦", _s(pan.get("本卦", ""))), ("互卦", _s(pan.get("互卦", ""))),
             ("变卦", _s(pan.get("变卦", "")))]
    if not names[0][1]:
        return None
    try:
        dong = int(pan.get("动爻") or 0)
    except (TypeError, ValueError):
        dong = 0
    cols = []
    for label, name in names:
        lines = _gua_lines(name) or (0,) * 6
        body = []
        for i in range(6, 0, -1):
            ch = _YAO_YANG if lines[i - 1] else _YAO_YIN
            if label == "本卦" and i == dong:
                ch += "○" if lines[i - 1] else "×"
            body.append(ch)
        cols.append((label, name, body))
    cw = 14
    out = [" " * 4 + "".join(_pad("%s %s" % (c[0], c[1]), cw) for c in cols)]
    for li in range(6):
        out.append(" " * 4 + "".join(_pad(c[2][li], cw) for c in cols))
    out.append("体%s（%s）　用%s（%s）　体用：%s" % (
        _s(pan.get("体卦", "")), _s(pan.get("体五行", "")),
        _s(pan.get("用卦", "")), _s(pan.get("用五行", "")), _s(pan.get("体用关系", ""))))
    out.append("月令%s　卦气%s　应期%s" % (
        _s(pan.get("月令", "")), _s((pan.get("分析") or {}).get("卦气旺衰", "")),
        _s((pan.get("分析") or {}).get("应期", ""))))
    out.append("图例：━━━ 阳　━　━ 阴　○ 阳动　× 阴动；三卦并排＝始／中／终")
    return "\n".join(_clamp(out))


def _art_liuren(pan):
    """四课 + 三传链（左课右传，同框对齐）。"""
    sk = pan.get("四課") or {}
    sc = pan.get("三傳") or {}
    if not sk and not sc:
        return None
    w1, w2 = 20, 26
    bar = "─" * w1
    out = ["┌" + bar + "┬" + "─" * w2 + "┐",
           "│" + _pad("四课（下/上·天将）", w1) + "│" + _pad("三传（支·天将·六亲·遁干）", w2) + "│",
           "├" + bar + "┼" + "─" * w2 + "┤"]
    pairs = (("四課", "初傳"), ("三課", "中傳"), ("二課", "末傳"), ("一課", ""))
    for ke, chuan in pairs:
        v = sk.get(ke) or []
        left = "%s课 %s %s" % (_s(ke[0]), _s(v[0]) if v else "—",
                              _s(v[1]) if len(v) > 1 else "") if v else ""
        t = sc.get(chuan) or []
        right = ""
        if chuan and t:
            right = "%s %s·%s·%s·%s" % (_s(chuan), _s(t[0]),
                                        _s(t[1]) if len(t) > 1 else "—",
                                        _s(t[2]) if len(t) > 2 else "—",
                                        _s(t[3]) if len(t) > 3 else "—")
        out.append("│" + _pad(left, w1) + "│" + _pad(right, w2) + "│")
    out.append("└" + "─" * w1 + "┴" + "─" * w2 + "┘")
    out.append("课体：%s　日马：%s" % (
        "、".join(_s(x) for x in (pan.get("格局") or [])) or "—",
        _s(pan.get("日馬", ""))))
    fix = pan.get("_三传修正") or {}
    if fix:
        out.append("三传：原%s → 修正%s" % (_zh(fix.get("原三传")), _zh(fix.get("修正为"))))
    out.append("图例：课列「下/上·天将」，传列「支·天将·六亲·遁干」；一课上神为发用之源")
    return "\n".join(_clamp(out))


def _art_hehun(pan):
    """双造并排（年/月/日/时四柱）+ 六维条。"""
    m, f = pan.get("男方") or {}, pan.get("女方") or {}
    if not m and not f:
        return None
    cw, inner = 14, 12
    cols = ("年", "月", "日", "时")
    top = "┌" + "┬".join("─" * cw for _ in cols) + "┐"
    mid = "├" + "┼".join("─" * cw for _ in cols) + "┤"
    bot = "└" + "┴".join("─" * cw for _ in cols) + "┘"

    def row(cells):
        return "│" + "│".join(" " + _pad(_clip(c, inner), inner) + " " for c in cells) + "│"

    out = [top]
    out.append(row(["%s柱" % c for c in cols]))
    out.append(mid)
    for who, p in (("男", m), ("女", f)):
        cz = p.get("四柱") or {}
        out.append(row(["%s %s" % (who, _s(cz.get(c, ""))) for c in cols]))
    out.append(bot)
    for who, p in (("男", m), ("女", f)):
        out.append("%s：日主%s（%s）｜身%s%s分｜喜%s｜忌%s｜纳音%s｜生肖%s" % (
            who, _s(p.get("日主", "")), _s(p.get("日主五行", "")),
            _s(p.get("身强弱", "")), _s(p.get("旺衰得分", "")),
            _zh(p.get("喜")), _zh(p.get("忌")), _s(p.get("纳音", "")),
            _s(p.get("生肖", ""))))
    d = pan.get("维度") or {}
    parts = []
    for k in ("生肖", "日主五行", "夫妻宫", "纳音"):
        v = d.get(k) or {}
        if v:
            parts.append("%s%s(%s)" % (k, _s(v.get("关系", "")), _s(v.get("分", ""))))
    if parts:
        out.append("六维：%s" % "　".join(parts))
    zp = d.get("四柱全盘") or {}
    if zp:
        out.append("四柱合计：%s 分　用神互补：%s 分　总分：%s（%s）" % (
            _s(zp.get("分", "")), _s((d.get("用神互补") or {}).get("分", "")),
            _s(pan.get("总分", "")), _s(pan.get("等级", ""))))
    out.append("图例：上两行＝男女四柱（年→时），下行＝六维关系与分值")
    return "\n".join(_clamp(out))


def _art_zeri(pan):
    """十二时辰条（★推荐 ●当前），上排子→巳、下排午→亥。"""
    shi = pan.get("时辰") or []
    if not shi:
        return None
    rec = " ".join(_s(x) if isinstance(x, str) else fmt_value(x)
                   for x in (pan.get("推荐时辰") or []))
    cur = fmt_value(pan.get("当前时辰")) if pan.get("当前时辰") else ""
    cells = []
    for it in shi:
        name = _s(it.get("时辰", ""))
        mark = ""
        if name and name in rec:
            mark += "★"
        if cur and name and name in cur:
            mark += "●"
        cells.append("%s %s%s" % (name, _s(it.get("干支", "")), mark))
    cw = 10
    bar = "─" * (cw * 6)
    out = ["┌" + bar + "┐"]
    for start in (0, 6):
        row = "".join(_pad(cells[i] if i < len(cells) else "", cw)
                      for i in range(start, start + 6))
        out.append("│" + _clip(row, cw * 6) + "│")
    out.append("└" + bar + "┘")
    out.append("日课：%s（%s）｜建除%s（%s）｜黄道%s（%s）｜值宿%s（%s）" % (
        _s(pan.get("日期", "")), _s(pan.get("干支", "")), _s(pan.get("建除", "")),
        _s(pan.get("建除吉凶", "")), _s(pan.get("黄道", "")), _s(pan.get("黄道吉凶", "")),
        _s(pan.get("二十八宿", "")), _s(pan.get("宿吉凶", ""))))
    ss = pan.get("神煞") or {}
    out.append("吉神：%s　凶煞：%s" % (_zh(ss.get("吉神")), _zh(ss.get("凶煞"))))
    out.append("图例：★ 推荐时辰　● 当前时辰　十二时辰逐格看，别只推一个")
    return "\n".join(_clamp(out))


def _art_qizheng(pan):
    """十二宫方盘（地支定位）+ 中央命宫与相位。"""
    gongs = pan.get("十二宫") or []
    if not gongs:
        return None
    by_zhi, by_idx = {}, {}
    for i, g in enumerate(gongs):
        by_zhi[_s(g.get("地支"))] = g
        by_idx[i] = _s(g.get("宫名"))
    stars = {}
    for sec in ("七政", "四余"):
        for name, v in (pan.get(sec) or {}).items():
            idx = v.get("宫位")
            if isinstance(idx, int):
                stars.setdefault(idx, []).append(_s(name))
    cw, inner = 12, 10

    def cell(zhi):
        g = by_zhi.get(zhi)
        if not g:
            return ("", "", "")
        idx = [i for i, gg in enumerate(gongs) if gg is g][0]
        l1 = _clip("%s%s" % (zhi, _s(g.get("宫名", ""))), inner)
        l2 = _clip("、".join(stars.get(idx, [])) or "—", inner)
        return (l1, l2, _clip(_s(g.get("星座", "")), inner))

    grid = [[cell(z) if z else None for z in row] for row in _ZIWEI_GRID]
    top = "┌" + "┬".join("─" * cw for _ in range(4)) + "┐"
    mid = "├" + "┼".join("─" * cw for _ in range(4)) + "┤"
    bot = "└" + "┴".join("─" * cw for _ in range(4)) + "┘"
    mj = pan.get("命宫") or {}
    ph = pan.get("相位分析") or {}
    center = [
        "命宫%s（%s）" % (_s(mj.get("地支", "")), _s(mj.get("星座", ""))),
        "相位%s：吉%s／凶%s" % (_s(ph.get("相位总数", "")),
                              _s(ph.get("吉相数量", "")), _s(ph.get("凶相数量", ""))),
        "四柱 %s" % _s(pan.get("农历四柱", "")),
        "论：%s" % _s(ph.get("综合判断", "")),
        "断：%s" % ("；".join(_s(x) for x in (pan.get("断语") or [])) or "—"),
        "格：%s" % ("、".join(_s(x) for x in (pan.get("格局") or [])) or "无格"),
    ]
    cw_c = 2 * cw
    out = [top]
    for ri, row in enumerate(grid):
        if ri in (0, 3):
            for li in range(3):
                out.append("│" + "│".join(" " + _pad(c[li], inner) + " " for c in row) + "│")
        else:
            left, right = row[0], row[3]
            for li in range(3):
                n = (ri - 1) * 3 + li
                c = center[n] if n < len(center) else ""
                out.append("│" + " " + _pad(left[li], inner) + " "
                           + "│" + " " + _pad(_clip(c, cw_c - 2), cw_c - 2) + " "
                           + "│" + " " + _pad(right[li], inner) + " " + "│")
        out.append(bot if ri == 3 else mid)
    out.append("图例：格内三行＝支·宫名／本宫星曜／星座；中央＝命宫、相位、四柱")
    return "\n".join(_clamp(out))


def _art_jinkoujue(pan):
    """四位竖列（贵神→地分）+ 五动条。"""
    four = pan.get("四位") or {}
    if not four:
        return None
    order = ("贵神", "将神", "人元", "地分")
    w = 8
    out = ["┌" + "─" * (w * 2 + 20) + "┐"]
    for pos in order:
        v = four.get(pos) or {}
        line = "%s %s（%s·%s）%s" % (
            _pad(pos, w), _s(v.get("符号", "")), _s(v.get("五行", "")),
            _s(v.get("阴阳", "")), ("｜" + _s(v.get("吉凶", ""))) if v.get("吉凶") else "")
        out.append("│" + _pad(_clip(line, w * 2 + 18), w * 2 + 18) + "│")
    out.append("└" + "─" * (w * 2 + 20) + "┘")
    for it in (pan.get("五动") or []):
        if isinstance(it, list) and len(it) >= 3:
            out.append("动·%s（%s）：%s" % (_s(it[0]), _s(it[1]), _s(it[2])))
    out.append("用爻：%s" % _s(pan.get("用爻", "")))
    out.append("图例：四位自下而上为 地分→人元→将神→贵神（本图自上而下倒排）")
    return "\n".join(_clamp(out))


def _art_touzi(pan):
    """双术并列（梅花／六爻）+ 时间窗条。"""
    mh, ly = pan.get("梅花") or {}, pan.get("六爻") or {}
    if not mh and not ly:
        return None
    inp = pan.get("输入") or {}
    a1 = mh.get("分析") or {}
    a2 = ly.get("分析") or {}
    w1, w2 = 30, 30
    bar = "─" * w1
    m1 = "梅花 %s→%s" % (_s(mh.get("本卦", "")), _s(mh.get("变卦", "")))
    m2 = "体%s用%s %s" % (_s(mh.get("体五行", "")), _s(mh.get("用五行", "")),
                         _s(mh.get("体用关系", "")))
    m3 = "旺%s 评分%s %s" % (_s(a1.get("卦气旺衰", "")), _s(a1.get("评分", "")),
                           _s(a1.get("吉凶", "")))
    m4 = "应期%s" % _s(a1.get("应期", ""))
    l1 = "六爻 %s→%s" % (_s(ly.get("本卦", "")), _s(ly.get("变卦", "")))
    l2 = "用神%s 落%s" % (_s(a2.get("用神", "")), _s(a2.get("落爻", "")))
    l3 = "%s 评分%s %s" % (_s((a2.get("旺衰") or {}).get("等级", "")),
                          _s(a2.get("评分", "")), _s(a2.get("吉凶", "")))
    l4 = "世应%s" % "／".join(_s(x) for x in (a2.get("世应") or []))
    out = ["┌" + bar + "┬" + bar + "┐",
           "│" + _pad("梅花（象）", w1) + "│" + _pad("六爻（爻）", w2) + "│",
           "├" + bar + "┼" + bar + "┤"]
    for a, b in ((m1, l1), (m2, l2), (m3, l3), (m4, l4)):
        out.append("│" + _pad(_clip(a, w1 - 1), w1) + "│" + _pad(_clip(b, w2 - 1), w2) + "│")
    out.append("└" + bar + "┴" + bar + "┘")
    out.append("标的%s（%s）｜%s｜占时%s｜seed%s" % (
        _s(inp.get("标的", "")), _s(inp.get("市场名", "")),
        _s(inp.get("时间窗名", "")), _s(inp.get("占时", "")), _s(pan.get("seed", ""))))
    out.append("图例：左梅花右六爻，两术独立起卦、不融合；分歧须在结论里并列")
    return "\n".join(_clamp(out))


_LUOSHU = ((4, 9, 2), (3, 5, 7), (8, 1, 6))


def _art_fengshui(pan):
    """流年飞星九宫（洛书位）+ 吉凶方位。"""
    fx = pan.get("流年飞星") or {}
    if not fx:
        return None
    cw, inner = 18, 16
    top = "┌" + "┬".join("─" * cw for _ in range(3)) + "┐"
    mid = "├" + "┼".join("─" * cw for _ in range(3)) + "┤"
    bot = "└" + "┴".join("─" * cw for _ in range(3)) + "┘"
    out = [top]
    for row in _LUOSHU:
        cells = []
        for g in row:
            v = fx.get(str(g)) or {}
            name = _s(v.get("名称", ""))
            short = name[1:5] if len(name) > 5 else name
            cells.append((_clip("%s %s" % (_s(v.get("飞星", g)), short), inner),
                          _clip("%s｜%s" % (_s(v.get("吉凶", "")), _s(v.get("方位", ""))), inner)))
        for li in range(2):
            out.append("│" + "│".join(" " + _pad(c[li], inner) + " " for c in cells) + "│")
        out.append(mid if row is not _LUOSHU[2] else bot)
    fw = pan.get("流年方位") or {}
    out.append("命卦%s（%s）　五黄%s　二黑%s" % (
        _s(pan.get("命卦", "")), _s(pan.get("东西命", "")),
        _s(fw.get("五黄方", "")), _s(fw.get("二黑方", ""))))
    out.append("吉方：%s　凶方：%s" % (_zh(fw.get("吉方")), _zh(fw.get("凶方"))))
    out.append("图例：格内＝飞星数+星名（上行）／吉凶·方位（下行）；洛书位固定，飞星逐年移")
    return "\n".join(_clamp(out))


_TAIYI_GRID = (("巽", "巳", "午", "未", "坤"),
               ("辰", None, None, None, "申"),
               ("卯", None, "中", None, "酉"),
               ("寅", None, None, None, "戌"),
               ("艮", "丑", "子", "亥", "乾"))


def _art_taiyi(pan):
    """十六宫方位盘（宫名 + 十六宫分佈值）+ 局式条。"""
    fen = pan.get("十六宮分佈") or {}
    if not fen:
        return None
    cw, inner = 9, 7
    top = "┌" + "┬".join("─" * cw for _ in range(5)) + "┐"
    mid = "├" + "┼".join("─" * cw for _ in range(5)) + "┤"
    bot = "└" + "┴".join("─" * cw for _ in range(5)) + "┘"
    out = [top]
    for ri, row in enumerate(_TAIYI_GRID):
        cells = []
        for g in row:
            if not g:
                cells.append(" " * inner)
            else:
                v = fen.get(g, "")
                if isinstance(v, list):
                    v = "%d神" % len(v) if v else "—"
                cells.append(_pad(_clip("%s %s" % (_s(g), fmt_value(v)), inner), inner))
        out.append("│" + "│".join(" " + c + " " for c in cells) + "│")
        out.append(bot if ri == 4 else mid)
    js = pan.get("局式") or {}
    out.append("局式：%s（数%s｜%s｜积年%s）" % (
        _s(js.get("文", "")), _s(js.get("數", "")), _s(js.get("年", "")),
        _s(js.get("積年數", ""))))
    out.append("太乙%s　天乙%s　地乙%s　四神%s　直符%s　文昌%s　始击%s" % (
        _s(pan.get("太乙", "")), _s(pan.get("天乙", "")), _s(pan.get("地乙", "")),
        _s(pan.get("四神", "")), _s(pan.get("直符", "")),
        _s((pan.get("文昌") or ["—"])[0]), _s(pan.get("始擊", ""))))
    out.append("主算%s／%s／%s　客算%s／%s／%s　定算%s　八门值事%s" % (
        _s((pan.get("主算") or [""])[0]), _s(pan.get("主將", "")), _s(pan.get("主參", "")),
        _s((pan.get("客算") or [""])[0]), _s(pan.get("客將", "")), _s(pan.get("客參", "")),
        _s((pan.get("定算") or [""])[0]), _s(pan.get("八門值事", ""))))
    gm = pan.get("釋格局") or {}
    if gm:
        out.append("格局：%s" % "；".join("%s＝%s" % (_s(k), _s(v)) for k, v in gm.items()))
    out.append("图例：十六宫方位盘，格内＝宫名+该宫神数（详值见下表）")
    return "\n".join(_clamp(out))


def render_art(shufa, pan, idmap=None):
    """字符画盘图（不含代码围栏）。"""
    art = None
    if shufa == "六爻":
        art = _art_liuyao(pan)
    elif shufa == "奇门":
        art = _art_qimen(pan)
    elif shufa == "小六壬":
        art = _art_xiaoliuren(pan)
    elif shufa == "八字":
        art = _art_bazi(pan)
    elif shufa in ("紫微", "紫微斗数"):
        art = _art_ziwei(pan)
    elif shufa == "梅花":
        art = _art_meihua(pan)
    elif shufa == "大六壬":
        art = _art_liuren(pan)
    elif shufa == "择日":
        art = _art_zeri(pan)
    elif shufa == "七政四余":
        art = _art_qizheng(pan)
    elif shufa == "金口诀":
        art = _art_jinkoujue(pan)
    elif shufa == "投资占验":
        art = _art_touzi(pan)
    elif shufa == "风水":
        art = _art_fengshui(pan)
    elif shufa in ("太乙", "太乙神数"):
        art = _art_taiyi(pan)
    elif shufa in ("八字合婚", "合婚"):
        art = _art_hehun(pan)
    return art or _art_generic(shufa, pan, idmap)


def _art_ref(shufa, idmap):
    """图上各层 → F 编号，形成「看图 → 查表」对照。"""
    pairs = {
        "六爻": (("本卦", "本卦"), ("变卦", "变卦"), ("动变", "动爻"),
                 ("六神", "六神"), ("世应", "世爻"), ("空破", "旬空")),
        "奇门": (("门", "门（九宫）"), ("星", "星（九宫）"), ("神", "神（九宫）"),
                 ("天盘干", "天盘干（九宫）"), ("地盘干", "地盘干（九宫）"),
                 ("值符", "值符星宫"), ("值使", "值使门宫")),
        "小六壬": (("落宫", "最终落宫"), ("五行", "落宫五行"),
                   ("方位", "配神方位"), ("快慢", "快慢")),
        "八字": (("年柱", "年柱"), ("月柱", "月柱"), ("日柱", "日柱"), ("时柱", "时柱"),
                 ("日主", "日主"), ("大运", "大运八步")),
        "紫微": (("十二宫", "命宫"), ("命宫", "命宫"), ("身宫", "身宫"),
                 ("三方四正", "命宫三方四正"), ("四化", "生年四化")),
        "梅花": (("本卦", "本卦"), ("互卦", "互卦"), ("变卦", "变卦"),
                 ("体用", "体用关系"), ("动爻", "动爻")),
        "大六壬": (("四课", "一课"), ("三传", "初傳"), ("课体", "课体"), ("天将", "天将")),
        "择日": (("日课", "建除"), ("黄道", "黄道"), ("值宿", "二十八宿"),
                 ("时辰", "时辰·子时")),
        "七政四余": (("命宫", "命宫"), ("十二宫", "十二宫·命宫"),
                     ("相位", "相位总数"), ("断语", "断语")),
        "金口诀": (("贵神", "贵神"), ("将神", "将神"), ("人元", "人元"),
                   ("地分", "地分"), ("用爻", "用爻")),
        "投资占验": (("梅花", "梅花·本卦"), ("六爻", "六爻·本卦"),
                     ("用神", "六爻·用神"), ("时间窗", "时间窗名")),
        "风水": (("命卦", "命卦"), ("飞星", "飞星·5宫"), ("五黄", "五黄方"),
                 ("理煞", "理煞·今年三煞")),
        "太乙": (("局式", "局式"), ("太乙", "太乙"), ("主算", "主算"),
                 ("八门", "八門值事"), ("十六宫", "十六宮分佈")),
        "太乙神数": (("局式", "局式"), ("太乙", "太乙"), ("主算", "主算"),
                     ("八门", "八門值事"), ("十六宫", "十六宮分佈")),
    }.get(shufa, ())
    out = []
    for label, field in pairs:
        if field in idmap:
            out.append("%s→%s" % (label, idmap[field]))
    return "对照：" + "　".join(out) if out else ""


# ---------------------------------------------------------------- 盘面全量表（形制图之外的第二份：值全给）

def _md(head, body):
    """markdown 表（无宽度限制，值全给不截断）。"""
    out = ["| " + " | ".join(head) + " |",
           "|" + "|".join("---" for _ in head) + "|"]
    for r in body:
        out.append("| " + " | ".join(_cell(x) if x not in (None, "") else "—" for x in r) + " |")
    return "\n".join(out)


def _f(idmap, *names):
    for n in names:
        if n in idmap:
            return idmap[n]
    return "—"


def _pt_liuyao(pan, idmap):
    z = pan.get("装卦") or {}
    ana = pan.get("分析") or {}
    out = ["**表 A · 逐爻（自下而上）**", ""]
    body = []
    dong = set(pan.get("动爻") or [])
    for i, r in enumerate(_yaos(pan), start=1):
        pos = _YAO_POS[i - 1]
        body.append([pos, r.get("六神", ""), (r.get("本卦") or "").strip(),
                     r.get("世应", ""), ("动" if i in dong else ""),
                     (r.get("变卦") or "").strip(), r.get("化", ""),
                     "、".join(k for k in ("空", "破", "冲") if r.get(k))])
    out.append(_md(["爻位", "六神", "六亲干支", "世应", "动", "变爻", "化", "空破冲"], body))
    out += ["", "**表 B · 卦体与判断层**", ""]
    gong, gw = z.get("宫", ""), z.get("宫五行", "")
    gong_s = gong if (not gw or gw in gong) else "%s（%s）" % (gong, gw)
    out.append(_md(["项", "值", "F 号"], [
        ["本卦", pan.get("本卦", ""), _f(idmap, "本卦")],
        ["变卦", pan.get("变卦", ""), _f(idmap, "变卦")],
        ["宫", gong_s or "—", _f(idmap, "宫")],
        ["六冲六合", "六冲" if pan.get("本卦") in _LIUCHONG else (
            "六合" if pan.get("本卦") in _LIUHE else "皆非"), _f(idmap, "六冲六合")],
        ["用神", ana.get("用神", ""), _f(idmap, "用神")],
        ["落爻", ana.get("落爻", ""), _f(idmap, "落爻")],
        ["旺衰", "%s（分 %s）" % ((ana.get("旺衰") or {}).get("等级", ""),
                                (ana.get("旺衰") or {}).get("分数", "")),
         _f(idmap, "用神旺衰")],
        ["月建／日辰", "%s／%s" % (z.get("月建", ""), z.get("日辰", "")), _f(idmap, "月建")],
        ["旬空", z.get("旬空", ""), _f(idmap, "旬空")],
        ["评分（分项）", "%s（%s）" % (ana.get("评分", ""), "；".join(
            "%s%+d" % (k, v) for k, v in (ana.get("分项") or {}).items()) or "无"),
         _f(idmap, "吉凶评分")],
    ]))
    fu = z.get("伏神") or []
    if fu:
        out += ["", "**表 C · 伏神与飞神**", ""]
        out.append(_md(["六亲", "干支", "伏爻", "飞神"], [
            [f.get("六亲", ""), f.get("干支", ""), f.get("伏爻", ""),
             (f.get("飞神") or "").strip()] for f in fu]))
    return "\n".join(out)


def _pt_qimen(pan, idmap):
    t = _qm(pan)
    vs = t.get("值符值使") or {}
    out = ["**表 A · 九宫（门／星／神／天地盘）**", ""]
    men, xing, shen = _gmap(t, "門"), _gmap(t, "星"), _gmap(t, "神")
    tian, di = _gmap(t, "天盤"), _gmap(t, "地盤")
    body = []
    for g in ("坎", "艮", "震", "巽", "中", "乾", "兑", "坤", "离"):
        body.append([g, men.get(g, ""), xing.get(g, ""), shen.get(g, ""),
                     tian.get(g, ""), di.get(g, "")])
    out.append(_md(["宫", "门", "星", "八神", "天盘干", "地盘干"], body))
    out += ["", "**表 B · 盘局与值符值使**", ""]
    kong = t.get("旬空") or {}
    zf = [_s(x) for x in (vs.get("值符星宮") or [])]
    zs = [_s(x) for x in (vs.get("值使門宮") or [])]
    out.append(_md(["项", "值", "F 号"], [
        ["排盘方式", t.get("排盤方式", ""), _f(idmap, "排盘方式")],
        ["干支", _fmt_gz(t.get("干支", "")), _f(idmap, "干支")],
        ["局（节气）", "%s｜%s" % (t.get("排局", ""), t.get("節氣", "")), _f(idmap, "排局")],
        ["旬首", t.get("旬首", ""), _f(idmap, "旬首")],
        ["日空／时空", "%s／%s" % (kong.get("日空", ""), kong.get("時空", "")),
         _f(idmap, "旬空·时空")],
        ["值符", "天%s·%s" % (zf[0], zf[1]) if len(zf) >= 2 else "".join(zf),
         _f(idmap, "值符星宫")],
        ["值使", "%s门·%s" % (zs[0], zs[1]) if len(zs) >= 2 else "".join(zs),
         _f(idmap, "值使门宫")],
        ["三吉门", _sanji_men(pan), _f(idmap, "三吉门")],
        ["门迫", _men_po(pan), _f(idmap, "门迫")],
        ["五不遇时", _wubuyu(pan), _f(idmap, "五不遇时")],
        ["玉女守门", _yushoumen(pan), _f(idmap, "玉女守门")],
        ["三奇得使", _sanqi_deshi(pan), _f(idmap, "三奇得使")],
        ["空亡落宫", _kong_gong(pan), _f(idmap, "空亡落宫")],
    ]))
    return "\n".join(out)


def _pt_bazi(pan, idmap):
    zhu = pan.get("四柱") or {}
    ana = pan.get("分析") or {}
    out = ["**表 A · 四柱全盘**", ""]
    body = []
    for pos in ("年", "月", "日", "时"):
        z = zhu.get(pos) or {}
        body.append([pos + "柱", z.get("干支", ""), z.get("十神", ""),
                     "、".join(_s(x) for x in (z.get("藏干") or [])),
                     "、".join(_s(x) for x in (z.get("藏干十神") or [])),
                     z.get("五行", ""), z.get("纳音", ""), z.get("地势", ""),
                     z.get("空亡", "")])
    out.append(_md(["柱", "干支", "十神", "藏干", "藏干十神", "五行", "纳音", "地势", "空亡"], body))
    ws = ana.get("旺衰") or {}
    mp, dp = ws.get("主路径") or {}, ws.get("独立评估") or {}
    xj = ana.get("喜忌") or {}
    meta = pan.get("元信息") or {}
    out += ["", "**表 B · 元局与判断层**", ""]
    out.append(_md(["项", "值", "F 号"], [
        ["公历／农历", "%s｜%s" % (meta.get("公历", ""), meta.get("农历", "")), _f(idmap, "公历")],
        ["性别", meta.get("性别", ""), _f(idmap, "性别")],
        ["命宫／胎元", "%s／%s" % (pan.get("命宫", ""), pan.get("胎元", "")), _f(idmap, "命宫")],
        ["日主", "%s（%s）" % ((pan.get("日主") or {}).get("干支", ""),
                              (pan.get("日主") or {}).get("五行", "")), _f(idmap, "日主")],
        ["旺衰·主路径", "%s（%s 分）" % (mp.get("判定", ""), mp.get("得分", "")),
         _f(idmap, "旺衰·主路径")],
        ["旺衰·独立评估", "%s（%s 分，%s）" % (dp.get("判定", ""), dp.get("得分", ""),
                                            dp.get("旺相休囚死", "")), _f(idmap, "旺衰·独立评估")],
        ["格局", ana.get("格局", ""), _f(idmap, "格局")],
        ["喜／忌", "喜%s／忌%s" % (_zh(xj.get("喜")), _zh(xj.get("忌"))), _f(idmap, "喜用五行")],
        ["综合", "%s 分（%s）" % ((ana.get("综合评分") or {}).get("总分", ""),
                                (ana.get("综合评分") or {}).get("等级", "")),
         _f(idmap, "综合评分")],
    ]))
    dy = pan.get("大运") or []
    if dy:
        out += ["", "**表 C · 大运九步（▲当前）**", ""]
        cur = _dayun_now(dy)
        body = []
        for i, d in enumerate(dy, start=1):
            tag = "▲" if cur is d else ""
            body.append([str(i) + tag, d.get("干支", ""), d.get("起始岁", ""),
                         d.get("起始年", "")])
        out.append(_md(["步", "干支", "起始岁", "起始年"], body))
    return "\n".join(out)


def _pt_ziwei(pan, idmap):
    out = ["**表 A · 十二宫全盘**", ""]
    body = []
    for g in (pan.get("十二宫") or []):
        dx = g.get("大限") or []
        tag = "".join(x for x, k in (("命", g.get("命")), ("身", g.get("身"))) if k)
        stars = "、".join("%s%s" % (_s(s[0]), ("(" + _s(s[1]) + ")") if len(s) > 1 and s[1] else "")
                          for s in (g.get("主星") or [])) or "空宫"
        body.append([_s(g.get("支", "")), _s(g.get("宫", "")) + ("【%s】" % tag if tag else ""),
                     _s(g.get("干", "")), stars,
                     "、".join(_s(x) for x in (g.get("辅星") or [])) or "—",
                     "%s–%s" % (dx[0], dx[1]) if len(dx) >= 2 else "—",
                     "是" if g.get("空宫") else ""])
    out.append(_md(["支", "宫", "宫干", "主星(亮度)", "辅星", "大限", "空宫"], body))
    out += ["", "**表 B · 四化全景**", ""]
    rows2 = [["生年四化", pan.get("四化", ""), _f(idmap, "生年四化")]]
    for f in (pan.get("四化飞星") or []):
        rows2.append(["飞星·%s" % _s(f.get("四化", "")),
                      "%s → %s（%s）" % (_s(f.get("星", "")), _s(f.get("宫", "")), _s(f.get("支", ""))),
                      _f(idmap, "四化飞星·%s" % _s(f.get("四化", "")))])
    out.append(_md(["层", "值", "F 号"], rows2))
    by = {}
    for h in (pan.get("宫干四化") or []):
        by.setdefault(_s(h.get("宫", "")), []).append(h)
    if by:
        out += ["", "**表 C · 宫干四化（逐宫）**", ""]
        body = []
        for gname, hs in by.items():
            body.append([gname, "、".join("%s%s 飞入 %s（%s）" % (
                _s(h.get("四化", "")), _s(h.get("星", "")),
                _s(h.get("飞入", "")), _s(h.get("支", ""))) for h in hs),
                _f(idmap, "%s·宫干四化" % gname)])
        out.append(_md(["宫", "四化", "F 号"], body))
    return "\n".join(out)


def _pt_liuren(pan, idmap):
    sk, sc = pan.get("四課") or {}, pan.get("三傳") or {}
    out = ["**表 A · 四课**", ""]
    body = []
    for k in ("四課", "三課", "二課", "一課"):
        v = sk.get(k) or []
        body.append(["%s课" % _s(k[0]), v[0] if v else "", v[1] if len(v) > 1 else "",
                     _f(idmap, "%s课" % _s(k[0]))])
    out.append(_md(["课", "上下（下/上）", "天将", "F 号"], body))
    out += ["", "**表 B · 三传**", ""]
    body = []
    for k in ("初傳", "中傳", "末傳"):
        v = sc.get(k) or []
        body.append([_s(k), v[0] if v else "", v[1] if len(v) > 1 else "",
                     v[2] if len(v) > 2 else "", v[3] if len(v) > 3 else "",
                     _f(idmap, _s(k))])
    out.append(_md(["传", "支", "天将", "六亲", "遁干", "F 号"], body))
    tt = pan.get("天地盤") or {}
    if tt:
        out += ["", "**表 C · 天地盘与天将（十二位）**", ""]
        out.append(_md(["层", "十二位（子→亥序已按盘面）"], [
            ["天盘", "、".join(_s(x) for x in (tt.get("天盤") or []))],
            ["地盘", "、".join(_s(x) for x in (tt.get("地盤") or []))],
            ["天将", "、".join(_s(x) for x in (tt.get("天將") or []))],
        ]))
    ss = pan.get("_神煞") or {}
    if ss:
        out += ["", "**表 D · 神煞**", ""]
        out.append(_md(["神煞", "地支", "吉凶"], [
            [_s(k), v.get("地支", ""), v.get("吉凶", "")] for k, v in ss.items()]))
    return "\n".join(out)


def _pt_meihua(pan, idmap):
    ana = pan.get("分析") or {}
    out = ["**表 A · 六卦并列**", ""]
    out.append(_md(["卦位", "卦名", "F 号"], [
        ["本卦", pan.get("本卦", ""), _f(idmap, "本卦")],
        ["互卦", pan.get("互卦", ""), _f(idmap, "互卦")],
        ["变卦", pan.get("变卦", ""), _f(idmap, "变卦")],
        ["错卦", pan.get("错卦", ""), _f(idmap, "错卦")],
        ["综卦", pan.get("综卦", ""), _f(idmap, "综卦")],
        ["复卦上", pan.get("复卦上", ""), _f(idmap, "复卦上")],
        ["复卦下", pan.get("复卦下", ""), _f(idmap, "复卦下")],
    ]))
    out += ["", "**表 B · 体用与卦气**", ""]
    out.append(_md(["项", "值", "F 号"], [
        ["上下卦", "上%s（%s）／下%s（%s）" % (pan.get("上卦", ""), pan.get("上卦数", ""),
                                          pan.get("下卦", ""), pan.get("下卦数", "")),
         _f(idmap, "本卦")],
        ["动爻", "第%s爻" % pan.get("动爻", ""), _f(idmap, "动爻")],
        ["体／用", "体%s（%s）／用%s（%s）" % (pan.get("体卦", ""), pan.get("体五行", ""),
                                          pan.get("用卦", ""), pan.get("用五行", "")),
         _f(idmap, "体卦")],
        ["体用关系", "%s（体用生克：%s）" % (pan.get("体用关系", ""), ana.get("体用生克", "")),
         _f(idmap, "体用关系")],
        ["月令／卦气", "%s／%s（概率：%s）" % (pan.get("月令", ""), ana.get("卦气旺衰", ""),
                                          ana.get("概率", "")), _f(idmap, "卦气旺衰")],
        ["应期", ana.get("应期", ""), _f(idmap, "应期")],
        ["评分／吉凶", "%s／%s" % (ana.get("评分", ""), ana.get("吉凶", "")), _f(idmap, "评分")],
    ]))
    return "\n".join(out)


# 小六壬六宫（与 pan/xiaoliuren.py 同源，此处只供全量表排版）
GONG_NAMES = ("大安", "留连", "速喜", "赤口", "小吉", "空亡")
_GONG_ATTR = {
    "大安": ("木", "东（青龙）", "一五七", "安稳、不动"),
    "留连": ("水", "北（玄武；另本作南）", "二八十", "迟滞、反复"),
    "速喜": ("火", "南（朱雀）", "三六九", "快、喜"),
    "赤口": ("金", "西（白虎）", "四七十", "口舌、争执"),
    "小吉": ("木", "不定（三说并存）", "一五七", "小有得、和合"),
    "空亡": ("土", "中（不给方）", "三六九", "落空、无着"),
}
_GONG_PACE = {"大安": "缓", "留连": "迟", "速喜": "快", "赤口": "快",
              "小吉": "缓", "空亡": "迟"}
_GONG_FANG = {"大安": "可定方（东）", "速喜": "可定方（南）", "赤口": "可定方（西）",
              "留连": "不定方", "小吉": "不定方", "空亡": "不定方"}


def _pt_xiaoliuren(pan, idmap):
    san = pan.get("三宫") or {}
    mark = {}
    for key, sym in (("月宫", "①"), ("日宫", "②"), ("时宫", "③")):
        if san.get(key):
            mark[san[key]] = mark.get(san[key], "") + sym
    body = []
    for g in GONG_NAMES:
        wx, fang, shu, zhu = _GONG_ATTR.get(g, ("", "", "", ""))
        body.append([g + ("●" if g == (pan.get("落宫") or "") else ""),
                     wx, fang, shu, zhu,
                     _GONG_PACE.get(g, ""), _GONG_FANG.get(g, ""),
                     mark.get(g, "")])
    out = ["**表 A · 六宫全属性（●＝最终落宫，①②③＝月/日/时）**", "",
           _md(["宫", "五行", "配神方位", "谋事数", "主事", "快慢", "可定方", "落点"], body),
           "", "**表 B · 三宫与断**", ""]
    out.append(_md(["项", "值", "F 号"], [
        ["农历／时辰", "%s｜%s" % (pan.get("农历", ""), pan.get("时辰", "")), _f(idmap, "农历")],
        ["月宫／日宫／时宫", "%s／%s／%s" % (san.get("月宫", ""), san.get("日宫", ""),
                                        san.get("时宫", "")), _f(idmap, "月宫")],
        ["最终落宫", san.get("落宫") or pan.get("落宫", ""), _f(idmap, "最终落宫")],
        ["吉凶／断", "%s｜%s" % (pan.get("吉凶", ""), pan.get("断", "")), _f(idmap, "吉凶")],
    ]))
    return "\n".join(out)


def _pt_zeri(pan, idmap):
    ss = pan.get("神煞") or {}
    out = ["**表 A · 日课**", ""]
    out.append(_md(["项", "值", "F 号"], [
        ["日期／干支", "%s｜%s" % (pan.get("日期", ""), pan.get("干支", "")), _f(idmap, "日期")],
        ["建除（吉凶）", "%s（%s）" % (pan.get("建除", ""), pan.get("建除吉凶", "")),
         _f(idmap, "建除")],
        ["黄道（吉凶）", "%s（%s）" % (pan.get("黄道", ""), pan.get("黄道吉凶", "")),
         _f(idmap, "黄道")],
        ["值宿（吉凶）", "%s（%s）" % (pan.get("二十八宿", ""), pan.get("宿吉凶", "")),
         _f(idmap, "二十八宿")],
        ["吉神／凶煞", "%s／%s" % (_zh(ss.get("吉神")), _zh(ss.get("凶煞"))), _f(idmap, "吉神")],
        ["综合／等级", "%s／%s" % (pan.get("综合评分", ""), pan.get("等级", "")),
         _f(idmap, "综合评分")],
        ["推荐时辰", "、".join(_s(x) if isinstance(x, str) else fmt_value(x)
                             for x in (pan.get("推荐时辰") or [])) or "无", _f(idmap, "推荐时辰")],
    ]))
    shi = pan.get("时辰") or []
    if shi:
        out += ["", "**表 B · 十二时辰**", ""]
        out.append(_md(["时辰", "时间", "干支", "吉凶", "F 号"], [
            [it.get("时辰", ""), it.get("时间", ""), it.get("干支", ""), it.get("吉凶", ""),
             _f(idmap, "时辰·%s" % _s(it.get("时辰", "")))] for it in shi]))
    cur = pan.get("当前时辰")
    if cur:
        out += ["", "当前时辰：%s" % fmt_value(cur)]
    return "\n".join(out)


def _pt_qizheng(pan, idmap):
    out = ["**表 A · 十二宫**", ""]
    out.append(_md(["宫", "地支", "星座", "F 号"], [
        [g.get("宫名", ""), g.get("地支", ""), g.get("星座", ""),
         _f(idmap, "十二宫·%s" % _s(g.get("宫名", "")))] for g in (pan.get("十二宫") or [])]))
    out += ["", "**表 B · 七政四余落度**", ""]
    body = []
    for sec in ("七政", "四余"):
        for name, v in (pan.get(sec) or {}).items():
            body.append([sec, _s(name), _s(v.get("黄经", "")), _s(v.get("恒星黄经", "")),
                         "%s（%s）" % (_s(v.get("宫名", "")), _s(v.get("地支", ""))),
                         _s(v.get("星座", "")), _s(v.get("宿", "")),
                         _s(v.get("庙旺", "")), _s(v.get("五行", "")), _s(v.get("吉凶", ""))])
    out.append(_md(["类", "星曜", "黄经", "恒星黄经", "落宫（支）", "星座", "宿", "庙旺", "五行", "吉凶"], body))
    ph = pan.get("相位分析") or {}
    out += ["", "**表 C · 相位**", ""]
    body = []
    for it in (ph.get("重要相位") or []):
        body.append([it.get("星曜", ""), it.get("相位", ""), it.get("角度", ""), it.get("吉凶", "")])
    if body:
        out.append(_md(["星曜", "相位", "角度", "吉凶"], body))
    out.append("")
    out.append("相位总数 %s（吉 %s／凶 %s）；综合：%s" % (
        ph.get("相位总数", ""), ph.get("吉相数量", ""), ph.get("凶相数量", ""),
        ph.get("综合判断", "")))
    for it in (ph.get("相位详解") or []):
        out.append("- %s" % _s(it))
    return "\n".join(out)


def _pt_jinkoujue(pan, idmap):
    four = pan.get("四位") or {}
    out = ["**表 A · 四位**", ""]
    body = []
    for pos in ("贵神", "将神", "人元", "地分"):
        v = four.get(pos) or {}
        body.append([pos, v.get("符号", ""), v.get("名", ""), v.get("五行", ""),
                     v.get("阴阳", ""), v.get("吉凶", ""), v.get("主事", ""),
                     _f(idmap, pos)])
    out.append(_md(["位", "符号", "名", "五行", "阴阳", "吉凶", "主事", "F 号"], body))
    out += ["", "**表 B · 生克与动**", ""]
    body = []
    for it in (pan.get("五动") or []):
        if isinstance(it, list) and len(it) >= 3:
            body.append(["五动·%s" % _s(it[0]), _s(it[1]), _s(it[2]),
                         _f(idmap, "五动·%s" % _s(it[0]))])
    for it in (pan.get("三动") or []):
        body.append(["三动", "", _s(it), _f(idmap, "三动")])
    if body:
        out.append(_md(["类", "关系", "断语", "F 号"], body))
    out.append("")
    out.append("生克断：%s" % ("；".join(_s(x) for x in (pan.get("生克断") or [])) or "—"))
    out.append("")
    out.append("总断：%s" % _s(pan.get("总断", "")))
    out += ["", "**表 C · 用爻与旺相休囚**", ""]
    body = [[_s(wx), _s(st), _f(idmap, "旺相休囚·%s" % _s(wx))]
            for wx, st in (pan.get("旺相休囚") or {}).items()]
    out.append(_md(["五行", "旺相休囚", "F 号"], body))
    out.append("")
    out.append("用爻：%s｜季节：%s｜聚管：%s" % (_s(pan.get("用爻", "")), _s(pan.get("季节", "")),
                                            fmt_value(pan.get("聚管")) if pan.get("聚管") else "空"))
    return "\n".join(out)


def _pt_touzi(pan, idmap):
    inp = pan.get("输入") or {}
    out = ["**表 A · 标的与起卦**", ""]
    out.append(_md(["项", "值", "F 号"], [
        ["标的／市场", "%s（%s）" % (inp.get("标的", ""), inp.get("市场名", "")), _f(idmap, "标的")],
        ["时间窗", "%s（%s，%s 个交易日）" % (inp.get("时间窗名", ""), inp.get("时间窗", ""),
                                       inp.get("交易日数", "")), _f(idmap, "时间窗名")],
        ["占时／seed", "%s｜%s" % (inp.get("占时", ""), pan.get("seed", "")), _f(idmap, "占时")],
        ["起卦方式", pan.get("起卦方式", ""), _f(idmap, "起卦方式")],
        ["指纹", pan.get("指纹", ""), _f(idmap, "指纹")],
    ]))
    sub = {"梅花": pan.get("梅花"), "六爻": pan.get("六爻")}
    for tag, fn in (("梅花", _pt_meihua), ("六爻", _pt_liuyao)):
        if sub[tag]:
            out += ["", "**表 B%s · %s全盘**" % ("1" if tag == "梅花" else "2", tag), ""]
            pre = {}
            for k, v in idmap.items():
                if k.startswith(tag + "·"):
                    pre[k[len(tag) + 1:]] = v
            out.append(fn(sub[tag], pre))
    return "\n".join(out)


def _pt_fengshui(pan, idmap):
    out = ["**表 A · 游年九星（八方）**", ""]
    out.append(_md(["方位", "九星", "吉凶", "五行", "含义", "F 号"], [
        [_s(g), v.get("九星", ""), v.get("吉凶", ""), v.get("五行", ""), v.get("含义", ""),
         _f(idmap, "游年·%s" % _s(g))] for g, v in (pan.get("游年九星") or {}).items()]))
    out += ["", "**表 B · 流年飞星（九宫）**", ""]
    order = sorted((pan.get("流年飞星") or {}).items(), key=lambda kv: int(kv[0]))
    out.append(_md(["宫", "飞星", "名称", "五行", "吉凶", "方位", "卦", "含义", "F 号"], [
        [_s(g), v.get("飞星", ""), v.get("名称", ""), v.get("五行", ""), v.get("吉凶", ""),
         v.get("方位", ""), v.get("卦", ""), v.get("含义", ""),
         _f(idmap, "飞星·%s宫" % _s(g))] for g, v in order]))
    fw = pan.get("流年方位") or {}
    sha = pan.get("煞气") or {}
    lay = pan.get("布局建议") or {}
    out += ["", "**表 C · 方位、煞气与布局**", ""]
    rows2 = [
        ["命卦／东西命", "%s／%s" % (pan.get("命卦", ""), pan.get("东西命", "")), _f(idmap, "命卦")],
        ["吉方", _zh(fw.get("吉方")), _f(idmap, "吉方")],
        ["凶方", _zh(fw.get("凶方")), _f(idmap, "凶方")],
        ["五黄／二黑", "%s／%s" % (fw.get("五黄方", ""), fw.get("二黑方", "")), _f(idmap, "五黄方")],
        ["理煞", "；".join(_s(x) for x in (sha.get("理煞") or [])), _f(idmap, "形煞")],
        ["化解", "；".join(_s(x) for x in (sha.get("化解") or [])), _f(idmap, "化解·正南：挂铜铃")],
        ["形煞", _zh(sha.get("形煞")), _f(idmap, "形煞")],
    ]
    for room, v in (lay.get("房间布局") or {}).items():
        rows2.append(["布局·%s" % _s(room), _s(v), _f(idmap, "房间布局·%s" % _s(room))])
    for it in (lay.get("注意事项") or []):
        rows2.append(["注意", _s(it), _f(idmap, "注意事项·%s" % _s(str(it)[:8]))])
    out.append(_md(["项", "值", "F 号"], rows2))
    return "\n".join(out)


def _pt_taiyi(pan, idmap):
    js = pan.get("局式") or {}
    out = ["**表 A · 局式**", ""]
    out.append(_md(["项", "值", "F 号"], [
        ["计式", pan.get("太乙計", ""), _f(idmap, "太乙計")],
        ["公式类别", pan.get("太乙公式類別", ""), _f(idmap, "太乙公式類別")],
        ["局（数/年）", "%s（%s｜%s）" % (js.get("文", ""), js.get("數", ""), js.get("年", "")),
         _f(idmap, "局式·文")],
        ["积年", js.get("積年數", ""), _f(idmap, "局式·積年數")],
        ["五子元局", pan.get("五子元局", ""), _f(idmap, "五子元局")],
        ["干支五柱", "、".join(_s(x) for x in (pan.get("干支") or [])), _f(idmap, "干支")],
        ["太岁／阳九／百六", "%s／%s／%s" % (pan.get("太歲", pan.get("太岁", "")),
                                       pan.get("陽九", pan.get("阳九", "")),
                                       pan.get("百六", "")), _f(idmap, "太岁")],
        ["值宿", "%s（太岁宿%s）" % (pan.get("二十八宿值日", ""), pan.get("太歲二十八宿", "")),
         _f(idmap, "二十八宿值日")],
    ]))
    out += ["", "**表 B · 诸神落宫**", ""]
    body = []
    for label, key in (("太乙", "太乙"), ("天乙", "天乙"), ("地乙", "地乙"), ("四神", "四神"),
                       ("直符", "直符"), ("文昌（天目）", "文昌"), ("始击", "始擊"),
                       ("合神", "合神"), ("计神", "計神"), ("定目", "定目"),
                       ("君基", "君基"), ("臣基", "臣基"), ("民基", "民基"),
                       ("五福", "五福"), ("帝符", "帝符"), ("太尊", "太尊"),
                       ("大游", "大游"), ("小游", "小游"), ("飞鸟", "飛鳥")):
        v = pan.get(key)
        if v in (None, "", []):
            continue
        body.append([label, fmt_value(v), _f(idmap, label if key in ("太乙",) else key)])
    out.append(_md(["神", "落宫／值", "F 号"], body))
    out += ["", "**表 C · 主客定算与胜负**", ""]
    out.append(_md(["项", "值", "F 号"], [
        ["主算", fmt_value(pan.get("主算")), _f(idmap, "主算")],
        ["主将／主参", "%s／%s" % (pan.get("主將", ""), pan.get("主參", "")), _f(idmap, "主将")],
        ["客算", fmt_value(pan.get("客算")), _f(idmap, "客算")],
        ["客将／客参", "%s／%s" % (pan.get("客將", ""), pan.get("客參", "")), _f(idmap, "客将")],
        ["定算", fmt_value(pan.get("定算")), _f(idmap, "定算")],
        ["三门／五将", "%s %s" % (pan.get("推三門具不具", ""), pan.get("推五將發不發", "")),
         _f(idmap, "推三门具不具")],
        ["主客相关", pan.get("推主客相闗法", ""), _f(idmap, "推主客相闗法")],
        ["阴阳厄会", pan.get("推陰陽以占厄會", pan.get("推阴阳以占厄會", "")),
         _f(idmap, "推阴阳以占厄會")],
        ["胜负", pan.get("推多少以占勝負", ""), _f(idmap, "推多少以占勝負")],
        ["成败", pan.get("推孤單以占成敗", ""), _f(idmap, "推孤單以占成敗")],
    ]))
    gm = pan.get("釋格局") or {}
    if gm:
        out += ["", "**表 D · 格局**", ""]
        out.append(_md(["格", "释义"], [[k, v] for k, v in gm.items()]))
    mf = pan.get("八門分佈") or {}
    if mf:
        out += ["", "八门分布：%s（值事门：%s）" % (
            "、".join("%s%s" % (k, v) for k, v in mf.items()), pan.get("八門值事", ""))]
    ws = pan.get("八宮旺衰") or {}
    if ws:
        out.append("八宫旺衰：%s" % "、".join("%s宫%s" % (k, v) for k, v in ws.items()))
    return "\n".join(out)


def _pt_hehun(pan, idmap):
    out = ["**表 A · 双方四柱**", ""]
    body = []
    for side in ("男方", "女方"):
        p = pan.get(side) or {}
        cz = p.get("四柱") or {}
        body.append([side, cz.get("年", ""), cz.get("月", ""), cz.get("日", ""), cz.get("时", ""),
                     p.get("日主", ""), p.get("日主五行", ""), p.get("身强弱", ""),
                     p.get("旺衰得分", ""), _zh(p.get("喜")), _zh(p.get("忌")),
                     p.get("纳音", ""), p.get("生肖", ""), _f(idmap, "%s四柱" % side)])
    out.append(_md(["方", "年柱", "月柱", "日柱", "时柱", "日主", "日主五行", "身强弱",
                    "旺衰得分", "喜", "忌", "纳音", "生肖", "F 号"], body))
    d = pan.get("维度") or {}
    out += ["", "**表 B · 六维比对**", ""]
    body = []
    for k in ("生肖", "日主五行", "夫妻宫", "纳音"):
        v = d.get(k) or {}
        if v:
            body.append([k, v.get("关系", ""), v.get("分", ""), _f(idmap, k)])
    zp = d.get("四柱全盘") or {}
    for it in (zp.get("明细") or []):
        body.append(["%s柱比对" % it.get("柱", ""),
                     "男%s vs 女%s → %s" % (it.get("男", ""), it.get("女", ""), it.get("关系", "")),
                     it.get("分", ""), _f(idmap, "%s柱比对" % it.get("柱", ""))])
    if zp:
        body.append(["四柱合计", "", zp.get("分", ""), _f(idmap, "四柱全盘合计")])
    yh = d.get("用神互补") or {}
    if yh:
        body.append(["用神互补", "；".join(_s(x) for x in (yh.get("说明") or [])),
                     yh.get("分", ""), _f(idmap, "用神互补")])
    out.append(_md(["维度", "关系／说明", "分", "F 号"], body))
    out.append("")
    out.append("**总分 %s → 等级 %s**" % (pan.get("总分", ""), pan.get("等级", "")))
    return "\n".join(out)


def _pt_shefu(pan, idmap):
    out = ["**表 A · 特征维度（值／置信／权重）**", ""]
    body = []
    for name, vals in (pan.get("维度") or {}).items():
        body.append([name, "；".join("%s（%s·%s）" % (v.get("值", ""), v.get("置信", ""),
                                                  v.get("权重", "")) for v in vals),
                     _f(idmap, name)])
    out.append(_md(["维度", "候选值", "F 号"], body))
    blind = pan.get("盲区") or {}
    if blind:
        out += ["", "**表 B · 盲区（缺≠非）**", ""]
        out.append(_md(["类", "说明"], [[k, "；".join(_s(x) for x in v) if isinstance(v, list) else _s(v)]
                                     for k, v in blind.items()]))
    out.append("")
    out.append("起式：%s｜信号：%s｜命中：%s" % (
        pan.get("起式", ""), "、".join(_s(x) for x in (pan.get("信号") or [])),
        pan.get("命中信号数", "")))
    return "\n".join(out)


def _pt_shiwu(pan, idmap):
    out = ["**表 A · 分维结论**", ""]
    body = []
    for k, v in pan.items():
        if k in ("schema", "limitation", "确定性", "术") or str(k).startswith("_"):
            continue
        if isinstance(v, dict):
            body.append([_s(k), v.get("结论", ""), v.get("置信", ""),
                         v.get("依据", ""), _f(idmap, _s(k))])
    out.append(_md(["维度", "结论", "置信", "依据", "F 号"], body))
    out.append("")
    out.append("术式：%s" % pan.get("术", ""))
    return "\n".join(out)


PAN_TABLES = {
    "六爻": _pt_liuyao,
    "奇门": _pt_qimen,
    "八字": _pt_bazi,
    "紫微": _pt_ziwei,
    "紫微斗数": _pt_ziwei,
    "大六壬": _pt_liuren,
    "梅花": _pt_meihua,
    "小六壬": _pt_xiaoliuren,
    "择日": _pt_zeri,
    "七政四余": _pt_qizheng,
    "金口诀": _pt_jinkoujue,
    "投资占验": _pt_touzi,
    "风水": _pt_fengshui,
    "太乙": _pt_taiyi,
    "太乙神数": _pt_taiyi,
    "合婚": _pt_hehun,
    "八字合婚": _pt_hehun,
    "射覆": _pt_shefu,
    "失物寻人": _pt_shiwu,
}


def pan_tables(shufa, pan, rows):
    """盘面全量表：按术的形制组织（行=对象／列=属性），值全给不截断。

    与「盘面影响总表」（F 编号八列）分工：本表是**盘的原貌**（给人读盘），
    总表是**影响评估**（逐行判通道/程度，给校验器查）。两者刻意重复。
    """
    idmap = {r["f"]: r["id"] for r in rows}
    fn = PAN_TABLES.get(shufa)
    if fn and pan:
        return fn(pan, idmap)
    by = {}
    for r in rows:
        by.setdefault(r["cluster"] or "—", []).append(r)
    out = []
    for c, rs in by.items():
        out.append("**簇 %s**" % c)
        out.append("")
        out.append(_md(["字段", "盘面值", "F 号"],
                       [[r["f"], r["value"], r["id"]] for r in rs]))
        out.append("")
    return "\n".join(out).rstrip()


# ---------------------------------------------------------------- 附录五件

def render_table(rows):
    head = ("| 编号 | 字段 | 盘面值 | 簇 | 通道 | 程度 | 落段 | 说明 |",
            "|---|---|---|---|---|---|---|---|")
    body = ["| %s | %s | %s | %s | %s | %s | %s | %s |" % (
        r["id"], _cell(r["f"]), r["value"] or "—", _cell(r["cluster"]),
        r["channel"], r["degree"], r["seg"], _cell(r["note"])) for r in rows]
    return "\n".join(head + tuple(body))


def _stat(rows):
    cnt = {}
    for r in rows:
        cnt[r["degree"]] = cnt.get(r["degree"], 0) + 1
    order = (DEGREE_TODO, "决定", "修正", "刻度", "取象", "无影响", "不适用")
    parts = ["%s %d" % (k, cnt[k]) for k in order if cnt.get(k)]
    for k, v in cnt.items():
        if k not in order:
            parts.append("%s %d" % (k, v))
    return "**统计**：%d 项 = %s。" % (len(rows), " ／ ".join(parts))


def _cluster_table(rows):
    order, agg = [], {}
    for r in rows:
        c = r["cluster"]
        if c in ("—", "", None):
            continue
        if c not in agg:
            order.append(c)
            agg[c] = {"n": 0, "must": 0, "got": 0, "ids": []}
        agg[c]["n"] += 1
        agg[c]["ids"].append(r["id"])
        if r["must"]:
            agg[c]["must"] += 1
    out = ["| 簇 | 字段数 | 必到项 | 编号 | 簇结论（待填） |", "|---|---|---|---|---|"]
    if not order:
        return "本术暂无簇定义（通用兜底）：须按 `docs/<术>.md` 的簇清单补簇后再生成一次。"
    for c in order:
        a = agg[c]
        out.append("| %s | %d | %d/%d | %s | 待填：一句结论 + 簇内失败条件 |" % (
            c, a["n"], a["must"], a["must"],
            "%s–%s" % (a["ids"][0], a["ids"][-1]) if len(a["ids"]) > 1 else a["ids"][0]))
    return "\n".join(out)


def _search_terms(shufa, rows):
    """检索词由字段生成：每个字段都是一条要查的条目，查不到就写未检得。"""
    words = [r["f"] for r in rows if r["degree"] != "不适用"]
    return words


def _search_table(shufa, rows):
    out = ["| 检索词 | 命中 | 结果（书名与句） |", "|---|---|---|"]
    for w in _search_terms(shufa, rows):
        if w in ("用神旺衰", "评分分项"):
            continue
        out.append("| `%s` | 待填 | 待填：书名 + 原句；查不到写「✗ 未检得」并列出已查书目 |" % _cell(w))
    return "\n".join(out)


def _review_table(rows):
    out = ["| 问 | 答（拿掉它结论会不会变） |", "|---|---|"]
    for r in rows:
        out.append("| 拿掉 %s「%s」，结论会变吗？ | 待填：会／不会，变在哪一档 |"
                   % (r["id"], _cell(r["f"])))
    return "\n".join(out)


def render_appendix(shufa, rows):
    return "\n".join([
        "## 附录（五件，产出时必须填满）",
        "",
        "### 附一 · 信号簇检查表",
        "",
        _cluster_table(rows),
        "",
        "### 附二 · 被否分支（≥2 条，或写「已逐簇检查，无可否项」）",
        "",
        "1. **分支一**（依 F__、F__）",
        "   - 采用后会怎样：待填（结论变成什么、建议怎么改）",
        "   - 否掉理由：待填（盘面条件或原文，须标编号；不许「感觉不对」）",
        "   - 保留价值：待填（它最终起了什么作用 + 何时应升级为主判）",
        "2. **分支二**（依 F__）",
        "   - 采用后会怎样：待填",
        "   - 否掉理由：待填",
        "   - 保留价值：待填",
        "",
        "### 附三 · 复核三问（逐个决定级字段）",
        "",
        _review_table(rows),
        "",
        "### 附四 · 检索留痕（≥3 条，至少 1 条未检得）",
        "",
        _search_table(shufa, rows),
        "",
        "### 附五 · 五率自评",
        "",
        "| 指标 | 值 | 说明 |",
        "|---|---|---|",
        "| 覆盖率 | 待测 | 总表字段 ÷ 盘面清单字段，须 100% |",
        "| 影响评估率 | 待测 | 每行有通道 + 六档程度，无禁止写法 |",
        "| 引用率 | 待测 | 决定+修正级被正文引用 ≥80% |",
        "| 检索留痕 | 待测 | 每条有记录，含 ≥1 条未检得 |",
        "| 链路完整率 | 待测 | 每条结论 `依 F##` 全部回指总表编号 |",
        "| 盘图 / 分支 / 可证伪 | 待填 | 三者缺一即不合格 |",
        "",
        "> 跑 `tests/fcfv_test.py` 拿实测值，别手填。",
        "",
        "### 附六 · 结论×字段矩阵（每条结论读过哪些字段）",
        "",
        "| 结论 | 采信（依 F##） | 读过未采信（另写 F##） | 字段数 |",
        "|---|---|---|---|",
        "| 结论1（一句话） | 待填 F__、F__ | 待填 F__（读了为何不采） | 待填 |",
        "| 结论2（一句话） | 待填 F__ | 待填 | 待填 |",
        "| 结论3（一句话） | 待填 F__ | 待填 | 待填 |",
        "| 结论4（一句话） | 待填 F__ | 待填 | 待填 |",
        "| 结论5（一句话） | 待填 F__ | 待填 | 待填 |",
        "",
        "> 这张表是「有没有真读盘」的对账口：决定级字段必须至少被一条结论读过（采信或明写未采信）；"
        "**只用一个字段就下判断 → 不合格**；至少要有 1 条「读过但没采信」的记录。",
    ])


# ---------------------------------------------------------------- 装配

def build(shufa, pan, question="", moment="", title=None, rows=None, prose=False):
    """pan → 底账骨架文档（盘图 + 八列总表 + 附录五件）。

    `rows`/`prose`：本术没有盘面 JSON 时，用散文层抽出的字段行顶替，并在文首标明来源。
    """
    if rows is None:
        rows = manifest(shufa, pan, question=question)
    for i, r in enumerate(rows, start=1):
        r.setdefault("id", "F%02d" % i)
    idmap = {r["f"]: r["id"] for r in rows}
    if pan:
        tops = {}
        for r in rows:
            top = r["f"].split("·")[0].split("#")[0]
            tops.setdefault(top, r["id"])
        art = render_art(shufa, pan, tops)
    else:
        art = "本术无盘图：尚未产出盘面 JSON，盘面即下方「散文层字段表」。"
    ref = _art_ref(shufa, idmap)
    schema = _s(pan.get("schema", "")) if pan else ""
    head = [
        "# %s · 盘面骨架（产线自动生成）" % (title or shufa),
        "",
        "> 盘面来源：%s｜问事：%s｜占时：%s" % (
            schema or ("散文层（本术未产盘面 JSON）" if prose else "—"),
            question or (pan or {}).get("问事") or "未填",
            moment or (pan or {}).get("占时") or "见盘面"),
        "> 口径：`RULE_SPEC_盘面覆盖 v4`——一张总表八列、六档程度、六条通道、字数不设限。",
        "> 本文件的边界：**字段、盘面值、编号、盘图已经全给**；"
        "通道／程度／落段／说明须逐行判——写「待判」交不了差。",
    ]
    if prose:
        head.append("> ⚠ 本术尚无盘面 JSON，下表按散文「键：值」抽字段：**可能不全**，"
                    "须对照 `docs/%s.md` 第①段补字段后再写。" % shufa)
    head += [
        "",
        "---",
        "",
        "## ① 排盘",
        "",
        "### 1.1 盘图（字符画）",
        "",
        "```text",
        art,
        "```",
        "",
    ]
    if ref:
        head += [ref, ""]
    head += [
        "### 1.2 盘面全量表（值全给，不截断）",
        "",
        "> 本表是**盘的原貌**：按本术形制组织（行＝对象／列＝属性），列出盘面每一个值。",
        "> 下节 1.3 是**影响评估**（F 编号八列）——同一批字段，一张用来读盘，一张用来逐行判。",
        "",
        pan_tables(shufa, pan, rows) if pan else "（本术无盘面 JSON，略）",
        "",
        "### 1.3 盘面影响总表（%s–%s，共 %d 项，v4 八列）" % (
            rows[0]["id"] if rows else "F01",
            rows[-1]["id"] if rows else "F01", len(rows)),
        "",
        render_table(rows),
        "",
        _stat(rows),
        "",
        "---",
        "",
        "## 正文（②–⑩ 按 docs 段骨架写，每条结论标 `依 F##`）",
        "",
        "> 占位：盘面解读／原文与译文／结论摘要（含分歧并列与可证伪）／分步解读（按簇）／"
        "确定性标注／时间节奏／行动建议／风险边界。",
        "> 硬约束：每条结论 = 盘面事实（依 F##）→ 用了哪条规则或原文 → 取什么象 → 得什么结论；"
        "决定级结论须写「什么情况下算我错」。",
        "> 另附两行：`依 F03、F05`（采信）＋`另读未采信 F07、F12`（读过但没进这条判断）——"
        "只写一个字段就下判断，验收直接不合格。",
        "",
        "---",
        "",
        render_appendix(shufa, rows),
        "",
    ]
    return "\n".join(head)


def write(shufa, text, out_path, question="", moment="", title=None):
    """术法终端输出 → 骨架 md 落盘；返回文件路径。

    首选盘面 JSON；没有 JSON 的术退用散文层「键：值」抽字段（文首标明来源与风险）。
    """
    pan = extract_pan(text)
    if pan:
        doc = build(shufa, pan, question=question, moment=moment, title=title)
    else:
        rows = _prose_rows(text)
        if not rows:
            raise ValueError("输出里既没有盘面 JSON，也没有可抽的「键：值」盘面行")
        doc = build(shufa, None, question=question, moment=moment, title=title,
                    rows=rows, prose=True)
    folder = os.path.dirname(os.path.abspath(out_path))
    if folder and not os.path.isdir(folder):
        os.makedirs(folder, exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(doc)
    return out_path
