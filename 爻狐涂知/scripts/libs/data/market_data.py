# -*- coding: utf-8 -*-
"""行情数据统一入口。上层（投资占起盘/后验）只依赖 get_kline。

流程：缓存命中 → 返回；否则联网拉取 → 写缓存 → 返回；
      联网失败 → 用过期缓存降级；离线模式 → 只用缓存。
所有失败都返回 available=False 的结构，**不抛异常**，让上层降级为纯术数。
"""
import os
import time

from data import cache
from data import sources

_OFFLINE = os.environ.get("YAHOO_OFFLINE") or os.environ.get("YAOHU_OFFLINE") == "1"


def get_kline(code, market, period="daily", lookback_days=60):
    """获取标的 K 线。

    返回 dict：
      df         DataFrame（标准化列，含 date/open/high/low/close/volume/source/kind）或 None
      available  bool
      source     数据来源标记：sina/em/sge/cache/stale-cache 或 None
      fetched_at 缓存时间戳或 None
      stale      是否用了过期缓存（降级）
      offline    是否离线模式
      reason     不可用时的原因说明
    """
    result = {"df": None, "available": False, "source": None,
              "fetched_at": None, "stale": False, "offline": _OFFLINE, "reason": None}

    # 1. 未缓存的市场直接返回不可用
    if market not in sources.ROUTER:
        result["reason"] = f"市场「{market}」暂无行情数据源（已接入：a/etf/gold）"
        return result

    # 2. 缓存命中（未过期）
    df, meta = cache.load(code, market, period)
    if df is not None and len(df) > 0:
        result.update({"df": df, "available": True, "source": "cache",
                       "fetched_at": meta.get("fetched_at")})
        return result

    # 3. 离线模式：不联网，尝试过期缓存降级
    if _OFFLINE:
        df2, meta2 = cache.load_any(code, market, period)
        if df2 is not None and len(df2) > 0:
            result.update({"df": df2, "available": True, "source": "stale-cache",
                           "fetched_at": meta2.get("fetched_at"), "stale": True,
                           "reason": "离线模式，使用本地缓存（可能过期）"})
            return result
        result["reason"] = "离线模式且无本地缓存"
        return result

    # 4. 联网拉取
    try:
        fetcher = sources.ROUTER[market]
        df = fetcher(code, lookback_days=lookback_days)
    except sources.DataUnavailable as e:
        # 联网失败：用过期缓存降级
        df2, meta2 = cache.load_any(code, market, period)
        if df2 is not None and len(df2) > 0:
            result.update({"df": df2, "available": True, "source": "stale-cache",
                           "fetched_at": meta2.get("fetched_at"), "stale": True,
                           "reason": f"联网拉取失败，降级用本地缓存（{e}）"})
            return result
        result["reason"] = f"联网拉取失败且无缓存：{e}"
        return result

    if df is None or len(df) == 0:
        result["reason"] = "数据源返回空"
        return result

    # 5. 写缓存并返回
    try:
        cache.save(df, code, market, period)
    except Exception:  # noqa: BLE001 — 缓存写失败不影响返回
        pass
    result.update({"df": df, "available": True,
                   "source": str(df.get("source", "?").iloc[0]) if len(df) else "?",
                   "fetched_at": time.time()})
    return result
