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

# 短线五分档：3日 / 1周(5交易日) / 2周(10) / 1月(21) / 3月(63)
DEFAULT_WINDOWS = ("3d", "1w", "2w", "1m", "3m")

# 矩阵列名（报告顶部一行一档，必须短）
WINDOW_SHORT = {"1d": "1日", "3d": "3日", "1w": "5日（1周）", "2w": "10日（2周）",
                "1m": "1月", "3m": "3月"}


def normalize_market(market):
    s = str(market or "a").strip().lower()
    return _MARKET_ALIAS.get(s, s)


def normalize_window(window):
    s = str(window or "1w").strip().lower()
    return _WINDOW_ALIAS.get(s, s)


def normalize_windows(spec):
    """时间窗列表规范化：接受 "3d,1w,1m" / ["3d","1w"] / None（默认五分档）。"""
    if not spec:
        return list(DEFAULT_WINDOWS)
    parts = ([x for x in str(spec).replace("，", ",").replace("/", ",").split(",")]
             if isinstance(spec, str) else list(spec))
    out = []
    for p in parts:
        p = str(p).strip()
        if not p:
            continue
        w = normalize_window(p)
        if w not in WINDOWS:
            raise ValueError(f"未知时间窗「{p}」，可选：{'/'.join(WINDOWS)}")
        if w not in out:
            out.append(w)
    return out or list(DEFAULT_WINDOWS)


def fingerprint(code, market="a", window="1w", dt=None):
    """起卦指纹：同一输入必然同一哈希，用于确定性起卦与防改口。"""
    dt = dt or _dt.datetime.now()
    payload = {"code": str(code).strip().upper(), "market": normalize_market(market),
               "window": normalize_window(window),
               "time": dt.strftime("%Y-%m-%d %H:%M")}
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _fetch_market_facts(code, market):
    """拉取行情事实锚点。任何失败都返回可用=False，不抛异常、不影响起卦。

    延迟导入 data：with_data=False 或数据层未安装时，touzi 起卦照常运行。
    """
    try:
        from data import get_kline, data_trend
    except Exception as e:  # noqa: BLE001
        return {"可用": False, "原因": f"数据层不可用：{type(e).__name__}: {e}"}
    r = get_kline(code, market, "daily", lookback_days=60)
    if not r["available"] or r["df"] is None or len(r["df"]) < 5:
        return {"可用": False, "来源": r.get("source"),
                "原因": r.get("reason") or "行情数据不足（<5根）"}
    tr = data_trend(r["df"])
    snap = tr.get("snapshot", {})
    ma_state = "缠绕"
    if snap.get("ma5") and snap.get("ma10") and snap.get("ma20"):
        if snap["ma5"] > snap["ma10"] > snap["ma20"]:
            ma_state = "多头"
        elif snap["ma5"] < snap["ma10"] < snap["ma20"]:
            ma_state = "空头"

    def _fmt(p):
        return f"{p * 100:+.2f}%" if p is not None else "—"

    # 同长度回看：每个时间窗回看等长交易日「已发生」涨跌，供矩阵里做事实对照。
    # 这是历史事实，不是预测，也不参与方向裁决。
    closes = [float(x) for x in r["df"]["close"].tolist() if x == x]
    lookback = {}
    for w, (_label, days) in WINDOWS.items():
        lookback[w] = _fmt(closes[-1] / closes[-1 - days] - 1) if len(closes) > days else "—"

    return {
        "可用": True,
        "来源": r.get("source"),
        "数据时间": snap.get("last_date"),
        "当前价": snap.get("last_close"),
        "近5日涨跌": _fmt(snap.get("pct_5d")),
        "近20日涨跌": _fmt(snap.get("pct_20d")),
        "同长度回看": lookback,
        "均线状态": ma_state,
        "数据侧方向": tr.get("direction"),
        "数据侧置信度": tr.get("confidence"),
        "数据侧依据": tr.get("basis", []),
        "降级": r.get("stale", False),
        "原因": r.get("reason"),
    }


def cast(code, market="a", window="1w", dt=None, mode="auto", seed=None, with_data=False):
    """起盘。返回梅花 + 六爻两副盘（六爻问事固定为「求财」，用神取妻财）。

    mode=auto：确定性起卦，同输入同卦；
    mode=coin：六爻铜钱真随机，seed 随盘面保存，可重放；
    with_data=True：注入行情事实锚点（真实K线 + 数据侧方向），失败自动降级。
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

    result = {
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
    if with_data:
        result["行情事实"] = _fetch_market_facts(code, market)
    return result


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


# —— 时家五术：只以「占时」立盘，不含标的信息 ——
SHIJIA_METHODS = ("小六壬", "大六壬", "奇门", "金口诀", "择日")


def _trading_days(dt, n):
    """占时之后的 n 个交易日（周末跳过；不含节假日，与 WINDOWS 的刻度口径一致）。"""
    out, d, got = [], dt, 0
    while got < n:
        d = d + _dt.timedelta(days=1)
        if d.weekday() >= 5:
            continue
        out.append({"日期": d.strftime("%Y-%m-%d"), "日": d.strftime("%m-%d"),
                    "星期": "一二三四五六日"[d.weekday()]})
        got += 1
    return out


def _zeri_days(dt, n=5):
    """逐日取建除十二神与黄道黑道（择日·日级宜忌）。"""
    from pan import zeri
    out = []
    for x in _trading_days(dt, n):
        y, m, d = (int(v) for v in x["日期"].split("-"))
        out.append({**x, "建除": zeri.get_jian_chu(y, m, d),
                    "黄道": zeri.get_huang_dao(y, m, d)})
    return out


def cast_shijia(dt=None, difen=None):
    """起时家五术（小六壬 / 大六壬 / 奇门 / 金口诀 / 择日），供投资占验做当下气机的横向印证。

    为什么五术只起一次、不按窗重起
    ------------------------------
    这五术的盘由「占时」（金口诀另加地分）决定，不含标的与周期。同一占时必然同盘：
    若为每个时间窗改一次时间再起，等于事后篡改起课时刻去凑结果，属自欺，也破坏可复现性。
    故五术在占时上各起一盘，再按「取象分工」映射到对应时间窗（映射见 judge.touzi.SHIJIA）。
    """
    from pan import liuren, qimen, jinkoujue, xiaoliuren
    import contextlib
    import io

    dt = dt or _dt.datetime.now()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):   # 四术起盘函数会打印，编排时旁路掉
        xlr = xiaoliuren.cast_detail(dt)
        lr = liuren.cast(dt)
        qm = qimen.cast(dt)
        jk = jinkoujue.cast(dt, difen)
    return {"占时": dt.strftime("%Y-%m-%d %H:%M"),
            "小六壬": xlr, "大六壬": lr, "奇门": qm, "金口诀": jk,
            "择日": _zeri_days(dt, 5)}


def cast_multi(code, market="a", windows=None, dt=None, mode="auto", seed=None,
               with_data=False):
    """多窗起盘：一窗一卦（六爻＋梅花各自独立起卦），另加时家四术一盘。

    · 窗口默认 3d/1w/2w/1m/3m（短线五分档），可用 "--windows 3d,1w,1m" 自定；
    · 每窗指纹含窗口名，故同标的同占时下、不同窗口必得不同卦（一窗一卦）；
    · 铜钱模式多窗时按 seed+序号 逐窗递增，保证可重放且窗间不同卦。
    """
    dt = dt or _dt.datetime.now()
    market = normalize_market(market)
    ws = normalize_windows(windows)
    code = str(code).strip()
    pans = []
    import contextlib
    import io

    buf = io.StringIO()
    for i, w in enumerate(ws):
        s = None
        if mode == "coin" and seed is not None:
            s = int(seed) + i
        with contextlib.redirect_stdout(buf):   # 五窗齐排会打印十副盘，编排时旁路，摘要另给
            pans.append(cast(code, market, w, dt, mode=mode, seed=s, with_data=with_data))
    first = pans[0]["input"]
    return {
        "输入": {"标的": code, "市场": market, "市场名": first["市场名"],
                 "占时": first["占时"], "模式": mode,
                 "时间窗": ws, "窗口数": len(ws),
                 "时间窗名": [WINDOWS[w][0] for w in ws],
                 "交易日数": [WINDOWS[w][1] for w in ws]},
        "窗口": pans,
        "时家": cast_shijia(dt),
    }


def pan_fact_multi(multi):
    """多窗盘面事实层（schema=touzi-multi-panfact-v1）。

    只出排盘事实；确定性标注与 limitation 属断法层，由 judge.touzi.pan_fact_multi 补齐。
    """
    sj = multi["时家"]
    return {
        "schema": "touzi-multi-panfact-v1",
        "输入": multi["输入"],
        "窗口": [{"时间窗": p["input"]["时间窗"], "时间窗名": p["input"]["时间窗名"],
                  "盘面": pan_fact(p)} for p in multi["窗口"]],
        "时家": {
            "占时": sj["占时"],
            "小六壬": sj["小六壬"],
            "大六壬": {k: v for k, v in sj["大六壬"].items() if not k.startswith("_")},
            "奇门": {k: v for k, v in (sj["奇门"].get("時家奇門") or {}).items()},
            "金口诀": {k: v for k, v in sj["金口诀"].items() if not k.startswith("_")},
        },
    }
