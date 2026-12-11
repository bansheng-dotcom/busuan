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
from pan import najia
from pan.touzi import WINDOWS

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
