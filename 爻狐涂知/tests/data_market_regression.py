# -*- coding: utf-8 -*-
"""行情数据层回归：symbol 补全 / 列标准化 / 路由 / 缓存命中 / 失败降级 / 离线模式。

全程 mock，不打真实网络（避免 CI 触发 akshare 限流）。
"""
import datetime as dt
import os
import sys
import tempfile
from unittest.mock import patch

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "scripts", "libs"))

from data import market_data, sources, cache  # noqa: E402

CHECKS = []


def ok(name, cond, detail=""):
    CHECKS.append(bool(cond))
    print(("  ✓ " if cond else "  ✗ ") + name + (f"  {detail}" if detail and not cond else ""))


def _make_df(rows=10, cols=None):
    """构造假 K 线（新浪英文列名）。"""
    cols = cols or ["date", "open", "high", "low", "close", "volume"]
    data = {c: [] for c in cols}
    base = dt.datetime(2026, 12, 1)
    for i in range(rows):
        data["date"].append((base + dt.timedelta(days=i)).strftime("%Y-%m-%d"))
        data["open"].append(100 + i)
        data["high"].append(101 + i)
        data["low"].append(99 + i)
        data["close"].append(100.5 + i)
        data["volume"].append(1000 + i * 10)
        for c in cols:
            if c not in ("date", "open", "high", "low", "close", "volume"):
                data[c].append(0)
    return pd.DataFrame(data)


def main():
    # 用临时缓存目录，不污染真实缓存
    tmp = tempfile.mkdtemp(prefix="yaohu_market_test_")
    os.environ["YAOHU_CACHE"] = tmp
    os.environ.pop("YAOHU_OFFLINE", None)
    # 重载 cache 模块的常量（它在 import 时读环境变量）
    import importlib
    importlib.reload(cache)
    importlib.reload(market_data)

    print("[1/6] symbol 补全")
    ok("600519→sh600519", sources.normalize_a_share_code("600519") == "sh600519")
    ok("000001→sz000001", sources.normalize_a_share_code("000001") == "sz000001")
    ok("300750→sz300750", sources.normalize_a_share_code("300750") == "sz300750")
    ok("518880→sh518880", sources.normalize_etf_code("518880") == "sh518880")
    ok("已带前缀不变", sources.normalize_a_share_code("sz000001") == "sz000001")

    print("[2/6] 列标准化（新浪英文 / 东财中文 / 黄金基准价）")
    df_sina = _make_df()
    std = sources._standardize(df_sina, "sina", "stock")
    ok("新浪列标准化含 date/close", list(std.columns[:6]) == sources.COLS)
    ok("标准化后行数一致", len(std) == 10)
    ok("close 非空", std["close"].notna().all())
    # 东财中文列名
    df_em = pd.DataFrame({
        "日期": ["2026-12-01", "2026-12-02"],
        "开盘": [10, 11], "收盘": [10.5, 11.5], "最高": [11, 12], "最低": [9, 10],
        "成交量": [100, 200],
    })
    std_em = sources._standardize(df_em, "em", "stock")
    ok("东财中文列映射 close", list(std_em["close"]) == [10.5, 11.5])
    # 黄金基准价
    df_gold = pd.DataFrame({"交易时间": ["2026-12-01", "2026-12-02"],
                            "晚盘价": [800, 805], "早盘价": [801, 806]})
    std_gold = sources._standardize(df_gold, "sge", "gold")
    ok("黄金基准价→close", list(std_gold["close"]) == [801, 806])

    print("[3/6] 未接入市场路由返回不可用")
    r = market_data.get_kline("BTC", "crypto")
    ok("crypto 无数据源 available=False", r["available"] is False)
    ok("crypto reason 含说明", "暂无行情数据源" in (r["reason"] or ""))

    print("[4/6] 缓存命中跳过网络")
    fake = _make_df()
    cache.save(fake, "600519", "a", "daily")

    def _boom(*a, **k):
        raise AssertionError("缓存命中时不应调用网络")
    with patch.dict("data.market_data.sources.ROUTER", {"a": _boom}):
        r = market_data.get_kline("600519", "a", "daily")
    ok("缓存命中 available=True", r["available"] is True)
    ok("缓存命中 source=cache", r["source"] == "cache")

    print("[5/6] 联网失败降级过期缓存")
    # 让缓存过期
    import time
    csv_p, meta_p = cache._paths("600519", "a", "daily")
    with open(meta_p, "w", encoding="utf-8") as f:
        import json
        json.dump({"fetched_at": time.time() - 99999, "rows": 10}, f)

    def _fail(*a, **k):
        raise sources.DataUnavailable("模拟限流")
    with patch.dict("data.market_data.sources.ROUTER", {"a": _fail}):
        r = market_data.get_kline("600519", "a", "daily")
    ok("失败降级 available=True", r["available"] is True)
    ok("失败降级 source=stale-cache", r["source"] == "stale-cache")
    ok("失败降级 stale=True", r["stale"] is True)

    print("[6/6] 离线模式 + 无缓存不可用")
    os.environ["YAOHU_OFFLINE"] = "1"
    importlib.reload(market_data)
    # 离线 + 有过期缓存 → 返回
    r = market_data.get_kline("600519", "a", "daily")
    ok("离线有缓存 available=True", r["available"] is True)
    ok("离线标记 offline=True", r["offline"] is True)
    # 离线 + 无缓存 → 不可用，且不调网络
    with patch.dict("data.market_data.sources.ROUTER", {"a": _boom}):
        r2 = market_data.get_kline("000001", "a", "daily")
    ok("离线无缓存 available=False", r2["available"] is False)

    os.environ.pop("YAOHU_OFFLINE", None)
    importlib.reload(market_data)

    # 清理
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)

    n = len(CHECKS)
    passed = sum(CHECKS)
    print(f"\n数据层回归：{passed}/{n} 通过")
    if passed != n:
        sys.exit(1)


if __name__ == "__main__":
    main()
