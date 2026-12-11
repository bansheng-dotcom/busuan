# -*- coding: utf-8 -*-
"""构建标准前事反推基准集 dataset.v1.json（盘面信息 → 带年份的标注事件）。

输入：data/celebrity50_zh.json（Celebrity50 原始数据，50 人，5 类别，事件文本带年份）。
输出：data/dataset.v1.json（冻结基准集，标准 schema）。
纪律：本脚本只做「原始数据 → 标准 schema」的机械转换，不做任何答案相关的推断/调参；
     生成后记录 SHA-256，之后任何人不得修改问题与标注（修改走 pending_revisions）。
"""
import json
import os
import re
import hashlib
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")
SRC = os.path.join(DATA_DIR, "celebrity50_zh.json")
OUT = os.path.join(DATA_DIR, "dataset.v1.json")

CATEGORIES = ["感情", "财富", "六亲", "事业", "健康"]  # 基准集固定类别
YEAR_RE = re.compile(r"(\d{4})\s*年")
DECADE_RE = re.compile(r"(\d{4})年代")


def extract_year(text, birth_year):
    """从事件文本提取锚定年份（首个 XXXX年；退而求其次 XXXX年代）。"""
    m = YEAR_RE.search(text)
    if m:
        y = int(m.group(1))
        if birth_year - 2 <= y <= 2100:
            return y
    m = DECADE_RE.search(text)
    if m:
        y = int(m.group(1))
        if birth_year - 2 <= y <= 2100:
            return y
    return None


def build():
    with open(SRC, encoding="utf-8") as f:
        raw = json.load(f)

    records = []
    stat_cat = {c: 0 for c in CATEGORIES}
    stat_events = 0
    stat_no_year = 0
    year_min, year_max = 9999, 0
    for p in raw:
        birth = p["profile"]["birth"]
        by = birth["year"]
        events = []
        for cat in CATEGORIES:
            for text in p.get("categories", {}).get(cat, []) or []:
                y = extract_year(text, by)
                if y is None:
                    stat_no_year += 1
                    continue
                # 过滤：出生前（如他人出生年）与未来年份
                if y < by or y > 2026:
                    continue
                events.append({"year": y, "category": cat, "text": text})
                stat_cat[cat] += 1
                stat_events += 1
                year_min = min(year_min, y)
                year_max = max(year_max, y)
        # 去重同一 (year, category)（保留全部文本）
        dedup = {}
        for e in events:
            key = (e["year"], e["category"])
            dedup.setdefault(key, []).append(e["text"])
        uniq_events = [{"year": k[0], "category": k[1], "texts": v}
                       for k, v in sorted(dedup.items())]
        records.append({
            "person_id": p["person_id"],
            "name": p.get("name", ""),
            "birth": {
                "year": by, "month": birth["month"], "day": birth["day"],
                "hour": birth.get("hour", 12), "minute": birth.get("minute", 0),
                "gender": 1 if p["profile"].get("gender") == "male" else 0,
                "place": birth.get("place", ""),
                "hour_approx": True,  # Celebrity50 时辰多为 12:00 近似值
            },
            "events": uniq_events,
            "source": "Celebrity50_zh.json",
        })

    dataset = {
        "schema_version": "1.0",
        "benchmark": "Celebrity50",
        "source_repo": "MirrorAI-Lab/BaZi-Persona",
        "source_file": "Celebrity50_zh.json",
        "source_sha": "58ed3068c4d94da71076220737aeb00a90b74bb9",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "categories": CATEGORIES,
        "records": records,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(dataset, f, ensure_ascii=False, indent=2)
    with open(OUT, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    print(f"[dataset] written {OUT}")
    print(f"[dataset] SHA-256 = {sha}")
    print(f"[dataset] records = {len(records)}  (raw people = {len(raw)})")
    print(f"[dataset] labeled (year,category) events = {stat_events}  "
          f"(dedup uniq = {sum(len(r['events']) for r in records)})")
    print(f"[dataset] per-category events = {stat_cat}")
    print(f"[dataset] events without extractable year (skipped) = {stat_no_year}")
    print(f"[dataset] year range = {year_min} .. {year_max}")
    return sha


if __name__ == "__main__":
    build()
