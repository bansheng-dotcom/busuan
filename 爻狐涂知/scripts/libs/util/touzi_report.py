# -*- coding: utf-8 -*-
"""投资占验 → 断卦报告 payload（duan-v1）生成器。

为什么要有这一层
----------------
报告正文的解释质量靠人写，但**盘面事实、矩阵、逐窗断语必须来自真实起盘**，
不能每次手抄，否则报告与卦对不上。本模块把 `pan.touzi.cast_multi` 的盘与
`judge.touzi.judge_multi` 的判定整理成 duan-v1 payload，交给 `util.report` 渲染
Markdown + HTML 双格式。

口径（与 judge.touzi 一致，不得放宽）
------------------------------------
只写方向倾向 / 时间窗 / 风险 / 适配持有期；不写买卖点、目标价、仓位、收益金额。
"""
from pan.touzi import WINDOW_SHORT

# 求财类典籍原句（均为已复核条目，按「书名:行号」引用；报告渲染时只留书名）
_Q = {
    "财空": {"ref": "增删卜易:8",
             "quote": "占求财若得财星持世，或日月动爻作子孙生合世爻……若遇兄弟持世及兄弟爻动于卦中，"
                      "或世临旬空月破，何异缘木求鱼。"},
    "兄弟": {"ref": "火珠林:115",
             "quote": "兄弟为劫财之神，大忌隐伏。动发主虚诈不实之事……若旺相，主口舌忧疑破财。"},
    "体用": {"ref": "梅花易数:624",
             "quote": "占求财，以体为主，以用为财。体克用，有财；用克体，无财……体用比和，财利快意。"},
    "变卦": {"ref": "梅花易数:573",
             "quote": "用吉变凶者，先吉后凶；用凶变吉者，先凶后吉。"},
    "六壬": {"ref": "六壬分类占断·求财",
             "quote": "日干所克之神为财；青龙得位财喜临门，传财化鬼财休觅。"},
    "奇门": {"ref": "秘笈大全·占求财",
             "quote": "生门为财方，甲子戊为财神；二宫生克比和验得失，空亡墓绝返吟不得。"},
    "金口": {"ref": "六壬神课金口诀古本·五动爻诵",
             "quote": "将克神为财动，利求财；神克将为贼动，损财卑幼病。"},
    "小六壬": {"ref": "小六壬·六宫掌诀",
                "quote": "大安主安稳，速喜主快而喜，小吉主小有喜；留连主拖，赤口主口舌破财，空亡主落空。"},
}


def _ev(*keys, pans=()):
    """组装 evidence：典籍原句 + 盘面字段。"""
    out = []
    for k in keys:
        q = _Q.get(k)
        if q:
            out.append({"type": "classic", **q})
    for p in pans:
        out.append({"type": "pan", "ref": p})
    return out


def _fact(name, value):
    return {"name": name, "value": value}


def _window_facts(multi, res):
    """逐窗盘面事实：卦象、动爻、综合判定（一档一行，便于矩阵对照）。"""
    facts = []
    for pan, row in zip(multi["窗口"], res["窗口"]):
        liu, mei = pan["六爻"], pan["梅花"]
        dong = "、".join(str(x) for x in (liu["动爻"] or [])) or "无（静卦）"
        facts.append(_fact(f"{row['窗名']} · 六爻", f"{liu['本卦']} → {liu['变卦']}；动爻 {dong}"))
        facts.append(_fact(f"{row['窗名']} · 梅花",
                           f"{mei['本卦']} → 互卦{mei['互卦']} → {mei['变卦']}；"
                           f"体{mei['体卦']}({mei['体五行']}) 用{mei['用卦']}({mei['用五行']})"))
    return facts


def _shijia_block(res):
    """时家四术：报告里要逐术写清「它负责哪一档、盘是什么、断什么」。"""
    sj = res["时家"]
    return [
        {"术": "小六壬",
         "盘": f"{sj['小六壬']['三宫']}，落{sj['小六壬']['落宫']}",
         "覆盖": "3日",
         "方向": sj["小六壬"]["方向"],
         "断": sj["小六壬"]["依据"],
         "角色": "超短快断：只看当下气机顺不顺，不断幅度（六宫只给快慢吉凶）"},
        {"术": "金口诀",
         "盘": f"{sj['金口诀']['四位']}；动：{sj['金口诀']['动']}",
         "覆盖": "3日 / 5日",
         "方向": sj["金口诀"]["方向"],
         "断": sj["金口诀"]["依据"],
         "角色": "主客速断：以「财动/贼动/妻动/鬼动」定财向，属四位生克的即时判断"},
        {"术": "大六壬",
         "盘": f"三传 {sj['大六壬']['三传']}（{sj['大六壬']['格局']}）",
         "覆盖": "5日 / 1月 / 3月",
         "方向": "、".join(f"{x['阶段']}{x['方向']}" for x in sj["大六壬"]["分段"]),
         "断": "；".join(f"{x['阶段']}：{x['依据']}" for x in sj["大六壬"]["分段"]),
         "角色": "分段应期与资金动向：初传应近段、中传应中段、末传应末段，只给三段各自的强弱"},
        {"术": "奇门",
         "盘": f"{sj['奇门']['排局']}；{sj['奇门']['值使']}",
         "覆盖": "1月 / 3月",
         "方向": sj["奇门"]["方向"],
         "断": sj["奇门"]["依据"],
         "角色": "时机与主客强弱：生门为财方、甲子戊为财神，看两宫生克比和定得失"},
    ]


def _matrix(multi, res):
    """时间窗矩阵 + 逐窗解读（报告顶部主体）。"""
    windows = []
    for pan, row in zip(multi["窗口"], res["窗口"]):
        mf = pan.get("行情事实") or {}
        lb = (mf.get("同长度回看") or {}).get(row["时间窗"])
        data = (f"同长度回看 {lb}（已发生的涨跌，非预测）"
                if lb and lb != "—" else "")
        if row.get("数据交叉"):
            data += f"；数据侧与术数侧{row['数据交叉']['verdict']}"
        if row.get("数据备注"):
            data = (data + "；" if data else "") + row["数据备注"]
        votes = []
        for v in row["术法"]:
            votes.append({"术": v["术"], "方向": v["方向"], "依据": v["依据"]})
        num = {2: "两术", 3: "三术", 4: "四术", 5: "五术", 6: "六术"}.get(
            len(votes), f"{len(votes)}术")
        windows.append({
            "档": row["窗名"], "方向": row["方向"], "评级": row["评级"],
            "强度": row["强度"], "置信": row["置信"], "节点": row["节点"],
            "降级": row["降级"], "六爻": row["六爻卦"], "梅花": row["梅花卦"],
            "术断": votes, "数据": data, "白话": row["白话"],
            "断": f"{num}合看：{row['方向']}（综合分 {row['综合分']:+.2f}，"
                  f"±1 为满分区间）；" + ("有术与六爻反向，已降级为「仅供参考」。"
                                         if row["降级"] else "各术同侧，未见反向冲突。"),
        })
    return {"note": "一档一卦：每档按「标的＋市场＋档位＋占时」指纹独立起卦，"
                    "不同档位必然不同卦；时家四术只按取象分工对应档位，不按档重起。",
            "windows": windows}


def build_payload(multi, res, sector="", title=None, meta=None):
    """把多窗盘面 + 判定整理成 duan-v1 payload。"""
    inp = multi["输入"]
    rows = res["窗口"]
    hold = res["适配持有期"]
    best = next(r for r in rows if r["窗名"] == hold["最优窗"])
    worst = next(r for r in rows if r["窗名"] == hold["最弱窗"])

    facts = [
        _fact("标的", inp["标的"]),
        _fact("市场口径", inp["市场名"]),
        _fact("占时", inp["占时"]),
        _fact("时间窗", "、".join(WINDOW_SHORT.get(w, w) for w in inp["时间窗"])
              + f"（共 {inp['窗口数']} 档，一档一卦）"),
        _fact("起卦方式", multi["窗口"][0]["起卦方式"]),
    ]
    facts += _window_facts(multi, res)

    mf = multi["窗口"][0].get("行情事实") or {}
    if mf.get("可用"):
        facts.append(_fact("行情事实 · 最新价/净值",
                           f"{mf.get('当前价')}（数据时间 {mf.get('数据时间')}，来源 {mf.get('来源')}）"))
        facts.append(_fact("行情事实 · 近段涨跌",
                           f"近5日 {mf.get('近5日涨跌')}｜近20日 {mf.get('近20日涨跌')}"))
        facts.append(_fact("行情事实 · 均线排列", mf.get("均线状态", "—")))
        lb = mf.get("同长度回看") or {}
        facts.append(_fact("行情事实 · 同长度回看",
                           "｜".join(f"{WINDOW_SHORT.get(w, w)} {v}" for w, v in lb.items())))
        if mf.get("数据侧方向"):
            facts.append(_fact("数据侧方向（已发生走势）",
                               f"{mf['数据侧方向']}（置信度 {mf.get('数据侧置信度')}）"))
    else:
        facts.append(_fact("行情事实", f"未获取（{mf.get('原因') or '未启用'}），本次为纯术数推演"))

    if sector:
        from judge.touzi import sector_element
        facts.append(_fact("板块五行",
                           f"{sector}属{sector_element(sector, inp['市场'])}"
                           f"（按类象速查取象，流派有分歧，只并列呈现）"))

    claims = []
    for pan, row in zip(multi["窗口"], res["窗口"]):
        votes = "；".join(f"{v['术']}指{v['方向']}（{v['依据']}）" for v in row["术法"])
        claims.append({
            "text": f"「{row['窗名']}」综合{row['方向']}（{row['评级']}·{row['六爻分']}/100，"
                    f"强度{row['强度']}，置信{row['置信']}）：{votes}",
            "evidence": _ev("体用", pans=[f"六爻·{row['窗名']}", f"梅花·{row['窗名']}"]),
            "confidence": row["置信"],
        })
        if row["降级"]:
            claims.append({
                "text": f"「{row['窗名']}」出现方向相反的术："
                        + "、".join(x["术"] for x in row["交叉"] if x["标记"] == "冲突")
                        + "——按规矩降级为「仅供参考」，不取对自己有利的那一术硬下结论",
                "evidence": _ev(pans=[f"交叉验证·{row['窗名']}"]),
                "confidence": "低",
            })

    sj = res["时家"]
    claims.append({
        "text": f"大六壬三传分段：{sj['大六壬']['三传']}（{sj['大六壬']['格局']}）——"
                + "；".join(f"{x['阶段']}{x['方向']}（{x['依据']}）" for x in sj["大六壬"]["分段"]),
        "evidence": _ev("六壬", pans=["大六壬.三传"]),
        "confidence": "中",
    })
    claims.append({
        "text": f"奇门求财：{sj['奇门']['依据']}，故{ sj['奇门']['方向']}",
        "evidence": _ev("奇门", pans=["奇门.生门与甲子戊"]),
        "confidence": "中",
    })
    claims.append({
        "text": f"金口诀速断：{sj['金口诀']['依据']}；小六壬{sj['小六壬']['三宫']}，"
                f"落{sj['小六壬']['落宫']}，{sj['小六壬']['依据']}",
        "evidence": _ev("金口", "小六壬", pans=["金口诀.四位", "小六壬.落宫"]),
        "confidence": "低",
    })
    if mf.get("可用"):
        claims.append({
            "text": f"行情事实侧：净值/价格处于均线{mf.get('均线状态')}排列，"
                    f"近5日 {mf.get('近5日涨跌')}、近20日 {mf.get('近20日涨跌')}——"
                    f"数据侧方向「{mf.get('数据侧方向')}」；它只作事实锚点与交叉验证，不参与起卦",
            "evidence": _ev(pans=["行情事实.均线", "行情事实.区间涨跌"]),
            "confidence": "中",
        })

    timing_text = "；".join(
        f"{r['窗名']} 观察 {r['节点']}" for r in rows)
    div_row = max(rows, key=lambda r: sum(1 for x in r["交叉"] if x["标记"] == "冲突"))
    div_n = sum(1 for x in div_row["交叉"] if x["标记"] == "冲突")
    div = (f"{div_row['窗名']} 档是分歧最大的一段（{div_n} 术与六爻反向，已降级）"
           if div_n else "各档内部未见方向相反的术")
    timing = {
        "text": f"五档观察刻度：{timing_text}。最近一档（{rows[0]['窗名']}）先看信号是否兑现，"
                f"再看 5日 与 10日 两档能否维持同向；{div}；3月 档只看结构有没有被修复。",
        "note": "节点由动爻与窗口交易日折算，是观察刻度、不是承诺日期；到点只核对信号是否兑现，不据此加减仓。",
    }

    actions = {
        "qu": f"把注意力放在「{hold['最优窗']}」这一档：{best['白话'].split('；')[0]}；"
              f"到观察节点只核对信号，不追加判断；同时留意{yijing(mf)}",
        "bi": f"不在「{hold['最弱窗']}」这一档逆势加码，也不用长期持有的耐心去容忍短窗回撤；"
              f"不因为某一术偏强就把它当结论——本盘"
              f"{'存在降级档' if any(r['降级'] for r in rows) else '未见直接冲突'}，且整体强度都不高",
        "step": f"今天做一件小事：把这只标的在你账户里的「实际持有周期」写下来，"
                f"和本盘最优点（{hold['最优窗']}）对一下——如果对不上，问题不在卦，在持有期与判断期不一致。",
    }

    baihua = {
        "shuyu": "五档＝同一只标的在 3日 / 5日 / 10日 / 1月 / 3月 五个时间尺度上各起一卦，"
                 "一档一卦，不是一卦套五档；体用＝你和持仓是「体」、标的与资金是「用」；"
                 "用神＝六爻里代表「钱」的那一爻（妻财），它旺不旺、动不动，决定这档顺不顺。",
        "wenshi": f"短看，{rows[0]['窗名']}是「{rows[0]['方向']}」；"
                  f"中看，{best['窗名']}是五档里最顺的一档（{best['方向']}）；"
                  f"长看，{worst['窗名']}偏「{worst['方向']}」。"
                  f"一句话：{hold['适配']}",
    }

    return {
        "schema": "duan-v1",
        "method": title or "投资占验（五窗矩阵 · 六爻＋梅花＋时家四术）",
        "facts": facts,
        "claims": claims,
        "timing": timing,
        "actions": actions,
        "baihua": baihua,
        "matrix": _matrix(multi, res),
        "shijia": _shijia_block(res),
        "holding": {"适配": hold["适配"], "不宜": hold["不宜"]},
        "buy": res["该不该买"],
        "limitation": ("五窗只给方向倾向、时间窗与风险信号；不得由卦象推断具体价格、涨跌幅、"
                       "买卖点、仓位或收益金额。时家四术以占时立盘、按取象分工对应档位，"
                       "不按档重起；板块五行与四术断语流派有分歧，此处并列呈现、不代断。"),
        "disclaimer": ("以上内容属传统术数文化研习，仅供娱乐与文化参考，不构成医疗、法律、投资、"
                       "婚姻等任何专业决策依据。重大事项请咨询相应专业人士、理性判断。"),
        **(meta or {}),
    }


def yijing(mf):
    """行情侧的「该看什么」一句（无数据时退回通用提醒）。"""
    if not mf or not mf.get("可用"):
        return "政策与资金面的实质变化"
    parts = ["均线能否走平"]
    if mf.get("数据侧方向") in ("偏跌", "震荡"):
        parts.append("放量能否接力")
    parts.append("板块相对强弱是否转向")
    return "、".join(parts)
