# -*- coding: utf-8 -*-
"""投资占验断法：方向分级 / 强度 / 时间窗 / 风险信号 / 多术交叉验证。

硬边界
------
只给「倾向 + 时间窗 + 风险提示」；不出买入卖出、目标价、仓位、收益金额。
术数给不出价格与幅度，任何此类输出都属越界，gate 会按 R-TZ-09 拦截。

判法来源
--------
六爻用神沿用「求财」链：妻财=标的/收益，官鬼=风险/政策压制，兄弟=抛压劫财，
子孙=行情发动之源，父母=消息与制度；世爻=自己与持仓，应爻=市场与对手盘。
梅花以体用生克定方向：用生体（资金来助）偏涨，体生用（资金外泄）偏跌。
"""
from judge.rules import pan_meta
from judge.rules import fusion_mark
from pan import najia
from pan.touzi import WINDOWS
from pan.touzi import WINDOW_SHORT

# 板块 → 五行（类象速查见 references/投资类象速查.md）
SECTOR_WX = {
    "金融": "金", "银行": "金", "券商": "金", "保险": "金", "黄金": "金", "有色": "金",
    "科技": "火", "半导体": "火", "电子": "火", "软件": "火", "传媒": "火", "电力": "火",
    "能源": "水", "煤炭": "水", "石油": "水", "化工": "水", "航运": "水", "物流": "水",
    "地产": "土", "建筑": "土", "建材": "土", "农业": "土", "食品": "土",
    "医药": "木", "环保": "木", "军工": "木", "机械": "木", "消费": "木",
}

_SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
_KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}

# 七级评级（与全技能统一的 0-100 分档）
_GRADES = ((85, "上上"), (75, "上吉"), (65, "中上"), (50, "中平"),
           (40, "中下"), (25, "下平"), (0, "下下"))

# 常见六冲卦（八纯卦 + 无妄/大壮；流派有出入，只作波动加剧提示）
_SIX_CHONG = {"乾为天", "坤为地", "震为雷", "巽为风", "坎为水", "离为火",
              "艮为山", "兑为泽", "天雷无妄", "雷天大壮"}

LIMITATION = ("投资占验只给方向倾向、时间窗与风险提示；不得由卦象推断具体价格、涨跌幅、"
              "买卖点、仓位或收益金额，也不构成任何投资建议。")


def sector_element(name, market="a"):
    """板块/市场 → 五行类象。未收录时按市场给默认值。"""
    if name and name in SECTOR_WX:
        return SECTOR_WX[name]
    return {"gold": "金", "crypto": "火", "overseas": "金"}.get(market, "土")


def yongshen_map(market="a"):
    """市场 → 六亲用神角色说明（只说明取象，不直接定吉凶）。"""
    return {
        "标的/收益": "妻财", "风险/政策压制": "官鬼", "抛压/劫财": "兄弟",
        "行情发动之源": "子孙", "消息/制度": "父母",
        "自己与持仓": "世爻", "市场与对手盘": "应爻",
        "市场": market,
    }


def grade(score):
    """0-100 → 七级评级 + 方向三分（偏涨/震荡/偏跌）。"""
    score = max(0, min(100, int(round(score))))
    name = next(n for th, n in _GRADES if score >= th)
    if score >= 65:
        direction = "偏涨"
    elif score < 45:
        direction = "偏跌"
    else:
        direction = "震荡"
    return {"score": score, "grade": name, "direction": direction}


def meihua_trend(ti_wx, yong_wx):
    """梅花体用 → 涨跌倾向。体=自己与持仓，用=标的与市场反馈。R-TZ-01/02。"""
    if _SHENG.get(yong_wx) == ti_wx:
        return {"direction": "偏涨", "strength": "强", "evidence": "R-TZ-01",
                "basis": f"用生体（{yong_wx}生{ti_wx}）：外部资金/买盘来助"}
    if yong_wx == ti_wx:
        return {"direction": "震荡偏强", "strength": "中", "evidence": "R-TZ-02",
                "basis": f"体用比和（{ti_wx}）：多空同气，方向不明但不易崩"}
    if _KE.get(ti_wx) == yong_wx:
        return {"direction": "震荡", "strength": "中", "evidence": "R-TZ-02",
                "basis": f"体克用（{ti_wx}克{yong_wx}）：可控但费力，需主动操作才成"}
    if _SHENG.get(ti_wx) == yong_wx:
        return {"direction": "偏跌", "strength": "中", "evidence": "R-TZ-02",
                "basis": f"体生用（{ti_wx}生{yong_wx}）：资金外泄，付出多回报少"}
    return {"direction": "偏跌", "strength": "强", "evidence": "R-TZ-01",
            "basis": f"用克体（{yong_wx}克{ti_wx}）：外部压制，逆势耗损"}


def liuyao_trend(analysis):
    """六爻用神分析 → 涨跌倾向（评分 + 用神旺衰）。R-TZ-03。"""
    g = grade(analysis.get("评分", 50))
    level = (analysis.get("旺衰") or {}).get("等级", "平")
    strength = "强" if level in ("旺", "相") and g["direction"] == "偏涨" else (
        "强" if level in ("衰", "死") and g["direction"] == "偏跌" else "中")
    return {"direction": g["direction"], "strength": strength,
            "score": g["score"], "grade": g["grade"], "evidence": "R-TZ-03",
            "basis": f"用神{analysis.get('用神', '妻财')}在{analysis.get('落爻', '—')}，"
                     f"旺衰「{level}」，评分 {g['score']}"}


def risk_signals(pan, analysis):
    """风险信号：只提示「该留意什么」，不给操作指令。R-TZ-04~08。"""
    out, dong_count = [], {}
    r = pan["盘"]
    for x in r.get("六爻", []):
        if not x.get("动"):
            continue
        qin = x["本卦"].split()[0]
        if qin in ("官鬼", "兄弟"):
            dong_count[qin] = dong_count.get(qin, 0) + 1
    if dong_count.get("官鬼"):
        out.append({"signal": "官鬼发动", "level": "高", "evidence": "R-TZ-04",
                    "note": f"政策/监管/利空压制，行情易被外力打断（{dong_count['官鬼']}爻动）"})
    if dong_count.get("兄弟"):
        out.append({"signal": "兄弟发动", "level": "中", "evidence": "R-TZ-05",
                    "note": f"抛压与分流，涨幅容易被劫；注意放量滞涨（{dong_count['兄弟']}爻动）"})
    dim = analysis.get("分项") or {}
    if "用神旬空" in dim:
        out.append({"signal": "用神旬空", "level": "中", "evidence": "R-TZ-06",
                    "note": "主线未实，涨跌容易虚；等「出空」再看方向确认"})
    if "用神月破" in dim:
        out.append({"signal": "用神月破", "level": "高", "evidence": "R-TZ-06",
                    "note": "趋势有破位之象，反弹先看能否修复"})
    if (analysis.get("世应") or ["", ""])[0] == "应克世":
        out.append({"signal": "应克世", "level": "中", "evidence": "R-TZ-07",
                    "note": "市场与对手盘压制自己，逆势操作代价高"})
    if pan["本卦"] in _SIX_CHONG:
        out.append({"signal": "六冲之卦", "level": "中", "evidence": "R-TZ-08",
                    "note": "波动加剧，容易冲高回落；不宜把日内波动当趋势"})
    return out


def fusion(liuyao, meihua):
    """多术交叉验证：一致 / 互补 / 冲突（冲突必须降级）。R-TZ-10。"""
    a, b = liuyao["direction"], meihua["direction"]
    b = "偏涨" if b == "震荡偏强" else b
    if a == b:
        return {"verdict": "一致", "degrade": False, "evidence": "R-TZ-10",
                "note": f"六爻与梅花同指「{a}」，信号相互印证"}
    if "震荡" in (a, b):
        return {"verdict": "互补", "degrade": False, "evidence": "R-TZ-10",
                "note": f"六爻指「{a}」、梅花指「{b}」，一方给方向一方给状态"}
    return {"verdict": "冲突", "degrade": True, "evidence": "R-TZ-10",
            "note": f"六爻指「{a}」、梅花指「{b}」方向相反，只能降级为「仅供参考」"}


def _shu_direction(fu, lt, mt):
    """从两术融合得出术数侧综合方向（三档：偏涨/震荡/偏跌；冲突返回「冲突」）。"""
    if fu["verdict"] == "一致":
        return lt["direction"]
    if fu["verdict"] == "互补":
        for t in (lt, mt):
            d = t.get("direction")
            if d in ("偏涨", "偏跌"):
                return d
        return "震荡"
    return "冲突"


def data_cross(shu_dir, data_dir):
    """数据侧（真实行情走势）与术数侧交叉验证。

    一致 → boost（卦象与真实走势相互印证）；
    相反 → degrade（以事实为准，卦象仅供参考）；
    数据震荡/未知 或 术数本身冲突 → 中性（不增不减）。
    数据侧是已发生走势的事实描述，不是预测，不构成投资建议。
    """
    if not data_dir or data_dir in ("未知", "震荡"):
        return {"verdict": "中性", "degrade": False, "boost": False,
                "note": f"数据侧方向「{data_dir or '未知'}」，不构成独立印证也不构成冲突"}
    if shu_dir == "冲突":
        return {"verdict": "中性", "degrade": False, "boost": False,
                "note": f"术数两术本身冲突，数据侧「{data_dir}」不作降级依据（事实已在行情锚点展示）"}
    if data_dir == shu_dir:
        return {"verdict": "一致", "degrade": False, "boost": True,
                "note": f"数据侧与术数侧同指「{data_dir}」，真实行情走势与卦象推演相互印证"}
    return {"verdict": "冲突", "degrade": True, "boost": False,
            "note": f"数据侧指「{data_dir}」、术数侧指「{shu_dir}」，真实走势与卦象推演相反——以事实为准，卦象结论仅供参考"}


def _market_block(mf):
    """生成行情事实锚点的展示文本（无数据返回 None）。"""
    if not mf or not mf.get("可用"):
        return None
    lines = ["  行情事实（真实K线，已发生，非预测）："]
    src_note = "　⚠使用过期缓存" if mf.get("降级") else ""
    lines.append(f"    数据时间 {mf.get('数据时间', '—')}　来源 {mf.get('来源', '—')}{src_note}")
    lines.append(f"    当前价 {mf.get('当前价', '—')}　近5日 {mf.get('近5日涨跌', '—')}"
                 f"　近20日 {mf.get('近20日涨跌', '—')}　均线{mf.get('均线状态', '—')}")
    if mf.get("数据侧方向"):
        lines.append(f"    数据侧方向：{mf['数据侧方向']}（置信度 {mf.get('数据侧置信度', '—')}）")
    return "\n".join(lines)


def timing(window, dong):
    """时间窗内关键节点（交易日刻度）。应期属推演，不给确定日期。R-TZ-11。"""
    label, days = WINDOWS.get(window, WINDOWS["1w"])
    nodes = sorted({n for n in (3, 5, 8, 13) if n < days} | {days})
    return {"window": label, "days": days, "nodes": nodes, "evidence": "R-TZ-11",
            "note": "节点为动爻数与窗口折算的观察刻度，不是承诺日期；到点只看信号是否兑现"}


def judge(pan):
    """组合判定：六爻 + 梅花 + 交叉验证 + 风险 + 时间窗；若盘面注入了行情事实，追加数据侧交叉验证。"""
    analysis = najia.yongshen_analysis(pan["六爻"]["盘"], "求财")
    lt = liuyao_trend(analysis)
    mt = meihua_trend(pan["梅花"]["体五行"], pan["梅花"]["用五行"])
    fu = fusion(lt, mt)
    res = {
        "用神分析": analysis,
        "六爻": lt,
        "梅花": mt,
        "交叉验证": fu,
        "风险信号": risk_signals(pan["六爻"], analysis),
        "时间窗": timing(pan["input"]["时间窗"], pan["六爻"]["动爻"]),
        "limitation": LIMITATION,
    }
    mf = pan.get("行情事实")
    if mf and mf.get("可用"):
        res["数据侧"] = {
            "方向": mf.get("数据侧方向"),
            "置信度": mf.get("数据侧置信度"),
            "依据": mf.get("数据侧依据", []),
        }
        res["数据交叉验证"] = data_cross(_shu_direction(fu, lt, mt), mf.get("数据侧方向"))
    elif mf is not None:
        # 注入了但拉取失败：记录降级标记，供 summary 标注
        res["数据侧"] = {"方向": None, "可用": False, "原因": mf.get("原因")}
    return res


def pan_fact(pan):
    """盘面事实层 JSON（在排盘事实上补确定性标注与本术 limitation）。"""
    from pan.touzi import pan_fact as _fact
    fact = _fact(pan)
    fact.update(pan_meta("六爻"))
    fact["limitation"] = LIMITATION
    if "行情事实" in pan:
        fact["行情事实"] = pan["行情事实"]
    return fact


def pan_fact_multi(multi):
    """多窗盘面事实层：逐窗补确定性标注与 limitation（盘面本身由 pan.touzi 出）。"""
    from pan.touzi import pan_fact_multi as _fact
    fact = _fact(multi)
    fact.update(pan_meta("六爻"))
    fact["limitation"] = LIMITATION
    fact["窗口"] = [{"时间窗": p["input"]["时间窗"], "时间窗名": p["input"]["时间窗名"],
                     "盘面": pan_fact(p)} for p in multi["窗口"]]
    return fact


def summary(pan, res, sector=""):
    """一眼摘要（对外展示文本；不含内部编号与脚本信息）。"""
    inp = pan["input"]
    lt, mt, fu = res["六爻"], res["梅花"], res["交叉验证"]
    wx = sector_element(sector, inp["市场"])
    lines = [
        f"【投资占验】{inp['标的']} · {inp['市场名']} · {inp['时间窗名']}"
        + (f" · 板块五行：{sector}属{wx}" if sector else ""),
        f"  起卦：{pan['起卦方式']}",
        f"  梅花：{pan['梅花']['本卦']} → {pan['梅花']['变卦']}　"
        f"体{pan['梅花']['体卦']}({pan['梅花']['体五行']}) 用{pan['梅花']['用卦']}({pan['梅花']['用五行']})　{mt['direction']}",
        f"  六爻：{pan['六爻']['本卦']} → {pan['六爻']['变卦']}　"
        f"动爻 {pan['六爻']['动爻'] or '无(静卦)'}　{lt['basis']}",
        f"  方向：{lt['direction']}（{lt['grade']} · {lt['score']}/100 · 强度{lt['strength']}）",
        f"  交叉验证：{fu['verdict']}——{fu['note']}",
    ]
    # 行情事实锚点 + 数据侧交叉验证（仅 with_data 且拉取成功时）
    mf = pan.get("行情事实")
    data_ok = bool(mf and mf.get("可用"))
    if data_ok:
        lines.append(_market_block(mf))
        dc = res.get("数据交叉验证")
        if dc:
            lines.append(f"  数据交叉验证：{dc['verdict']}——{dc['note']}")
    else:
        reason = (mf or {}).get("原因") if mf else "未启用，加 --with-data 可接入真实行情"
        lines.append(f"  行情事实：未获取（{reason}），以下为纯术数推演")
    if res["风险信号"]:
        lines.append("  风险信号：")
        for s in res["风险信号"]:
            lines.append(f"    · {s['signal']}（{s['level']}）：{s['note']}")
    else:
        lines.append("  风险信号：无显著动爻/空破信号，仍按正常波动对待")
    t = res["时间窗"]
    lines.append(f"  时间窗：{t['window']}，观察节点 T+{ '/'.join(str(n) for n in t['nodes']) }（{t['note']}）")
    lines.append(f"  边界：{res['limitation']}")
    if res.get("数据交叉验证", {}).get("degrade"):
        lines.append("  ⚠ 数据与卦象冲突：以真实行情事实为准，卦象方向仅供参考")
    lines.append("  以上属传统术数文化研习，仅供文化参考，不构成投资建议。")
    return "\n".join(lines)


# ==================== 多窗（短线五分档）+ 时家四术 ====================

# 时家四术的取象分工。四术都以「占时」立盘（金口诀另加地分），不含标的与周期，
# 故不按窗重起，只按「这一术回答的是哪一段」映射到窗口——这是分工，不是补卦。
SHIJIA = {
    "小六壬": {"覆盖": ("3d",), "角色": "3日超短快断（当下气机）",
               "依据": "《小六壬》六宫掌诀：大安/留连/速喜/赤口/小吉/空亡"},
    "金口诀": {"覆盖": ("3d", "1w"), "角色": "主客速断（财动/贼动定财向）",
               "依据": "《六壬神课金口诀古本》五动爻诵：将克神为财动、神克将为贼动"},
    "大六壬": {"覆盖": ("1w", "1m", "3m"), "角色": "分段应期与资金动向（初/中/末三传）",
               "依据": "《六壬分类占断·求财》：青龙得位财喜临门、传财化鬼财休觅"},
    "奇门": {"覆盖": ("1m", "3m"), "角色": "时机与主客强弱（生门为财方、甲子戊为财神）",
             "依据": "《秘笈大全》占求财：甲子戊与生门落宫生、比则得"},
    "择日": {"覆盖": ("3d", "1w"), "角色": "日级宜忌（建除十二神＋黄道黑道日）",
             "依据": "《协纪辨方书》建除十二神与黄道黑道：开成满定除为吉，破危闭为凶"},
}

# 数据侧证据（MA5/10/20、MACD、近5/20日涨跌）≈20 交易日尺度，只与「1月」档对齐比较。
# 拿它去判 3 日档属跨尺度硬套，会误降级，故其余档只列事实、不作降级依据。
DATA_SCALE_WINDOW = "1m"

# 方向 → 权重分（五分档）
_DIR_W = {"偏涨": 1.0, "震荡偏强": 0.5, "震荡": 0.0, "震荡偏弱": -0.5, "偏跌": -1.0}

# 权重：六爻为主判（成败）、梅花为过程、时家四术为辅助（只作横向印证）
_W_MAIN = {"六爻": 1.2, "梅花": 1.0}
_W_AUX = 0.7

# 奇门九宫五行（后天八卦）
_GONG_WX = {"坎": "水", "坤": "土", "震": "木", "巽": "木", "中": "土",
            "乾": "金", "兌": "金", "兑": "金", "艮": "土", "離": "火", "离": "火"}

# 大六壬三传六亲 → 求财方向（财=日干所克，兄=劫财，官=压制，子=生财之源，父=文书）
_LL_LQ = {"财": ("偏涨", "中", "财爻入传，求财得气"),
          "子": ("震荡偏强", "弱", "子孙入传，生财之源在而事未成"),
          "兄": ("偏跌", "中", "兄弟入传，劫财分流"),
          "官": ("震荡偏弱", "弱", "官鬼入传，压制与公务牵绊"),
          "父": ("震荡", "弱", "父母入传，文书辛劳、消息主导")}

_LL_JIANG = {"貴": "贵人", "蛇": "螣蛇", "雀": "朱雀", "合": "六合", "勾": "勾陈",
             "龍": "青龙", "空": "天空", "虎": "白虎", "常": "太常", "玄": "玄武",
             "陰": "太阴", "后": "天后"}

# 金口诀五动/三动 → 求财方向（正动优先于三动）
_JK_WUDONG = {
    "财动": ("偏涨", "中", "将克神：利求财，财路在将"),
    "贼动": ("偏跌", "中", "神克将：内贼损财，防勾连虚诈"),
    "妻动": ("偏跌", "弱", "干克方：有官求财不利、防损折"),
    "鬼动": ("偏跌", "弱", "方克干：忧灾怪、口舌喧争"),
    "官动": ("震荡", "弱", "神克干：利求官，常人公府事，不专主财向"),
}
_JK_SANDONG = {
    "父母动": ("偏涨", "弱", "方生干：为印绶，小干尊，大吉"),
    "子孙动": ("震荡偏强", "弱", "干生方：主子孙之事，小吉"),
    "兄弟动": ("震荡偏弱", "弱", "干方同：事在比肩，小凶"),
}
_JK_ORDER = ("财动", "贼动", "妻动", "鬼动", "官动")


def _verdict(direction):
    """方向 → 吉/凶/中（接 rules.fusion_mark 的三态口径）。"""
    w = _DIR_W.get(direction, 0.0)
    return "吉" if w > 0 else ("凶" if w < 0 else "中")


def _score_dir(score):
    """综合分 → 五分档方向。"""
    if score >= 0.55:
        return "偏涨"
    if score >= 0.2:
        return "震荡偏强"
    if score > -0.2:
        return "震荡"
    if score > -0.55:
        return "震荡偏弱"
    return "偏跌"


def xlr_trend(detail):
    """小六壬落宫 → 超短方向。六宫只断快慢吉凶，不断幅度，故强度一律记「弱」。"""
    from pan import xiaoliuren
    gong = detail.get("落宫", "")
    jx, duan = xiaoliuren._XLR_JX.get(gong, ("？", ""))
    yj = xiaoliuren._XLR_JX.get(detail.get("月宫", ""), ("？", ""))[0]
    sj = xiaoliuren._XLR_JX.get(detail.get("时宫", ""), ("？", ""))[0]
    direction = "偏涨" if jx == "吉" else ("偏跌" if jx == "凶" else "震荡")
    note = f"落{gong}（{jx}）：{duan}"
    if yj == "凶" and sj == "吉":
        direction = "震荡偏强"
        note = f"月宫{detail['月宫']}（滞）→ 时宫{detail['时宫']}（顺），由滞转顺"
    elif yj == "吉" and sj == "凶":
        direction = "震荡偏弱"
        note = f"月宫{detail['月宫']}（顺）→ 时宫{detail['时宫']}（滞），先顺后滞"
    return {"术": "小六壬", "方向": direction, "强度": "弱", "置信": "低",
            "依据": note, "引用": SHIJIA["小六壬"]["依据"], "角色": SHIJIA["小六壬"]["角色"]}


def jinkou_trend(pan):
    """金口诀四位五动 → 主客速断方向。正动优先，无正动退三动，全无则「四位无克从旺断」。"""
    hits = [x[0] for x in (pan.get("五动") or [])]
    pick = next((h for h in _JK_ORDER if h in hits), None)
    if pick:
        d, st, note = _JK_WUDONG[pick]
        return {"术": "金口诀", "方向": d, "强度": st, "置信": "低",
                "依据": f"{pick}——{note}", "引用": SHIJIA["金口诀"]["依据"],
                "角色": SHIJIA["金口诀"]["角色"]}
    hits3 = [x[0] for x in (pan.get("三动") or [])]
    for h in ("父母动", "子孙动", "兄弟动"):
        if h in hits3:
            d, st, note = _JK_SANDONG[h]
            return {"术": "金口诀", "方向": d, "强度": st, "置信": "低",
                    "依据": f"{h}——{note}", "引用": SHIJIA["金口诀"]["依据"],
                    "角色": SHIJIA["金口诀"]["角色"]}
    four = pan.get("四位") or {}
    wx = "、".join(f"{k}{v.get('符号', '')}({v.get('五行', '')})" for k, v in four.items())
    return {"术": "金口诀", "方向": "偏涨", "强度": "弱", "置信": "低",
            "依据": f"四位无克（相生/比和），从旺断；{wx}", "引用": SHIJIA["金口诀"]["依据"],
            "角色": SHIJIA["金口诀"]["角色"]}


def liuren_stage(pan):
    """大六壬三传 → 三段（初=近段、中=中段、末=末段）的方向与应期。"""
    out = []
    for key, stage, win in (("初傳", "近段", "1w"), ("中傳", "中段", "1m"),
                            ("末傳", "末段", "3m")):
        ch = (pan.get("三傳") or {}).get(key) or []
        if not ch:
            continue
        zhi, jiang, lq = ch[0], ch[1], ch[2]
        jname = _LL_JIANG.get(jiang, jiang)
        d, st, base = _LL_LQ.get(lq, ("震荡", "弱", "六亲未取到"))
        notes = [f"{key}{zhi}（{jname}·{lq}）：{base}"]
        if lq == "财" and jname in ("青龙", "太常"):
            d, st = "偏涨", "中"
            notes.append(f"财爻乘{jname}，财喜临门")
        if jname in ("玄武", "螣蛇", "天空"):
            d = "震荡偏弱" if d != "偏跌" else d
            st = "弱"
            notes.append(f"乘{jname}，防诈与落空，气不实")
        if len(ch) > 3 and ch[3] == "空":
            d, st = "震荡", "弱"
            notes.append("该段旬空，事虚待填实")
        out.append({"术": "大六壬", "阶段": stage, "窗": win, "方向": d,
                    "强度": st, "置信": "中", "依据": "；".join(notes),
                    "引用": SHIJIA["大六壬"]["依据"], "角色": SHIJIA["大六壬"]["角色"]})
    return out


def qimen_trend(pan):
    """奇门求财：生门为财方、天盘甲子戊为财神，看两宫生克比和定得失。"""
    sj = pan.get("時家奇門") or pan.get("时家奇门") or {}
    men = sj.get("門") or {}
    tp = sj.get("天盤") or {}
    sheng_gong = next((g for g, m in men.items() if m == "生"), None)
    wu_gong = next((g for g, gz in tp.items() if gz == "戊"), None)
    zs = (sj.get("值符值使") or {}).get("值使門宮") or []
    zs_note = f"值使{zs[0]}({zs[1]})" if len(zs) >= 2 else ""
    if not sheng_gong or not wu_gong:
        return {"术": "奇门", "方向": "震荡", "强度": "弱", "置信": "低",
                "依据": f"生门或甲子戊未落八宫（生门{sheng_gong or '—'}、戊{wu_gong or '—'}），"
                        f"求财两宫不齐，不作方向",
                "值使": zs_note, "引用": SHIJIA["奇门"]["依据"], "角色": SHIJIA["奇门"]["角色"]}
    a, b = _GONG_WX.get(wu_gong, "土"), _GONG_WX.get(sheng_gong, "土")
    if _SHENG.get(a) == b:
        d, st, note = "偏涨", "中", f"财神宫（戊在{wu_gong}·{a}）生财方（生门在{sheng_gong}·{b}），财来就我"
    elif a == b:
        d, st, note = "偏涨", "弱", f"财神宫与财方比和（同属{a}），两宫同气，得财"
    elif _SHENG.get(b) == a:
        d, st, note = "震荡", "弱", f"财方生财神（我生，{b}生{a}），求财隔手、费力"
    else:
        d, st, note = "偏跌", "中", f"财神宫与财方相克（{a}与{b}），求财受阻、防是非"
    return {"术": "奇门", "方向": d, "强度": st, "置信": "中",
            "依据": note, "值使": zs_note, "引用": SHIJIA["奇门"]["依据"],
            "角色": SHIJIA["奇门"]["角色"]}


def _window_label(w):
    return WINDOW_SHORT.get(w) or WINDOWS.get(w, ("", 0))[0]


def zeri_trend(days, n):
    """择日·建除黄道 → 窗口内逐日宜忌统计。

    为什么择日能管短线：它断的是「某一天宜不宜举事」，正好回答「这一档里动手顺不顺」。
    只统计、不指名哪天动手——指到具体某天就成了买卖建议，越界。
    """
    from pan.zeri import JIAN_CHU_JI_XIONG, HUANG_DAO_JI_XIONG
    sel = (days or [])[:n]
    if not sel:
        return {"术": "择日", "方向": "震荡", "强度": "弱", "置信": "低",
                "依据": "未取到交易日序列，本术不出方向", "明细": [],
                "引用": SHIJIA["择日"]["依据"], "角色": SHIJIA["择日"]["角色"]}
    ji = xiong = 0
    rows = []
    for x in sel:
        jc = JIAN_CHU_JI_XIONG.get(x["建除"], "平")
        hd = HUANG_DAO_JI_XIONG.get(x["黄道"], "平")
        bad = "凶" in jc or "凶" in hd
        good = (jc == "吉") and ("吉" in hd)
        mark = "凶" if bad else ("吉" if good else "平")
        ji += mark == "吉"
        xiong += mark == "凶"
        rows.append({"日": x["日"], "建除": x["建除"], "黄道": x["黄道"], "判": mark})
    total = len(sel)
    if ji > xiong:
        d = "偏涨"
    elif xiong > ji:
        d = "偏跌"
    else:
        d = "震荡"
    st = "中" if abs(ji - xiong) / total >= 0.6 else "弱"
    detail = "；".join(f"{r['日']}（{r['建除']}·{r['黄道']}）{r['判']}" for r in rows)
    return {"术": "择日", "方向": d, "强度": st, "置信": "低",
            "依据": f"未来{total}个交易日：吉{ji}／平{total - ji - xiong}／凶{xiong}——{detail}",
            "明细": rows, "引用": SHIJIA["择日"]["依据"], "角色": SHIJIA["择日"]["角色"]}


def _zs_text(zf):
    """值符值使 → 可读文本（引擎给的是 [门, 宫] 列表）。"""
    if not isinstance(zf, dict):
        return "—"
    men = zf.get("值使門宮") or []
    xing = zf.get("值符星宮") or []
    out = []
    if len(men) >= 2:
        out.append(f"值使{men[0]}({men[1]})")
    if len(xing) >= 2:
        out.append(f"值符{xing[0]}({xing[1]})")
    return "、".join(out) or "—"


def _baihua(direction, prev):
    """逐窗白话：一句人话，不带买卖指令。"""
    base = {
        "偏涨": "这档偏顺，资金愿意来接力；但别把「偏顺」当趋势，到节点只看信号有没有兑现",
        "震荡偏强": "这档是「偏暖的横」，慢慢往上挪，涨不快也不至于崩",
        "震荡": "这档是「磨」，涨不动也跌不狠，方向得等信号确认，别自己先替它下结论",
        "震荡偏弱": "这档偏「滞」，钱不太愿意进来；反弹先当反弹看，别当反转",
        "偏跌": "这档偏弱，抛压或外部压制还在，逆势硬扛是拿钱换难受",
    }[direction]
    if not prev:
        return base
    pw, pw_dir = prev
    delta = _DIR_W[direction] - _DIR_W[pw_dir]
    if delta >= 0.4:
        return base + f"；比「{pw}」那档明显转强，但强的是这一档的时间尺度，别拉长去看"
    if delta <= -0.4:
        return base + f"；比「{pw}」那档转弱，时间拉长后更不占优"
    return base + f"；与「{pw}」那档基本同气，短中期没换方向"


def _holding_advice(rows):
    """适配持有期：只在「有正分」的窗口里给档位，不给仓位与买卖动作。"""
    ok = [(r["综合分"], r["窗名"], r["时间窗"]) for r in rows]
    best_score, best_name, best_w = max(ok, key=lambda x: x[0])
    worst_score, worst_name, _ = min(ok, key=lambda x: x[0])
    weak = [r["窗名"] for r in rows if r["综合分"] <= -0.2]
    if best_score >= 0.55:
        shipei = (f"偏「{best_name}」这一档：五档里只有它给到偏强方向，持有期不该超过它的尺度，"
                  f"再往长拿就是在赌更长周期的信号")
    elif best_score >= 0.2:
        shipei = (f"只有「{best_name}」略偏强，属弱优势；持有期最多对到这一档，"
                  f"不要把短窗的一点顺，当成长期的底气")
    elif best_score > -0.2:
        shipei = "五档全在震荡与偏弱之间，没有一档给出偏强方向——不适合用「买入并持有等它涨」的思路对待，方向要等信号先确认"
    else:
        shipei = f"五档全部偏弱（最弱是「{worst_name}」），结构上不支持任何持有期；先看它能不能止跌，再谈持有"
    buyi = (f"「{'、'.join(weak)}」偏弱，别用长期持有的耐心去容忍这几档的回撤"
            if weak else "没有哪一档给出「可以放心长拿」的信号，任何一档都要留出犯错空间")
    return {"适配": shipei, "不宜": buyi, "最优窗": best_name,
            "最弱窗": worst_name, "最优分": round(best_score, 2),
            "最弱分": round(worst_score, 2)}


def judge_multi(multi):
    """五窗 + 六术的组合判定。逐窗给方向/评级/强度/置信/节点，末尾给适配持有期。"""
    shijia = multi["时家"]
    xlr = xlr_trend(shijia["小六壬"])
    jk = jinkou_trend(shijia["金口诀"])
    lr_stage = liuren_stage(shijia["大六壬"])
    qm = qimen_trend(shijia["奇门"])
    zj = {"3d": zeri_trend(shijia.get("择日"), 3), "1w": zeri_trend(shijia.get("择日"), 5)}

    rows, prev = [], None
    for pan in multi["窗口"]:
        w = pan["input"]["时间窗"]
        res = judge(pan)
        votes = [{"术": "六爻", "方向": res["六爻"]["direction"],
                  "强度": res["六爻"]["strength"], "置信": "中",
                  "依据": res["六爻"]["basis"], "引用": "《增删卜易》《火珠林》求财章",
                  "角色": "成败主判（用神旺衰＋动变＋世应）"},
                 {"术": "梅花", "方向": res["梅花"]["direction"],
                  "强度": res["梅花"]["strength"], "置信": "中",
                  "依据": res["梅花"]["basis"], "引用": "《梅花易数》体用占",
                  "角色": "过程与状态（体用生克＋变卦）"}]
        # 时家四术按分工只进它负责的窗口
        if w in SHIJIA["小六壬"]["覆盖"]:
            votes.append(xlr)
        if w in SHIJIA["金口诀"]["覆盖"]:
            votes.append(jk)
        if w in SHIJIA["择日"]["覆盖"]:
            votes.append({k: v for k, v in zj[w].items() if k not in ("明细", "角色")})
        for st in lr_stage:
            if st["窗"] == w:
                votes.append({k: v for k, v in st.items() if k not in ("阶段", "窗")})
        if w in SHIJIA["奇门"]["覆盖"]:
            votes.append(qm)

        weights = [_W_MAIN.get(v["术"], _W_AUX) for v in votes]
        score = sum(_DIR_W.get(v["方向"], 0.0) * wt for v, wt in zip(votes, weights)) / sum(weights)
        direction = _score_dir(score)

        # 交叉验证：以六爻为基准，逐术三态标记；出现「冲突」即降级
        base_v = _verdict(res["六爻"]["direction"])
        marks = []
        for v in votes[1:]:
            mark, note = fusion_mark(base_v, _verdict(v["方向"]), same_aspect=True)
            marks.append({"术": v["术"], "标记": mark, "说明": note,
                          "方向": v["方向"], "依据": v["依据"]})
        degrade = any(m["标记"] == "冲突" for m in marks) or res["交叉验证"]["verdict"] == "冲突"
        all_same = all(m["标记"] == "一致" for m in marks)
        conf = "低" if degrade else ("高" if all_same else "中")
        dc = res.get("数据交叉验证") or {}
        data_note = ""
        if dc and w != DATA_SCALE_WINDOW:
            # 数据侧证据是 20 日尺度的，与短档不对齐：只作事实参照，不参与降级
            data_note = (f"数据侧「{dc.get('verdict')}」基于 20 日尺度证据，"
                         f"与本档尺度不对齐，不作降级依据")
        elif dc and dc.get("degrade"):
            conf = "低"

        t = res["时间窗"]
        row = {
            "时间窗": w, "窗名": WINDOW_SHORT.get(w, t["window"]),
            "全称": t["window"], "交易日数": t["days"],
            "综合分": round(score, 2), "方向": direction,
            "评级": res["六爻"]["grade"], "六爻分": res["六爻"]["score"],
            "强度": next((v["强度"] for v in votes if v["术"] == "六爻"), "中"),
            "置信": conf, "降级": degrade,
            "节点": "T+" + "/".join(str(n) for n in t["nodes"]),
            "术法": votes, "交叉": marks, "数据备注": data_note,
            "六爻卦": f"{pan['六爻']['本卦']} → {pan['六爻']['变卦']}",
            "梅花卦": f"{pan['梅花']['本卦']} → {pan['梅花']['变卦']}",
            "风险": res["风险信号"],
            "白话": _baihua(direction, prev),
        }
        if dc and w == DATA_SCALE_WINDOW:
            row["数据交叉"] = dc
        rows.append(row)
        prev = (row["窗名"], direction)

    # 时家四术的盘面摘要（报告要逐术展示「它说了什么」）
    sj_sum = {
        "小六壬": {"落宫": shijia["小六壬"].get("落宫"),
                    "三宫": f"月{shijia['小六壬'].get('月宫')} / 日{shijia['小六壬'].get('日宫')}"
                            f" / 时{shijia['小六壬'].get('时宫')}",
                    "方向": xlr["方向"], "依据": xlr["依据"], "角色": xlr["角色"]},
        "金口诀": {"四位": "、".join(f"{k}{v.get('符号', '')}({v.get('五行', '')})"
                                     for k, v in (shijia["金口诀"].get("四位") or {}).items()),
                    "动": "、".join([x[0] for x in (shijia["金口诀"].get("五动") or [])]
                                    + [x[0] for x in (shijia["金口诀"].get("三动") or [])]) or "无",
                    "方向": jk["方向"], "依据": jk["依据"], "角色": jk["角色"]},
        "大六壬": {"格局": "、".join(shijia["大六壬"].get("格局") or []) or "—",
                    "三传": " → ".join(
                        f"{(shijia['大六壬'].get('三傳') or {}).get(k, ['—'])[0]}"
                        for k in ("初傳", "中傳", "末傳")),
                    "分段": [{"阶段": s["阶段"], "窗": _window_label(s["窗"]),
                              "方向": s["方向"], "依据": s["依据"]} for s in lr_stage],
                    "角色": SHIJIA["大六壬"]["角色"]},
        "奇门": {"排局": (shijia["奇门"].get("時家奇門") or {}).get("排局", "—"),
                  "值使": _zs_text((shijia["奇门"].get("時家奇門") or {}).get("值符值使")),
                  "方向": qm["方向"], "依据": qm["依据"], "角色": qm["角色"]},
        "择日": {"逐日": zj["1w"]["明细"], "方向": f"3日{zj['3d']['方向']} / 5日{zj['1w']['方向']}",
                  "依据": zj["1w"]["依据"], "角色": SHIJIA["择日"]["角色"]},
        "占时": shijia["占时"],
    }

    # 风险汇总（跨窗去重 + 时家提示）
    seen, risks = set(), []
    for r in rows:
        for s in r["风险"]:
            key = (s["signal"], s["level"])
            if key in seen:
                continue
            seen.add(key)
            risks.append({"信号": s["signal"], "级别": s["level"],
                          "说明": s["note"], "出现窗": r["窗名"]})
    for v in (xlr, jk, qm):
        if _DIR_W.get(v["方向"], 0) < 0:
            risks.append({"信号": f"{v['术']}提示", "级别": "中",
                          "说明": v["依据"], "出现窗": "、".join(
                              _window_label(w) for w in SHIJIA[v["术"]]["覆盖"])})

    hold = _holding_advice(rows)
    return {
        "输入": multi["输入"],
        "窗口": rows,
        "时家": sj_sum,
        "风险汇总": risks,
        "适配持有期": hold,
        "该不该买": {
            "能回答": [
                f"方向倾向：五档见上方矩阵——最顺是「{hold['最优窗']}」"
                f"（{next(r['方向'] for r in rows if r['窗名'] == hold['最优窗'])}），"
                f"最弱是「{hold['最弱窗']}」"
                f"（{next(r['方向'] for r in rows if r['窗名'] == hold['最弱窗'])}）",
                f"主要风险：{'、'.join(r['信号'] for r in risks[:4]) if risks else '无显著动爻/空破信号'}",
            ],
            "不能回答": "买不买、买多少、什么价格买、拿多久卖——术数没有这条信息通道，任何此类输出都属越界",
        },
        "limitation": LIMITATION,
    }


def summary_multi(multi, res, sector=""):
    """五窗一眼摘要（终端用；报告版由 util.report 渲染）。"""
    inp = res["输入"]
    lines = [f"【投资占验·五窗】{inp['标的']} · {inp['市场名']} · 占时 {inp['占时']}"
             + (f" · 板块五行：{sector}属{sector_element(sector, inp['市场'])}" if sector else ""),
             f"  起卦：{multi['窗口'][0]['起卦方式']}（一窗一卦）",
             "  时间窗矩阵：", "    窗口      方向      评级  强度  置信  关键节点"]
    for r in res["窗口"]:
        mark = " ⚠降级" if r["降级"] else ""
        lines.append(f"    {r['窗名']:<8}  {r['方向']:<6}  {r['评级']}  {r['强度']}    "
                     f"{r['置信']}    {r['节点']}{mark}")
        lines.append(f"      六爻 {r['六爻卦']}｜梅花 {r['梅花卦']}")
    sj = res["时家"]
    lines.append(f"  时家五术（{sj['占时']} 立盘，不按窗重起）：")
    lines.append(f"    · 小六壬：{sj['小六壬']['三宫']}，落{sj['小六壬']['落宫']} → {sj['小六壬']['方向']}")
    lines.append(f"    · 大六壬：{sj['大六壬']['三传']}（{sj['大六壬']['格局']}）"
                 f" → 近段{sj['大六壬']['分段'][0]['方向'] if sj['大六壬']['分段'] else '—'}"
                 f" / 中段{sj['大六壬']['分段'][1]['方向'] if len(sj['大六壬']['分段']) > 1 else '—'}"
                 f" / 末段{sj['大六壬']['分段'][2]['方向'] if len(sj['大六壬']['分段']) > 2 else '—'}")
    lines.append(f"    · 奇门：{sj['奇门']['排局']} → {sj['奇门']['方向']}（{sj['奇门']['依据']}）")
    lines.append(f"    · 金口诀：{sj['金口诀']['动']} → {sj['金口诀']['方向']}（{sj['金口诀']['依据']}）")
    lines.append(f"    · 择日：{sj['择日']['方向']}（{sj['择日']['依据']}）")
    lines.append(f"  适配持有期：{res['适配持有期']['适配']}")
    lines.append(f"  不宜：{res['适配持有期']['不宜']}")
    if res["风险汇总"]:
        lines.append("  风险信号：")
        for s in res["风险汇总"][:6]:
            lines.append(f"    · {s['信号']}（{s['级别']}）：{s['说明']}")
    lines.append(f"  边界：{res['limitation']}")
    lines.append("  以上属传统术数文化研习，仅供文化参考，不构成投资建议。")
    return "\n".join(lines)

