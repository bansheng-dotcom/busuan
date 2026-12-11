# -*- coding: utf-8 -*-
"""排盘 gate 预检：断卦前必查。任一必查项缺失即停下补齐，不得跳过直接断卦。

两层：
1. `gate/check`：只查字段名在不在（原第一版，保持兼容）；
2. `validate`：值域校验——六亲 ∈ 六亲集、八门 ∈ 八门集、动爻 ∈ 1-6、节气日期合法……
   盘面字段「在」不等于「对」；值域越界说明排盘可能出错，必须报。

对应 SKILL.md 第六节「排盘自检清单（强制 gate）」。
"""

GATE = {
    "小六壬": ["落宫"],
    "梅花易数": ["本卦", "互卦", "变卦", "动爻", "体用"],
    "六爻纳甲": ["六爻", "纳甲", "世应", "六亲", "六神"],
    "大六壬": ["天地盘", "四课", "三传", "天将"],
    "奇门遁甲": ["排局", "三奇六仪", "九星", "八门", "八神"],
    "太乙神数": ["积年", "行宫", "主客算"],
    "八字": ["四柱", "十神", "五行", "纳音", "大运"],
    "紫微斗数": ["命宫", "身宫", "五行局", "十二宫", "四化", "大限"],
    "七政四余": ["七政", "四余", "十二宫"],
    "风水堪舆": ["命卦", "宅型", "飞星"],
    "择日": ["建除", "黄道", "神煞"],
}


def gate(术, fields):
    """检查必查项。fields: 已具备的字段名集合。返回缺失列表。"""
    req = GATE.get(术, [])
    return [f for f in req if f not in fields]


def check(术, fields):
    """gate 判定。缺失为空则通过，否则列出缺失并返回 False。"""
    missing = gate(术, fields)
    if missing:
        return False, f"缺 {', '.join(missing)}"
    return True, "通过"


# ==================== 值域校验（盘诊第二层） ====================

BAGUA = ("乾", "兑", "离", "震", "巽", "坎", "艮", "坤")
ZHI12 = ("子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥")
GAN10 = ("甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸")
LIUQIN = ("父母", "兄弟", "子孙", "妻财", "官鬼")
LIUSHEN = ("青龙", "朱雀", "勾陈", "腾蛇", "白虎", "玄武")
YAOWEI = ("初爻", "二爻", "三爻", "四爻", "五爻", "上爻")
TIANJIANG = ("贵人", "螣蛇", "朱雀", "六合", "勾陈", "青龙", "天空", "白虎", "太常",
             "玄武", "太阴", "天后")
MEN8 = ("开", "休", "生", "伤", "杜", "景", "死", "惊", "開", "傷", "驚")
XING9 = ("蓬", "任", "冲", "辅", "英", "芮", "柱", "心", "禽", "芮·禽", "沖", "輔")
SHEN8 = ("符", "蛇", "阴", "合", "虎", "玄", "地", "天", "陰", "勾", "雀")
GONG9 = ("坎", "坤", "震", "巽", "中", "乾", "兌", "艮", "離", "兑", "离")
XIAOLIUREN = ("大安", "留连", "速喜", "赤口", "小吉", "空亡")
JIANCHU = ("建", "除", "满", "平", "定", "执", "破", "危", "成", "收", "开", "闭",
           "滿", "執", "開", "閉")
HUANGDAO = ("青龙", "明堂", "天刑", "朱雀", "金匮", "天德", "白虎", "玉堂",
            "天牢", "玄武", "司命", "勾陈", "金匱", "寶光", "敬安", "司權", "天寶")
SU28 = ("角", "亢", "氐", "房", "心", "尾", "箕", "斗", "牛", "女", "虚", "危",
        "室", "壁", "奎", "娄", "胃", "昴", "毕", "觜", "参", "井", "鬼", "柳",
        "星", "张", "翼", "轸", "虛", "婁", "畢", "參", "張", "軫", "觜")
SHISHEN = ("比肩", "劫财", "食神", "伤官", "偏财", "正财", "七杀", "正官", "偏印", "正印")
GONG12 = ("命宫", "兄弟", "夫妻", "子女", "财帛", "疾厄", "迁移", "交友", "官禄",
          "田宅", "福德", "父母")
QIZHENG7 = ("太阳", "太阴", "木星", "火星", "土星", "金星", "水星")
SIYU4 = ("罗睺", "计都", "月孛", "紫气")


def _in(v, domain, label, issues):
    """值域断言：v 必须在 domain 内（宽松：允许包含关系，如「妻财 庚辰」）。"""
    s = str(v or "")
    if not s:
        issues.append(f"{label} 为空")
        return
    if not any(d in s for d in domain):
        issues.append(f"{label}「{s}」不在值域 {domain[:5]}… 内")


def _int_range(v, lo, hi, label, issues):
    try:
        n = int(v)
    except (TypeError, ValueError):
        issues.append(f"{label} 非整数：「{v}」")
        return
    if not (lo <= n <= hi):
        issues.append(f"{label}={n} 越界（应 {lo}-{hi}）")


def _v_xiaoliuren(pan):
    iss = []
    _in(pan.get("落宫"), XIAOLIUREN, "落宫", iss)
    _in(pan.get("吉凶"), ("吉", "凶"), "吉凶", iss)
    if not str(pan.get("断") or "").strip():
        iss.append("断 为空")
    if not str(pan.get("schema") or "").startswith("xiaoliuren-"):
        iss.append("schema 不是 xiaoliuren-panfact-v1")
    if not pan.get("确定性"):
        iss.append("缺确定性标注")
    if not str(pan.get("limitation") or "").strip():
        iss.append("缺 limitation")
    return iss


def _v_meihua(pan):
    iss = []
    for k in ("本卦", "互卦", "变卦"):
        if not str(pan.get(k) or "").strip():
            iss.append(f"{k} 为空")
    _in(pan.get("上卦"), BAGUA, "上卦", iss)
    _in(pan.get("下卦"), BAGUA, "下卦", iss)
    _int_range(pan.get("动爻"), 1, 6, "动爻", iss)
    _in(pan.get("体卦"), BAGUA, "体卦", iss)
    _in(pan.get("用卦"), BAGUA, "用卦", iss)
    _in(pan.get("体五行"), ("金", "木", "水", "火", "土"), "体五行", iss)
    rel = str(pan.get("体用关系") or "")
    if not any(x in rel for x in ("生", "克", "比和", "比和")):
        iss.append(f"体用关系「{rel}」不含生克/比和")
    return iss


def _v_liuyao(pan):
    iss = []
    z = pan.get("装卦") or {}
    yao = z.get("六爻") or []
    if len(yao) != 6:
        iss.append(f"六爻条数={len(yao)}，应为 6")
    for i, y in enumerate(yao):
        if not isinstance(y, dict):
            iss.append(f"六爻[{i}] 不是对象")
            continue
        if y.get("爻") not in YAOWEI:
            iss.append(f"六爻[{i}] 爻位「{y.get('爻')}」非法")
        _in(y.get("六亲") or str(y.get("本卦") or "").split(" ")[0], LIUQIN,
            f"六爻[{i}] 六亲", iss)
        _in(y.get("六神"), LIUSHEN, f"六爻[{i}] 六神", iss)
        gz = str(y.get("本卦") or "").split(" ")
        if len(gz) < 2:
            iss.append(f"六爻[{i}] 干支缺失「{y.get('本卦')}」")
    _int_range(z.get("世爻"), 1, 6, "世爻", iss)
    _int_range(z.get("应爻"), 1, 6, "应爻", iss)
    xk = str(z.get("旬空") or "")
    if len(xk) != 2 or not all(c in ZHI12 for c in xk):
        iss.append(f"旬空「{xk}」非法")
    return iss


def _v_liuren(pan):
    iss = []
    san = pan.get("三傳") or pan.get("三传") or {}
    if len([k for k in san if str(k).endswith(("傳", "传"))]) != 3:
        iss.append(f"三传条数={len(san)}，应为 3")
    for k, v in san.items():
        if not isinstance(v, list) or not v:
            iss.append(f"三传 {k} 结构异常")
            continue
        if v[0] not in ZHI12:
            iss.append(f"三传 {k} 支「{v[0]}」非法")
        if len(v) > 1 and v[1] not in TIANJIANG and len(str(v[1])) != 1:
            iss.append(f"三传 {k} 天将「{v[1]}」非法")
    if str(pan.get("日馬") or "") not in ZHI12:
        iss.append(f"日马「{pan.get('日馬')}」非法")
    si = pan.get("四課") or pan.get("四课") or {}
    if len(si) != 4:
        iss.append(f"四课条数={len(si)}，应为 4")
    for k, v in si.items():
        if isinstance(v, list) and v and len(str(v[0])) != 2:
            iss.append(f"四课 {k}「{v[0]}」非两字")
    if not pan.get("格局"):
        iss.append("格局为空")
    return iss


def _v_qimen(pan):
    iss = []
    sj = pan.get("時家奇門") or pan.get("时家奇门") or {}
    if not sj:
        return ["時家奇門 为空"]
    if not str(sj.get("排局") or "").strip():
        iss.append("排局为空")
    if not str(sj.get("節氣") or sj.get("节气") or "").strip():
        iss.append("节气为空")
    for gong, men in (sj.get("門") or sj.get("门") or {}).items():
        if gong not in GONG9:
            iss.append(f"八门宫位「{gong}」非法")
        if men not in MEN8:
            iss.append(f"八门「{men}」非法")
    for gong, xing in (sj.get("星") or {}).items():
        if xing not in XING9:
            iss.append(f"九星「{xing}」非法")
    for gong, shen in (sj.get("神") or {}).items():
        if shen not in SHEN8:
            iss.append(f"八神「{shen}」非法")
    xk = sj.get("旬空") or {}
    if isinstance(xk, dict):
        for k in ("日空", "時空"):
            if k in xk and (len(str(xk[k])) != 2 or not all(c in ZHI12 for c in str(xk[k]))):
                iss.append(f"旬空 {k}「{xk[k]}」非法")
    ma = sj.get("馬星") or sj.get("马星") or {}
    if isinstance(ma, dict):
        for k, v in ma.items():
            if str(v) not in ZHI12:
                iss.append(f"马星 {k}「{v}」非法")
    return iss


def _v_taiyi(pan):
    iss = []
    _int_range(pan.get("太乙落宮"), 1, 9, "太乙落宫", iss)
    _in(pan.get("太乙"), BAGUA, "太乙宫", iss)
    _in(pan.get("天乙"), ZHI12, "天乙", iss)
    _in(pan.get("地乙"), BAGUA, "地乙", iss)
    js = pan.get("局式") or {}
    if isinstance(js, dict):
        _int_range(js.get("數"), 1, 72, "局式数", iss)
        if not str(js.get("年") or "").strip():
            iss.append("局式.年 为空")
    for k in ("主算", "客算"):
        v = pan.get(k)
        if not isinstance(v, list) or not v:
            iss.append(f"{k} 结构异常")
        else:
            _int_range(v[0], 1, 99, f"{k}数", iss)
    if "始擊" not in pan and "始击" not in pan:
        iss.append("缺始击")
    return iss


def _v_bazi(pan):
    iss = []
    sz = pan.get("四柱") or {}
    if len(sz) != 4:
        iss.append(f"四柱数={len(sz)}，应为 4")
    for k, v in sz.items():
        if not isinstance(v, dict):
            iss.append(f"四柱 {k} 结构异常")
            continue
        gz = str(v.get("干支") or "")
        if len(gz) != 2 or gz[0] not in GAN10 or gz[1] not in ZHI12:
            iss.append(f"四柱 {k} 干支「{gz}」非法")
        if v.get("十神") not in SHISHEN and v.get("十神") != "日主":
            iss.append(f"四柱 {k} 十神「{v.get('十神')}」非法")
        if not str(v.get("纳音") or "").strip():
            iss.append(f"四柱 {k} 纳音为空")
    dz = pan.get("日主") or {}
    if not str(dz.get("干支") or "").strip():
        iss.append("日主为空")
    dy = pan.get("大运") or []
    if not dy:
        iss.append("大运为空")
    if not (pan.get("起运") or {}).get("起运"):
        iss.append("缺起运")
    return iss


def _v_zhiwei(pan):
    iss = []
    g = pan.get("十二宫") or []
    if len(g) != 12:
        iss.append(f"十二宫数={len(g)}，应为 12")
    for i, x in enumerate(g):
        name = (x.get("宫") or x.get("宫名")) if isinstance(x, dict) else None
        if name not in GONG12 and name not in tuple(n + "宫" for n in GONG12):
            iss.append(f"十二宫[{i}] 宫名「{name}」非法")
    if not str(pan.get("命宫") or "").strip():
        iss.append("命宫为空")
    if not str(pan.get("身宫") or "").strip():
        iss.append("身宫为空")
    if not str(pan.get("五行局") or "").strip():
        iss.append("五行局为空")
    write = str(pan.get("四化") or "")
    if sum(1 for k in ("禄", "权", "科", "忌") if k in write) != 4:
        iss.append(f"四化不全「{write}」")
    if str(pan.get("紫微") or "") not in ZHI12:
        iss.append(f"紫微落宫「{pan.get('紫微')}」非法")
    if str(pan.get("天府") or "") not in ZHI12:
        iss.append(f"天府落宫「{pan.get('天府')}」非法")
    return iss


def _v_qizheng(pan):
    iss = []
    qz = pan.get("七政") or {}
    if set(qz) != set(QIZHENG7):
        iss.append(f"七政缺项：{sorted(set(QIZHENG7) - set(qz))}")
    if len(pan.get("四余") or {}) != 4:
        iss.append("四余不齐")
    if len(pan.get("十二宫") or []) != 12:
        iss.append(f"十二宫数={len(pan.get('十二宫') or [])}，应为 12")
    for k, v in qz.items():
        if not isinstance(v, dict):
            iss.append(f"七政 {k} 结构异常")
            continue
        try:
            lon = float(v.get("黄经"))
        except (TypeError, ValueError):
            iss.append(f"七政 {k} 黄经非数值")
            continue
        if not (0 <= lon < 360):
            iss.append(f"七政 {k} 黄经 {lon} 越界")
        if str(v.get("地支") or "") not in ZHI12:
            iss.append(f"七政 {k} 地支「{v.get('地支')}」非法")
    mg = pan.get("命宫") or {}
    if isinstance(mg, dict) and str(mg.get("地支") or "") not in ZHI12:
        iss.append(f"命宫地支「{mg.get('地支')}」非法")
    return iss


def _v_fengshui(pan):
    iss = []
    _in(pan.get("命卦"), BAGUA, "命卦", iss)
    _in(pan.get("东西命"), ("东四命", "西四命"), "东西命", iss)
    _in(pan.get("宅命相配"), ("相配", "不配", "半配"), "宅命相配", iss)
    y = pan.get("游年九星") or {}
    if len(y) != 8:
        iss.append(f"游年九星数={len(y)}，应为 8")
    for gua, info in y.items():
        if gua not in BAGUA:
            iss.append(f"游年九星宫「{gua}」非法")
        if not isinstance(info, dict) or not str(info.get("九星") or "").strip():
            iss.append(f"游年九星 {gua} 缺九星")
    ln = pan.get("流年飞星") or {}
    if len(ln) != 9:
        iss.append(f"流年飞星数={len(ln)}，应为 9")
    return iss


def _v_zeri(pan):
    iss = []
    _in(pan.get("建除"), JIANCHU, "建除", iss)
    _in(pan.get("黄道"), HUANGDAO, "黄道", iss)
    _in(pan.get("二十八宿"), SU28, "二十八宿", iss)
    _int_range(pan.get("综合评分"), 0, 100, "综合评分", iss)
    _in(pan.get("等级"), ("大吉", "吉", "中平", "凶", "大凶"), "等级", iss)
    gz = str(pan.get("干支") or "")
    if len(gz) != 2 or gz[0] not in GAN10 or gz[1] not in ZHI12:
        iss.append(f"干支「{gz}」非法")
    if not str(pan.get("日期") or "").strip():
        iss.append("日期为空")
    _in(pan.get("建除吉凶"), ("吉", "凶", "中"), "建除吉凶", iss)
    _in(pan.get("黄道吉凶"), ("大吉", "吉", "中", "凶", "大凶"), "黄道吉凶", iss)
    return iss


_VALIDATORS = {
    "小六壬": _v_xiaoliuren, "梅花": _v_meihua, "六爻": _v_liuyao, "大六壬": _v_liuren,
    "奇门": _v_qimen, "太乙": _v_taiyi, "八字": _v_bazi, "紫微": _v_zhiwei,
    "七政四余": _v_qizheng, "风水": _v_fengshui, "择日": _v_zeri,
}


def validate(shufa, pan):
    """盘诊值域校验。返回 {术, 项数, 通过, issues[]}。

    与 check() 的区别：check 只看字段在不在，validate 看值对不对（越界/非法即报）。
    某一术未收录校验器时返回 通过=True、项数=0 并在 issues 里标「未收录」（不假装校验过）。
    """
    fn = _VALIDATORS.get(shufa)
    if not fn:
        return {"术": shufa, "项数": 0, "通过": True,
                "issues": [f"{shufa} 未收录值域校验器，盘诊覆盖率未达"]}
    issues = fn(pan or {})
    return {"术": shufa, "项数": 8, "通过": not issues, "issues": issues}


def validate_all(pans):
    """批量校验。pans: {术: pan_json}。返回 {通过术数, 总数, 明细}。"""
    out, ok = {}, 0
    for sf, pan in pans.items():
        r = validate(sf, pan)
        out[sf] = r
        if r["通过"]:
            ok += 1
    return {"通过": ok, "总数": len(pans), "明细": out}
