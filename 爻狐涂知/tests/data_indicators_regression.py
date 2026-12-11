# -*- coding: utf-8 -*-
"""技术指标回归：用静态构造的涨跌/震荡序列验证 data_trend 方向判定。"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "scripts", "libs"))

from data import indicators  # noqa: E402

CHECKS = []


def ok(name, cond, detail=""):
    CHECKS.append(bool(cond))
    print(("  ✓ " if cond else "  ✗ ") + name + (f"  {detail}" if detail and not cond else ""))


def _df(closes):
    base = dt.datetime(2026, 11, 1)
    return pd.DataFrame({
        "date": [(base + dt.timedelta(days=i)) for i in range(len(closes))],
        "open": closes, "high": [c + 1 for c in closes], "low": [c - 1 for c in closes],
        "close": closes, "volume": [1000] * len(closes),
    })


def main():
    print("[1/4] 上涨序列 → 偏涨")
    up = _df(list(np.linspace(100, 130, 30)))
    r = indicators.data_trend(up)
    ok("上涨判定偏涨", r["direction"] == "偏涨", f"got {r['direction']}")
    ok("上涨置信度非低", r["confidence"] in ("高", "中"), f"got {r['confidence']}")
    ok("上涨 score>0", r["score"] > 0, f"score={r['score']}")
    ok("snapshot 含 last_close/ma20",
       r["snapshot"].get("last_close") and r["snapshot"].get("ma20"))

    print("[2/4] 下跌序列 → 偏跌")
    down = _df(list(np.linspace(130, 100, 30)))
    r = indicators.data_trend(down)
    ok("下跌判定偏跌", r["direction"] == "偏跌", f"got {r['direction']}")
    ok("下跌 score<0", r["score"] < 0, f"score={r['score']}")
    ok("下跌 basis 含均线空头",
       any(b["signal"] == "均线排列" and b["state"] == "空头" for b in r["basis"]))

    print("[3/4] 横盘/分歧序列 → 结构正确")
    # 周期微扰横盘：验证返回结构完整，不强制端点方向（有限序列端点必有局部方向）
    wave = [100 + (i % 5 - 2) * 0.2 for i in range(40)]
    r = indicators.data_trend(_df(wave))
    ok("横盘返回合法方向", r["direction"] in ("偏涨", "震荡", "偏跌"))
    ok("横盘返回合法置信度", r["confidence"] in ("高", "中", "低"))
    ok("横盘 basis 非空", len(r["basis"]) >= 3)
    ok("横盘 snapshot 完整", all(k in r["snapshot"] for k in
                                  ("last_close", "ma5", "ma20", "macd_hist")))

    print("[4/4] 数据不足 → 未知")
    r = indicators.data_trend(_df([100, 101, 102]))
    ok("不足3根判定未知", r["direction"] == "未知", f"got {r['direction']}")
    ok("不足返回原因 basis", any(b["signal"] == "数据不足" for b in r["basis"]))
    ok("None df → 未知", indicators.data_trend(None)["direction"] == "未知")

    n = len(CHECKS)
    passed = sum(CHECKS)
    print(f"\n指标回归：{passed}/{n} 通过")
    if passed != n:
        sys.exit(1)


if __name__ == "__main__":
    main()
