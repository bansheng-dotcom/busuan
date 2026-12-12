# -*- coding: utf-8 -*-
"""三术独立通道 · 事件级前事反推 + 后事预测（Phase 4 · 批次 4B）。

方向（用户确认）：八字 / 紫微 / 七政是三条独立并行通道，各自做前事反推 + 后事预测，
不融合为单一结论。本模块把 Phase 1–3 的引擎（原局取象 → 规则匹配 → 共振裁决 → 取象细化）
按术法隔离（art 参数）封装为「扫年份 → 每术法独立产出事件标签」的通道。

纪律：
  - 每通道只跑本术法规则（match_rules(art=...)）与本术法取象链（adjudicate(art=...)），
    不跨术叠加；
  - 前事 = 出生年 ~ 今年（含），后事 = 今年+1 ~ 今年+future_years；
  - 每年 build_facts 一次，三术法共享同一份盘面 facts（性能 + 一致性）；
  - 纯确定性：同输入多次运行字节级一致（无随机 / 无外部调用）。

兼容：qianshi.all_qianshi（旧基线，回测对照）保持不动；本模块是新增的事件级输出。
"""
import os
import sys
import io
import contextlib
import datetime

# 让本模块可独立运行（直接 python channel.py 时把 scripts/libs 加入 path）
_LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
if os.path.abspath(_LIB) not in sys.path:
    sys.path.insert(0, os.path.abspath(_LIB))

from judge import event_rules
from judge import adjudicator
from judge import refiner

ARTS = event_rules.ARTS  # ("八字", "紫微", "七政")
_TOP_N = 3
_FUTURE_YEARS = 10


def _this_year():
    return datetime.datetime.now().year


def _scan(y, mo, d, hour, gender, years, arts, top_n, lon=None):
    """扫给定年份列表，返回 {art: [{year, 候选, 裁决, 细化}, ...]}。

    每年 build_facts 一次（吞掉排盘 print），三术法共享 facts，各自按 art 隔离匹配/裁决/细化。
    年份列表内部按升序处理（调用方保证），展示层不再反转。
    lon 透传给 build_facts（七政排盘经度，best-effort；None 走默认）。
    """
    r = refiner.get_default_refiner()
    out = {art: [] for art in arts}
    for yr in years:
        with contextlib.redirect_stdout(io.StringIO()):
            facts = event_rules.build_facts(y, mo, d, hour, gender, yr, lon=lon)
        for art in arts:
            cands = event_rules.match_rules(facts, art=art)
            adj = adjudicator.adjudicate(cands, facts, art=art)
            refined = r.refine(adj, facts, top_n=top_n)
            out[art].append({
                "year": yr,
                "候选": cands,
                "裁决": adj,
                "细化": refined,
            })
    return out


def run_channel(art, y, mo, d, hour, gender, lon=None,
                start=None, end=None, future_years=_FUTURE_YEARS, top_n=_TOP_N):
    """单术法通道：前事（start~今年）+ 后事（今年+1~今年+future_years）。

    start/end 可覆盖前事扫描范围（默认 出生年~今年）；用于自检或限定区间。
    """
    if art not in ARTS:
        raise ValueError(f"未知术法 {art}，合法值：{ARTS}")
    this_year = _this_year()
    past_years = list(range(start if start is not None else y,
                            (end if end is not None else this_year) + 1))
    future_years_list = list(range(this_year + 1, this_year + future_years + 1))
    scanned = _scan(y, mo, d, hour, gender, past_years + future_years_list, [art], top_n, lon=lon)
    return {
        "术法": art,
        "前事": scanned[art][:len(past_years)],
        "后事": scanned[art][len(past_years):],
    }


def all_channels(y, mo, d, hour, gender, lon=None,
                 start=None, end=None, future_years=_FUTURE_YEARS, top_n=_TOP_N):
    """三术并列：八字 / 紫微 / 七政 各通道独立产出前事 + 后事（事件级）。

    不融合：三通道各自独立，分歧不强行合并。每年 build_facts 一次，三术共享。
    """
    this_year = _this_year()
    past_years = list(range(start if start is not None else y,
                            (end if end is not None else this_year) + 1))
    future_years_list = list(range(this_year + 1, this_year + future_years + 1))
    scanned = _scan(y, mo, d, hour, gender, past_years + future_years_list, ARTS, top_n, lon=lon)
    n_past = len(past_years)
    channels = {}
    for art in ARTS:
        channels[art] = {
            "术法": art,
            "前事": scanned[art][:n_past],
            "后事": scanned[art][n_past:],
        }
    return {
        "出生": f"{y}-{mo:02d}-{d:02d} {hour:02d}时",
        "性别": "男" if gender else "女",
        "今年": this_year,
        "前事范围": [past_years[0] if past_years else None, past_years[-1] if past_years else None],
        "后事范围": [future_years_list[0] if future_years_list else None,
                     future_years_list[-1] if future_years_list else None],
        "通道": channels,
    }


def _year_events(yr_item, by):
    """从某年结果提取展示用的 (标签, 共振强度) 列表（按裁决排序，Top-N）。"""
    out = []
    for r in yr_item["裁决"]:
        out.append((r["二级标签"], r["共振强度"], r["分歧"]))
    return out


def _format_channel_block(ch, by):
    art = ch["术法"]
    lines = [f"──── {art}通道 ────"]
    past_hit = [it for it in ch["前事"] if it["细化"].get("labels")]
    future_hit = [it for it in ch["后事"] if it["细化"].get("labels")]
    if not past_hit and not future_hit:
        lines.append("  （该通道扫描区间内无命中事件）")
        return lines
    lines.append("【前事】")
    if not past_hit:
        lines.append("  （无命中事件年份）")
    for it in past_hit:
        yr = it["year"]
        age = yr - by
        evs = _year_events(it, by)
        tags = "  ".join(f"{lab}{'⚠' if disp else ''}({'★' if s=='高' else '☆' if s=='中' else '·'})"
                         for lab, s, disp in evs)
        lines.append(f"  {yr}({age}岁)  {tags}")
    lines.append("【后事】")
    if not future_hit:
        lines.append("  （无命中事件年份）")
    for it in future_hit:
        yr = it["year"]
        age = yr - by
        evs = _year_events(it, by)
        tags = "  ".join(f"{lab}{'⚠' if disp else ''}({'★' if s=='高' else '☆' if s=='中' else '·'})"
                         for lab, s, disp in evs)
        lines.append(f"  {yr}({age}岁)  {tags}")
    return lines


def format_channel(ch, by):
    """单术通道 → 文本块（命理文案「前事反推」段用；三通道仍各自独立，不融合）。"""
    return "\n".join(_format_channel_block(ch, by))


def format_channels(m):
    by = int(m["出生"][:4])
    pr = m["前事范围"]; fr = m["后事范围"]
    L = ["══════ 命理三术·事件级前事反推 + 后事预测 ══════",
         f"出生 {m['出生']}（{m['性别']}）  今年 {m['今年']}  "
         f"前事 {pr[0]}~{pr[1]}  后事 {fr[0]}~{fr[1]}",
         "（八字/紫微/七政 三条独立通道，不融合；单条命中=候选，共振裁决排序；★高 ☆中 ·低）",
         ""]
    for art in ARTS:
        L += _format_channel_block(m["通道"][art], by)
        L.append("")
    return "\n".join(L).rstrip()


# ---------- 自检 ----------
def _selftest():
    # 小范围验证：前事 2017~2018 + 后事 1 年，覆盖三通道结构与隔离
    m = all_channels(2001, 9, 22, 4, 1, lon=118.9, start=2017, end=2018, future_years=1)
    assert set(m["通道"].keys()) == set(ARTS), "通道缺失"
    # 每通道前事 2 年、后事 1 年，结构完整
    for art in ARTS:
        ch = m["通道"][art]
        assert len(ch["前事"]) == 2 and len(ch["后事"]) == 1, f"{art} 通道年份数不对"
        for it in ch["前事"] + ch["后事"]:
            assert set(it.keys()) >= {"year", "候选", "裁决", "细化"}, f"{art} 结构缺字段"
            # 候选的术法字段必须等于本通道术法（隔离）
            assert all(c["术法"] == art for c in it["候选"]), f"{art} 通道混入异术候选"
    # 七政通道（批次 4C 起有规则）：2017 小限走官禄+吉 → 应出七政候选
    qz2017 = [it for it in m["通道"]["七政"]["前事"] if it["year"] == 2017][0]
    assert any(c["术法"] == "七政" for c in qz2017["候选"]), "2017 七政未命中候选"
    # 可复现：跑两次相等
    m2 = all_channels(2001, 9, 22, 4, 1, lon=118.9, start=2017, end=2018, future_years=1)
    assert m == m2, "通道结果不可复现"
    # 2017 八字通道应出「升学」（用户盘已知）
    bz2017 = [it for it in m["通道"]["八字"]["前事"] if it["year"] == 2017][0]
    assert any(r["二级标签"] == "升学" for r in bz2017["裁决"]), "2017 八字升学未命中"
    assert bz2017["裁决"][0]["共振强度"] == "高", "2017 升学未判高"
    # 格式化不报错
    txt = format_channels(m)
    assert "八字通道" in txt and "紫微通道" in txt and "七政通道" in txt
    print(f"[自检] 三通道结构/隔离/可复现 通过（前事2年+后事1年，七政通道已产出事件）")
    print("ALL PASS")


if __name__ == "__main__":
    _selftest()
