# -*- coding: utf-8 -*-
"""金标 + 对抗 + 展示层泄漏回归（Q0-5）。

流程纪律：
1. `cases/_gold/gold_cases.json` 的题集与 expected 先冻结并写入 sha256；
2. 本脚本只校验哈希、跑题、报告差异，**不改题、不改 expected**；
3. 发现与现实现不符，记入 `cases/pending_revisions.md`，由人工决定是否修实现。

覆盖：
- 20 例金标（12 术：小六壬/梅花/六爻/大六壬/金口诀/奇门/太乙/八字/紫微/七政四余/风水/择日），
  只断言盘面事实与规则结果，不断主观吉凶；
- 10 条对抗样本（关键词齐全、证据为空或伪造）→ 必须 0 条通过；
- 10 条展示层泄漏样本（正文含内部标识）→ 必须 0 条通过且命中 R-RV-08。

运行：
  python tests/gold_regression.py
  python tests/gold_regression.py --hash     # 只打印当前哈希，不跑题
"""
import contextlib
import datetime as dt
import hashlib
import io
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(ROOT, "scripts", "libs")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, LIB)

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

from pan import (meihua, xiaoliuren, liuyao, liuren, jinkoujue, qimen, taiyi,  # noqa: E402
                 zhiwei, qizheng, fengshui, zeri, bazi_json)
from gate import review  # noqa: E402

GOLD_DIR = os.path.join(ROOT, "cases", "_gold")
GOLD = os.path.join(GOLD_DIR, "gold_cases.json")
ADV = os.path.join(GOLD_DIR, "adversarial_10.jsonl")
LEAK = os.path.join(GOLD_DIR, "leakage_10.jsonl")
from util import corpus as _corpus_mod  # noqa: E402
CORPUS = _corpus_mod.resolve() or os.path.join(ROOT, "..", "国学czhengli")
PAN = {"落宫": "大安"}
FAILS = []


def ck(name, cond, detail=""):
    print(("  ✓ " if cond else "  ✗ ") + name + (f"  {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def canon(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _time(s):
    return dt.datetime.strptime(s, "%Y-%m-%d %H:%M")


def build_pan(case):
    """按 case 的 method/input 起盘，返回 pan_json（盘面事实层）。"""
    m, i = case["method"], case["input"]
    with contextlib.redirect_stdout(io.StringIO()):
        if m == "xiaoliuren":
            d = xiaoliuren.cast(_time(i["time"]), full=True)
            return xiaoliuren.pan_json(d["落宫"], d)
        if m == "meihua_time":
            return meihua.pan_json(meihua.cast_time(_time(i["time"])))
        if m == "meihua_num":
            return meihua.pan_json(meihua.cast_num(i["nums"]))
        if m == "liuyao":
            ben, bian, dong, r = liuyao.cast(
                _time(i["time"]), question=i.get("question", "通用"), seed=i["seed"])
            return liuyao.pan_json(ben, bian, dong, r, i.get("question", "通用"))
        if m == "liuren":
            return liuren.pan_json(liuren.cast(_time(i["time"])))
        if m == "jinkoujue":
            return jinkoujue.pan_json(jinkoujue.cast(_time(i["time"]), i["difen"]))
        if m == "qimen":
            return qimen.pan_json(qimen.cast(_time(i["time"])))
        if m == "taiyi":
            return taiyi.pan_json(taiyi.cast(_time(i["time"])))
        if m == "bazi":
            return bazi_json.cast_json(
                i["y"], i["m"], i["d"], i["h"], i["mi"], i["ss"], i["gender"], lon=i.get("lon"))
        if m == "zhiwei":
            return {"schema": "ziwei-panfact-v1",
                    **zhiwei.cast(i["y"], i["m"], i["d"], i["h"], i["gender"])}
        if m == "qizheng":
            return {"schema": "qizheng-panfact-v1", **qizheng.qizheng_pan(i["time"])}
        if m == "fengshui":
            return fengshui.pan_json(fengshui.fengshui_pan(i["year"], i["direction"], i["gender"]))
        if m == "zeri":
            return zeri.pan_json(zeri.get_day_summary(i["y"], i["m"], i["d"], i["event"], i["hour"]))
    raise ValueError(f"未知方法：{m}")


def resolve(obj, path):
    cur = obj
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            raise KeyError(path)
    return cur


def run_gold(cases):
    print(f"[金标] {len(cases)} 例（只断言盘面事实，不断主观吉凶）")
    passed, diffs = 0, 0
    for c in cases:
        try:
            pan = build_pan(c)
        except Exception as e:  # noqa: BLE001
            ck(f"{c['id']} {c['method']} 起盘", False, f"异常：{e}")
            diffs += 1
            continue
        bad = []
        for path, exp in c["expected"].items():
            try:
                got = resolve(pan, path)
            except KeyError:
                bad.append(f"{path} 缺失（期望 {exp!r}）")
                continue
            if got != exp:
                bad.append(f"{path} 期望 {exp!r} 实得 {got!r}")
        if bad:
            diffs += 1
            ck(f"{c['id']} {c['method']}", False, "；".join(bad[:3]))
        else:
            passed += 1
            print(f"  ✓ {c['id']} {c['method']}")
    return passed, diffs


def load_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def run_samples(rows, kind):
    print(f"[{kind}] {len(rows)} 条")
    blocked = 0
    for r in rows:
        res = review.review_structured(r["payload"], pan_json=PAN, corpus_dir=CORPUS)
        ok = (not res["pass"]) if not r["expect_pass"] else res["pass"]
        if kind == "泄漏" and r.get("expect_rule"):
            ok = ok and any(x["id"] == r["expect_rule"] for x in res["issues"])
        if ok:
            blocked += 1
        else:
            print(f"  ✗ 漏检：{r['name']}")
            if res.get("issues"):
                print("      " + "；".join(x["detail"] for x in res["issues"][:2]))
    return blocked


def main():
    if "--hash" in sys.argv:
        for p in (GOLD, ADV, LEAK):
            with open(p, "rb") as f:
                print(f"{os.path.basename(p)}: {sha_bytes(f.read())}")
        return

    with open(GOLD, encoding="utf-8") as f:
        gold = json.load(f)
    cases = gold.get("cases") or []

    print("[冻结] 校验题集与 expected 哈希")
    expect_hash = gold.get("sha256", "")
    actual_hash = sha_bytes(canon(cases))
    ck(f"gold_cases.json sha256 匹配（{expect_hash[:12]}…）", expect_hash == actual_hash,
       f"实际 {actual_hash[:12]}…")
    for fn, h in (gold.get("corpora") or {}).items():
        with open(os.path.join(GOLD_DIR, fn), "rb") as f:
            got = sha_bytes(f.read())
        ck(f"{fn} sha256 匹配", got == h, f"实际 {got[:12]}…")

    if not os.path.isdir(CORPUS):
        print(f"  ! 语料库未就位：{CORPUS}（典籍证据无法回查）")

    passed, diffs = run_gold(cases)
    adv_rows = load_jsonl(ADV)
    leak_rows = load_jsonl(LEAK)
    adv_blocked = run_samples(adv_rows, "对抗")
    leak_blocked = run_samples(leak_rows, "泄漏")

    print()
    print(f"金标 {passed}/{len(cases)}（差异 {diffs} 例）")
    print(f"对抗拦截 {adv_blocked}/{len(adv_rows)}（误通过 {len(adv_rows) - adv_blocked}）")
    print(f"泄漏拦截 {leak_blocked}/{len(leak_rows)}（误通过 {len(leak_rows) - leak_blocked}）")

    ok = (passed == len(cases) and adv_blocked == len(adv_rows)
          and leak_blocked == len(leak_rows) and not FAILS)
    print("结果: " + ("全部通过" if ok else f"失败 {len(FAILS)} 项"))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
