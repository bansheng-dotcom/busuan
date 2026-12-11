# -*- coding: utf-8 -*-
"""后验回填回归：四态判定 + 按交易日定位窗口（含跨周末）+ 未到期/无数据降级。

全部 mock 行情，不打真实网络。
"""
import datetime as dt
import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "scripts", "libs"))

from data import backtest  # noqa: E402

CHECKS = []


def ok(name, cond, detail=""):
    CHECKS.append(bool(cond))
    print(("  ✓ " if cond else "  ✗ ") + name + (f"  {detail}" if detail and not cond else ""))


def _mock_kline(dates, closes, available=True):
    """构造 get_kline 返回值。"""
    if not available:
        return {"available": False, "df": None}
    df = pd.DataFrame({"date": [pd.Timestamp(d) for d in dates], "close": closes})
    return {"available": True, "df": df}


def main():
    print("[1/3] 四态判定（judge_outcome）")
    ok("偏涨 +2% → 命中", backtest.judge_outcome("偏涨", 0.02) == "命中")
    ok("偏涨 -2% → 未命中", backtest.judge_outcome("偏涨", -0.02) == "未命中")
    ok("偏涨 +0.5% → 部分命中", backtest.judge_outcome("偏涨", 0.005) == "部分命中")
    ok("偏涨 -0.5% → 部分命中", backtest.judge_outcome("偏涨", -0.005) == "部分命中")
    ok("偏跌 -2% → 命中", backtest.judge_outcome("偏跌", -0.02) == "命中")
    ok("偏跌 +2% → 未命中", backtest.judge_outcome("偏跌", 0.02) == "未命中")
    ok("震荡 +0.5% → 命中", backtest.judge_outcome("震荡", 0.005) == "命中")
    ok("震荡 +2% → 未命中", backtest.judge_outcome("震荡", 0.02) == "未命中")

    print("[2/3] 按交易日定位窗口（跨周末，不按日历日）")
    # 2026-11-20 周五 → 11-23 周一（跨周末）。1 个交易日窗口应取 11-20 与 11-23 两收盘。
    dates = ["2026-11-18", "2026-11-19", "2026-11-20",
             "2026-11-23", "2026-11-24", "2026-11-25"]
    closes = [10.0, 10.0, 10.0, 9.0, 9.0, 9.0]
    backtest.get_kline = lambda *a, **k: _mock_kline(dates, closes)
    pct, op, cp, status = backtest._window_pct("600519", "a", dt.date(2026, 11, 20), 1)
    ok("跨周末 1d 能取到数据", status == "ok", f"status={status}")
    ok("期初=11-20 收盘 10.0", op == 10.0, f"op={op}")
    ok("期末=11-23 收盘 9.0", cp == 9.0, f"cp={cp}")
    ok("涨跌幅 -10%", abs(pct - (-0.10)) < 1e-9, f"pct={pct}")

    print("[3/3] 未到期 / 无数据 降级")
    # 交易日不足 5 个（只有 3 根），5 交易日窗口应判 not_ready
    backtest.get_kline = lambda *a, **k: _mock_kline(dates[:3], closes[:3])
    _, _, _, st = backtest._window_pct("600519", "a", dt.date(2026, 11, 18), 5)
    ok("交易日不足 → not_ready", st == "not_ready", f"status={st}")
    # 行情不可用
    backtest.get_kline = lambda *a, **k: _mock_kline([], [], available=False)
    _, _, _, st = backtest._window_pct("600519", "a", dt.date(2026, 11, 18), 1)
    ok("无行情 → no_data", st == "no_data", f"status={st}")

    n = len(CHECKS)
    passed = sum(CHECKS)
    print(f"\n后验回填回归：{passed}/{n} 通过")
    if passed != n:
        sys.exit(1)


if __name__ == "__main__":
    main()
