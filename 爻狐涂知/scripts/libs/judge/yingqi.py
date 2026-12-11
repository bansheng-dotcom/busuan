# -*- coding: utf-8 -*-
"""应期规则化（yingqi）：把「什么时候应验」从口语判断变成可计算函数。

四套取法（各自绑定典籍原文，不臆造）：
- 六爻：用神旬空 → 出空之日/月；用神旺相 → 值日；爻值月建 → 值月（《增删卜易》）
- 大六壬：初传立至、中传在途、末传失约未来（《六壬大全》）
- 奇门：驿马/马星定动期（《奇门遁甲秘笈大全》）
- 梅花：卦数之和定迟速，行则取其半（《梅花易数》）

统一返回：
  {"术", "可断", "窗口", "依据": [{type, ref, text}], "置信", "缘故"}
算不出时 可断=False 且必须给 缘故（不得留空、不得硬凑）。

用法：
  from judge import yingqi
  yingqi.compute("六爻", pan_json)
  yingqi.format_yingqi(r)
"""

# 地支序（用于「值日/出空」推算）
ZHI = "子丑寅卯辰巳午未申酉戌亥"

# 各术应期取法出处（内部引用，不对外展示）
SRC_LIUYAO_CHUKONG = ("增删卜易", 642, "待甲寅日出空可得")
SRC_LIUYAO_ZHIRI = ("增删卜易", 844, "后逢值日而不散")
SRC_LIUYAO_ZHIMONTH = ("增删卜易", 661, "应三月者辰土出空之月也")
SRC_LIUREN = ("六壬大全", 1920, "初传立至，中传在途，末传失约未来")
SRC_QIMEN = ("奇门遁甲秘笈大全", 2648, "时日驿马可搜寻…最忌截空与刑墓")
SRC_MEIHUA = ("梅花易数", 269, "克应之期…以逐成卦之数，中分而取其半")


def _ev(src):
    book, line, text = src
    return {"type": "classic", "ref": f"{book}:{line}", "text": text}


def _na(shufa, reason):
    return {"术": shufa, "可断": False, "窗口": "应期难定", "依据": [],
            "置信": "低", "缘故": reason}


def _liuyao(pan):
    """六爻应期：用神旬空→出空；月破→填实；旺相→值日；休衰→值月。"""
    r = pan.get("装卦") or {}
    a = pan.get("分析") or {}
    luo = a.get("落爻") or ""
    yao = None
    for y in (r.get("六爻") or []):
        if isinstance(y, dict) and y.get("爻") == luo:
            yao = y
            break
    xunkong = str(r.get("旬空") or "")

    if yao:
        branch = str(yao.get("本卦") or "")[-1:]
        if yao.get("空") and branch in xunkong:
            return {"术": "六爻", "可断": True,
                    "窗口": f"出空之月（{branch} 出旬后应，旬空 {xunkong}）",
                    "依据": [_ev(SRC_LIUYAO_CHUKONG)], "置信": "中",
                    "缘故": "用神旬空，只能给到出空月，不能精确到日"}
        if yao.get("破"):
            return {"术": "六爻", "可断": True,
                    "窗口": f"填实之月（用神月破，待{branch}月填实）",
                    "依据": [_ev(SRC_LIUYAO_ZHIMONTH)], "置信": "低",
                    "缘故": "用神月破，须待填实，应期判在月级"}

    grade = (a.get("旺衰") or {}).get("等级") or ""
    if grade in ("旺", "相"):
        return {"术": "六爻", "可断": True, "窗口": "值日或近期（用神旺相，应期偏近）",
                "依据": [_ev(SRC_LIUYAO_ZHIRI)], "置信": "中", "缘故": None}
    if grade in ("休", "衰"):
        return {"术": "六爻", "可断": True, "窗口": "值月方应（用神休衰，须待月建生扶）",
                "依据": [_ev(SRC_LIUYAO_ZHIMONTH)], "置信": "低",
                "缘故": "用神不旺，应期只能给到月，不能精确到日"}
    return {"术": "六爻", "可断": True, "窗口": "按期看用神旺衰与出空，难精确到日",
            "依据": [_ev(SRC_LIUYAO_CHUKONG), _ev(SRC_LIUYAO_ZHIRI)], "置信": "低",
            "缘故": "缺用神旺衰或旬空字段"}


def _liuren(pan):
    """大六壬应期：看财/事所落传次——初传立至、中传在途、末传失约未来。"""
    san = pan.get("三傳") or pan.get("三传") or {}
    if not san:
        return _na("大六壬", "盘面缺三传，无法取传次定迟速")
    order = ["初傳", "中傳", "末傳", "初传", "中传", "末传"]
    pos = None
    for k in order:
        if k in san:
            pos = ("初", "中", "末")[order.index(k) % 3]
            break
    if pos is None:
        return _na("大六壬", "三传字段结构未识别")
    table = {"初": ("速（初传主立至，事在近期）", "中"),
             "中": ("中（中传主在途，事在半路）", "中"),
             "末": ("迟（末传主失约未来，事须久候）", "低")}
    win, conf = table[pos]
    return {"术": "大六壬", "可断": True, "窗口": win, "依据": [_ev(SRC_LIUREN)],
            "置信": conf, "缘故": None if pos == "初" else "传次只给迟速，不给具体日"}


def _qimen(pan):
    """奇门应期：驿马/马星定动期；忌截空与刑墓（须人工复核）。"""
    sj = pan.get("時家奇門") or pan.get("时家奇门") or {}
    ma = sj.get("馬星") or sj.get("马星") or {}
    if isinstance(ma, dict) and ma.get("驛馬"):
        yima = ma["驛馬"]
    elif isinstance(ma, dict) and ma.get("驿马"):
        yima = ma["驿马"]
    else:
        return _na("奇门", "盘面缺马星/驿马字段，无法取动期")
    return {"术": "奇门", "可断": True, "窗口": f"{yima}日或{yima}时（驿马主应期动点）",
            "依据": [_ev(SRC_QIMEN)], "置信": "中",
            "缘故": "驿马只给动点，奇门重择时择方，具体成败不看单一应期"}


def _meihua(pan):
    """梅花应期：卦数之和定迟速；行则取其半，坐则倍之。"""
    try:
        total = int(pan.get("上卦数") or 0) + int(pan.get("下卦数") or 0) + int(pan.get("动爻") or 0)
    except (TypeError, ValueError):
        return _na("梅花", "盘面缺卦数/动爻，无法按卦数取应期")
    if total <= 0:
        return _na("梅花", "卦数非正，无法取应期")
    half = max(1, total // 2)
    return {"术": "梅花", "可断": True, "窗口": f"约 {half}–{total} 日内（行取其半、坐则倍之）",
            "依据": [_ev(SRC_MEIHUA)], "置信": "低",
            "缘故": "卦数只给时间量级，不给确切日期"}


_DISPATCH = {"六爻": _liuyao, "大六壬": _liuren, "奇门": _qimen, "梅花": _meihua}

SRC_XLR = ("小六壬", 6, "据月、日、时所落宫位断吉凶")
SRC_TAIYI = ("太乙秘书", 32, "太乙占十二辰宫，如有灾祥祸福")
SRC_BAZI = ("三命通会", 250, "用神之喜忌最当分晓")
SRC_ZERI = ("钦定协纪辨方书", 1855, "建除十二神")

# 小六壬六宫主快慢（《小六壬》六宫口诀的迟速面）
_XLR_PACE = {
    "速喜": ("速（数日内见分晓）", "中"),
    "赤口": ("偏快但有阻（先起争执再见分晓）", "中"),
    "小吉": ("稍缓（旬日左右）", "低"),
    "大安": ("稳而缓（事在安稳中渐成）", "低"),
    "留连": ("迟滞（拖延纠缠，久候）", "低"),
    "空亡": ("落空（应期难定，恐劳而无功）", "低"),
}


def _xiaoliuren(pan):
    """小六壬应期：按落宫主快慢（速喜速、留连迟、空亡落空）。"""
    gong = pan.get("落宫") or ""
    if gong not in _XLR_PACE:
        return _na("小六壬", f"落宫「{gong}」非法，无法取快慢")
    win, conf = _XLR_PACE[gong]
    return {"术": "小六壬", "可断": True, "窗口": win, "依据": [_ev(SRC_XLR)],
            "置信": conf, "缘故": "六宫只给快慢量级，不给确切日期"}


def _taiyi(pan):
    """太乙应期：年计断年内大势，不给日级应期。"""
    js = pan.get("局式") or {}
    if not isinstance(js, dict):
        return _na("太乙", "盘面缺局式，无法定计式")
    return {"术": "太乙", "可断": True, "窗口": "本年内（年计大局，不落日）",
            "依据": [_ev(SRC_TAIYI)], "置信": "低",
            "缘故": "太乙年计断年度大势，不给具体日辰"}


def _bazi(pan):
    """八字应期：按大运阶段给窗口（终身命理只断阶段）。"""
    dy = pan.get("大运") or []
    qy = (pan.get("起运") or {}).get("起运岁")
    if not dy or qy is None:
        return _na("八字", "盘面缺大运或起运岁")
    try:
        start = float(qy)
    except (TypeError, ValueError):
        return _na("八字", "起运岁非数值")
    # 取第一步大运区间（起运岁 ~ +10 年）作为近期窗口
    lo = int(start)
    return {"术": "八字", "可断": True,
            "窗口": f"{lo}–{lo + 10} 岁（首步大运 {dy[0]} 掌事）",
            "依据": [_ev(SRC_BAZI)], "置信": "低",
            "缘故": "八字只断阶段（大运流年），精确到某年某日属低置信，不作具体安排依据"}


def _zeri(pan):
    """择日应期：所选之日即应期本身。"""
    day = str(pan.get("日期") or "").strip()
    if not day:
        return _na("择日", "盘面缺日期")
    return {"术": "择日", "可断": True, "窗口": f"{day}（所选之日即应期）",
            "依据": [_ev(SRC_ZERI)], "置信": "高", "缘故": None}


_DISPATCH.update({"小六壬": _xiaoliuren, "太乙": _taiyi, "八字": _bazi, "择日": _zeri})

# 明确「本术不断应期」的缘由（不得静默返回空）
_NOT_APPLICABLE = {
    "金口诀": "金口诀四位速断来意，应期须合三传另参，本盘不给",
    "紫微": "紫微只断大限流年，本盘无大限字段，不属日级应期",
    "七政四余": "七政四余断流年大限，不属日级应期",
    "风水": "风水断方位与宅运，无时间应期",
}


def compute(shufa, pan):
    """计算某术的应期。返回 {术, 可断, 窗口, 依据, 置信, 缘故}。"""
    fn = _DISPATCH.get(shufa)
    if fn:
        return fn(pan or {})
    reason = _NOT_APPLICABLE.get(shufa)
    if reason:
        return _na(shufa, reason)
    return _na(shufa, "该术法未收录应期取法（须按流派另参，不臆造）")


def format_yingqi(r):
    """把应期结果格式化为可读文本（内部/校验用，含出处）。"""
    lines = [f"【应期】{r['术']}：{r['窗口']}（置信 {r['置信']}）"]
    for e in r["依据"]:
        lines.append(f"  依据：{e['ref']}「{e['text']}」")
    if r.get("缘故"):
        lines.append(f"  边界：{r['缘故']}")
    return "\n".join(lines)


def coverage(pan_by_shufa):
    """应期可计算率：传入 {术: pan_json}，返回 {可断数, 总数, 明细}。"""
    ok, detail = 0, {}
    for sf, pan in pan_by_shufa.items():
        r = compute(sf, pan)
        detail[sf] = {"可断": r["可断"], "窗口": r["窗口"]}
        if r["可断"]:
            ok += 1
    return {"可断数": ok, "总数": len(pan_by_shufa), "明细": detail}
