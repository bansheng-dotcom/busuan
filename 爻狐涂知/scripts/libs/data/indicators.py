# -*- coding: utf-8 -*-
"""技术指标 + 数据侧方向判定。纯计算，不预测、不给幅度。

输出方向三档：偏涨 / 震荡 / 偏跌，依据为可解释的技术事实（均线排列、MACD、
近期涨跌、价格与均线位置）。所有百分比是对已发生走势的事实描述，非预测。
"""
import math

import numpy as np
import pandas as pd


def ma(series, n):
    return series.rolling(n, min_periods=1).mean()


def macd(close, fast=12, slow=26, signal=9):
    ema_fast = close.ewm(span=fast, adjust=False).mean()
    ema_slow = close.ewm(span=slow, adjust=False).mean()
    dif = ema_fast - ema_slow
    dea = dif.ewm(span=signal, adjust=False).mean()
    hist = (dif - dea) * 2
    return dif, dea, hist


def _pct(close, n):
    """近 n 个交易日涨跌幅（事实描述，非预测）。数据不足返回 None。"""
    if len(close) <= n:
        return None
    base = float(close.iloc[-n - 1])
    if base == 0:
        return None
    return float(close.iloc[-1]) / base - 1.0


def _last(v):
    try:
        x = v.iloc[-1]
    except (AttributeError, IndexError):
        return None
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return None
    return float(x)


def snapshot(df):
    """取最新一根 K 线的指标快照。"""
    close = df["close"].astype(float)
    out = {}
    out["last_close"] = _last(close)
    d = df["date"].iloc[-1]
    out["last_date"] = d.date().isoformat() if hasattr(d, "date") else str(d)
    out["ma5"] = _last(ma(close, 5)) if len(close) >= 5 else None
    out["ma10"] = _last(ma(close, 10)) if len(close) >= 10 else None
    out["ma20"] = _last(ma(close, 20)) if len(close) >= 20 else None
    out["pct_5d"] = _pct(close, 5)
    out["pct_20d"] = _pct(close, 20)
    dif, dea, hist = macd(close)
    out["macd_dif"] = _last(dif)
    out["macd_dea"] = _last(dea)
    out["macd_hist"] = _last(hist)
    return out


def _fmt_pct(p):
    return f"{p * 100:+.2f}%" if p is not None else "—"


def data_trend(df):
    """数据侧方向判定。返回 {direction, confidence, score, basis, snapshot}。

    direction: 偏涨 / 震荡 / 偏跌 / 未知
    只给方向与依据，不给目标价、涨跌幅预测或操作建议。
    """
    if df is None or len(df) < 5:
        return {"direction": "未知", "confidence": "低", "score": 0,
                "basis": [{"signal": "数据不足", "state": "—",
                           "note": "K线少于5根，无法判定数据侧方向"}],
                "snapshot": {}}

    snap = snapshot(df)
    basis = []
    score = 0

    # 1. 均线排列
    if snap["ma5"] and snap["ma10"] and snap["ma20"]:
        if snap["ma5"] > snap["ma10"] > snap["ma20"]:
            score += 1
            basis.append({"signal": "均线排列", "state": "多头",
                          "note": "MA5>MA10>MA20，短期趋势向上"})
        elif snap["ma5"] < snap["ma10"] < snap["ma20"]:
            score -= 1
            basis.append({"signal": "均线排列", "state": "空头",
                          "note": "MA5<MA10<MA20，短期趋势向下"})
        else:
            basis.append({"signal": "均线排列", "state": "缠绕",
                          "note": "均线纠缠，短期方向不明"})

    # 2. MACD 动能
    if snap["macd_dif"] is not None and snap["macd_dea"] is not None and snap["macd_hist"] is not None:
        if snap["macd_dif"] > snap["macd_dea"] and snap["macd_hist"] > 0:
            score += 1
            basis.append({"signal": "MACD", "state": "多头",
                          "note": "DIF>DEA 且红柱放大，动能向上"})
        elif snap["macd_dif"] < snap["macd_dea"] and snap["macd_hist"] < 0:
            score -= 1
            basis.append({"signal": "MACD", "state": "空头",
                          "note": "DIF<DEA 且绿柱放大，动能向下"})
        else:
            basis.append({"signal": "MACD", "state": "中性",
                          "note": "多空动能均衡，方向待选"})

    # 3. 近5日涨跌（事实）
    p5 = snap["pct_5d"]
    if p5 is not None:
        if p5 > 0:
            score += 1
            basis.append({"signal": "近5日", "state": "上涨",
                          "note": f"近5日涨跌 {_fmt_pct(p5)}（已发生事实）"})
        elif p5 < 0:
            score -= 1
            basis.append({"signal": "近5日", "state": "下跌",
                          "note": f"近5日涨跌 {_fmt_pct(p5)}（已发生事实）"})

    # 4. 近20日涨跌（事实）
    p20 = snap["pct_20d"]
    if p20 is not None:
        if p20 > 0:
            score += 1
            basis.append({"signal": "近20日", "state": "上涨",
                          "note": f"近20日涨跌 {_fmt_pct(p20)}（已发生事实）"})
        elif p20 < 0:
            score -= 1
            basis.append({"signal": "近20日", "state": "下跌",
                          "note": f"近20日涨跌 {_fmt_pct(p20)}（已发生事实）"})

    # 5. 价格与 MA20 位置
    if snap["ma20"] and snap["last_close"]:
        if snap["last_close"] > snap["ma20"]:
            score += 1
            basis.append({"signal": "价格位置", "state": "均线上方",
                          "note": "现价在 MA20 之上，中期偏强"})
        else:
            score -= 1
            basis.append({"signal": "价格位置", "state": "均线下方",
                          "note": "现价在 MA20 之下，中期偏弱"})

    # 综合方向
    if score >= 2:
        direction = "偏涨"
    elif score <= -2:
        direction = "偏跌"
    else:
        direction = "震荡"

    # 置信度：信号一致度
    n = len(basis)
    if n and abs(score) >= n - 1:
        confidence = "高"
    elif abs(score) >= 2:
        confidence = "中"
    else:
        confidence = "低"

    return {"direction": direction, "confidence": confidence, "score": score,
            "basis": basis, "snapshot": snap}
