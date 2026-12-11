# -*- coding: utf-8 -*-
"""投资占验起盘：按「标的 + 市场 + 时间窗 + 占时」确定性起卦，或铜钱摇卦。

为什么用指纹起卦
----------------
若只用占时起卦，同一时刻问三只标的会得到同一个卦——等于一卦套多票。
本模块把输入规范化后取 sha256 作起卦种子，保证：

  · 同一标的、市场、时间窗、占时 → 同卦（可复现、可回归、防反复占改口）
  · 不同标的或不同周期 → 不同卦（一标的一卦、一窗一卦）

铜钱模式用真随机（系统熵源），seed 会随盘面保存，可 --seed 重放。
"""
import datetime as _dt
import hashlib
import json
import random

from pan import liuyao
from pan import meihua

MARKETS = {"a": "A股个股", "etf": "指数/ETF基金", "gold": "黄金/大宗商品",
           "crypto": "加密资产", "overseas": "海外市场"}

_MARKET_ALIAS = {
    "a": "a", "a股": "a", "股票": "a", "个股": "a", "同花顺": "a",
    "etf": "etf", "基金": "etf", "指数": "etf", "支付宝基金": "etf",
    "gold": "gold", "黄金": "gold", "大宗": "gold", "商品": "gold", "原油": "gold",
    "crypto": "crypto", "加密": "crypto", "btc": "crypto", "比特币": "crypto",
    "overseas": "overseas", "海外": "overseas", "美股": "overseas",
}

# 时间窗：交易日数用于应期节点折算（不含节假日，只作推演刻度）
WINDOWS = {"1d": ("未来1个交易日", 1), "3d": ("未来3个交易日", 3),
           "1w": ("未来1周", 5), "2w": ("未来2周", 10),
           "1m": ("未来1个月", 21), "3m": ("未来3个月", 63)}

_WINDOW_ALIAS = {"1天": "1d", "一天": "1d", "3天": "3d", "三天": "3d",
                 "1周": "1w", "一周": "1w", "2周": "2w", "两周": "2w",
                 "1月": "1m", "一个月": "1m", "3月": "3m", "三个月": "3m"}


def normalize_market(market):
    s = str(market or "a").strip().lower()
    return _MARKET_ALIAS.get(s, s)


def normalize_window(window):
    s = str(window or "1w").strip().lower()
    return _WINDOW_ALIAS.get(s, s)


def fingerprint(code, market="a", window="1w", dt=None):
    """起卦指纹：同一输入必然同一哈希，用于确定性起卦与防改口。"""
    dt = dt or _dt.datetime.now()
    payload = {"code": str(code).strip().upper(), "market": normalize_market(market),
               "window": normalize_window(window),
               "time": dt.strftime("%Y-%m-%d %H:%M")}
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def cast(code, market="a", window="1w", dt=None, mode="auto", seed=None):
    """起盘。返回梅花 + 六爻两副盘（六爻问事固定为「求财」，用神取妻财）。

    mode=auto：确定性起卦，同输入同卦；
    mode=coin：六爻铜钱真随机，seed 随盘面保存，可重放。
    """
    dt = dt or _dt.datetime.now()
    market, window = normalize_market(market), normalize_window(window)
    if market not in MARKETS:
        raise ValueError(f"未知市场「{market}」，可选：{'/'.join(MARKETS)}")
    if window not in WINDOWS:
        raise ValueError(f"未知时间窗「{window}」，可选：{'/'.join(WINDOWS)}")
    code = str(code).strip()
    fp = fingerprint(code, market, window, dt)

    # 梅花：指纹前两段作数字起卦（月令按占时取，保证 --time 可重放）
    a, b = int(fp[:8], 16), int(fp[8:16], 16)
    mei = meihua.cast_num_dt([a, b], dt)

    # 六爻：确定性模式用指纹第三段作 seed；铜钱模式用系统熵源并记录 seed
    if mode == "coin":
        s = seed if seed is not None else random.SystemRandom().randint(1, 2 ** 31)
        mode_note = "铜钱摇卦（真随机，seed 可重放）"
    else:
        s = seed if seed is not None else int(fp[16:24], 16) % (2 ** 31)
        mode_note = "确定性起卦（标的+市场+时间窗+占时指纹）"
    ben, bian, dong, r = liuyao.cast(dt, "求财", s)

    return {
        "input": {"标的": code, "市场": market, "市场名": MARKETS[market],
                  "时间窗": window, "时间窗名": WINDOWS[window][0],
                  "交易日数": WINDOWS[window][1],
                  "占时": dt.strftime("%Y-%m-%d %H:%M"), "模式": mode},
        "fingerprint": fp,
        "起卦方式": mode_note,
        "seed": s,
        "梅花": mei,
        "六爻": {"本卦": ben, "变卦": bian, "动爻": dong, "盘": r},
    }


def pan_fact(pan):
    """盘面事实层 JSON（schema=touzi-panfact-v1，机读，与散文并存）。

    只出事实，不挂确定性/limitation 标注——那些属断法层，由 judge.touzi.pan_fact 补齐。
    """
    liu = pan["六爻"]
    return {
        "schema": "touzi-panfact-v1",
        "输入": pan["input"],
        "指纹": pan["fingerprint"],
        "起卦方式": pan["起卦方式"],
        "seed": pan["seed"],
        "梅花": meihua.pan_json(pan["梅花"]),
        "六爻": liuyao.pan_json(liu["本卦"], liu["变卦"], liu["动爻"], liu["盘"], "求财"),
    }
