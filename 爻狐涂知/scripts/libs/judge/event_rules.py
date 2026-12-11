# -*- coding: utf-8 -*-
"""事件标签规则库 + 匹配引擎（Phase 2 · 建事件标签规则库）。

职责：把「原局有象 + 岁运引动」落成可判定的事件候选。
纪律（升级方案 3.2 / 3.4）：
  - 每条规则的触发/反例是可判定谓词（非自然语言铁断）；
  - 每条规则 source 指向典籍 passage-id，可用 scripts/classical_search.py 回查原文；
  - 取象链字段标记信号来源（十神/宫位/作用/断语），供 Phase 3 防同源污染裁决；
  - 单条命中只给「候选」不下定论；共振排序在 Phase 3。

用法：
  from judge import event_rules
  facts = event_rules.build_facts(2001, 9, 22, 4, 1, year=2024)
  cands = event_rules.match_rules(facts)
"""
import os
import sys

# 让本模块可独立运行（直接 python event_rules.py 时把 scripts/libs 加入 path）
_LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
if os.path.abspath(_LIB) not in sys.path:
    sys.path.insert(0, os.path.abspath(_LIB))

from pan import bazi_liunian
import xingchong
from judge import yuanqu

# 天干 → (五行, 阴阳)：1=阳 0=阴
_GAN = {"甲": ("木", 1), "乙": ("木", 0), "丙": ("火", 1), "丁": ("火", 0),
        "戊": ("土", 1), "己": ("土", 0), "庚": ("金", 1), "辛": ("金", 0),
        "壬": ("水", 1), "癸": ("水", 0)}
_SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
_KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}


def shishen_of(ri_gan, other_gan):
    """以日主为中心，计算 other_gan 的十神（精确到正偏）。"""
    if ri_gan not in _GAN or other_gan not in _GAN:
        return None
    rw, ry = _GAN[ri_gan]
    ow, oy = _GAN[other_gan]
    same_yin = (ry == oy)
    if rw == ow:
        return "比肩" if same_yin else "劫财"
    if _SHENG[rw] == ow:          # 我生
        return "食神" if same_yin else "伤官"
    if _KE[rw] == ow:             # 我克
        return "偏财" if same_yin else "正财"
    if _KE[ow] == rw:             # 克我
        return "七杀" if same_yin else "正官"
    if _SHENG[ow] == rw:          # 生我
        return "偏印" if same_yin else "正印"
    return None


# ---------- 七政原局缓存（同出生盘只排一次，供多年流年复用）----------
_QZ_BD_CACHE = {}


def _get_qz_bd(y, mo, d, hour, gender, lon):
    """取七政原局 bd（命宫地支 + 星曜黄经），按出生盘缓存，避免每年重排。"""
    key = (y, mo, d, hour, gender)
    if key not in _QZ_BD_CACHE:
        try:
            from pan import qizheng as _qz
            s = f"{y:04d}-{mo:02d}-{d:02d} {hour:02d}:00"
            qp = _qz.qizheng_pan(s) if lon is None else _qz.qizheng_pan(s, lon=lon)
            ming = (qp.get("命宫") or {}).get("地支")
            stars = {nm: info.get("黄经", 180.0) for nm, info in
                     {**qp.get("七政", {}), **qp.get("四余", {})}.items()}
            _QZ_BD_CACHE[key] = {"出生年份": y, "命宫地支": ming, "星曜位置": stars}
        except Exception as e:  # noqa: BLE001
            _QZ_BD_CACHE[key] = {"错误": str(e)}
    return _QZ_BD_CACHE[key]


# ---------- facts 构造 ----------
def build_facts(y, mo, d, hour, gender, year, lon=None):
    """构造某年的盘面事实：原局取象 + 该年流年 + 紫微 + 七政（均 best-effort）。"""
    nat = yuanqu.bazi_yuanqu(y, mo, d, hour, gender)
    ld = bazi_liunian.liunian_deep(y, mo, d, gender, start=year, n=1, hour=hour)
    row = ld["data"][0]
    lg, lz = row["gz"][0], row["gz"][1]
    ri_gan = nat["日主"]["干"]
    ri_zhi = nat["四柱"][2]["地支"]
    nian_zhi = nat["四柱"][0]["地支"]

    def _zhi_rel(a, b):
        try:
            return xingchong.zhi_relation(a, b)["主关系"]
        except Exception:
            return "平"

    # 原局柱间是否有某类关系
    def _nat_rel_has(kw):
        for r in nat.get("原局柱间关系", []):
            rels = r.get("支", {}).get("关系列表", [])
            if any(kw in rel for rel in rels):
                return True
            if kw in (r.get("干", {}).get("关系", "") or ""):
                return True
        return False

    facts = {
        "原局": nat,
        "日主干": ri_gan, "日支": ri_zhi, "日主五行": nat["日主"]["五行"],
        "身强弱档次": nat["身强弱"]["档次"],
        "喜": nat["喜忌"]["喜"], "忌": nat["喜忌"]["忌"],
        "原局透干十神": [p["天干十神"] for i, p in enumerate(nat["四柱"]) if i != 2],
        "原局有冲": _nat_rel_has("冲"),
        "原局有刑": _nat_rel_has("刑"),
        "原局有合": _nat_rel_has("合"),
        "流年": {
            "年": year, "干": lg, "支": lz,
            "天干十神": shishen_of(ri_gan, lg),
            "与日支关系": _zhi_rel(lz, ri_zhi),
            "与年支关系": _zhi_rel(lz, nian_zhi),
            "xi_ji": row.get("xi_ji"), "chonghe": row.get("chonghe", []),
            "大运": row.get("dayun"),
        },
    }
    # 紫微 best-effort：失败不影响八字候选
    try:
        zw = yuanqu.ziwei_yuanqu(y, mo, d, hour, gender)
        palaces = {}
        for g in zw.get("十二宫", []):
            name = g.get("宫")
            if not name:
                continue
            stars = []
            for s in g.get("主星", []) or []:
                stars.append(s[0] if isinstance(s, (list, tuple)) else s)
            stars += list(g.get("辅星", []) or [])
            palaces[name] = stars
        facts["紫微"] = {"命宫": zw.get("命宫"), "十二宫星": palaces}
    except Exception:
        facts["紫微"] = None
    # 七政 best-effort：失败不影响八字/紫微候选（Phase 4C 七政通道）
    try:
        from pan import liunian as _ln
        bd = _get_qz_bd(y, mo, d, hour, gender, lon)
        if "错误" in bd:
            facts["七政"] = None
        else:
            r = _ln.LiuNianCalculator().analyze_liu_nian(bd, year)
            facts["七政"] = {
                "命宫地支": bd.get("命宫地支"),
                "流年": {
                    "年": year,
                    "大限宫位": r["大限"].get("大限宫位"),
                    "大限吉凶": r["大限"].get("大限吉凶"),
                    "小限宫位": r["小限"].get("小限宫位"),
                    "小限吉凶": r["小限"].get("小限吉凶"),
                    "评分": r.get("流年评分"),
                    "判断": r.get("流年判断"),
                    "断语": r.get("流年断语", []),
                },
            }
    except Exception:
        facts["七政"] = None
    return facts


# ---------- 谓词注册 ----------
PREDICATES = {}


def pred(name):
    def deco(fn):
        PREDICATES[name] = fn
        return fn
    return deco


def _流年干透(f, ss):
    return f["流年"]["天干十神"] == ss


@pred("流年干透正财")
def _p(f): return _流年干透(f, "正财")
@pred("流年干透偏财")
def _p(f): return _流年干透(f, "偏财")
@pred("流年干透财")
def _p(f): return _流年干透(f, "正财") or _流年干透(f, "偏财")
@pred("流年干透正官")
def _p(f): return _流年干透(f, "正官")
@pred("流年干透七杀")
def _p(f): return _流年干透(f, "七杀")
@pred("流年干透官杀")
def _p(f): return _流年干透(f, "正官") or _流年干透(f, "七杀")
@pred("流年干透比肩")
def _p(f): return _流年干透(f, "比肩")
@pred("流年干透劫财")
def _p(f): return _流年干透(f, "劫财")
@pred("流年干透比劫")
def _p(f): return _流年干透(f, "比肩") or _流年干透(f, "劫财")
@pred("流年干透食神")
def _p(f): return _流年干透(f, "食神")
@pred("流年干透伤官")
def _p(f): return _流年干透(f, "伤官")
@pred("流年干透食伤")
def _p(f): return _流年干透(f, "食神") or _流年干透(f, "伤官")
@pred("流年干透正印")
def _p(f): return _流年干透(f, "正印")
@pred("流年干透偏印")
def _p(f): return _流年干透(f, "偏印")
@pred("流年干透印")
def _p(f): return _流年干透(f, "正印") or _流年干透(f, "偏印")


@pred("身旺")
def _p(f): return "旺" in f["身强弱档次"]
@pred("身弱")
def _p(f): return "弱" in f["身强弱档次"]


def _原局透(f, names):
    return any(s in f["原局透干十神"] for s in names)
@pred("原局透比劫")
def _p(f): return _原局透(f, ["比肩", "劫财"])
@pred("原局透财")
def _p(f): return _原局透(f, ["正财", "偏财"])
@pred("原局透官杀")
def _p(f): return _原局透(f, ["正官", "七杀"])
@pred("原局透食伤")
def _p(f): return _原局透(f, ["食神", "伤官"])
@pred("原局透印")
def _p(f): return _原局透(f, ["正印", "偏印"])
@pred("原局透正官")
def _p(f): return "正官" in f["原局透干十神"]
@pred("原局有冲")
def _p(f): return bool(f.get("原局有冲"))
@pred("原局有刑")
def _p(f): return bool(f.get("原局有刑"))
@pred("原局有合")
def _p(f): return bool(f.get("原局有合"))


@pred("流年冲日支")
def _p(f): return f["流年"]["与日支关系"] == "六冲"
@pred("流年合日支")
def _p(f): return f["流年"]["与日支关系"] == "六合"
@pred("流年冲年支")
def _p(f): return f["流年"]["与年支关系"] == "六冲"
@pred("流年为喜")
def _p(f): return f["流年"]["xi_ji"] == "喜"
@pred("流年为忌")
def _p(f): return f["流年"]["xi_ji"] == "忌"


def _紫微宫有(f, palace, stars):
    zw = f.get("紫微")
    if not zw:
        return False
    pal = zw.get("十二宫星", {}).get(palace, [])
    return any(s in pal for s in stars)
_SHA = ["擎羊", "陀罗", "火星", "铃星", "地空", "地劫"]
@pred("紫微迁移宫见天马")
def _p(f): return _紫微宫有(f, "迁移宫", ["天马"])
@pred("紫微夫妻宫见红鸾")
def _p(f): return _紫微宫有(f, "夫妻宫", ["红鸾", "天喜"])
@pred("紫微命宫见贪狼")
def _p(f): return _紫微宫有(f, "命宫", ["贪狼"])
@pred("紫微夫妻宫见煞")
def _p(f): return _紫微宫有(f, "夫妻宫", _SHA)
@pred("紫微迁移宫见煞")
def _p(f): return _紫微宫有(f, "迁移宫", _SHA)


# ---------- 七政谓词（Phase 4C · 术法隔离，仅七政通道使用）----------
_QZ_PALACES = ["命宫", "财帛", "兄弟", "田宅", "男女", "奴仆",
               "夫妻", "疾厄", "迁移", "官禄", "福德", "相貌"]


def _qz(f):
    return ((f.get("七政") or {}).get("流年")) or {}


# 大限/小限入某宫（默认参数绑定循环变量，避免闭包陷阱）
for _p in _QZ_PALACES:
    PREDICATES[f"七政大限{_p}"] = lambda f, _p=_p: _qz(f).get("大限宫位") == _p
    PREDICATES[f"七政小限{_p}"] = lambda f, _p=_p: _qz(f).get("小限宫位") == _p

PREDICATES["七政大限凶"] = lambda f: _qz(f).get("大限吉凶") == "凶"
PREDICATES["七政大限吉"] = lambda f: _qz(f).get("大限吉凶") == "吉"
PREDICATES["七政小限凶"] = lambda f: _qz(f).get("小限吉凶") == "凶"
PREDICATES["七政小限吉"] = lambda f: _qz(f).get("小限吉凶") == "吉"
PREDICATES["七政流年凶"] = lambda f: (_qz(f).get("评分") or 50) <= 40
PREDICATES["七政流年吉"] = lambda f: (_qz(f).get("评分") or 50) >= 60


def _qz_xiong_ru(f, palace):
    return any(f"凶星入{palace}" in ln for ln in (_qz(f).get("断语") or []))


PREDICATES["七政凶星入命宫"] = lambda f: _qz_xiong_ru(f, "命宫")
PREDICATES["七政凶星入疾厄"] = lambda f: _qz_xiong_ru(f, "疾厄")
PREDICATES["七政凶星入夫妻"] = lambda f: _qz_xiong_ru(f, "夫妻")


# ---------- 规则库（7 个一级类）----------
# 每条：id / 术法(八字/紫微/七政) / 一级类 / 二级标签 / 触发(谓词AND) /
#       反例(命中任一即降级) / source(passage-id) / confidence / 取象链
# 术法隔离（Phase 4A）：每条规则只归属单一术法；原跨术法混合规则已拆为
#   各术法独立规则（同二级标签，不同 id 后缀 _b=八字 / _z=紫微），
#   运行时 match_rules(art=...) 只跑该术法规则，确保通道独立、不跨术叠加。
ARTS = ("八字", "紫微", "七政")
RULES = [
    # ---- wealth 财运（八字）----
    {"id": "wealth_进财_01", "术法": "八字", "一级类": "wealth", "二级标签": "进财",
     "触发": ["流年干透财", "身旺", "流年为喜"],
     "反例": ["原局透比劫", "流年冲日支"],
     "source": ["三命通会:1686"], "confidence": "中",
     "取象链": ["十神取象", "作用取象"]},
    {"id": "wealth_破财_02", "术法": "八字", "一级类": "wealth", "二级标签": "破财",
     "触发": ["流年干透比劫", "原局透财", "流年为忌"],
     "反例": ["原局透官杀"],
     "source": ["千里命稿:1303", "命理探源:1038"], "confidence": "中",
     "取象链": ["十神取象", "作用取象"]},
    {"id": "wealth_投资得失_03", "术法": "八字", "一级类": "wealth", "二级标签": "投资得失",
     "触发": ["流年干透偏财", "原局有冲", "身弱"],
     "反例": [],
     "source": ["渊海子平:254"], "confidence": "低",
     "取象链": ["十神取象", "作用取象"]},

    # ---- health 健康（八字）----
    {"id": "health_外伤_04", "术法": "八字", "一级类": "health", "二级标签": "外伤",
     "触发": ["流年干透七杀", "流年冲日支"],
     "反例": ["流年干透食神"],
     "source": ["三命通会:687", "五行精纪:3505"], "confidence": "中",
     "取象链": ["十神取象", "作用取象"]},
    {"id": "health_炎症热病_05", "术法": "八字", "一级类": "health", "二级标签": "炎症/热病",
     "触发": ["流年干透伤官", "流年为忌", "身弱"],
     "反例": [],
     "source": ["三命通会:1744"], "confidence": "低",
     "取象链": ["十神取象", "断语取象"]},
    {"id": "health_手术_06", "术法": "八字", "一级类": "health", "二级标签": "手术",
     "触发": ["原局有冲", "流年冲日支", "流年干透官杀"],
     "反例": [],
     "source": ["三命通会:2158", "五行精纪:4109"], "confidence": "低",
     "取象链": ["作用取象", "宫位取象"]},

    # ---- career 事业学业（八字）----
    {"id": "career_升迁_07", "术法": "八字", "一级类": "career", "二级标签": "升迁",
     "触发": ["流年干透正官", "流年为喜", "原局透印"],
     "反例": ["流年干透伤官"],
     "source": ["三命通会:1603"], "confidence": "中",
     "取象链": ["十神取象", "宫位取象"]},
    {"id": "career_降职失业_08", "术法": "八字", "一级类": "career", "二级标签": "降职失业",
     "触发": ["流年干透伤官", "原局透正官", "流年为忌"],
     "反例": [],
     "source": ["三命通会:1744"], "confidence": "中",
     "取象链": ["十神取象", "断语取象"]},
    {"id": "career_升学_09", "术法": "八字", "一级类": "career", "二级标签": "升学",
     "触发": ["流年干透正印", "流年为喜"],
     "反例": ["流年干透财"],
     "source": ["三命通会:600", "千里命稿:2276"], "confidence": "中",
     "取象链": ["十神取象"]},

    # ---- relationships 感情婚姻 ----
    # 结婚：原混合规则（八字合日支 + 紫微夫妻宫红鸾）拆为两术法独立规则
    {"id": "rel_结婚_10", "术法": "八字", "一级类": "relationships", "二级标签": "结婚",
     "触发": ["流年合日支"],
     "反例": ["流年冲日支"],
     "source": ["三命通会:578"], "confidence": "中",
     "取象链": ["作用取象"]},
    {"id": "rel_结婚_10z", "术法": "紫微", "一级类": "relationships", "二级标签": "结婚",
     "触发": ["紫微夫妻宫见红鸾"],
     "反例": [],
     "source": ["紫微斗数全书:291"], "confidence": "中",
     "取象链": ["宫位取象"]},
    {"id": "rel_分手离婚_11", "术法": "八字", "一级类": "relationships", "二级标签": "分手/离婚",
     "触发": ["流年冲日支", "流年干透比劫"],
     "反例": [],
     "source": ["三命通会:6182"], "confidence": "中",
     "取象链": ["作用取象", "十神取象"]},
    # 桃花：原混合规则（八字干透偏财 + 紫微命宫贪狼）拆为两术法独立规则
    {"id": "rel_桃花_12", "术法": "八字", "一级类": "relationships", "二级标签": "桃花",
     "触发": ["流年干透偏财"],
     "反例": [],
     "source": ["渊海子平:254"], "confidence": "低",
     "取象链": ["十神取象"]},
    {"id": "rel_桃花_12z", "术法": "紫微", "一级类": "relationships", "二级标签": "桃花",
     "触发": ["紫微命宫见贪狼"],
     "反例": [],
     "source": ["紫微斗数全书:54"], "confidence": "低",
     "取象链": ["宫位取象"]},

    # ---- kinship 六亲（八字）----
    {"id": "kin_得子_13", "术法": "八字", "一级类": "kinship", "二级标签": "得子",
     "触发": ["流年干透食神", "流年为喜"],
     "反例": ["流年干透偏印"],
     "source": ["三命通会:1746", "三命通会:611"], "confidence": "中",
     "取象链": ["十神取象"]},
    {"id": "kin_长辈健康_14", "术法": "八字", "一级类": "kinship", "二级标签": "长辈健康",
     "触发": ["流年冲年支", "流年干透官杀"],
     "反例": [],
     "source": ["三命通会:340", "三命通会:5372"], "confidence": "中",
     "取象链": ["宫位取象", "作用取象"]},
    {"id": "kin_手足纷争_15", "术法": "八字", "一级类": "kinship", "二级标签": "手足纷争",
     "触发": ["流年干透比劫", "原局有冲"],
     "反例": [],
     "source": ["三命通会:340"], "confidence": "低",
     "取象链": ["十神取象", "作用取象"]},

    # ---- mobility 变动迁移 ----
    # 搬家/远行：原混合规则（八字冲日支 + 紫微迁移宫天马）拆为两术法独立规则
    {"id": "mob_搬家远行_16", "术法": "八字", "一级类": "mobility", "二级标签": "搬家/远行",
     "触发": ["流年冲日支"],
     "反例": [],
     "source": ["五行精纪:4241"], "confidence": "中",
     "取象链": ["作用取象"]},
    {"id": "mob_搬家远行_16z", "术法": "紫微", "一级类": "mobility", "二级标签": "搬家/远行",
     "触发": ["紫微迁移宫见天马"],
     "反例": [],
     "source": ["紫微斗数全书:250"], "confidence": "中",
     "取象链": ["宫位取象"]},
    {"id": "mob_出国换环境_17", "术法": "紫微", "一级类": "mobility", "二级标签": "出国/换环境",
     "触发": ["紫微迁移宫见天马", "紫微迁移宫见煞"],
     "反例": [],
     "source": ["紫微斗数全书:252"], "confidence": "低",
     "取象链": ["宫位取象"]},

    # ---- litigation 人际官非（八字）----
    {"id": "lit_口舌官非_18", "术法": "八字", "一级类": "litigation", "二级标签": "口舌/官非",
     "触发": ["流年干透伤官", "原局透正官", "流年为忌"],
     "反例": [],
     "source": ["三命通会:1744"], "confidence": "中",
     "取象链": ["十神取象", "断语取象"]},
    {"id": "lit_合伙纠纷_19", "术法": "八字", "一级类": "litigation", "二级标签": "合伙纠纷",
     "触发": ["原局透比劫", "流年干透财"],
     "反例": [],
     "source": ["千里命稿:1303", "三命通会:340"], "confidence": "低",
     "取象链": ["十神取象", "作用取象"]},

    # ---- 七政四余（Phase 4C · 大限/小限入宫 + 流年星曜吉凶，独立通道）----
    {"id": "qz_结婚_21", "术法": "七政", "一级类": "relationships", "二级标签": "结婚",
     "触发": ["七政小限夫妻"],
     "反例": ["七政小限凶"],
     "source": ["张果星宗:392", "星学大成:134"], "confidence": "低",
     "取象链": ["七政宫限取象"]},
    {"id": "qz_分手离婚_22", "术法": "七政", "一级类": "relationships", "二级标签": "分手/离婚",
     "触发": ["七政小限夫妻", "七政小限凶"],
     "反例": [],
     "source": ["张果星宗:140"], "confidence": "中",
     "取象链": ["七政宫限取象"]},
    {"id": "qz_外伤_23", "术法": "七政", "一级类": "health", "二级标签": "外伤",
     "触发": ["七政小限疾厄", "七政小限凶"],
     "反例": [],
     "source": ["张果星宗:1369", "星学大成:507"], "confidence": "中",
     "取象链": ["七政宫限取象"]},
    {"id": "qz_搬家远行_24", "术法": "七政", "一级类": "mobility", "二级标签": "搬家/远行",
     "触发": ["七政小限迁移"],
     "反例": [],
     "source": ["张果星宗:392", "张果星宗:140"], "confidence": "低",
     "取象链": ["七政宫限取象"]},
    {"id": "qz_升学升迁_25", "术法": "七政", "一级类": "career", "二级标签": "升迁",
     "触发": ["七政小限官禄", "七政小限吉"],
     "反例": [],
     "source": ["张果星宗:360", "张果星宗:341"], "confidence": "中",
     "取象链": ["七政宫限取象"]},
    {"id": "qz_降职失业_26", "术法": "七政", "一级类": "career", "二级标签": "降职失业",
     "触发": ["七政小限官禄", "七政小限凶"],
     "反例": [],
     "source": ["张果星宗:360"], "confidence": "中",
     "取象链": ["七政宫限取象"]},
    {"id": "qz_进财_27", "术法": "七政", "一级类": "wealth", "二级标签": "进财",
     "触发": ["七政小限财帛", "七政小限吉"],
     "反例": [],
     "source": ["张果星宗:138", "星学大成:138"], "confidence": "中",
     "取象链": ["七政宫限取象"]},
    {"id": "qz_破财灾厄_28", "术法": "七政", "一级类": "wealth", "二级标签": "破财",
     "触发": ["七政凶星入命宫"],
     "反例": [],
     "source": ["星学大成:507", "张果星宗:1377"], "confidence": "低",
     "取象链": ["七政星曜取象"]},
]


# ---------- 匹配引擎 ----------
def match_rules(facts, art=None):
    """对某年 facts 跑规则，返回候选事件列表（单条命中=候选，不下定论）。

    art=None：跑全部规则（兼容旧调用，行为不变）；
    art in ARTS：只跑该术法规则，实现三术通道隔离（Phase 4A）。
    """
    cands = []
    for r in RULES:
        if art is not None and r.get("术法") != art:
            continue
        trig_ok = all(PREDICATES.get(c, lambda f: False)(facts) for c in r["触发"])
        if not trig_ok:
            continue
        anti_hit = [c for c in r["反例"] if PREDICATES.get(c, lambda f: False)(facts)]
        cands.append({
            "id": r["id"], "术法": r["术法"],
            "一级类": r["一级类"], "二级标签": r["二级标签"],
            "confidence": r["confidence"], "取象链": r["取象链"],
            "source": r["source"],
            "触发命中": list(r["触发"]), "反例命中": anti_hit,
            "状态": "候选" if not anti_hit else "候选(有反例)",
        })
    return cands


def format_candidates(cands, year=None):
    if not cands:
        return ("【事件候选】%s 无命中（规则层未给候选，需结合上下文或 Phase 3 扩展）"
                % (f"{year}年" if year else ""))
    lines = [f"【事件候选】{year}年 命中 {len(cands)} 条（单条=候选，共振裁决见 Phase 3）"]
    for c in cands:
        lines.append(
            f"  · [{c['一级类']}] {c['二级标签']}（置信 {c['confidence']}，{c['状态']}）")
        lines.append(f"    触发：{' + '.join(c['触发命中'])}")
        if c["反例命中"]:
            lines.append(f"    反例命中：{'、'.join(c['反例命中'])}")
        lines.append(f"    取象链：{'/'.join(c['取象链'])}  出处：{'、'.join(c['source'])}")
    return "\n".join(lines)


# ---------- 自检 ----------
def _selftest():
    # 1) 所有规则引用的谓词都已注册
    missing = set()
    for r in RULES:
        for c in r["触发"] + r["反例"]:
            if c not in PREDICATES:
                missing.add(c)
    assert not missing, f"规则引用了未注册谓词：{missing}"
    # 2) 每条规则至少 2 个取象链（防同源，单一取象链除外但需≥1）
    assert all(len(r["取象链"]) >= 1 for r in RULES), "存在空取象链规则"
    # 3) 每条规则有 source
    assert all(r["source"] for r in RULES), "存在无 source 规则"
    # 3.5) 术法归属隔离：每条规则有且仅有一个合法术法
    assert all(r.get("术法") in ARTS for r in RULES), "存在非法或缺失术法的规则"
    ids = [r["id"] for r in RULES]
    assert len(ids) == len(set(ids)), "存在重复规则 id"
    # 4) 用户盘 2024 年跑通（不报错，能出候选集合）
    f = build_facts(2001, 9, 22, 4, 1, year=2024, lon=118.9)
    c = match_rules(f)
    assert isinstance(c, list), "match_rules 未返回列表"
    # 4.5) art 过滤生效：三通道互不污染；art=None = 三通道并集（兼容旧行为）
    c_bz = match_rules(f, art="八字")
    c_zw = match_rules(f, art="紫微")
    c_qz = match_rules(f, art="七政")
    assert all(x["术法"] == "八字" for x in c_bz), "八字通道混入非八字候选"
    assert all(x["术法"] == "紫微" for x in c_zw), "紫微通道混入非紫微候选"
    assert all(x["术法"] == "七政" for x in c_qz), "七政通道混入非七政候选"
    assert {x["id"] for x in c} == {x["id"] for x in c_bz} | {x["id"] for x in c_zw} | {x["id"] for x in c_qz}, \
        "art=None 结果 ≠ 八字∪紫微∪七政（兼容性破坏）"
    # 七政通道（Phase 4C）：规则≥5、关键谓词已注册、真实盘能触发
    assert sum(1 for r in RULES if r["术法"] == "七政") >= 5, "七政规则不足 5 条"
    assert all(p in PREDICATES for p in
               ["七政小限夫妻", "七政小限疾厄", "七政小限官禄", "七政凶星入命宫"]), \
        "七政谓词缺失"
    f14 = build_facts(2001, 9, 22, 4, 1, year=2014, lon=118.9)  # 2014 小限走夫妻
    c14_qz = match_rules(f14, art="七政")
    assert c14_qz and all(x["术法"] == "七政" for x in c14_qz), \
        "七政通道在 2014 真实盘未产出候选"
    print(f"[自检] 规则 {len(RULES)} 条（八字{sum(1 for r in RULES if r['术法']=='八字')} / "
          f"紫微{sum(1 for r in RULES if r['术法']=='紫微')} / "
          f"七政{sum(1 for r in RULES if r['术法']=='七政')}），谓词 {len(PREDICATES)} 个，缺失谓词 0")
    print(format_candidates(c, 2024))
    print("ALL PASS")


if __name__ == "__main__":
    _selftest()
