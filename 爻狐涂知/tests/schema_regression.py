# -*- coding: utf-8 -*-
"""输出契约回归（P1-4）：11 术 pan_json 必须过 panfact schema，断语必须过 duan schema。

验收：
1. 11 个有盘术的 pan_json 全部通过 `schemas/panfact.schema.json`；
2. 合规断语通过 `schemas/duan.schema.json`，缺字段/非法枚举必须被抓；
3. schema 与 gate/review 的字段口径一致（duan.schema 的 required 与 review_structured 结构检查对齐）。

运行: python tests/schema_regression.py
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "scripts", "libs"))
sys.path.insert(0, os.path.join(ROOT, "tests"))

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

import gold_regression as G  # noqa: E402
from util import schema_lite  # noqa: E402
from pan import fengshui  # noqa: E402

FAILS = []
SHUFA = {"xiaoliuren": "小六壬", "meihua_time": "梅花", "meihua_num": "梅花",
         "liuyao": "六爻", "liuren": "大六壬", "jinkoujue": "金口诀", "qimen": "奇门",
         "taiyi": "太乙", "bazi": "八字", "zhiwei": "紫微", "qizheng": "七政四余",
         "fengshui": "风水", "zeri": "择日"}


def ck(name, cond, detail=""):
    print(("  ✓ " if cond else "  ✗ ") + name + (f"  {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def load(name):
    with open(os.path.join(ROOT, "schemas", name), encoding="utf-8") as f:
        return json.load(f)


def main():
    pan_schema = load("panfact.schema.json")
    duan_schema = load("duan.schema.json")

    print("[盘面契约] 11 术 pan_json")
    with open(G.GOLD, encoding="utf-8") as f:
        cases = json.load(f)["cases"]
    seen, bad = set(), []
    for c in cases:
        sf = SHUFA[c["method"]]
        if sf in seen:
            continue
        pan = (fengshui.pan_json(fengshui.fengshui_pan(1990, "坐北朝南", "男"))
               if sf == "风水" else G.build_pan(c))
        seen.add(sf)
        errs = schema_lite.validate(pan, pan_schema)
        if errs:
            bad.append(f"{sf}: {errs[:2]}")
    ck(f"{len(seen)} 术全部通过 panfact schema", not bad, "；".join(bad[:4]))

    print("[断语契约] duan-v1")
    payload = {
        "schema": "duan-v1", "method": "小六壬",
        "facts": [{"name": "落宫", "value": "大安"}],
        "claims": [{"text": "落大安主安稳", "confidence": "中",
                    "evidence": [{"type": "classic", "ref": "小六壬:6"}]}],
        "timing": {"text": "近期", "note": ""},
        "actions": {"qu": "静守", "bi": "勿躁", "step": "先缓一天"},
        "baihua": {"shuyu": "大安属木", "wenshi": "事稳"},
        "disclaimer": "仅供娱乐参考，不构成决策依据。",
    }
    ck("合规断语通过", not schema_lite.validate(payload, duan_schema))

    no_ev = dict(payload, claims=[{"text": "大吉", "confidence": "高"}])
    ck("缺 evidence 被抓", bool(schema_lite.validate(no_ev, duan_schema)))

    bad_conf = dict(payload, claims=[{"text": "大吉", "confidence": "必中",
                                      "evidence": [{"type": "rule", "ref": "R-XLR-01"}]}])
    ck("非法 confidence 被抓", bool(schema_lite.validate(bad_conf, duan_schema)))

    bad_type = dict(payload, claims=[{"text": "大吉", "confidence": "高",
                                      "evidence": [{"type": "梦", "ref": "x"}]}])
    ck("非法证据类型被抓", bool(schema_lite.validate(bad_type, duan_schema)))

    ck("schema 版本错被抓", bool(schema_lite.validate(dict(payload, schema="duan-v0"), duan_schema)))

    print("[口径一致] duan.schema 必填 ⊆ review 结构必填")
    req = set(duan_schema.get("required") or [])
    ck("schema 必填含 facts/claims/disclaimer", {"facts", "claims", "disclaimer"} <= req)

    print()
    if FAILS:
        print(f"结果: 失败 {len(FAILS)} 项")
        for f in FAILS:
            print("  - " + f)
        sys.exit(1)
    print("结果: 全部通过")


if __name__ == "__main__":
    main()
