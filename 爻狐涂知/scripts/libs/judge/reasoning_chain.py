# -*- coding: utf-8 -*-
"""分段推理链（reasoning chain）：把「单条规则命中」升级为「课体→三传→类神」式多段推演。

与 `duanyu_extra.py` 的区别：
- 单条规则答「这一条成立吗」；
- 本模块答「整件事怎么走」——按术法定分段，每段给判定，再叠**复合规则**（跨段条件同时成立）。

覆盖三术（各 4 条复合规则，均带正反例）：
  大六壬：课体 → 三传 → 类神       （R-LRC-01~C04）
  紫微  ：格局 → 宫位 → 四化       （R-ZWC-01~C04）
  梅花  ：本卦体用 → 互卦 → 变卦   （R-MHC-01~C04）

统一输出：
  {"术", "段": [{"name", "verdict", "detail"}], "结论", "命中规则":[{id,name,verdict}], "依据":[...]}

纪律：
- 每段必须有盘面字段支撑，缺段即降级并写明「缺 X 段，结论仅作参考」；
- 复合规则必须是**跨段条件同时成立**，不是单条规则的别名；
- 结论只做方向（吉/中/凶），不编具体日期与人名。
"""

ZHI = "子丑寅卯辰巳午未申酉戌亥"
# 六爻/梅花用：卦名首字 → 八卦
_GUA_BY_CHAR = {"天": "乾", "地": "坤", "雷": "震", "风": "巽",
                "水": "坎", "火": "离", "山": "艮", "泽": "兑"}
WX = {"乾": "金", "兑": "金", "离": "火", "震": "木",
      "巽": "木", "坎": "水", "艮": "土", "坤": "土"}
SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}

# 六壬十二天将吉凶（简表，用于复合规则）
JI_JIANG = ("貴", "龍", "合", "常", "后")
XIONG_JIANG = ("虎", "玄", "蛇", "勾", "空", "雀")


# ==================== 工具 ====================

def _gua_of(name, idx):
    """从卦名取第 idx 个三爻卦（0=上卦，1=下卦）。"""
    s = str(name or "")
    for ch in (s[idx:idx + 1] if len(s) > idx else ""):
        if ch in _GUA_BY_CHAR:
            return _GUA_BY_CHAR[ch]
    return None


def _wx_of_gua_name(name, idx):
    g = _gua_of(name, idx)
    return WX.get(g) if g else None


def _san(san, key):
    v = (san or {}).get(key)
    return v if isinstance(v, list) and len(v) >= 3 else None


# ==================== 大六壬：课体 → 三传 → 类神 ====================

def _liuren_segments(pan):
    keti = pan.get("格局") or []
    keti = keti if isinstance(keti, list) else [str(keti)]
    san = pan.get("三傳") or pan.get("三传") or {}
    chuan = {"初传": _san(san, "初傳"), "中传": _san(san, "中傳"), "末传": _san(san, "末傳")}

    segs = []
    # 段一：课体
    if keti:
        if any(k in "、".join(keti) for k in ("返吟", "伏吟")):
            v, d = "凶", f"课体「{'、'.join(keti)}」主反复/停滞"
        elif any(k in "、".join(keti) for k in ("元首", "重審", "重审")):
            v, d = "吉", f"课体「{'、'.join(keti)}」主事从外来、尊卑顺"
        else:
            v, d = "中", f"课体「{'、'.join(keti)}」无极端倾向"
    else:
        v, d = "中", "缺课体字段，第一段降级"
    segs.append({"name": "课体", "verdict": v, "detail": d})

    # 段二：三传
    have = [k for k, v2 in chuan.items() if v2]
    if len(have) == 3:
        ji = sum(1 for v2 in chuan.values() if v2[1] in JI_JIANG)
        xiong = sum(1 for v2 in chuan.values() if v2[1] in XIONG_JIANG)
        v = "吉" if ji > xiong else ("凶" if xiong > ji else "中")
        d = f"三传吉将 {ji} / 凶将 {xiong}"
    else:
        v, d = "中", f"三传不全（仅 {len(have)} 传），第二段降级"
    segs.append({"name": "三传", "verdict": v, "detail": d})

    # 段三：类神（末传所乘六亲）
    mo = chuan.get("末传")
    if mo:
        qin = mo[2]
        jx = {"財": "吉", "财": "吉", "官": "中", "父": "中", "子": "吉", "兄": "凶"}
        v = jx.get(qin, "中")
        d = f"末传乘「{qin}」，落 {mo[0]} 支，将 {mo[1]}"
    else:
        v, d = "中", "缺末传，类神段无法定"
    segs.append({"name": "类神", "verdict": v, "detail": d})
    return segs, chuan


def _lr_c01(pan):
    segs, c = _liuren_segments(pan)
    keti = "、".join(pan.get("格局") or [])
    mo = c.get("末传")
    return ("返吟" in keti and bool(mo) and mo[1] == "玄" and mo[2] in ("財", "财"))


def _lr_c02(pan):
    segs, c = _liuren_segments(pan)
    keti = "、".join(pan.get("格局") or [])
    ch = c.get("初传")
    return ("元首" in keti or "重審" in keti or "重审" in keti) and bool(ch) and ch[1] in JI_JIANG


def _lr_c03(pan):
    segs, c = _liuren_segments(pan)
    keti = "、".join(pan.get("格局") or [])
    vals = [v for v in c.values() if v]
    return ("伏吟" in keti and len(vals) == 3
            and all(v[1] in XIONG_JIANG for v in vals))


def _lr_c04(pan):
    segs, c = _liuren_segments(pan)
    a, b = c.get("初传"), c.get("末传")
    return bool(a) and bool(b) and a[1] in XIONG_JIANG and b[1] in JI_JIANG


# ==================== 紫微：格局 → 宫位 → 四化 ====================

def _ziwei_segments(pan):
    segs = []
    hits = pan.get("格局命中")
    if not isinstance(hits, list):
        try:
            from judge import ziwei_geju
            hits = ziwei_geju.judge_patterns(pan) or []
        except Exception:  # noqa: BLE001
            hits = []
    ji = [h["格局"] for h in hits if h.get("吉凶") == "吉"]
    xiong = [h["格局"] for h in hits if h.get("吉凶") == "凶"]
    broken = [h["格局"] for h in hits if h.get("破格")]
    if hits:
        v = "凶" if (xiong and not ji) or broken else ("吉" if ji and not xiong else "中")
        d = f"吉格 {len(ji)} / 凶格 {len(xiong)} / 破格 {len(broken)}"
    else:
        v, d = "中", "未见具名格局，第一段降级"
    segs.append({"name": "格局", "verdict": v, "detail": d})

    gongs = pan.get("十二宫") or []
    ming = pan.get("命宫") or ""
    main_count = 0
    if isinstance(gongs, list) and gongs:
        for g in gongs:
            if isinstance(g, dict) and g.get("命"):
                main_count = len(g.get("主星") or [])
                break
        v = "吉" if main_count else "中"
        d = f"命宫「{ming}」主星 {main_count} 颗"
    else:
        v, d = "中", "缺十二宫，第二段降级"
    segs.append({"name": "宫位", "verdict": v, "detail": d})

    sx = str(pan.get("四化") or "")
    fx = str(pan.get("四化飞星") or "")
    jihit = "忌" in sx
    chong = any(x in fx for x in ("命宫", "财帛", "官禄", "夫妻"))
    if sx:
        v = "凶" if (jihit and chong) else "中"
        d = f"生年四化「{sx}」" + ("，化忌冲强宫" if (jihit and chong) else "")
    else:
        v, d = "中", "缺四化，第三段降级"
    segs.append({"name": "四化", "verdict": v, "detail": d})
    return segs, {"ji": ji, "xiong": xiong, "chong": chong}


def _zw_c01(pan):
    segs, d = _ziwei_segments(pan)
    return bool(d["ji"]) and not d["chong"]


def _zw_c02(pan):
    segs, d = _ziwei_segments(pan)
    return bool(d["ji"]) and d["chong"]


def _zw_c03(pan):
    segs, d = _ziwei_segments(pan)
    return bool(d["xiong"])


def _zw_c04(pan):
    segs, d = _ziwei_segments(pan)
    return (not d["ji"]) and (not d["xiong"]) and bool(str(pan.get("四化") or ""))


# ==================== 梅花：本卦体用 → 互卦 → 变卦 ====================

def _meihua_segments(pan):
    segs = []
    rel = str(pan.get("体用关系") or "")
    ti, yong = pan.get("体五行"), pan.get("用五行")
    if rel:
        v = "吉" if ("比和" in rel or "用生体" in rel) else ("凶" if "用克体" in rel else "中")
        d = f"本卦体用：{rel}（体{ti} / 用{yong}）"
    else:
        v, d = "中", "缺体用关系，第一段降级"
    segs.append({"name": "本卦体用", "verdict": v, "detail": d})

    hu = pan.get("互卦")
    hu_low = _wx_of_gua_name(hu, 1) if hu else None
    if hu_low and ti:
        if SHENG.get(hu_low) == ti:
            v, d = "吉", f"互卦「{hu}」下卦属{hu_low}，生体{ti}"
        elif KE.get(hu_low) == ti:
            v, d = "凶", f"互卦「{hu}」下卦属{hu_low}，克体{ti}"
        else:
            v, d = "中", f"互卦「{hu}」下卦属{hu_low}，与体{ti}无生克"
    else:
        v, d = "中", "缺互卦或体五行，第二段降级"
    segs.append({"name": "互卦", "verdict": v, "detail": d})

    bian = pan.get("变卦")
    bian_low = _wx_of_gua_name(bian, 1) if bian else None
    if bian_low and ti:
        if SHENG.get(bian_low) == ti:
            v, d = "吉", f"变卦「{bian}」下卦属{bian_low}，生体{ti}"
        elif KE.get(bian_low) == ti:
            v, d = "凶", f"变卦「{bian}」下卦属{bian_low}，克体{ti}"
        else:
            v, d = "中", f"变卦「{bian}」下卦属{bian_low}，与体{ti}无生克"
    else:
        v, d = "中", "缺变卦或体五行，第三段降级"
    segs.append({"name": "变卦", "verdict": v, "detail": d})
    return segs, {"rel": rel, "hu": hu_low, "bian": bian_low, "ti": ti}


def _mh_c01(pan):
    segs, d = _meihua_segments(pan)
    return "比和" in d["rel"] and SHENG.get(d["bian"]) == d["ti"]


def _mh_c02(pan):
    segs, d = _meihua_segments(pan)
    return "体生用" in d["rel"] and KE.get(d["bian"]) == d["ti"]


def _mh_c03(pan):
    segs, d = _meihua_segments(pan)
    return SHENG.get(d["hu"]) == d["ti"] and KE.get(d["bian"]) == d["ti"]


def _mh_c04(pan):
    segs, d = _meihua_segments(pan)
    return "体克用" in d["rel"] and (d["hu"] == d["ti"])


# ==================== 规则表 ====================

RULES = []


def _add(rid, shufa, name, fn, verdict, ok, bad, src):
    RULES.append({"id": rid, "术": shufa, "name": name, "fn": fn,
                  "verdict": verdict, "ok": ok, "bad": bad, "出处": src})


_LR_SRC = "《六壬大全》:1920「初传立至，中传在途，末传失约未来」"
_add("R-LRC-01", "大六壬", "返吟课＋末传财乘玄武＝反复失财", _lr_c01, "凶",
     {"格局": ["返吟"],
      "三傳": {"初傳": ["子", "虎", "父", "空"], "中傳": ["亥", "常", "父", "癸"],
               "末傳": ["戌", "玄", "財", "壬"]}},
     {"格局": ["返吟"],
      "三傳": {"初傳": ["子", "虎", "父", "空"], "中傳": ["亥", "常", "父", "癸"],
               "末傳": ["戌", "常", "財", "壬"]}}, _LR_SRC)
_add("R-LRC-02", "大六壬", "元首课＋初传吉将＝事从外来而顺", _lr_c02, "吉",
     {"格局": ["元首"],
      "三傳": {"初傳": ["午", "龍", "財", "庚"], "中傳": ["卯", "常", "兄", "丁"],
               "末傳": ["子", "合", "父", "甲"]}},
     {"格局": ["元首"],
      "三傳": {"初傳": ["午", "虎", "財", "庚"], "中傳": ["卯", "常", "兄", "丁"],
               "末傳": ["子", "合", "父", "甲"]}}, _LR_SRC)
_add("R-LRC-03", "大六壬", "伏吟课＋三传全凶将＝停滞不宜动", _lr_c03, "凶",
     {"格局": ["伏吟"],
      "三傳": {"初傳": ["申", "虎", "兄", "空"], "中傳": ["寅", "玄", "財", "戊"],
               "末傳": ["巳", "勾", "官", "辛"]}},
     {"格局": ["伏吟"],
      "三傳": {"初傳": ["申", "虎", "兄", "空"], "中傳": ["寅", "玄", "財", "戊"],
               "末傳": ["巳", "龍", "官", "辛"]}}, _LR_SRC)
_add("R-LRC-04", "大六壬", "初传凶将＋末传吉将＝先难后易", _lr_c04, "吉",
     {"格局": ["重審"],
      "三傳": {"初傳": ["卯", "虎", "官", "辛"], "中傳": ["午", "玄", "父", "空"],
               "末傳": ["酉", "常", "子", "乙"]}},
     {"格局": ["重審"],
      "三傳": {"初傳": ["卯", "虎", "官", "辛"], "中傳": ["午", "玄", "父", "空"],
               "末傳": ["酉", "勾", "子", "乙"]}}, _LR_SRC)

_ZW_SRC = "《紫微斗数全书》:328「财帛、官禄、福德、迁移、田宅为强宫」"
_add("R-ZWC-01", "紫微", "吉格成立＋化忌不冲强宫＝吉格可用", _zw_c01, "吉",
     {"命宫": "乙未", "四化": "禄[巨门] 权[太阳] 科[文曲] 忌[文昌]", "四化飞星": {"忌": "疾厄宫"},
      "格局命中": [{"格局": "紫府同宫", "吉凶": "吉", "破格": False}],
      "十二宫": [{"宫": "命宫", "主星": [["紫微", "庙"]], "命": True}]},
     {"命宫": "乙未", "四化": "禄[巨门] 权[太阳] 科[文曲] 忌[文昌]", "四化飞星": {"忌": "命宫"},
      "格局命中": [{"格局": "紫府同宫", "吉凶": "吉", "破格": False}],
      "十二宫": [{"宫": "命宫", "主星": [["紫微", "庙"]], "命": True}]}, _ZW_SRC)
_add("R-ZWC-02", "紫微", "吉格成立但化忌冲命/财/官＝吉中带破", _zw_c02, "凶",
     {"命宫": "乙未", "四化": "禄[巨门] 权[太阳] 科[文曲] 忌[文昌]", "四化飞星": {"忌": "命宫"},
      "格局命中": [{"格局": "紫府同宫", "吉凶": "吉", "破格": False}],
      "十二宫": [{"宫": "命宫", "主星": [["紫微", "庙"]], "命": True}]},
     {"命宫": "乙未", "四化": "禄[巨门] 权[太阳] 科[文曲] 忌[文昌]", "四化飞星": {"忌": "疾厄宫"},
      "格局命中": [{"格局": "紫府同宫", "吉凶": "吉", "破格": False}],
      "十二宫": [{"宫": "命宫", "主星": [["紫微", "庙"]], "命": True}]}, _ZW_SRC)
_add("R-ZWC-03", "紫微", "见凶格＝按凶格断", _zw_c03, "凶",
     {"命宫": "乙未", "四化": "忌[文昌]", "四化飞星": {"忌": "疾厄宫"},
      "十二宫": [{"宫": "命宫", "主星": [], "命": True}],
      "格局命中": [{"格局": "刑囚夹印", "吉凶": "凶", "破格": False}]},
     {"命宫": "乙未", "四化": "忌[文昌]", "四化飞星": {"忌": "疾厄宫"},
      "十二宫": [{"宫": "命宫", "主星": [], "命": True}],
      "格局命中": [{"格局": "紫府同宫", "吉凶": "吉", "破格": False}]}, _ZW_SRC)
_add("R-ZWC-04", "紫微", "无具名格局＋四化齐全＝按三方四正中平断", _zw_c04, "中",
     {"命宫": "乙未", "四化": "禄[巨门] 权[太阳] 科[文曲] 忌[文昌]", "四化飞星": {"忌": "疾厄宫"},
      "十二宫": [{"宫": "命宫", "主星": [], "命": True}]},
     {"命宫": "乙未", "四化": "禄[巨门] 权[太阳] 科[文曲] 忌[文昌]", "四化飞星": {"忌": "疾厄宫"},
      "十二宫": [{"宫": "命宫", "主星": [["紫微", "庙"]], "命": True}],
      "格局命中": [{"格局": "紫府同宫", "吉凶": "吉", "破格": False}]}, _ZW_SRC)

_MH_SRC = "《梅花易数》:68「体用总诀」"
_add("R-MHC-01", "梅花", "体用比和＋变卦生体＝事顺而终吉", _mh_c01, "吉",
     {"体用关系": "体用比和(吉)", "体五行": "金", "用五行": "金",
      "本卦": "乾为天", "互卦": "乾为天", "变卦": "天地否"},
     {"体用关系": "体用比和(吉)", "体五行": "金", "用五行": "金",
      "本卦": "乾为天", "互卦": "乾为天", "变卦": "火天大有"}, _MH_SRC)
_add("R-MHC-02", "梅花", "体生用＋变卦克体＝泄气且后段受阻", _mh_c02, "凶",
     {"体用关系": "体生用(泄气)", "体五行": "土", "用五行": "金",
      "本卦": "泽地萃", "互卦": "风山渐", "变卦": "水风井"},
     {"体用关系": "体生用(泄气)", "体五行": "土", "用五行": "金",
      "本卦": "泽地萃", "互卦": "风山渐", "变卦": "火天大有"}, _MH_SRC)
_add("R-MHC-03", "梅花", "互卦生体＋变卦克体＝中段有助、后段受阻", _mh_c03, "中",
     {"体用关系": "体克用(费力)", "体五行": "土", "用五行": "水",
      "本卦": "水地比", "互卦": "山火贲", "变卦": "水风井"},
     {"体用关系": "体克用(费力)", "体五行": "土", "用五行": "水",
      "本卦": "水地比", "互卦": "山地剥", "变卦": "水风井"}, _MH_SRC)
_add("R-MHC-04", "梅花", "体克用＋互卦比和＝费力可成", _mh_c04, "中",
     {"体用关系": "体克用(费力)", "体五行": "木", "用五行": "土",
      "本卦": "风地观", "互卦": "雷风恒", "变卦": "风地观"},
     {"体用关系": "体克用(费力)", "体五行": "木", "用五行": "土",
      "本卦": "风地观", "互卦": "山火贲", "变卦": "风地观"}, _MH_SRC)


# ==================== 六爻：用神 → 世应 → 动变 ====================

_MEN_NORM = {"開": "开", "傷": "伤", "驚": "惊", "兌": "兑", "離": "离", "復": "复"}
_STAR_NORM = {"沖": "冲", "輔": "辅", "芮·禽": "禽", "芮": "芮", "禽": "禽"}


def _norm_men(m):
    return _MEN_NORM.get(str(m), str(m))


def _norm_gong(g):
    return _MEN_NORM.get(str(g), str(g))


def _norm_star(s):
    s = str(s)
    if s.startswith("天"):
        return s
    return "天" + _STAR_NORM.get(s, s)


def _liuyao_segments(pan):
    z = pan.get("装卦") or {}
    an = pan.get("分析") or {}
    segs = []
    grade = ((an.get("旺衰") or {}).get("等级")) or ""
    v = "吉" if grade in ("旺", "相") else ("凶" if grade in ("休", "衰") else "中")
    segs.append({"name": "用神", "verdict": v,
                 "detail": f"用神「{an.get('用神', '—')}」落{an.get('落爻', '—')}，旺衰「{grade or '缺'}」"})

    sx = an.get("世应") or []
    s0 = str(sx[0]) if sx else ""
    v = "吉" if "世克应" in s0 else ("凶" if "应克世" in s0 else "中")
    segs.append({"name": "世应", "verdict": v, "detail": f"世应关系「{s0 or '缺'}」"})

    yao = z.get("六爻") or []
    dong = [y for y in yao if isinstance(y, dict) and y.get("动")]
    jin = sum(1 for y in yao if isinstance(y, dict) and y.get("化") == "进神")
    tui = sum(1 for y in yao if isinstance(y, dict) and y.get("化") == "退神")
    if not yao:
        v, d = "中", "缺六爻装卦，第三段降级"
    elif jin > tui:
        v, d = "吉", f"动爻 {len(dong)} 个，化进 {jin} / 化退 {tui}"
    elif tui > jin:
        v, d = "凶", f"动爻 {len(dong)} 个，化退 {tui}"
    else:
        v, d = "中", f"动爻 {len(dong)} 个，无进退"
    segs.append({"name": "动变", "verdict": v, "detail": d})
    return segs, {"grade": grade, "sx": s0, "dong": len(dong), "jin": jin, "tui": tui}


def _ly_c01(pan):
    segs, c = _liuyao_segments(pan)
    return c["grade"] in ("旺", "相") and "应克世" not in c["sx"]


def _ly_c02(pan):
    segs, c = _liuyao_segments(pan)
    return c["grade"] in ("休", "衰") and "应克世" in c["sx"]


def _ly_c03(pan):
    segs, c = _liuyao_segments(pan)
    fx = (pan.get("分析") or {}).get("分项") or {}
    try:
        ji = int(fx.get("忌神动克") or 0)
    except (TypeError, ValueError):
        ji = 0
    return c["grade"] in ("旺", "相") and ji < 0


# ==================== 奇门：值符 → 值使 → 三吉门/格局 ====================

def _qimen_segments(pan):
    from judge import rules as R
    sj = pan.get("時家奇門") or pan.get("时家奇门") or {}
    zf = sj.get("值符值使") or {}
    xing, xing_gong = (zf.get("值符星宮") or ["", ""])[:2]
    men, men_gong = (zf.get("值使門宮") or ["", ""])[:2]
    segs = []

    if xing:
        j = R.qimen_star(_norm_star(xing)).get("judgment", "中")
        segs.append({"name": "值符", "verdict": j,
                     "detail": f"值符星「{xing}」落{xing_gong}宫（{j}）"})
    else:
        segs.append({"name": "值符", "verdict": "中", "detail": "缺值符星，第一段降级"})

    if men:
        j = R.qimen_men(_norm_men(men)).get("judgment", "中")
        segs.append({"name": "值使", "verdict": j,
                     "detail": f"值使门「{men}」落{men_gong}宫（{j}）"})
    else:
        segs.append({"name": "值使", "verdict": "中", "detail": "缺值使门，第二段降级"})

    mens = sj.get("門") or sj.get("门") or {}
    ji_men = [g for g, m in mens.items() if _norm_men(m) in ("开", "休", "生")]
    if mens:
        v = "吉" if len(ji_men) >= 2 else ("凶" if len(ji_men) == 0 else "中")
        segs.append({"name": "三吉门", "verdict": v,
                     "detail": f"三吉门 {len(ji_men)} 个（{('、'.join(ji_men)) or '无'}）"})
    else:
        segs.append({"name": "三吉门", "verdict": "中", "detail": "缺八门，第三段降级"})
    return segs, {"ji_men": len(ji_men), "men": _norm_men(men), "men_gong": men_gong,
                  "xing": xing, "sj": sj}


def _qm_menpo(sj):
    from judge import rules as R
    n = 0
    for g, m in (sj.get("門") or sj.get("门") or {}).items():
        try:
            if R.qimen_menpo(_norm_men(m), _norm_gong(g)).get("judgment") == "凶":
                n += 1
        except Exception:  # noqa: BLE001
            continue
    return n


def _qm_xiongge(sj):
    from judge import rules as R
    tp, dp = sj.get("天盤") or {}, sj.get("地盤") or {}
    n = 0
    for g, gan in tp.items():
        d = dp.get(g)
        if not d:
            continue
        try:
            if "凶" in str(R.qimen_geju(gan, d).get("judgment", "")):
                n += 1
        except Exception:  # noqa: BLE001
            continue
    return n


def _qm_c01(pan):
    segs, c = _qimen_segments(pan)
    return segs[0]["verdict"] == "吉" and c["ji_men"] >= 2


def _qm_c02(pan):
    segs, c = _qimen_segments(pan)
    return segs[1]["verdict"] == "凶" and _qm_menpo(c["sj"]) >= 1


def _qm_c03(pan):
    segs, c = _qimen_segments(pan)
    return c["ji_men"] >= 2 and _qm_xiongge(c["sj"]) >= 2


# ==================== 小六壬：落宫 → 快慢 → 断语 ====================

_XLR_PACE = {"速喜": "快", "赤口": "快", "小吉": "缓", "大安": "缓",
             "留连": "迟", "空亡": "迟"}


def _xiaoliuren_segments(pan):
    gong = pan.get("落宫") or ""
    jx = pan.get("吉凶") or ""
    segs = [{"name": "落宫", "verdict": "吉" if jx == "吉" else ("凶" if jx == "凶" else "中"),
             "detail": f"落宫「{gong}」判{jx or '缺'}"}]
    pace = _XLR_PACE.get(gong)
    segs.append({"name": "快慢", "verdict": "中", "detail": f"落宫「{gong}」主{pace or '未收录'}"})
    duan = str(pan.get("断") or "").strip()
    segs.append({"name": "断语", "verdict": "中" if duan else "中",
                 "detail": duan or "缺断语，第三段降级"})
    return segs, {"gong": gong, "jx": jx, "pace": pace, "duan": duan}


def _xlc_c01(pan):
    segs, c = _xiaoliuren_segments(pan)
    return c["jx"] == "吉" and c["pace"] == "快"


def _xlc_c02(pan):
    segs, c = _xiaoliuren_segments(pan)
    return c["jx"] == "凶" and c["pace"] == "迟"


def _xlc_c03(pan):
    segs, c = _xiaoliuren_segments(pan)
    return c["jx"] == "凶" and c["pace"] == "快"


# ==================== 金口诀：贵神 → 生克 → 地分 ====================

def _jinkoujue_segments(pan):
    four = pan.get("四位") or {}
    gs = four.get("贵神") or {}
    segs = []
    gjx = gs.get("吉凶")
    segs.append({"name": "贵神", "verdict": gjx if gjx in ("吉", "凶") else "中",
                 "detail": f"贵神「{gs.get('名', '—')}」（{gs.get('五行', '—')}）判{gjx or '未标'}"})
    sk = pan.get("生克断") or []
    txt = "；".join(str(x) for x in sk) if isinstance(sk, list) else str(sk)
    has_ke = "克" in txt
    segs.append({"name": "生克", "verdict": "凶" if has_ke else "吉",
                 "detail": (txt[:60] + "…") if txt else "缺生克断，第二段降级"})
    df = four.get("地分") or {}
    segs.append({"name": "地分", "verdict": "中",
                 "detail": f"地分「{df.get('符号', '—')}」（{df.get('五行', '—')}）"})
    return segs, {"g": gjx, "has_ke": has_ke, "txt": txt}


def _jkc_c01(pan):
    segs, c = _jinkoujue_segments(pan)
    return c["g"] == "吉" and not c["has_ke"]


def _jkc_c02(pan):
    segs, c = _jinkoujue_segments(pan)
    return c["g"] == "凶" and c["has_ke"]


def _jkc_c03(pan):
    segs, c = _jinkoujue_segments(pan)
    return c["g"] == "吉" and c["has_ke"] and ("克人元" in c["txt"] or "克贵神" in c["txt"])


# ==================== 太乙：主算 → 客算 → 落宫 ====================

def _taiyi_segments(pan):
    from judge import rules as R
    segs = []
    for name, key in (("主算", "主算"), ("客算", "客算")):
        v = pan.get(key)
        if isinstance(v, list) and v:
            j = R.taiyi_suan(v).get("judgment", "中")
            segs.append({"name": name, "verdict": j if j in ("吉", "凶") else "中",
                         "detail": f"{name} {v[0]}（{j}）"})
        else:
            segs.append({"name": name, "verdict": "中", "detail": f"缺{name}，该段降级"})
    ws = pan.get("八宮旺衰") or {}
    gong = pan.get("太乙落宮")
    val = None
    if isinstance(ws, dict):
        val = ws.get(gong) or ws.get(str(gong))
    if val:
        j = R.taiyi_luogong_wangshuai(val).get("judgment", "中")
        segs.append({"name": "落宫", "verdict": j, "detail": f"太乙落{gong}宫，旺衰「{val}」（{j}）"})
    else:
        segs.append({"name": "落宫", "verdict": "中", "detail": "缺落宫旺衰，第三段降级"})
    return segs, {"zhu": segs[0]["verdict"], "ke": segs[1]["verdict"],
                  "luo": segs[2]["verdict"], "ws": val,
                  "yan": "始擊掩" in str(pan.get("文昌") or "") or "始击掩" in str(pan.get("文昌") or "")}


def _tyc_c01(pan):
    segs, c = _taiyi_segments(pan)
    return c["zhu"] == "吉" and c["ke"] == "凶" and c["ws"] in ("旺", "相")


def _tyc_c02(pan):
    segs, c = _taiyi_segments(pan)
    return c["zhu"] == "凶" and c["ke"] == "吉" and c["ws"] in ("死", "沒", "没", "囚", "廢", "废")


def _tyc_c03(pan):
    segs, c = _taiyi_segments(pan)
    return c["zhu"] == "吉" and c["ke"] == "吉" and c["yan"]


# ==================== 八字：旺衰 → 格局 → 调候喜忌 ====================

def _bazi_segments(pan):
    an = pan.get("分析") or {}
    ws = ((an.get("旺衰") or {}).get("主路径") or {}).get("判定") or ""
    segs = []
    v = "吉" if ("强" in ws or "旺" in ws) else ("凶" if "弱" in ws else "中")
    segs.append({"name": "旺衰", "verdict": v, "detail": f"主路径旺衰「{ws or '缺'}」"})
    gj = str(an.get("格局") or "")
    segs.append({"name": "格局", "verdict": "吉" if gj else "中",
                 "detail": f"格局「{gj}」" if gj else "缺格局，第二段降级"})
    xi = (an.get("喜忌") or {}).get("喜") or []
    ji = (an.get("喜忌") or {}).get("忌") or []
    segs.append({"name": "调候", "verdict": "中",
                 "detail": f"喜{'、'.join(xi) or '缺'}；忌{'、'.join(ji) or '缺'}"})
    return segs, {"ws": ws, "gj": gj, "xi": xi, "ji": ji}


def _bzc_c01(pan):
    segs, c = _bazi_segments(pan)
    return ("强" in c["ws"] or "旺" in c["ws"]) and bool(c["gj"])


def _bzc_c02(pan):
    segs, c = _bazi_segments(pan)
    return "弱" in c["ws"] and len(c["ji"]) >= 3


def _bzc_c03(pan):
    segs, c = _bazi_segments(pan)
    return "弱" in c["ws"] and bool(c["xi"])


# ==================== 七政四余：命宫 → 庙旺 → 格局 ====================

def _qizheng_segments(pan):
    segs = []
    mg = pan.get("命宫") or {}
    if mg:
        d = (f"命宫 {(mg.get('宫名') if isinstance(mg, dict) else '—')}"
             f"{('／' + mg.get('地支')) if isinstance(mg, dict) and mg.get('地支') else ''}")
    else:
        d = "缺命宫，第一段降级"
    segs.append({"name": "命宫", "verdict": "中", "detail": d})
    qz = pan.get("七政") or {}
    miao = sum(1 for v in qz.values() if isinstance(v, dict) and v.get("庙旺") in ("庙", "旺", "得地"))
    xian = sum(1 for v in qz.values() if isinstance(v, dict) and v.get("庙旺") in ("陷", "落"))
    v = "吉" if miao > xian else ("凶" if xian > miao else "中")
    d = f"庙旺 {miao} / 陷落 {xian}" if qz else "缺七政，第二段降级"
    segs.append({"name": "庙旺", "verdict": v, "detail": d})
    hits = pan.get("格局") or []
    n = len(hits) if isinstance(hits, list) else 0
    segs.append({"name": "格局", "verdict": "吉" if n else "中",
                 "detail": f"命中格局 {n} 个" if n else "未见具名格局"})
    return segs, {"miao": miao, "xian": xian, "ge": n}


def _qzc_c01(pan):
    segs, c = _qizheng_segments(pan)
    return c["miao"] >= 3 and c["ge"] >= 1


def _qzc_c02(pan):
    segs, c = _qizheng_segments(pan)
    return c["xian"] >= 3


def _qzc_c03(pan):
    segs, c = _qizheng_segments(pan)
    return c["miao"] >= 2 and c["ge"] == 0


# ==================== 风水：宅命 → 游年 → 流年 ====================

def _fengshui_segments(pan):
    segs = []
    pei = str(pan.get("宅命相配") or "")
    v = "吉" if pei == "相配" else ("凶" if pei == "不配" else "中")
    segs.append({"name": "宅命", "verdict": v,
                 "detail": f"命卦「{pan.get('命卦', '—')}」×宅型「{pan.get('宅型', '—')}」→{pei or '缺'}"})
    yx = pan.get("游年九星") or {}
    ji = sum(1 for x in yx.values() if isinstance(x, dict) and "吉" in str(x.get("吉凶")))
    xiong = sum(1 for x in yx.values() if isinstance(x, dict) and "凶" in str(x.get("吉凶")))
    v = "吉" if ji > xiong else ("凶" if xiong > ji else "中")
    segs.append({"name": "游年", "verdict": v, "detail": f"游年吉方 {ji} / 凶方 {xiong}"})
    fw = pan.get("流年方位") or {}
    wh = fw.get("五黄方") if isinstance(fw, dict) else None
    segs.append({"name": "流年", "verdict": "中",
                 "detail": f"流年五黄到「{wh}」，宜避动土" if wh else "缺流年方位，第三段降级"})
    return segs, {"pei": pei, "ji": ji, "xiong": xiong, "wh": wh}


def _fsc_c01(pan):
    segs, c = _fengshui_segments(pan)
    return c["pei"] == "相配" and c["ji"] >= 4


def _fsc_c02(pan):
    segs, c = _fengshui_segments(pan)
    return c["pei"] == "不配" and c["xiong"] >= 4


def _fsc_c03(pan):
    segs, c = _fengshui_segments(pan)
    return c["pei"] == "相配" and bool(c["wh"])


# ==================== 择日：建除 → 黄道 → 评分 ====================

def _zeri_segments(pan):
    segs = []
    for name, k in (("建除", "建除吉凶"), ("黄道", "黄道吉凶")):
        v = str(pan.get(k) or "")
        j = "吉" if "吉" in v else ("凶" if "凶" in v else "中")
        d = f"{name}「{pan.get(name, '—')}」判{v or '缺'}"
        if not v:
            d += "（该段降级）"
        segs.append({"name": name, "verdict": j, "detail": d})
    raw = pan.get("综合评分")
    try:
        score = int(raw or 0)
    except (TypeError, ValueError):
        score = 0
    v = "吉" if score >= 80 else ("凶" if score < 50 else "中")
    d = f"综合评分 {score}/100"
    if raw is None:
        d += "（缺评分，该段降级）"
    segs.append({"name": "评分", "verdict": v, "detail": d})
    return segs, {"jc": segs[0]["verdict"], "hd": segs[1]["verdict"], "score": score}


def _zrc_c01(pan):
    segs, c = _zeri_segments(pan)
    return c["jc"] == "吉" and c["hd"] == "吉" and c["score"] >= 80


def _zrc_c02(pan):
    segs, c = _zeri_segments(pan)
    return c["jc"] == "凶" and c["hd"] == "凶"


def _zrc_c03(pan):
    segs, c = _zeri_segments(pan)
    return c["jc"] == "吉" and c["hd"] == "凶"


# ==================== 九术规则登记 ====================

_LY_SRC = "《火珠林》:46「占求财事皆看财爻」"
_add("R-LYC-01", "六爻", "用神旺＋世不受克＝事可成", _ly_c01, "吉",
     {"装卦": {"六爻": [{"爻": "初爻", "动": "动"}]},
      "分析": {"用神": "妻财", "落爻": "三爻", "旺衰": {"等级": "旺"},
               "世应": ["世克应", "吉", "我克对方"], "分项": {"忌神动克": 0}}},
     {"装卦": {"六爻": [{"爻": "初爻"}]},
      "分析": {"旺衰": {"等级": "旺"}, "世应": ["应克世", "凶", "对方克我"],
               "分项": {"忌神动克": 0}}}, _LY_SRC)
_add("R-LYC-02", "六爻", "用神衰＋应克世＝事难成且受制", _ly_c02, "凶",
     {"装卦": {"六爻": [{"爻": "初爻"}]},
      "分析": {"旺衰": {"等级": "衰"}, "世应": ["应克世", "凶", "对方克我"],
               "分项": {"忌神动克": 0}}},
     {"装卦": {"六爻": [{"爻": "初爻"}]},
      "分析": {"旺衰": {"等级": "旺"}, "世应": ["应克世", "凶", "对方克我"],
               "分项": {"忌神动克": 0}}}, _LY_SRC)
_add("R-LYC-03", "六爻", "用神旺但忌神动克＝吉中有阻", _ly_c03, "中",
     {"装卦": {"六爻": [{"爻": "初爻"}]},
      "分析": {"旺衰": {"等级": "旺"}, "世应": ["世应比和", "中", "势均"],
               "分项": {"忌神动克": -15}}},
     {"装卦": {"六爻": [{"爻": "初爻"}]},
      "分析": {"旺衰": {"等级": "旺"}, "世应": ["世应比和", "中", "势均"],
               "分项": {"忌神动克": 0}}}, _LY_SRC)

_QM_SRC = "《奇门遁甲秘笈大全》:1788「惊景二门主之」"
_QM_OK = {"時家奇門": {"值符值使": {"值符星宮": ["任", "艮"], "值使門宮": ["開", "乾"]},
                     "門": {"坎": "生", "乾": "開", "兌": "休", "離": "景"},
                     "星": {"艮": "任"}, "天盤": {"艮": "戊"}, "地盤": {"艮": "己"}}}
_QM_BAD = {"時家奇門": {"值符值使": {"值符星宮": ["英", "離"], "值使門宮": ["死", "坎"]},
                      "門": {"坎": "死", "離": "死", "兌": "驚"},
                      "星": {"離": "英"}, "天盤": {"離": "戊"}, "地盤": {"離": "己"}}}
_add("R-QMC-01", "奇门", "值符吉星＋三吉门≥2＝宜行事", _qm_c01, "吉", _QM_OK, _QM_BAD, _QM_SRC)
_add("R-QMC-02", "奇门", "值使凶门＋有门迫＝事阻", _qm_c02, "凶", _QM_BAD, _QM_OK, _QM_SRC)
_add("R-QMC-03", "奇门", "三吉门≥2 但凶格多＝吉中带破", _qm_c03, "中",
     {"時家奇門": {"值符值使": {"值符星宮": ["任", "艮"], "值使門宮": ["開", "乾"]},
                "門": {"坎": "生", "乾": "開", "兌": "休"},
                "天盤": {"艮": "庚", "坎": "庚", "乾": "庚"},
                "地盤": {"艮": "丙", "坎": "丙", "乾": "丙"}}},
     _QM_OK, _QM_SRC)

_XLR_SRC = "《小六壬》:6「据月、日、时所落宫位断吉凶」"
_add("R-XLC-01", "小六壬", "吉宫＋主快＝事速成", _xlc_c01, "吉",
     {"落宫": "速喜", "吉凶": "吉", "断": "快而喜，宜速行"},
     {"落宫": "留连", "吉凶": "凶", "断": "纠缠拖延"}, _XLR_SRC)
_add("R-XLC-02", "小六壬", "凶宫＋主迟＝事拖延", _xlc_c02, "凶",
     {"落宫": "留连", "吉凶": "凶", "断": "纠缠拖延"},
     {"落宫": "速喜", "吉凶": "吉", "断": "快而喜"}, _XLR_SRC)
_add("R-XLC-03", "小六壬", "凶宫但主快＝凶来得快宜速避", _xlc_c03, "中",
     {"落宫": "赤口", "吉凶": "凶", "断": "口舌破财，防争斗"},
     {"落宫": "留连", "吉凶": "凶", "断": "纠缠拖延"}, _XLR_SRC)

_JK_SRC = "《六壬神课金口诀古本》:11「十二贵神所属」"
_add("R-JKC-01", "金口诀", "贵神吉＋四位无克＝百事吉", _jkc_c01, "吉",
     {"四位": {"贵神": {"名": "青龙", "五行": "木", "吉凶": "吉"},
               "地分": {"符号": "午", "五行": "火"}},
      "生克断": ["神生方：宛转和合，得贵人之力"]},
     {"四位": {"贵神": {"名": "青龙", "五行": "木", "吉凶": "吉"},
               "地分": {"符号": "午", "五行": "火"}},
      "生克断": ["干克神：外来取索，防人谋害"]}, _JK_SRC)
_add("R-JKC-02", "金口诀", "贵神凶＋有克＝灾病缠", _jkc_c02, "凶",
     {"四位": {"贵神": {"名": "白虎", "五行": "金", "吉凶": "凶"},
               "地分": {"符号": "午", "五行": "火"}},
      "生克断": ["方克干：忧灾怪、口舌喧争"]},
     {"四位": {"贵神": {"名": "白虎", "五行": "金", "吉凶": "凶"},
               "地分": {"符号": "午", "五行": "火"}},
      "生克断": ["神生方：宛转和合"]}, _JK_SRC)
_add("R-JKC-03", "金口诀", "贵神吉但有克尊长＝吉中防损", _jkc_c03, "中",
     {"四位": {"贵神": {"名": "青龙", "五行": "木", "吉凶": "吉"},
               "地分": {"符号": "午", "五行": "火"}},
      "生克断": ["克贵神：伤尊长"]},
     {"四位": {"贵神": {"名": "青龙", "五行": "木", "吉凶": "吉"},
               "地分": {"符号": "午", "五行": "火"}},
      "生克断": ["神生方：宛转和合"]}, _JK_SRC)

_TY_SRC = "《太乙秘书》:592「主客算」"
_TY_OK = {"主算": [16, ["三才足數", "下和"]], "客算": [3, ["無天", "純陽"]],
          "太乙落宮": 7, "八宮旺衰": {7: "旺", 3: "死"}, "文昌": ["申", "始擊掩"]}
_TY_BAD = {"主算": [3, ["無天", "純陽"]], "客算": [16, ["三才足數"]],
           "太乙落宮": 3, "八宮旺衰": {7: "旺", 3: "死"}, "文昌": ["申"]}
_add("R-TYC-01", "太乙", "主吉客凶＋落宫旺相＝宜守可成", _tyc_c01, "吉", _TY_OK, _TY_BAD, _TY_SRC)
_add("R-TYC-02", "太乙", "主凶客吉＋落宫死沒＝宜退", _tyc_c02, "凶", _TY_BAD, _TY_OK, _TY_SRC)
_add("R-TYC-03", "太乙", "主客皆吉但带掩格＝吉中有阻", _tyc_c03, "中",
     {"主算": [16, ["三才足數", "下和"]], "客算": [25, ["三才足數"]],
      "太乙落宮": 7, "八宮旺衰": {7: "旺"}, "文昌": ["申", "始擊掩"]},
     {"主算": [16, ["三才足數", "下和"]], "客算": [25, ["三才足數"]],
      "太乙落宮": 7, "八宮旺衰": {7: "旺"}, "文昌": ["申"]}, _TY_SRC)

_BZ_SRC = "《三命通会》:993「用戊为正财巳偏财…财官有用」"
_add("R-BZC-01", "八字", "身强＋格局成＝可担财官", _bzc_c01, "吉",
     {"分析": {"旺衰": {"主路径": {"判定": "强"}}, "格局": "伤官格",
               "喜忌": {"喜": ["土"], "忌": ["木"]}}},
     {"分析": {"旺衰": {"主路径": {"判定": "弱"}}, "格局": "伤官格",
               "喜忌": {"喜": ["土"], "忌": ["木"]}}}, _BZ_SRC)
_add("R-BZC-02", "八字", "身弱＋忌神多＝力不从心", _bzc_c02, "凶",
     {"分析": {"旺衰": {"主路径": {"判定": "弱"}}, "格局": "",
               "喜忌": {"喜": ["火"], "忌": ["木", "水", "金"]}}},
     {"分析": {"旺衰": {"主路径": {"判定": "弱"}}, "格局": "",
               "喜忌": {"喜": ["火"], "忌": ["木"]}}}, _BZ_SRC)
_add("R-BZC-03", "八字", "身弱但有喜用＝弱而有救", _bzc_c03, "中",
     {"分析": {"旺衰": {"主路径": {"判定": "弱"}}, "格局": "正印格",
               "喜忌": {"喜": ["火", "土"], "忌": ["金"]}}},
     {"分析": {"旺衰": {"主路径": {"判定": "强"}}, "格局": "正印格",
               "喜忌": {"喜": ["火"], "忌": ["金"]}}}, _BZ_SRC)

_QZ_SRC = "《果老星宗》·星曜庙旺"
_QZ_OK = {"命宫": {"宫名": "命宫", "地支": "卯"},
          "七政": {"太阳": {"庙旺": "庙"}, "太阴": {"庙旺": "旺"}, "木星": {"庙旺": "得地"},
                   "火星": {"庙旺": "平"}, "土星": {"庙旺": "平"}, "金星": {"庙旺": "平"},
                   "水星": {"庙旺": "平"}},
          "格局": [{"名称": "金水相生", "吉凶": "吉"}]}
_QZ_BAD = {"命宫": {"宫名": "命宫", "地支": "卯"},
           "七政": {"太阳": {"庙旺": "陷"}, "太阴": {"庙旺": "陷"}, "木星": {"庙旺": "落"},
                    "火星": {"庙旺": "平"}, "土星": {"庙旺": "平"}, "金星": {"庙旺": "平"},
                    "水星": {"庙旺": "平"}},
           "格局": []}
_add("R-QZC-01", "七政四余", "庙旺星≥3＋有吉格＝根基好", _qzc_c01, "吉", _QZ_OK, _QZ_BAD, _QZ_SRC)
_add("R-QZC-02", "七政四余", "陷落星≥3＝根基弱", _qzc_c02, "凶", _QZ_BAD, _QZ_OK, _QZ_SRC)
_add("R-QZC-03", "七政四余", "庙旺≥2 但无具名格局＝中平", _qzc_c03, "中",
     {"命宫": {"地支": "卯"},
      "七政": {"太阳": {"庙旺": "庙"}, "太阴": {"庙旺": "旺"}, "木星": {"庙旺": "平"},
               "火星": {"庙旺": "平"}, "土星": {"庙旺": "平"}, "金星": {"庙旺": "平"},
               "水星": {"庙旺": "平"}}, "格局": []},
     _QZ_OK, _QZ_SRC)

_FS_SRC = "《黄帝宅经》:10「先修刑祸，后修福德，即吉」"
_FS_JI = {"巽": {"九星": "生气", "吉凶": "大吉"}, "震": {"九星": "天医", "吉凶": "吉"},
          "離": {"九星": "延年", "吉凶": "吉"}, "坎": {"九星": "伏位", "吉凶": "吉"},
          "坤": {"九星": "絕命", "吉凶": "大凶"}, "艮": {"九星": "五鬼", "吉凶": "凶"},
          "乾": {"九星": "六煞", "吉凶": "凶"}, "兌": {"九星": "禍害", "吉凶": "凶"}}
_FS_XIONG = {"巽": {"九星": "絕命", "吉凶": "大凶"}, "震": {"九星": "五鬼", "吉凶": "凶"},
             "離": {"九星": "六煞", "吉凶": "凶"}, "坎": {"九星": "禍害", "吉凶": "凶"},
             "坤": {"九星": "生氣", "吉凶": "大吉"}, "艮": {"九星": "天醫", "吉凶": "吉"},
             "乾": {"九星": "延年", "吉凶": "吉"}, "兌": {"九星": "伏位", "吉凶": "吉"}}
_add("R-FSC-01", "风水", "宅命相配＋吉方≥4＝吉宅", _fsc_c01, "吉",
     {"命卦": "坎", "宅型": "坎宅", "宅命相配": "相配", "游年九星": _FS_JI,
      "流年方位": {"五黄方": "正南"}},
     {"命卦": "坎", "宅型": "坎宅", "宅命相配": "不配", "游年九星": _FS_XIONG,
      "流年方位": {"五黄方": "正南"}}, _FS_SRC)
_add("R-FSC-02", "风水", "宅命不配＋凶方≥4＝凶宅", _fsc_c02, "凶",
     {"命卦": "坎", "宅型": "坤宅", "宅命相配": "不配", "游年九星": _FS_XIONG,
      "流年方位": {}},
     {"命卦": "坎", "宅型": "坎宅", "宅命相配": "相配", "游年九星": _FS_JI,
      "流年方位": {}}, _FS_SRC)
_add("R-FSC-03", "风水", "相配但流年五黄到方＝吉中带煞", _fsc_c03, "中",
     {"命卦": "坎", "宅型": "坎宅", "宅命相配": "相配", "游年九星": _FS_JI,
      "流年方位": {"五黄方": "正南"}},
     {"命卦": "坎", "宅型": "坎宅", "宅命相配": "相配", "游年九星": _FS_JI,
      "流年方位": {}}, _FS_SRC)

_ZR_SRC = "《钦定协纪辨方书》:1855「建除十二神」"
_add("R-ZRC-01", "择日", "建除吉＋黄道吉＋高分＝大吉可用", _zrc_c01, "吉",
     {"建除": "成", "建除吉凶": "大吉", "黄道": "明堂", "黄道吉凶": "大吉",
      "综合评分": 100, "等级": "大吉"},
     {"建除": "破", "建除吉凶": "大凶", "黄道": "天刑", "黄道吉凶": "凶",
      "综合评分": 35, "等级": "凶"}, _ZR_SRC)
_add("R-ZRC-02", "择日", "建除凶＋黄道凶＝凶日宜避", _zrc_c02, "凶",
     {"建除": "破", "建除吉凶": "大凶", "黄道": "天刑", "黄道吉凶": "凶",
      "综合评分": 35, "等级": "凶"},
     {"建除": "成", "建除吉凶": "大吉", "黄道": "明堂", "黄道吉凶": "大吉",
      "综合评分": 100, "等级": "大吉"}, _ZR_SRC)
_add("R-ZRC-03", "择日", "建除吉但黄道凶＝信号冲突降级", _zrc_c03, "中",
     {"建除": "满", "建除吉凶": "吉", "黄道": "勾陈", "黄道吉凶": "凶",
      "综合评分": 60, "等级": "中平"},
     {"建除": "成", "建除吉凶": "大吉", "黄道": "明堂", "黄道吉凶": "大吉",
      "综合评分": 100, "等级": "大吉"}, _ZR_SRC)


# ==================== 对外接口 ====================

_CHAINS = {"大六壬": _liuren_segments, "紫微": _ziwei_segments, "梅花": _meihua_segments,
           "六爻": _liuyao_segments, "奇门": _qimen_segments, "小六壬": _xiaoliuren_segments,
           "金口诀": _jinkoujue_segments, "太乙": _taiyi_segments, "八字": _bazi_segments,
           "七政四余": _qizheng_segments, "风水": _fengshui_segments, "择日": _zeri_segments}
_SEG_NAMES = {"大六壬": ("课体", "三传", "类神"), "紫微": ("格局", "宫位", "四化"),
              "梅花": ("本卦体用", "互卦", "变卦"),
              "六爻": ("用神", "世应", "动变"), "奇门": ("值符", "值使", "三吉门"),
              "小六壬": ("落宫", "快慢", "断语"), "金口诀": ("贵神", "生克", "地分"),
              "太乙": ("主算", "客算", "落宫"), "八字": ("旺衰", "格局", "调候"),
              "七政四余": ("命宫", "庙旺", "格局"), "风水": ("宅命", "游年", "流年"),
              "择日": ("建除", "黄道", "评分")}


def run(shufa, pan):
    """跑某术的分段推理链。返回 {术, 段[], 结论, 命中规则[], 依据}。"""
    fn = _CHAINS.get(shufa)
    if not fn:
        return {"术": shufa, "段": [], "结论": "中",
                "命中规则": [], "依据": [],
                "说明": f"{shufa} 未建分段推理链（不以单条规则冒充推理）"}
    segs, _ctx = fn(pan or {})
    hits = []
    for r in RULES:
        if r["术"] != shufa:
            continue
        try:
            fired = bool(r["fn"](pan or {}))
        except Exception:  # noqa: BLE001
            fired = False
        if fired:
            hits.append({"id": r["id"], "name": r["name"], "verdict": r["verdict"]})
    verdicts = [h["verdict"] for h in hits]
    if "凶" in verdicts and "吉" in verdicts:
        concl = "信号冲突"
    elif verdicts:
        concl = verdicts[0]
    else:
        vs = [s["verdict"] for s in segs]
        concl = "凶" if vs.count("凶") > vs.count("吉") else ("吉" if vs.count("吉") > vs.count("凶") else "中")
    return {"术": shufa, "段": segs, "结论": concl, "命中规则": hits,
            "依据": [{"type": "rule", "ref": h["id"]} for h in hits]}


def format_chain(r):
    lines = [f"【分段推理】{r['术']} → 结论：{r['结论']}"]
    for s in r["段"]:
        lines.append(f"  · {s['name']}：{s['verdict']}｜{s['detail']}")
    if r["命中规则"]:
        lines.append("  命中复合规则：" + "；".join(f"{h['name']}（{h['verdict']}）"
                                                for h in r["命中规则"]))
    else:
        lines.append("  命中复合规则：无（按分段多数断）")
    if r.get("说明"):
        lines.append("  ⚠ " + r["说明"])
    return "\n".join(lines)


def all_rules():
    return RULES


def by_shufa():
    out = {}
    for r in RULES:
        out.setdefault(r["术"], []).append(r)
    return out


def run_rule(r):
    """跑一条复合规则的正例与反例。"""
    ok = bool(r["fn"](r["ok"]))
    bad = bool(r["fn"](r["bad"]))
    return {"id": r["id"], "术": r["术"], "name": r["name"],
            "正例命中": ok, "反例命中": bad, "pass": ok and not bad}
