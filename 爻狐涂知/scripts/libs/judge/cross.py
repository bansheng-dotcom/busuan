# -*- coding: utf-8 -*-
"""多术互参机器化（cross）：把 SKILL.md 第十节「多术互参」从口头要求变成可执行函数。

分工（固定组合，见 SKILL.md 第十节）：
- 成败线：六爻（成败）+ 梅花（体用）+ 小六壬（快断）
- 时空线：奇门（方位时机）+ 大六壬（人事情态应期）+ 太乙（主客胜负）

规则（R-XV-01 交叉验证）：
- 同向（全吉/全凶）→ 一致，置信度不降；
- 吉凶直接相反 → 判「信号冲突」，置信度强制降一级，并追加「仅供参考」；
- 不同侧面（互补组合且不矛盾）→ 互补，不降级。

统一返回：
  {"verdict", "consistent", "downgrade", "confidence", "note", "conflicts"[]}

用法：
  from judge import cross
  cross.merge([{"术": "六爻", "吉凶": "吉"}, {"术": "梅花", "吉凶": "凶"}])
"""

# 固定互参组合（顺序即主次）
COMBOS = {
    "成败": ("六爻", "梅花", "小六壬"),
    "时空": ("奇门", "大六壬", "太乙"),
}
# 组合内各术回答的侧面（不同侧面 → 互补不冲突）
ASPECT = {
    "六爻": "成败", "梅花": "体用动静", "小六壬": "快慢吉凶",
    "奇门": "方位时机", "大六壬": "人事情态应期", "太乙": "主客胜负",
}

_LEVELS = ("高", "中", "低")


def downgrade(conf):
    """置信度降一级（高→中→低，低仍为低）。"""
    if conf in _LEVELS:
        i = _LEVELS.index(conf)
        return _LEVELS[min(i + 1, len(_LEVELS) - 1)]
    return "低"


def _is(verdict, keys):
    return any(k in str(verdict) for k in keys)


def merge(verdicts, combo=None):
    """多术互参合并。

    verdicts: [{"术": 名称, "吉凶": 吉/凶/中/信号冲突, "置信": 可选}]
    combo: COMBOS 的键（"成败"/"时空"），或 None 按传入学法判断。
    """
    if not verdicts or not isinstance(verdicts, list):
        return {"verdict": "无信号", "consistent": False, "downgrade": False,
                "confidence": "低", "note": "未提供任何术法结论，不得下断",
                "conflicts": ["无输入"]}

    names = [str(v.get("术", "")) for v in verdicts]
    label = combo or next((k for k, v in COMBOS.items()
                           if sum(1 for n in names if n in v) >= 2), None)

    jx = [str(v.get("吉凶", "")) for v in verdicts]
    has_ji = any(_is(x, ("吉",)) and not _is(x, ("凶",)) for x in jx)
    has_xiong = any(_is(x, ("凶",)) for x in jx)
    base_conf = "高" if all(v.get("置信") in (None, "高") for v in verdicts) else "中"

    if has_ji and has_xiong:
        return {"verdict": "信号冲突", "consistent": False, "downgrade": True,
                "confidence": downgrade(base_conf),
                "note": f"{'、'.join(n for n in names)} 吉凶相反，降级为「信号冲突，仅供参考」",
                "conflicts": [f"{v.get('术')}={v.get('吉凶')}" for v in verdicts]}

    if has_ji:
        return {"verdict": "吉", "consistent": True, "downgrade": False,
                "confidence": base_conf,
                "note": f"{'、'.join(names)} 同向主吉" + (f"（{label}线互补）" if label else ""),
                "conflicts": []}
    if has_xiong:
        return {"verdict": "凶", "consistent": True, "downgrade": False,
                "confidence": base_conf,
                "note": f"{'、'.join(names)} 同向主凶" + (f"（{label}线互补）" if label else ""),
                "conflicts": []}

    return {"verdict": "中", "consistent": True, "downgrade": False,
            "confidence": "低", "note": f"{'、'.join(names)} 均非明确吉凶，按中平断",
            "conflicts": []}


def aspects(verdicts):
    """返回各术回答的侧面，用于判断「互补」还是「同侧面冲突」。"""
    return [{"术": v.get("术"), "侧面": ASPECT.get(str(v.get("术")), "未归类")}
            for v in verdicts or []]


def format_cross(r):
    """格式化互参结果（内部/校验用）。"""
    lines = [f"【多术互参】{r['verdict']}（置信 {r['confidence']}）"]
    lines.append(f"  {'降级' if r['downgrade'] else '未降级'}：{r['note']}")
    for c in r["conflicts"]:
        lines.append(f"  ⚠ {c}")
    return "\n".join(lines)
