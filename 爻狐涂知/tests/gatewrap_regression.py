# -*- coding: utf-8 -*-
"""cast.py 交付 gate 回归：--review / --draft / --strict / 未终审。

验收（Q0-2 第一版）：
1. 不带 gate 参数 → 输出完全不变；
2. --review 不带 --draft → 附 gate_report.id，status=未终审；
3. --draft 合规 + --strict → 退出码 0，status=通过，review 8/8；
4. --draft 伪造证据 + --strict → 退出码 1，status=需补，命中 R-RV-02；
5. --draft 含内部标识 + --strict → 退出码 1，命中 R-RV-08。

运行: python tests/gatewrap_regression.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAST = os.path.join(ROOT, "scripts", "cast.py")
sys.path.insert(0, os.path.join(ROOT, "scripts", "libs"))
from util import corpus as _corpus_mod  # noqa: E402
CORPUS = _corpus_mod.resolve() or os.path.join(ROOT, "..", "国学czhengli")
FAILS = []


def ck(name, cond):
    print(("  ✓ " if cond else "  ✗ ") + name)
    if not cond:
        FAILS.append(name)


def run(args):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    p = subprocess.run([sys.executable, CAST] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env, cwd=ROOT)
    return p


def draft(**kw):
    p = {
        "schema": "duan-v1",
        "method": "小六壬",
        "facts": [{"name": "落宫", "value": "大安"}],
        "claims": [{
            "text": "最终落大安，主安稳无碍",
            "evidence": [
                {"type": "classic", "ref": "小六壬:36"},
                {"type": "rule", "ref": "R-XLR-01"},
                {"type": "pan", "ref": "落宫"},
            ],
            "confidence": "高",
        }],
        "baihua": {"shuyu": "大安属木，主静", "wenshi": "今天这件事稳"},
        "timing": {"text": "今日内，偏午后"},
        "actions": {"qu": "留出安静时间", "bi": "别硬憋", "step": "午后喝杯温水"},
        "disclaimer": "以上仅供娱乐参考，不构成任何决策依据。",
    }
    p.update(kw)
    return p


def main():
    print("[cast gate] --review / --draft / --strict")
    tmp = tempfile.mkdtemp(prefix="yaohu_gate_")
    try:
        base = ["xiaoliuren", "--json", "--time", "2026-12-11 11:44"]

        # 1. 默认（不带 gate 参数）：stdout 不变，stderr 附 [gate] 行
        p0 = run(base)
        ck("默认退出 0", p0.returncode == 0)
        ck("默认 stdout 无 gate_report 信封", "gate_report" not in p0.stdout)
        ck("默认仍是盘面 JSON", '"schema": "xiaoliuren-panfact-v1"' in p0.stdout)
        ck("默认 stdout 可解析出盘面 JSON",
           isinstance(__import__("util.gatewrap", fromlist=["x"])._extract_json(p0.stdout), dict))
        ck("默认 stderr 有 [gate] 行", "[gate]" in p0.stderr)
        ck("默认 gate 状态未终审", "status=未终审" in p0.stderr)

        # 1b. --no-gate 完全透传（stderr 不再有 gate 行）
        pn = run(base + ["--no-gate"])
        ck("--no-gate 退出 0", pn.returncode == 0)
        ck("--no-gate 无 [gate] 行", "[gate]" not in pn.stderr)
        ck("--no-gate stdout 仍是盘面 JSON", '"schema": "xiaoliuren-panfact-v1"' in pn.stdout)

        # 2. --review 未终审
        p1 = run(base + ["--review"])
        ck("--review 退出 0", p1.returncode == 0)
        env1 = json.loads(p1.stdout)
        rep1 = env1["gate_report"]
        ck("信封 schema", env1["schema"] == "cast-gate-v1")
        ck("gate_report 有 id", len(rep1["id"]) == 12)
        ck("未终审状态", rep1["status"] == "未终审")
        ck("盘面 JSON 已捕获", env1["cast"].get("落宫") == "大安")

        # 3. 合规 draft + strict
        good = os.path.join(tmp, "good.json")
        with open(good, "w", encoding="utf-8") as f:
            json.dump(draft(), f, ensure_ascii=False)
        p2 = run(base + ["--review", "--draft", good, "--corpus", CORPUS, "--strict"])
        env2 = json.loads(p2.stdout)
        ck("合规 draft 退出 0", p2.returncode == 0)
        ck("合规 draft 状态通过", env2["gate_report"]["status"] == "通过")
        ck("合规 draft review 8/8", env2["gate_report"]["review"]["passed"] == 8)

        # 4. 伪造证据 + strict
        bad = os.path.join(tmp, "bad.json")
        with open(bad, "w", encoding="utf-8") as f:
            json.dump(draft(claims=[{
                "text": "大吉",
                "evidence": [{"type": "classic", "ref": "不存在书:1"}],
                "confidence": "高",
            }]), f, ensure_ascii=False)
        p3 = run(base + ["--review", "--draft", bad, "--corpus", CORPUS, "--strict"])
        env3 = json.loads(p3.stdout)
        ck("伪造证据退出 1", p3.returncode == 1)
        ck("伪造证据状态需补", env3["gate_report"]["status"] == "需补")
        ck("伪造证据命中 R-RV-02",
           any(i["id"] == "R-RV-02" for i in env3["gate_report"]["review"]["issues"]))

        # 5. 内部标识泄漏 + strict
        leak = os.path.join(tmp, "leak.json")
        with open(leak, "w", encoding="utf-8") as f:
            json.dump(draft(claims=[{
                "text": "结论（规则 R-XLR-01）",
                "evidence": [{"type": "rule", "ref": "R-XLR-01"}],
                "confidence": "高",
            }]), f, ensure_ascii=False)
        p4 = run(base + ["--review", "--draft", leak, "--corpus", CORPUS, "--strict"])
        env4 = json.loads(p4.stdout)
        ck("泄漏 draft 退出 1", p4.returncode == 1)
        ck("泄漏 draft 命中 R-RV-08",
           any(i["id"] == "R-RV-08" for i in env4["gate_report"]["review"]["issues"]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print()
    if FAILS:
        print(f"结果: 失败 {len(FAILS)} 项")
        for f in FAILS:
            print("  - " + f)
        sys.exit(1)
    print("结果: 全部通过")


if __name__ == "__main__":
    main()
