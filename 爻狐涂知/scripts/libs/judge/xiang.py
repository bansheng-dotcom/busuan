# -*- coding: utf-8 -*-
"""多面取象结构化（xiang）：把「一个信号多张脸」从文字纪律变成可校验结构。

纪律（SKILL.md / CLAUDE.md）：同一个盘面信号（卦/爻/支/将/星）不得只取一面就下断，
必须至少给两面（正反/体用/人物与物象），并写明反例条件，否则视为「取象单薄」。

统一结构：
  faces = [{"face": 面名, "source": 出处, "confidence": 高/中/低, "counterexample": 反例条件}, ...]
返回：
  {"signal", "faces", "ok": faces>=2, "issues": []}

数据源：references/八卦取象速查.md、references/现代类象映射.md、references/射覆特征画像.md，
每条 source 标明具体速查表，便于回查。

用法：
  from judge import xiang
  xiang.faces("离")
  xiang.check(faces)
"""

CONF = ("高", "中", "低")

# 八卦：象、性、物、人、方位/时令五面（源自《梅花易数》万物类象与 references/八卦取象速查.md）
_BAGUA = {
    "乾": [("象", "天、圆、君父", "references/八卦取象速查.md"),
           ("性", "刚健、主动、果决", "references/八卦取象速查.md"),
           ("物", "金玉、圆物、贵重硬物", "references/射覆特征画像.md"),
           ("人", "长者、领导、父辈", "references/现代类象映射.md")],
    "兑": [("象", "泽、口、毁折", "references/八卦取象速查.md"),
           ("性", "喜悦、口舌、言语", "references/八卦取象速查.md"),
           ("物", "金属、刀剪、有声之物", "references/射覆特征画像.md"),
           ("人", "少女、说客、演艺者", "references/现代类象映射.md")],
    "离": [("象", "火、日、电、文书", "references/八卦取象速查.md"),
           ("性", "明亮、附丽、外刚内柔", "references/八卦取象速查.md"),
           ("物", "雉、龟蟹蚌、干燥轻浮物", "references/射覆特征画像.md"),
           ("人", "中女、文士、目明者", "references/现代类象映射.md")],
    "震": [("象", "雷、动、长子", "references/八卦取象速查.md"),
           ("性", "奋动、惊惧、突发", "references/八卦取象速查.md"),
           ("物", "竹木、乐器、有声震动之物", "references/射覆特征画像.md"),
           ("人", "长男、行动者", "references/现代类象映射.md")],
    "巽": [("象", "风、木、长女", "references/八卦取象速查.md"),
           ("性", "顺入、进退、不决", "references/八卦取象速查.md"),
           ("物", "绳、香、细长柔物", "references/射覆特征画像.md"),
           ("人", "长女、谋士、往来者", "references/现代类象映射.md")],
    "坎": [("象", "水、月、沟渠、险", "references/八卦取象速查.md"),
           ("性", "陷、智、隐伏", "references/八卦取象速查.md"),
           ("物", "液体、鱼、带核之物", "references/射覆特征画像.md"),
           ("人", "中男、盗、医", "references/现代类象映射.md")],
    "艮": [("象", "山、止、少男", "references/八卦取象速查.md"),
           ("性", "静止、阻隔、笃实", "references/八卦取象速查.md"),
           ("物", "土石、瓜果、坚硬有节之物", "references/射覆特征画像.md"),
           ("人", "少男、隐者、守成者", "references/现代类象映射.md")],
    "坤": [("象", "地、母、众", "references/八卦取象速查.md"),
           ("性", "柔顺、承载、迟缓", "references/八卦取象速查.md"),
           ("物", "布帛、陶瓦、方形柔软物", "references/射覆特征画像.md"),
           ("人", "老母、众人、农人", "references/现代类象映射.md")],
}

# 五行：性/色/形/器官 四面
_WUXING = {
    "木": [("性", "生发、条达、仁", "references/术语百科.md"),
           ("色", "青、绿", "references/现代类象映射.md"),
           ("形", "长直、细高", "references/射覆特征画像.md"),
           ("体", "肝胆、筋", "references/现代类象映射.md")],
    "火": [("性", "炎上、明亮、礼", "references/术语百科.md"),
           ("色", "赤、紫", "references/现代类象映射.md"),
           ("形", "尖、扁、有孔窍", "references/射覆特征画像.md"),
           ("体", "心、小肠、目", "references/现代类象映射.md")],
    "土": [("性", "厚载、中和、信", "references/术语百科.md"),
           ("色", "黄、褐", "references/现代类象映射.md"),
           ("形", "方、厚重", "references/射覆特征画像.md"),
           ("体", "脾胃、肌肉", "references/现代类象映射.md")],
    "金": [("性", "肃杀、收敛、义", "references/术语百科.md"),
           ("色", "白、银", "references/现代类象映射.md"),
           ("形", "圆、硬、有声", "references/射覆特征画像.md"),
           ("体", "肺、大肠、皮毛", "references/现代类象映射.md")],
    "水": [("性", "润下、流动、智", "references/术语百科.md"),
           ("色", "黑、玄", "references/现代类象映射.md"),
           ("形", "曲、软、有核", "references/射覆特征画像.md"),
           ("体", "肾、膀胱、耳", "references/现代类象映射.md")],
}

# 十二天将：主事/吉凶/人物 三面（《六壬大全》十二天将主事总纲）
_TIANJIANG = {
    "青龙": [("主事", "财喜、升迁、富足", "六壬大全:2375"),
             ("吉凶", "吉", "六壬大全:2375"),
             ("人物", "贵人、尊长、有钱人", "references/六壬分类占断速查.md")],
    "白虎": [("主事", "死丧、道路、血光", "六壬大全:2375"),
             ("吉凶", "凶", "六壬大全:2375"),
             ("人物", "武人、病者、丧家", "references/六壬分类占断速查.md")],
    "玄武": [("主事", "盗贼、暗昧、失脱", "六壬大全:2375"),
             ("吉凶", "凶", "六壬大全:2375"),
             ("人物", "盗、骗子、暗中人", "references/六壬分类占断速查.md")],
    "朱雀": [("主事", "文书、口舌、信息", "六壬大全:2375"),
             ("吉凶", "中", "六壬大全:2375"),
             ("人物", "信使、教师、讼者", "references/六壬分类占断速查.md")],
    "六合": [("主事", "婚姻、和合、交易", "六壬大全:2375"),
             ("吉凶", "吉", "六壬大全:2375"),
             ("人物", "媒人、合伙人", "references/六壬分类占断速查.md")],
    "勾陈": [("主事", "斗讼、勾连、田土", "六壬大全:2375"),
             ("吉凶", "凶", "六壬大全:2375"),
             ("人物", "讼者、争产者", "references/六壬分类占断速查.md")],
}


def faces(signal, domain=None):
    """取某信号的多面类象。

    domain 缺省按信号自动判（八卦→五行→天将）。返回
    {signal, domain, faces[], ok}；未收录返回 ok=False 且 faces=[]（不臆造）。
    """
    table, dom = None, domain
    if dom is None:
        if signal in _BAGUA:
            table, dom = _BAGUA, "八卦"
        elif signal in _WUXING:
            table, dom = _WUXING, "五行"
        elif signal in _TIANJIANG:
            table, dom = _TIANJIANG, "天将"
    else:
        table = {"八卦": _BAGUA, "五行": _WUXING, "天将": _TIANJIANG}.get(dom)

    if not table or signal not in table:
        return {"signal": signal, "domain": dom, "faces": [], "ok": False,
                "issues": [f"「{signal}」未收录多面类象，须按典籍另参，不得只取一面"]}

    out = []
    for face, content, src in table[signal]:
        out.append({
            "face": face,
            "content": content,
            "source": src,
            "confidence": "中",
            "counterexample": _counterexample(dom, signal, face),
        })
    return {"signal": signal, "domain": dom, "faces": out,
            "ok": len(out) >= 2, "issues": [] if len(out) >= 2 else ["面数不足 2，取象单薄"]}


def _counterexample(dom, signal, face):
    """为每一面写反例条件：什么情况下这一面不成立。"""
    if dom == "八卦":
        return f"若盘面另见克制或落空，{signal}之「{face}」不作实断"
    if dom == "五行":
        return f"若{signal}在月令休囚或受冲，其「{face}」仅作倾向不作定论"
    if dom == "天将":
        return f"若{signal}落空亡或受制，其「{face}」减弱，不可单凭此面定性"
    return "须结合旺衰与所问之事再定"


def check(fs):
    """校验取象是否合格：≥2 面、每面有 source 与 counterexample、面名不重复。"""
    issues = []
    if not isinstance(fs, list) or len(fs) < 2:
        issues.append("面数不足 2")
    names = set()
    for i, f in enumerate(fs or []):
        if not isinstance(f, dict):
            issues.append(f"faces[{i}] 不是对象")
            continue
        if not str(f.get("face", "")).strip():
            issues.append(f"faces[{i}] 缺 face")
        if f.get("face") in names:
            issues.append(f"faces[{i}] 面名重复「{f.get('face')}」")
        names.add(f.get("face"))
        if not str(f.get("source", "")).strip():
            issues.append(f"faces[{i}] 缺 source")
        if not str(f.get("counterexample", "")).strip():
            issues.append(f"faces[{i}] 缺 counterexample")
        if f.get("confidence") not in CONF:
            issues.append(f"faces[{i}] confidence 非法")
    return {"ok": not issues, "issues": issues}


def format_faces(r):
    """把取象结果格式化为可读文本（内部/校验用）。"""
    lines = [f"【多面取象】{r['signal']}（{r.get('domain') or '未归类'}）"]
    for f in r["faces"]:
        lines.append(f"  · {f['face']}：{f['content']}（{f['source']}；置信 {f['confidence']}）")
        lines.append(f"    反例：{f['counterexample']}")
    if r.get("issues"):
        lines.append("  ⚠ " + "；".join(r["issues"]))
    return "\n".join(lines)
