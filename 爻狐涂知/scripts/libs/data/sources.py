# -*- coding: utf-8 -*-
"""行情数据源适配（akshare）。集中封装，接口改名/限流只改这一处。

设计原则
--------
* 延迟导入 akshare：本模块可在未安装 akshare 时被 import，仅调用时报 DataUnavailable。
* 所有异常归一化为 DataUnavailable：接口失效 / 限流 / 网络失败 / 空数据。
* 默认走新浪源（东方财富限流时不中断），东财作备用依次探测。
* 返回标准化 DataFrame：列固定 [date, open, high, low, close, volume]，date 升序。
"""
import datetime as _dt

COLS = ["date", "open", "high", "low", "close", "volume"]


class DataUnavailable(Exception):
    """行情数据不可用：接口失效 / 限流 / 网络失败 / 无缓存。"""


# ---------- symbol 规范化 ----------

def normalize_a_share_code(code):
    """A 股代码补交易所前缀：6→sh，0/3→sz，8/4→bj。已带前缀则原样返回。"""
    c = str(code).strip().lower()
    if c.startswith(("sh", "sz", "bj")):
        return c
    if c.startswith("6"):
        return "sh" + c
    if c.startswith(("0", "3")):
        return "sz" + c
    if c.startswith(("8", "4")):
        return "bj" + c
    return "sh" + c


def normalize_etf_code(code):
    """ETF 代码补前缀：5 开头→sh，1 开头→sz。"""
    c = str(code).strip().lower()
    if c.startswith(("sh", "sz")):
        return c
    if c.startswith("5"):
        return "sh" + c
    if c.startswith("1"):
        return "sz" + c
    return "sh" + c


# ---------- 内部工具 ----------

def _date_window(lookback_days):
    end = _dt.datetime.now()
    start = end - _dt.timedelta(days=lookback_days + 30)  # 多取含节假日/停牌
    return start.strftime("%Y%m%d"), end.strftime("%Y%m%d")


def _try(fn):
    try:
        return fn()
    except DataUnavailable:
        raise
    except Exception as e:  # noqa: BLE001 — 归一化所有源异常
        raise DataUnavailable(f"{type(e).__name__}: {e}") from e


def _try_multi(sources):
    """依次尝试多个源函数，第一个成功返回 (df, source_name)；全失败抛 DataUnavailable。"""
    errs = []
    for fn in sources:
        try:
            df, src = _try(fn)
            return df, src
        except DataUnavailable as e:
            errs.append(f"{getattr(fn, '__name__', '?')}: {e}")
    raise DataUnavailable("所有数据源均不可用 — " + " | ".join(errs))


def _standardize(df, source, kind):
    """把各源各异的列名统一为 COLS，date 转 datetime 升序，close 为空的行剔除。"""
    import pandas as pd
    if df is None or len(df) == 0:
        raise DataUnavailable(f"{source} 返回空数据")
    out = pd.DataFrame()
    cols = {str(c).lower(): c for c in df.columns}
    # date 列映射
    for cand in ("date", "日期", "交易时间", "净值日期"):
        if cand in cols:
            out["date"] = pd.to_datetime(df[cols[cand]], errors="coerce")
            break
    # OHLCV 映射（东财中文列名 / 新浪英文列名 / 场外基金净值）
    _map = {
        "open": ("open", "开盘"),
        "high": ("high", "最高"),
        "low": ("low", "最低"),
        "close": ("close", "收盘", "单位净值"),
        "volume": ("volume", "成交量"),
    }
    for dst, cands in _map.items():
        for cand in cands:
            if cand in cols:
                out[dst] = pd.to_numeric(df[cols[cand]], errors="coerce")
                break
        else:
            out[dst] = pd.NA
    # 黄金现货无 OHLC：用基准价作 close
    if kind == "gold" and out["close"].isna().all():
        for cand in ("早盘价", "晚盘价"):
            if cand in cols:
                out["close"] = pd.to_numeric(df[cols[cand]], errors="coerce")
                break
    out = out.dropna(subset=["date", "close"])
    out = out.sort_values("date").drop_duplicates(subset=["date"]).reset_index(drop=True)
    out["source"] = source
    out["kind"] = kind
    return out[COLS + ["source", "kind"]]


# ---------- 对外 fetch 接口 ----------

def fetch_a_share(code, lookback_days=60):
    """A 股日线。主源新浪，备源东财。"""
    import akshare as ak
    sym = normalize_a_share_code(code)
    raw = str(code).strip()
    s, e = _date_window(lookback_days)

    def _sina():
        return ak.stock_zh_a_hist_sina(
            symbol=sym, period="daily", start_date=s, end_date=e, adjust=""), "sina"

    def _em():
        return ak.stock_zh_a_hist_em(
            symbol=raw, period="daily", start_date=s, end_date=e, adjust="qfq"), "em"

    df, src = _try_multi([_sina, _em])
    return _standardize(df, src, kind="stock")


def fetch_etf(code, lookback_days=60):
    """ETF / 场外基金日线。主源新浪场内 ETF，备源东财 ETF，末位兜底场外基金净值。"""
    import akshare as ak
    sym = normalize_etf_code(code)
    raw = str(code).strip()
    s, e = _date_window(lookback_days)

    def _sina():
        # fund_etf_hist_sina 部分版本不接受日期参数，拉全量后本地截断
        return ak.fund_etf_hist_sina(symbol=sym), "sina"

    def _em():
        return ak.fund_etf_hist_em(
            symbol=raw, period="daily", start_date=s, end_date=e, adjust="qfq"), "em"

    def _fund_nav():
        # 场外基金（如 018734）没有场内 K 线，新浪 ETF 接口会直接失败；
        # 用东财「单位净值走势」兜底，只给净值序列（无 OHLC/成交量）
        return ak.fund_open_fund_info_em(symbol=raw, indicator="单位净值走势"), "em-fund"

    # 逐源「拉取 + 标准化」一起试：新浪对场外基金会返回空表而不报错，
    # 必须在校验通过后才算命中，否则兜底的净值通道永远轮不到。
    import pandas as pd
    errs = []
    for fn in (_sina, _em, _fund_nav):
        try:
            df, src = _try(fn)
            std = _standardize(df, src, kind="etf")
            cutoff = pd.Timestamp.now() - pd.Timedelta(days=lookback_days + 30)
            return std[std["date"] >= cutoff].reset_index(drop=True)
        except DataUnavailable as e:
            errs.append(f"{fn.__name__}: {e}")
    raise DataUnavailable("所有数据源均不可用 — " + " | ".join(errs))


def fetch_gold(code=None, lookback_days=60):
    """黄金现货（上海金基准价）。code 仅作记录，接口无 symbol。"""
    import akshare as ak
    import pandas as pd

    def _sge():
        return ak.spot_golden_benchmark_sge(), "sge"

    df, src = _try_multi([_sge])
    std = _standardize(df, src, kind="gold")
    cutoff = pd.Timestamp.now() - pd.Timedelta(days=lookback_days + 30)
    std = std[std["date"] >= cutoff].reset_index(drop=True)
    return std


ROUTER = {
    "a": fetch_a_share,
    "etf": fetch_etf,
    "gold": fetch_gold,
    # 其他市场暂未接入数据源，调用时由上层返回 DataUnavailable
}
