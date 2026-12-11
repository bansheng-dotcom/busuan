# -*- coding: utf-8 -*-
"""投资占后验闭环：登记预测 + 到期自动拉行情回填四态裁决。

登记：占验带 --register 时，把方向预测写入 cases/outcomes.jsonl（哈希锁，防事后改）。
回填：cast.py touzi-check 扫描到期的投资预测，拉真实行情计算窗口期涨跌，自动判定。

结构化字段（code/market/direction/days）存在 timing dict 里，回填时恢复；
timing 额外字段不影响 outcome 的结构校验（只要求 text 非空），也参与 pred_hash。
"""
import datetime as _dt
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(_HERE)))
_CASES = os.path.join(_ROOT, "cases")
if _CASES not in sys.path:
    sys.path.insert(0, _CASES)

import outcome  # noqa: E402
from data import get_kline  # noqa: E402

THRESHOLD = 0.01  # 方向判定阈值：窗口期 ±1% 以内视为横盘（部分命中）


def _window_days(window):
    from pan.touzi import WINDOWS
    return WINDOWS.get(window, WINDOWS["1w"])[1]


def register_prediction(pan, res, path=None):
    """从占验结果登记一条预测。返回 (rec_or_None, msg)。已登记过不报错，返回提示。"""
    inp = pan["input"]
    code, market, window = inp["标的"], inp["市场"], inp["时间窗"]
    days = _window_days(window)
    direction = res.get("六爻", {}).get("direction", "震荡")
    confidence = "中"
    dc = res.get("数据交叉验证")
    if dc:
        if dc.get("boost"):
            confidence = "高"
        elif dc.get("degrade"):
            confidence = "低"
    case = f"TZ-{market}-{code}-{window}-{pan.get('fingerprint', '')[:10]}"
    pred_text = f"未来{inp['时间窗名']} {code}（{inp['市场名']}）方向「{direction}」"
    timing = {
        "text": inp["时间窗名"],
        "days": days,
        "code": code,
        "market": market,
        "window": window,
        "direction": direction,
        "registered_date": inp.get("占时", "")[:10],
    }
    try:
        rec = outcome.register(case, "投资占验", [{"text": pred_text}],
                               timing, confidence, path=path or outcome.PATH)
        return rec, f"已登记后验预测 {rec['id']}（到期自动回填，方向「{direction}」· 置信{confidence}）"
    except ValueError as e:
        return None, f"未登记后验预测：{e}"


def judge_outcome(pred_direction, window_pct):
    """根据预测方向与实际窗口期涨跌幅判定四态。window_pct 为小数（0.02 = +2%）。"""
    if window_pct is None:
        return "未知"
    if pred_direction == "偏涨":
        if window_pct > THRESHOLD:
            return "命中"
        if window_pct < -THRESHOLD:
            return "未命中"
        return "部分命中"
    if pred_direction == "偏跌":
        if window_pct < -THRESHOLD:
            return "命中"
        if window_pct > THRESHOLD:
            return "未命中"
        return "部分命中"
    # 震荡
    if abs(window_pct) <= THRESHOLD:
        return "命中"
    return "未命中"


def _window_pct(code, market, start_date, days):
    """按「登记日起连续 days 个交易日」拉行情，返回 (涨跌幅, 期初价, 期末价, 状态)。

    状态：ok / not_ready（交易日还不够，未到期）/ no_data（无行情或覆盖不足）。
    """
    r = get_kline(code, market, "daily", lookback_days=250)
    if not r["available"] or r["df"] is None or len(r["df"]) == 0:
        return None, None, None, "no_data"
    import pandas as pd
    df = r["df"]
    sd = pd.Timestamp(start_date)
    seg = df[df["date"] >= sd]
    # 数据覆盖不足：行情起点明显晚于登记日，无法定位真实期初
    if len(seg) == 0 or seg["date"].iloc[0] > sd + pd.Timedelta(days=10):
        return None, None, None, "no_data"
    if len(seg) < days + 1:
        return None, None, None, "not_ready"
    seg = seg.iloc[:days + 1]
    open_price = float(seg["close"].iloc[0])
    close_price = float(seg["close"].iloc[-1])
    if open_price == 0:
        return None, None, None, "no_data"
    return close_price / open_price - 1, open_price, close_price, "ok"


def auto_check(path=None):
    """扫描到期的投资预测，自动拉行情回填四态裁决。返回处理报告。"""
    path = path or outcome.PATH
    rows = outcome.load(path)
    report = {"scanned": 0, "filled": 0, "skipped": 0, "failed": 0, "details": []}
    for rec in rows:
        if rec.get("method") != "投资占验" or rec.get("status") != "pending":
            continue
        report["scanned"] += 1
        timing = rec.get("timing") or {}
        days = timing.get("days")
        reg_date = timing.get("registered_date") or (rec.get("registered_at") or "")[:10]
        if not days or not reg_date:
            report["skipped"] += 1
            report["details"].append(f"{rec['id']} 缺时间窗信息，跳过")
            continue
        try:
            start = _dt.datetime.strptime(reg_date, "%Y-%m-%d").date()
        except ValueError:
            report["skipped"] += 1
            continue
        code, market = timing.get("code"), timing.get("market")
        direction = timing.get("direction", "震荡")
        pct, open_p, close_p, status = _window_pct(code, market, start, days)
        if status == "not_ready":
            report["skipped"] += 1
            report["details"].append(f"{rec['id']} 未到期（交易日不足 {days} 个），跳过")
            continue
        if status == "no_data":
            verdict, actual = "未知", f"无法获取 {code}（{market}）行情数据"
        else:
            verdict = judge_outcome(direction, pct)
            actual = (f"窗口期涨跌 {pct * 100:+.2f}%（期初 {open_p:.2f} → 期末 {close_p:.2f}，"
                      f"口径：±{THRESHOLD * 100:.0f}% 内为横盘）")
        try:
            outcome.fill(rec["id"], actual, [verdict], path=path)
            report["filled"] += 1
            report["details"].append(f"{rec['id']} {code} 回填：{verdict}")
        except ValueError as e:
            report["failed"] += 1
            report["details"].append(f"{rec['id']} 回填失败：{e}")
    return report
