# -*- coding: utf-8 -*-
"""行情数据层。统一入口 get_kline，上层不直接碰 akshare。"""
from data.market_data import get_kline
from data.indicators import data_trend, snapshot
from data.sources import (DataUnavailable, normalize_a_share_code,
                          normalize_etf_code, ROUTER)
from data import cache
