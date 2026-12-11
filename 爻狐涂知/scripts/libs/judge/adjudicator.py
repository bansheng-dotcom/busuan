# -*- coding: utf-8 -*-
"""多信号共振裁决器（Phase 3 · 实现升级方案 3.4）。

输入：event_rules.match_rules 产出的某年候选事件集合 + 该年 facts。
输出：按共振强度排序的事件列表，每条带共振标注。
纪律（3.4）：
  - 单个信号只给「候选」不下断；共振强度由「不同取象链的命中数」决定；
  - 「独立信号」= 来自不同取象链条（十神/宫位/作用/断语），去重计数，防同源污染；
  - 纯确定性：同输入多次运行输出字节级一致（可复现，无随机/无外部调用）。

裁决规则（3.4）：
  - 弱（1 条独立取象链命中）→ 置信「低」
  - 中（2 条独立取象链同指）→ 置信「中」
  - 强（≥3 条独立取象链，或 2 链 + 喜忌方向一致）→ 置信「高」
  - 分歧（相反事件对同现）→ 双方保留、置信降「低」、标分歧、备注需仲裁
"""
import os
import sys

_LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
if os.path.abspath(_LIB) not in sys.path:
    sys.path.insert(0, os.path.abspath(_LIB))

# 二级标签吉凶极性（用于 3.4「喜忌方向一致」判定）
LABEL_POLARITY = {
    # 吉
    "进财": "吉", "升迁": "吉", "升学": "吉", "结婚": "吉", "得子": "吉",
    # 凶
    "破财": "凶", "外伤": "凶", "炎症/热病": "凶", "手术": "凶",
    "降职失业": "凶", "分手/离婚": "凶", "长辈健康": "凶", "手足纷争": "凶",
    "口舌/官非": "凶", "合伙纠纷": "凶",
    # 中性（不参与喜忌极性加成）
    "投资得失": "中性", "桃花": "中性", "搬家/远行": "中性", "出国/换环境": "中性",
}

# 相反事件对（双向映射）—— 同现则标分歧
_OPPOSITE_PAIRS = [
    ("进财", "破财"),
    ("结婚", "分手/离婚"),
    ("升迁", "降职失业"),
]
OPPOSITE = {}
for a, b in _OPPOSITE_PAIRS:
    OPPOSITE[a] = b
    OPPOSITE[b] = a

# 每个二级标签的独立取象信号（落自 3.2 taxonomy「主要取象来源」）。
# 裁决器据此从盘面 facts 独立判定四条取象链各自是否命中——不依赖规则标注，
# 避免复合规则虚增共振数（防同源污染）。
#   十神: 流年干透任一即「十神取象」命中
#   宫位: (宫名, 星列表)，该宫见任一星即「宫位取象」命中
#   作用: 作用信号键，任一命中即「作用取象」命中
# 「断语取象」= 该标签有规则命中（cands 中存在），即典籍断语命中。
LABEL_SIGNALS = {
    "进财":       {"十神": ["正财", "偏财"], "宫位": ("财帛宫", ["禄存", "武曲", "太阴"]), "作用": ["合日支", "原局有合"]},
    "破财":       {"十神": ["比肩", "劫财"], "宫位": ("财帛宫", ["擎羊", "陀罗", "地空", "地劫"]), "作用": ["冲日支", "原局有冲"]},
    "投资得失":   {"十神": ["偏财"], "宫位": ("财帛宫", ["地空", "地劫"]), "作用": ["原局有冲"]},
    "外伤":       {"十神": ["七杀"], "宫位": ("疾厄宫", ["擎羊", "火星", "铃星"]), "作用": ["冲日支", "原局有刑"]},
    "炎症/热病":  {"十神": ["伤官"], "宫位": ("疾厄宫", ["火星", "铃星"]), "作用": []},
    "手术":       {"十神": ["正官", "七杀"], "宫位": ("疾厄宫", ["擎羊", "陀罗"]), "作用": ["冲日支", "原局有冲", "原局有刑"]},
    "升迁":       {"十神": ["正官"], "宫位": ("官禄宫", ["紫微", "太阳", "文昌"]), "作用": ["合日支"]},
    "降职失业":   {"十神": ["伤官"], "宫位": ("官禄宫", ["擎羊", "陀罗"]), "作用": ["冲日支", "原局有冲"]},
    "升学":       {"十神": ["正印", "偏印"], "宫位": ("官禄宫", ["文昌", "文曲"]), "作用": []},
    "结婚":       {"十神": ["正财", "正官"], "宫位": ("夫妻宫", ["红鸾", "天喜"]), "作用": ["合日支"]},
    "分手/离婚":  {"十神": ["比肩", "劫财"], "宫位": ("夫妻宫", ["擎羊", "陀罗", "地空"]), "作用": ["冲日支"]},
    "桃花":       {"十神": ["偏财", "伤官"], "宫位": ("命宫", ["贪狼", "文曲"]), "作用": []},
    "得子":       {"十神": ["食神"], "宫位": ("子女宫", []), "作用": []},
    "长辈健康":   {"十神": ["正官", "七杀"], "宫位": ("父母宫", []), "作用": ["冲年支"]},
    "手足纷争":   {"十神": ["比肩", "劫财"], "宫位": ("兄弟宫", ["擎羊", "陀罗"]), "作用": ["原局有冲", "冲日支"]},
    "搬家/远行":  {"十神": [], "宫位": ("迁移宫", ["天马"]), "作用": ["冲日支"]},
    "出国/换环境": {"十神": [], "宫位": ("迁移宫", ["天马", "地空", "地劫"]), "作用": ["冲日支"]},
    "口舌/官非":  {"十神": ["伤官"], "宫位": ("命宫", ["巨门", "擎羊"]), "作用": ["原局有刑"]},
    "合伙纠纷":   {"十神": ["比肩", "劫财"], "宫位": ("财帛宫", ["擎羊", "陀罗"]), "作用": ["原局有冲"]},
}

# 七政取象链信号（Phase 4C）：每个二级标签对应的七政宫限 / 凶星入宫关键词。
# 独立于 LABEL_SIGNALS（八字/紫微），从 facts["七政"]["流年"] 判定，防同源污染：
#   七政宫限取象 = 大限宫位 或 小限宫位 落在该标签对应宫
#   七政星曜取象 = 流年断语含「凶星入X」且 X 在该标签凶星宫列表
QZ_LABEL_SIGNALS = {
    "结婚":      {"宫限": ["夫妻"], "凶星宫": []},
    "分手/离婚": {"宫限": ["夫妻"], "凶星宫": ["夫妻"]},
    "外伤":      {"宫限": ["疾厄"], "凶星宫": ["疾厄"]},
    "搬家/远行": {"宫限": ["迁移"], "凶星宫": []},
    "升迁":      {"宫限": ["官禄"], "凶星宫": []},
    "降职失业":  {"宫限": ["官禄"], "凶星宫": ["官禄"]},
    "进财":      {"宫限": ["财帛"], "凶星宫": []},
    "破财":      {"宫限": ["命宫", "财帛"], "凶星宫": ["命宫", "财帛"]},
}


def _qz_flow(facts):
    return ((facts.get("七政") or {}).get("流年")) or {}


def _qz_hit(label, facts):
    """返回该标签命中的七政取象链集合（独立判定，不依赖规则标注）。"""
    sig = QZ_LABEL_SIGNALS.get(label)
    if not sig:
        return set()
    qz = _qz_flow(facts)
    chains = set()
    if sig.get("宫限") and (qz.get("大限宫位") in sig["宫限"] or qz.get("小限宫位") in sig["宫限"]):
        chains.add("七政宫限取象")
    duanyu = qz.get("断语") or []
    if sig.get("凶星宫") and any(f"凶星入{p}" in ln for p in sig["凶星宫"] for ln in duanyu):
        chains.add("七政星曜取象")
    return chains


def _流年干透(facts, shishen_list):
    return facts.get("流年", {}).get("天干十神") in (shishen_list or [])


def _宫位见星(facts, palace, stars):
    zw = facts.get("紫微")
    if not zw or not stars:
        return False
    pal = zw.get("十二宫星", {}).get(palace, [])
    return any(s in pal for s in stars)


def _作用命中(facts, keys):
    if not keys:
        return False
    m = {
        "冲日支": facts.get("流年", {}).get("与日支关系") == "六冲",
        "合日支": facts.get("流年", {}).get("与日支关系") == "六合",
        "冲年支": facts.get("流年", {}).get("与年支关系") == "六冲",
        "原局有刑": bool(facts.get("原局有刑")),
        "原局有冲": bool(facts.get("原局有冲")),
        "原局有合": bool(facts.get("原局有合")),
    }
    return any(m.get(k) for k in keys)


def _chain_evidence(label, cands, facts, art=None):
    """独立判定该标签的取象链命中情况（从 facts，不依赖规则标注）。

    术法隔离（Phase 4A）：art 指定通道时，只计该术法的信号链，
      避免跨术法信号虚增共振数——
      八字通道：十神取象 + 作用取象（流年与日支刑冲合害）+ 断语取象
      紫微通道：宫位取象（紫微十二宫见星）+ 断语取象
      七政通道：七政宫限取象 + 七政星曜取象 + 断语取象（批次 4C）
      art=None：四链全判（兼容旧调用，行为不变）
    """
    chains = set()
    sig = LABEL_SIGNALS.get(label)
    if sig:
        if art in (None, "八字"):
            if _流年干透(facts, sig["十神"]):
                chains.add("十神取象")
            if _作用命中(facts, sig["作用"]):
                chains.add("作用取象")
        if art in (None, "紫微"):
            if sig["宫位"] and sig["宫位"][1] and _宫位见星(facts, sig["宫位"][0], sig["宫位"][1]):
                chains.add("宫位取象")
    if art in (None, "七政"):
        chains |= _qz_hit(label, facts)
    if any(c["二级标签"] == label for c in (cands or [])):
        chains.add("断语取象")
    return chains


_STRENGTH_ORDER = {"高": 0, "中": 1, "低": 2}


def adjudicate(cands, facts, art=None):
    """对某年候选集合做共振裁决，返回排序后的事件列表（纯确定性）。

    art：指定通道时，取象链只计该术法信号（见 _chain_evidence），
         与 match_rules(art=...) 配合实现三术各自独立裁决。
         art=None：四链全判（兼容旧调用）。
    """
    if not cands:
        return []
    xi_ji = (facts or {}).get("流年", {}).get("xi_ji")

    # 按二级标签分组，聚合取象链 / 触发 / source
    groups = {}
    for c in cands:
        groups.setdefault(c["二级标签"], []).append(c)
    present = set(groups.keys())

    results = []
    for label, members in groups.items():
        # 共振数 = 从盘面 facts 独立判定的命中取象链数（不依赖规则标注，防同源）
        chains = _chain_evidence(label, cands, facts, art)
        n = len(chains)
        triggers = []
        sources = []
        arts = set()
        for m in members:
            triggers += m.get("触发命中", [])
            sources += m.get("source", [])
            if m.get("术法"):
                arts.add(m["术法"])
        polarity = LABEL_POLARITY.get(label, "中性")
        aligned = ((polarity == "吉" and xi_ji == "喜") or
                   (polarity == "凶" and xi_ji == "忌"))

        if n >= 3:
            strength = "高"
        elif n == 2 and aligned:
            strength = "高"          # 3.4：2 链 + 喜忌方向一致 → 强
        elif n == 2:
            strength = "中"
        else:
            strength = "低"

        opp = OPPOSITE.get(label)
        in_dispute = bool(opp and opp in present)

        results.append({
            "二级标签": label,
            "术法": sorted(arts),
            "一级类": members[0]["一级类"],
            "共振强度": "低" if in_dispute else strength,
            "取象链数": n,
            "取象链": sorted(chains),
            "喜忌对齐": aligned,
            "流年喜忌": xi_ji,
            "分歧": in_dispute,
            "分歧对方": opp if in_dispute else None,
            "证据触发": sorted(set(triggers)),
            "source": sorted(set(sources)),
            "候选规则数": len(members),
        })

    # 确定性排序：强度降序 → 分歧排后 → 二级标签字典序兜底
    results.sort(key=lambda r: (
        _STRENGTH_ORDER.get(r["共振强度"], 9),
        1 if r["分歧"] else 0,
        r["二级标签"],
    ))
    return results


def format_adjudicated(adj, year=None):
    if not adj:
        return ("【共振裁决】%s 无候选事件（规则层未命中）"
                % (f"{year}年" if year else ""))
    lines = [f"【共振裁决】{year}年 共 {len(adj)} 个事件（按共振强度排序）"]
    for i, r in enumerate(adj, 1):
        tag = "⚠分歧" if r["分歧"] else r["共振强度"]
        disp = f"（与「{r['分歧对方']}」方向相反，需仲裁）" if r["分歧"] else ""
        lines.append(
            f"  {i}. [{r['一级类']}] {r['二级标签']}  共振{tag}  "
            f"取象链{r['取象链数']}={'+'.join(r['取象链'])}  "
            f"喜忌对齐={'是' if r['喜忌对齐'] else '否'}{disp}")
        lines.append(f"     证据触发：{'、'.join(r['证据触发'])}  出处：{'、'.join(r['source'])}")
    return "\n".join(lines)


def _selftest():
    # 构造一组假候选验证裁决逻辑 + 可复现
    from judge import event_rules as er
    # 用真实盘面跑某年，再裁决，跑两次断言完全一致
    import io, contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        f = er.build_facts(2001, 9, 22, 4, 1, 2017)
        c = er.match_rules(f)
    a1 = adjudicate(c, f)
    a2 = adjudicate(c, f)
    assert a1 == a2, "裁决结果不可复现"
    # ---- 共振强弱判定（基于 facts 独立取象链，不依赖规则标注）----
    def _mkfacts(ss=None, palace_stars=None, rel="平", xi_ji=None,
                 youxing=False, youchong=False, youhe=False):
        return {"流年": {"天干十神": ss, "与日支关系": rel,
                         "与年支关系": "平", "xi_ji": xi_ji},
                "原局有刑": youxing, "原局有冲": youchong, "原局有合": youhe,
                "紫微": {"十二宫星": palace_stars or {}}}

    c_marry = [{"二级标签": "结婚", "一级类": "relationships",
                "取象链": [], "触发命中": ["a"], "source": ["s"]}]
    # 结婚：十神(正财)+宫位(夫妻宫红鸾)+作用(合日支)+断语(规则命中)=4链 → 高
    assert adjudicate(c_marry, _mkfacts(ss="正财", palace_stars={"夫妻宫": ["红鸾"]},
                       rel="六合", xi_ji="喜"))[0]["共振强度"] == "高", "4链未判高"
    # 2链(十神+断语) + 喜忌对齐(吉遇喜) → 高
    assert adjudicate(c_marry, _mkfacts(ss="正财", xi_ji="喜"))[0]["共振强度"] == "高"
    # 2链(十神+断语) 不对齐 → 中
    assert adjudicate(c_marry, _mkfacts(ss="正财", xi_ji="忌"))[0]["共振强度"] == "中"
    # 单链(仅断语) → 低
    assert adjudicate(c_marry, _mkfacts(xi_ji="喜"))[0]["共振强度"] == "低"

    # ---- 分歧检出：相反事件对同现 → 双方标分歧、降置信 ----
    c_dispute = [
        {"二级标签": "进财", "一级类": "wealth", "取象链": [], "触发命中": ["x"], "source": ["s1"]},
        {"二级标签": "破财", "一级类": "wealth", "取象链": [], "触发命中": ["y"], "source": ["s2"]},
    ]
    out = adjudicate(c_dispute, _mkfacts(xi_ji="忌"))
    labels = {r["二级标签"]: r for r in out}
    assert labels["进财"]["分歧"] and labels["破财"]["分歧"], "分歧未检出"
    assert labels["进财"]["共振强度"] == "低", "分歧未降置信"

    # ---- 术法隔离（Phase 4A）：同 facts 下各通道只计本术法取象链 ----
    f_multi = _mkfacts(ss="正财", palace_stars={"夫妻宫": ["红鸾"]},
                       rel="六合", xi_ji="喜")
    ca = _chain_evidence("结婚", c_marry, f_multi, art=None)
    cb = _chain_evidence("结婚", c_marry, f_multi, art="八字")
    cz = _chain_evidence("结婚", c_marry, f_multi, art="紫微")
    assert ca == {"十神取象", "作用取象", "宫位取象", "断语取象"}, ca
    assert cb == {"十神取象", "作用取象", "断语取象"}, cb
    assert "宫位取象" not in cb, "八字通道不应计紫微宫位取象"
    assert cz == {"宫位取象", "断语取象"}, cz
    assert "十神取象" not in cz and "作用取象" not in cz, "紫微通道不应计八字信号"
    # adjudicate 透传 art：八字通道 3 链 / 紫微通道 2 链
    assert adjudicate(c_marry, f_multi, art="八字")[0]["取象链数"] == 3
    assert adjudicate(c_marry, f_multi, art="紫微")[0]["取象链数"] == 2
    # ---- 七政取象链（Phase 4C）：宫限/星曜两链独立判定，与八字/紫微隔离 ----
    f_qz = {"七政": {"流年": {"大限宫位": "疾厄", "小限宫位": "夫妻",
                              "断语": ["【太阳】吉星入官禄", "【火星】凶星入夫妻"]}}}
    c_break = [{"二级标签": "分手/离婚", "一级类": "relationships",
                "取象链": [], "触发命中": ["a"], "source": ["s"]}]
    c_inj = [{"二级标签": "外伤", "一级类": "health", "取象链": [], "触发命中": ["a"], "source": ["s"]}]
    # 结婚：小限夫妻→宫限；结婚无凶星宫→无星曜；规则命中→断语 = 2链 → 中
    assert _chain_evidence("结婚", c_marry, f_qz, art="七政") == {"七政宫限取象", "断语取象"}
    # 分手/离婚：小限夫妻→宫限；凶星入夫妻→星曜；规则命中→断语 = 3链 → 高
    assert _chain_evidence("分手/离婚", c_break, f_qz, art="七政") == \
        {"七政宫限取象", "七政星曜取象", "断语取象"}
    assert adjudicate(c_break, f_qz, art="七政")[0]["取象链数"] == 3
    assert adjudicate(c_break, f_qz, art="七政")[0]["共振强度"] == "高"
    # 外伤：大限疾厄→宫限；此盘无凶星入疾厄→无星曜；规则命中→断语 = 2链 → 中
    assert _chain_evidence("外伤", c_inj, f_qz, art="七政") == {"七政宫限取象", "断语取象"}
    # 隔离：七政通道不计八字/紫微信号
    assert "十神取象" not in _chain_evidence("分手/离婚", c_break, f_qz, art="七政")
    # art=None 兼容性：与不传 art 结果一致
    assert adjudicate(c_marry, f_multi, art=None) == adjudicate(c_marry, f_multi)
    print("[自检] 裁决逻辑通过：可复现、分歧检出、强弱判定、术法隔离正确")
    print(format_adjudicated(a1, 2017))
    print("ALL PASS")


if __name__ == "__main__":
    _selftest()
