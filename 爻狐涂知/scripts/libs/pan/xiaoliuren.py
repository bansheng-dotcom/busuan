# -*- coding: utf-8 -*-
"""小六壬：月日时掌诀"""
import datetime

GONG = ["大安", "留连", "速喜", "赤口", "小吉", "空亡"]
DIZHI = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]


def cast_detail(dt=None, y=None, m=None, d=None, h=None):
    """月/日/时三落宫 + 最终落宫（不打印）。

    多术编排（如投资占验一次起五窗）要复用同一套掌诀，故把计算抽到这里，
    cast() 只负责打印与返回落宫，避免两处算法各写一份而漂移。
    """
    now = dt or datetime.datetime.now()
    if y is None or m is None or d is None:
        try:
            from lunar_python import Solar
            l = Solar.fromYmd(now.year, now.month, now.day).getLunar()
            y, m, d = l.getYear(), abs(l.getMonth()), l.getDay()
        except Exception:
            y, m, d = now.year, now.month, now.day
            print("[小六壬] 警告：农历换算失败，退用公历月日，结果可能不准")
    if h is None:
        h = (now.hour + 1) // 2 % 12    # 时辰 0子...11亥
    yue = GONG[(m - 1) % 6]
    ri = GONG[(m - 1 + d - 1) % 6]
    shi = GONG[(m - 1 + d - 1 + h) % 6]
    return {"农历": f"{y}年{m}月{d}日", "时辰": DIZHI[h],
            "月宫": yue, "日宫": ri, "时宫": shi, "落宫": shi}


def cast(dt=None, y=None, m=None, d=None, h=None, full=False):
    """掐指起盘并打印。`full=True` 返回整份明细（月/日/时三宫齐），否则只回最终落宫。"""
    r = cast_detail(dt, y, m, d, h)
    print(f"[小六壬] 农历{r['农历']} {r['时辰']}时")
    print(f"月->{r['月宫']}  日->{r['日宫']}  时->{r['时宫']}")
    print(f"落宫: {r['落宫']}")
    return r if full else r["落宫"]


_XLR_JX = {"大安": ("吉", "安稳顺遂，宜守宜静"), "留连": ("凶", "纠缠拖延，防口舌是非"),
           "速喜": ("吉", "快而喜，宜速行"), "赤口": ("凶", "口舌破财，防争斗"),
           "小吉": ("吉", "小有喜，宜周旋"), "空亡": ("凶", "落空，劳而无功")}

# 六宫属性（docs/小六壬.md 模块 B 六神全表）：五行／配神方位／谋事数／主事
_GONG_ATTR = {
    "大安": ("木", "东（青龙）", "一五七", "安稳、不动"),
    "留连": ("水", "北（玄武；另本馆失物速查作南，民间多版本）", "二八十", "迟滞、反复"),
    "速喜": ("火", "南（朱雀）", "三六九", "快、喜"),
    "赤口": ("金", "西（白虎）", "四七十", "口舌、争执"),
    "小吉": ("木", "不定（三说并存：水北／木不给方／口诀坤方）", "一五七", "小有得、和合"),
    "空亡": ("土", "中（不可面向，故不给方）", "三六九", "落空、无着"),
}
# 落点：快慢（与推理链同一口径）与「能不能定方」（docs 模块 D「四定二不定」）
_GONG_PACE = {"大安": "缓", "留连": "迟", "速喜": "快", "赤口": "快",
              "小吉": "缓", "空亡": "迟"}
_GONG_FANG = {"大安": "可定方（东）", "速喜": "可定方（南）", "赤口": "可定方（西）",
              "留连": "不定方（北／南两说）", "小吉": "不定方（三说并存）",
              "空亡": "不定方（落空无方）"}


def summary(gong):
    """一眼摘要卡：落宫/吉凶（借鉴八字/紫微升级的「一眼看懂」层）。"""
    jx, duan = _XLR_JX.get(gong, ("？", ""))
    return "\n".join([f"【一眼摘要】小六壬 · 落宫：{gong}", f"  吉凶：{jx} · {duan}"])


def pan_json(gong, detail=None):
    """盘面事实层 JSON（机读，schema=xiaoliuren-panfact-v1）。

    三宫（月/日/时/最终）、落宫属性（五行/配神方位/谋事数/主事）、落点（快慢/可否定方）
    全量摆出——v4「字段一个不丢」要求盘面缺什么就写什么，不许只留一个落宫。
    `detail` 不给时（只有落宫字符串的旧调用）只出属性与落点，不编造三宫。
    """
    from judge.rules import pan_meta
    jx, duan = _XLR_JX.get(gong, ("？", ""))
    wx, fang, shu, zhu = _GONG_ATTR.get(gong, ("", "", "", ""))
    out = {"schema": "xiaoliuren-panfact-v1"}
    if detail:
        out["农历"] = detail.get("农历", "")
        out["时辰"] = detail.get("时辰", "")
        out["三宫"] = {"月宫": detail.get("月宫", ""), "日宫": detail.get("日宫", ""),
                       "时宫": detail.get("时宫", ""), "落宫": detail.get("落宫", gong)}
    out["落宫"] = gong
    out["落宫属性"] = {"五行": wx, "配神方位": fang, "谋事数": shu, "主事": zhu}
    out["落点"] = {"快慢": _GONG_PACE.get(gong, ""), "可定方": _GONG_FANG.get(gong, "")}
    out["吉凶"] = jx
    out["断"] = duan
    out.update(pan_meta("小六壬"))
    return out