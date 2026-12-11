# -*- coding: utf-8 -*-
"""命理三术 · 主动反推前事（盲扫过去流年，按信号强度排序输出「哪年可能有什么事」）。

定位：纯前向反推——只根据盘面信号强度排序，不知道用户实际发生了什么；
用户事后对照事实来验证命中率。不违反复盘红线：所用规则在「不知道答案时」也能判定。

三术覆盖：八字（bazi_liunian 评分+合冲刑害）、紫微（化忌入宫+热力表）、七政四余（大限小限+流年评分）。
输出：每年异动分 + 三术方向 + 综合领域 + 置信度，按异动分降序。

诚实标注：
- 八字时柱按传入时辰排盘（默认午时 12 时以兼容旧调用）；传真实时辰则时柱取象恢复，未传则标注降级。
- 反推属 [规则推演]，非盘面硬事实；用于「校验命盘可信度」，不用于「拿答案改规则」。
"""
import datetime
from lunar_python import Solar
from pan import bazi_liunian, zhiwei, ziwei_liunian, qizheng, liunian

# 宫位 → 人事领域
PALACE_DOMAIN = {
    "命宫": "自身运势", "身宫": "身心状态", "财帛宫": "财运", "官禄宫": "事业学业",
    "夫妻宫": "感情婚姻", "疾厄宫": "健康", "迁移宫": "变动出行",
    "父母宫": "长辈文书学业", "交友宫": "人际朋友", "福德宫": "精神享受",
    "兄弟宫": "手足合伙", "子女宫": "子女后辈", "田宅宫": "家宅房产",
}
# 七政十二宫名 → 领域（七政用「官禄/男女/奴仆/相貌」等古名）
QIZHENG_DOMAIN = {
    "命宫": "自身运势", "财帛": "财运", "兄弟": "手足合伙", "田宅": "家宅房产",
    "男女": "子女后辈", "奴仆": "人际下属", "夫妻": "感情婚姻", "疾厄": "健康",
    "迁移": "变动出行", "官禄": "事业学业", "福德": "精神享受", "相貌": "名誉形象",
}


def _domain_of_palace(name):
    return PALACE_DOMAIN.get(name, name)


_PREFIX_STRIP = {"大限", "小限", "大运切换", "大限切换"}


def _core(domain):
    """从带修饰的领域串里提取核心人事领域词，供跨术聚合。"""
    if "·" in domain:
        pre, post = domain.split("·", 1)
        if pre in _PREFIX_STRIP:
            return post
        return pre
    return domain


# ---------- 八字 ----------
def _bazi_direction(score):
    if score >= 65:
        return "吉"
    if score <= 35:
        return "凶"
    return "平"


def _bazi_domains(row, base):
    """从八字流年信号推断领域。"""
    ds = set()
    # 特殊标签
    if row.get("tianke_dichong") or row.get("suiyun_binglin"):
        ds.add("重大变动")
    tags = " ".join(row.get("tags", []))
    if "太岁" in tags:
        ds.add("变动")
    ch = " ".join(row.get("chonghe", []))
    # 日支（男命妻宫）受冲合 → 感情
    if "日支" in ch:
        if any(k in ch for k in ("六冲", "相破", "刑")):
            ds.add("感情波折")
        elif "六合" in ch or "三合" in ch:
            ds.add("感情机遇")
    # 十神方向
    rel = row.get("rel", "")
    if "官杀" in rel:
        ds.add("事业压力/健康")
    elif "财" in rel and row.get("xi_ji") == "忌":
        ds.add("破财耗损")
    elif "食伤" in rel:
        ds.add("变动表达")
    elif "比劫" in rel:
        ds.add("竞争合伙")
    elif "印" in rel:
        ds.add("学业贵人")
    # 大运切换
    return sorted(ds)


def bazi_qianshi(y, mo, d, gender, start=None, end=None, hour=12):
    now = datetime.datetime.now().year
    start = start or (y + 6)
    end = end or now
    n = max(1, end - start + 1)
    b = bazi_liunian.liunian_deep(y, mo, d, gender, start, n, hour)
    rows = []
    prev_dayun = None
    for r in b["data"]:
        domains = _bazi_domains(r, b)
        dayun = r.get("dayun")
        if dayun and dayun != prev_dayun:
            domains.append("大运切换·阶段变动")
        if dayun:
            prev_dayun = dayun
        rows.append({
            "year": r["year"], "干支": r["gz"], "评分": r["score"],
            "方向": _bazi_direction(r["score"]), "领域": domains,
            "信号": (r.get("tags", []) + r.get("chonghe", []))[:4],
            "大运": dayun or "起运前",
            "异动": abs(r["score"] - 50),
        })
    return {"日主": b["日主"], "身强弱": b["身强弱"], "喜": b["喜"], "忌": b["忌"],
            "data": rows}


# ---------- 紫微 ----------
def _zw_star_palace(chart, name):
    for i, p in enumerate(chart["十二宫"]):
        if any(n == name for n, bb, s in p["主星"]) or name in p["辅星"]:
            return chart["十二宫"][i]["宫"]
    return "—"


def ziwei_qianshi(sy, sm, sd, hour, gender, start=None, end=None):
    now = datetime.datetime.now().year
    start = start or (sy + 6)
    end = end or now
    chart = zhiwei.cast(sy, sm, sd, hour, gender)
    rows = []
    prev_daxian = None
    for yr in range(start, end + 1):
        scan = ziwei_liunian.diji_scan(sy, sm, sd, hour, gender, yr)
        t = Solar.fromYmd(yr, 6, 1).getLunar()
        lg = t.getYearGan()
        lu, quan, ke, ji = zhiwei.SIHUA[lg]
        lu_pal = _zw_star_palace(chart, lu)
        ke_pal = _zw_star_palace(chart, ke)
        ji_pal = scan["流年忌"]["宫"]
        top = scan["热力表"][0]
        # 领域：化忌入宫 = 失，热力最高宫 = 重点
        domains = []
        if ji_pal and ji_pal != "—":
            domains.append(_domain_of_palace(ji_pal) + "·受压")
        if top["宫"] != ji_pal:
            domains.append(_domain_of_palace(top["宫"]) + "·重点")
        if lu_pal and lu_pal != "—":
            domains.append(_domain_of_palace(lu_pal) + "·有机遇")
        # 大限切换
        daxian = scan["大限"]["宫"]
        if daxian != prev_daxian:
            domains.append("大限切换·阶段变动")
            prev_daxian = daxian
        # 方向
        press = top["压力"]
        direction = "凶" if (top["档"] == "高压" or press >= 4) else ("吉" if press <= 1 else "平")
        rows.append({
            "year": yr, "流年": scan["流年"], "虚岁": scan["虚岁"],
            "化忌入宫": ji_pal, "化禄入宫": lu_pal, "热力最高": f"{top['宫']}({top['档']}{top['压力']})",
            "大限": daxian, "方向": direction, "领域": domains,
            "异动": min(45, int(press * 8)),
        })
    ming = next((p["支"] for p in chart["十二宫"] if p["命"]), "—")
    return {"命宫支": ming, "data": rows}


# ---------- 七政四余 ----------
def _qizheng_domains(r):
    ds = []
    dx = (r.get("大限宫位") or "")
    xx = (r.get("小限宫位") or "")
    if dx:
        ds.append(f"大限·{QIZHENG_DOMAIN.get(dx, dx)}")
    if xx:
        ds.append(f"小限·{QIZHENG_DOMAIN.get(xx, xx)}")
    # 流年凶星入宫
    for line in r.get("断语", []):
        if "凶星入" in line:
            g = line.split("凶星入", 1)[1].split(",", 1)[0].strip()
            ds.append(QIZHENG_DOMAIN.get(g, g) + "·防厄")
    return ds


def qizheng_qianshi(sy, sm, sd, hour, gender, lon=None, start=None, end=None):
    now = datetime.datetime.now().year
    start = start or (sy + 6)
    end = end or now
    s = f"{sy:04d}-{sm:02d}-{sd:02d} {hour:02d}:00"
    qp = qizheng.qizheng_pan(s, lon=lon) if lon is not None else qizheng.qizheng_pan(s)
    ming = qp["命宫"].get("地支")
    stars = {nm: info.get("黄经", 180.0) for nm, info in
             {**qp.get("七政", {}), **qp.get("四余", {})}.items()}
    calc = liunian.LiuNianCalculator()
    bd = {"出生年份": sy, "命宫地支": ming, "星曜位置": stars}
    rows = []
    prev_daxian = None
    for yr in range(start, end + 1):
        r = calc.analyze_liu_nian(bd, yr)
        dx = r["大限"]
        # 提取大限/小限宫位名（断语里「【大限】夫妻十年」「【小限】命宫一年」）
        dx_gong = ""
        xx_gong = ""
        for line in r.get("流年断语", []):
            if line.startswith("【大限】"):
                dx_gong = line.replace("【大限】", "").split("十年", 1)[0].strip()
            elif line.startswith("【小限】"):
                xx_gong = line.replace("【小限】", "").split("一年", 1)[0].strip()
        if dx_gong and dx_gong != prev_daxian:
            prev_daxian = dx_gong
        score = r["流年评分"]
        direction = "吉" if score >= 60 else ("凶" if score <= 40 else "平")
        enriched = {"大限宫位": dx_gong, "小限宫位": xx_gong, "断语": r.get("流年断语", [])}
        rows.append({
            "year": yr, "评分": score, "判断": r["流年判断"],
            "大限": dx_gong, "小限": xx_gong, "方向": direction,
            "领域": _qizheng_domains(enriched),
            "异动": abs(score - 50),
        })
    return {"命宫支": ming, "data": rows}


# ---------- 三术合并 ----------
def _majority_dir(vals):
    vals = [v for v in vals if v in ("吉", "凶", "平")]
    if not vals:
        return "平"
    from collections import Counter
    c = Counter(vals)
    top = c.most_common(1)[0]
    return top[0]


def _merge_domains(domain_lists):
    from collections import Counter
    flat = [_core(d) for dl in domain_lists for d in dl]
    c = Counter(flat)
    return [k for k, _ in c.most_common()]


def all_qianshi(y, mo, d, hour, gender, lon=None, start=None, end=None):
    bz = bazi_qianshi(y, mo, d, gender, start, end, hour)
    zw = ziwei_qianshi(y, mo, d, hour, gender, start, end)
    qz = qizheng_qianshi(y, mo, d, hour, gender, lon, start, end)
    bz_map = {r["year"]: r for r in bz["data"]}
    zw_map = {r["year"]: r for r in zw["data"]}
    qz_map = {r["year"]: r for r in qz["data"]}
    years = sorted(set(bz_map) | set(zw_map) | set(qz_map))
    merged = []
    for yr in years:
        b = bz_map.get(yr); z = zw_map.get(yr); q = qz_map.get(yr)
        dirs = [x["方向"] for x in (b, z, q) if x]
        domain_lists = [x["领域"] for x in (b, z, q) if x]
        yidong = sum(x["异动"] for x in (b, z, q) if x)
        # 一致加成
        if len(set(dirs)) == 1 and len(dirs) == 3:
            yidong += 15
        elif len(set([d for d in dirs if d != "平"])) == 1 and len([d for d in dirs if d != "平"]) >= 2:
            yidong += 8
        # 重大信号加成
        for x in (b, z, q):
            if not x:
                continue
            if any("重大变动" in d or "大限切换" in d or "大运切换" in d for d in x["领域"]):
                yidong += 8
        yidong = min(100, yidong)
        mdir = _majority_dir(dirs)
        domains = _merge_domains(domain_lists)
        # 置信度：方向一致 + 核心领域跨术重合
        agree = len(set(dirs)) == 1
        core_per_art = [set(_core(d) for d in dl) for dl in domain_lists]
        all_core = set().union(*core_per_art) if core_per_art else set()
        n_same_domain = max((sum(1 for s in core_per_art if c in s) for c in all_core), default=0)
        if agree and len(dirs) == 3:
            conf = "高"
        elif n_same_domain >= 2 or (len(set([d for d in dirs if d != "平"])) == 1 and len(dirs) >= 2):
            conf = "中"
        else:
            conf = "低"
        merged.append({
            "year": yr, "异动分": yidong, "综合方向": mdir, "综合领域": domains,
            "置信": conf, "八字": b, "紫微": z, "七政": q,
        })
    merged.sort(key=lambda r: -r["异动分"])
    return {"出生": f"{y}-{mo:02d}-{d:02d} {hour:02d}时", "hour": hour, "性别": "男" if gender else "女",
            "八字": {"日主": bz["日主"], "身强弱": bz["身强弱"], "喜": bz["喜"], "忌": bz["忌"]},
            "紫微命宫": zw["命宫支"], "七政命宫": qz["命宫支"],
            "years": merged}


def format_qianshi(m, top=None):
    L = []
    L.append(f"══════ 命理三术·前事反推 ══════")
    L.append(f"出生 {m['出生']}（{m['性别']}）  八字日主{m['八字']['日主']}身{m['八字']['身强弱']}  "
             f"喜{''.join(m['八字']['喜'])}忌{''.join(m['八字']['忌'])}  紫微命宫{m['紫微命宫']}  七政命宫{m['七政命宫']}")
    _hn = ("八字时柱按默认午时(12时)排盘，时辰不可考，时柱信号已降级"
           if m.get("hour", 12) == 12 else f"八字时柱按{m['hour']}时真实排盘")
    L.append(f"（纯前向扫描：只按盘面信号强度排序，不知实际发生了什么；请对照事实验证。{_hn}）")
    L.append("")
    by = int(m["出生"][:4])
    ys = m["years"][:top] if top else m["years"]
    for it in ys:
        mark = {"高": "★★★", "中": "★★", "低": "★"}[it["置信"]]
        arrow = {"吉": "↑吉", "凶": "↓凶", "平": "—平"}[it["综合方向"]]
        age = it["year"] - by
        dshow = it["综合领域"][:4]
        if age < 14:
            dshow = [d + ("(低龄)" if any(k in d for k in ("感情", "子女")) else "") for d in dshow]
        L.append(f"【{it['year']}】({age}岁) 异动 {it['异动分']:>3}  {arrow}  {mark}  领域: {'、'.join(dshow) or '—'}")
        if it["八字"]:
            b = it["八字"]
            L.append(f"   八字 {b['干支']} {b['评分']}分({b['方向']}) 大运{b['大运']} 信号: {'、'.join(b['信号'][:3]) or '—'}")
        if it["紫微"]:
            z = it["紫微"]
            L.append(f"   紫微 {z['流年']}虚{z['虚岁']} 化忌→{z['化忌入宫']} 化禄→{z['化禄入宫']} 热力{z['热力最高']} 大限{z['大限']}")
        if it["七政"]:
            q = it["七政"]
            L.append(f"   七政 {q['评分']}分({q['判断']}) 大限{q['大限']} 小限{q['小限']}")
        L.append("")
    L.append("> 以上属传统术数文化研习，仅供娱乐与文化参考，不构成医疗、法律、投资等任何专业决策依据。")
    L.append("> 反推为[规则推演]，用于校验命盘可信度，禁止据此反向修改断法规则。")
    return "\n".join(L)


if __name__ == "__main__":
    import sys
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    args = [int(x) for x in sys.argv[1:6]] if len(sys.argv) > 5 else [2001, 9, 22, 4, 1]
    lon = float(sys.argv[6]) if len(sys.argv) > 6 else 118.9
    m = all_qianshi(*args, lon=lon)
    print(format_qianshi(m))
