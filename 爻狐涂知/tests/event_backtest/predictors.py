# -*- coding: utf-8 -*-
"""前事反推回测 · 预测器适配器。

每个预测器是一个函数：predictor(record) -> {"scores": {year: float}, "cat_scores": {cat: {year: float}}}
- scores[year]       = 该年总体异动分（用于「任意事件」AUC）
- cat_scores[c][year] = 该年在类别 c 上的得分（用于类别条件 AUC）；无映射则该年该类别得分=0（缺席）

qianshi_v1：当前 qianshi 模块原样输出，不做任何改进——作为后续所有版本的对照基线。
领域→类别映射只取语义明确的；模糊/跨类领域（变动出行、重大变动、精神享受等）不映射到具体类别，
只贡献总体异动分。这样 v1 的类别分数是保守的、可审计的。
"""
import os
import sys
import json
import hashlib
import random

# 让 libs/ 可导入（与 cast.py 一致）
_HERE = os.path.dirname(os.path.abspath(__file__))
_SKILL_ROOT = os.path.abspath(os.path.join(_HERE, "..", ".."))
_LIB = os.path.join(_SKILL_ROOT, "scripts", "libs")
if _LIB not in sys.path:
    sys.path.insert(0, _LIB)

from judge import qianshi  # noqa: E402

CATEGORIES = ["感情", "财富", "六亲", "事业", "健康"]

# qianshi 综合领域核心词 → Celebrity50 类别（只映语义明确者）
DOMAIN_TO_CAT = {
    "感情婚姻": "感情", "感情波折": "感情", "感情机遇": "感情", "夫妻": "感情",
    "财运": "财富", "破财耗损": "财富", "家宅房产": "财富",
    "事业学业": "事业", "学业贵人": "事业", "事业压力/健康": "事业",
    "健康": "健康",
    "长辈文书学业": "六亲", "子女后辈": "六亲", "手足合伙": "六亲", "兄弟": "六亲",
}

CACHE_DIR = os.path.join(_HERE, "reports", "_cache")
os.makedirs(CACHE_DIR, exist_ok=True)


def _cache_path(name, person_id):
    h = hashlib.md5(person_id.encode("utf-8")).hexdigest()[:10]
    return os.path.join(CACHE_DIR, f"{name}_{h}.json")


def qianshi_v1(record, use_cache=True):
    """当前 qianshi 原样基线。lon=None（七政走默认；Celebrity50 时辰本就是近似值，经度从略）。"""
    pid = record["person_id"]
    cp = _cache_path("qianshi_v1", pid)
    if use_cache and os.path.exists(cp):
        with open(cp, encoding="utf-8") as f:
            return json.load(f)
    b = record["birth"]
    m = qianshi.all_qianshi(b["year"], b["month"], b["day"], b["hour"], b["gender"], lon=None)
    scores = {}
    cat_scores = {c: {} for c in CATEGORIES}
    for it in m["years"]:
        yr = it["year"]
        ydf = float(it["异动分"])
        scores[yr] = ydf
        mapped = set()
        for d in it.get("综合领域", []):
            core = qianshi._core(d)
            c = DOMAIN_TO_CAT.get(core)
            if c:
                mapped.add(c)
        for c in mapped:
            cat_scores[c][yr] = ydf
    out = {"scores": scores, "cat_scores": cat_scores}
    if use_cache:
        with open(cp, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False)
    return out


def random_predictor(record, seed=None):
    """随机基线：每年独立均匀打分，类别也独立——用于与 qianshi 对比的朴素参照。"""
    import datetime
    by = record["birth"]["year"]
    years = list(range(by + 6, datetime.datetime.now().year + 1))
    rng = random.Random((seed if seed is not None else 0) ^ hash(record["person_id"]) & 0xffffffff)
    scores = {y: rng.random() * 100 for y in years}
    cat_scores = {c: {y: rng.random() * 100 for y in years} for c in CATEGORIES}
    return {"scores": scores, "cat_scores": cat_scores}


PREDICTORS = {
    "qianshi_v1": qianshi_v1,
    "random": random_predictor,
}
