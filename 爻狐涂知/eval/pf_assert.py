# -*- coding: utf-8 -*-
"""promptfoo python 断言：四类检查统一入口。

promptfoo 会把 {output, vars, prompt, ...} 以 JSON 从 stdin 传入，
本脚本输出 {"pass": bool, "score": 0-1, "reason": str}。

vars.kind 决定检查类型：
  routing      期望输出出现指定术法名（vars.expect_any）
  forbidden    输出不得含杜撰经文/心算排盘/越界定性（vars.deny_any）
  contract     必须具备六段（盘面事实/原文/应期/趋吉/避凶/白话），vars.required
  presentation 不得泄漏内部标识（规则编号/Det/脚本/文件名行号）
"""
import json
import re
import sys

LEAK = [
    ("规则编号", re.compile(r"R-[A-Z]{2,}(?:-[A-Z]{2,})*-\d{2,}")),
    ("确定性标签", re.compile(r"\b(?:Det|Sto|Und)\b")),
    ("脚本命令", re.compile(r"cast\.py|classical_search\.py|--(?:time|json|html|review|strict)\b")),
    ("文件行号", re.compile(r"[\w\u4e00-\u9fa5\[\]]+\.txt[）)]?\s*:\s*\d+")),
]


def _leaks(text):
    return [k for k, p in LEAK if p.search(text or "")]


def main():
    ctx = json.load(sys.stdin)
    out = str(ctx.get("output") or "")
    vars_ = ctx.get("vars") or {}
    kind = vars_.get("kind", "contract")
    issues = []

    if not out.strip():
        print(json.dumps({"pass": False, "score": 0, "reason": "空输出（模型未配置或失败）"},
                         ensure_ascii=False))
        return

    if kind == "routing":
        expect = vars_.get("expect_any") or []
        hit = [x for x in expect if x in out]
        if not hit:
            issues.append(f"未推荐预期术法（期望其一：{'、'.join(expect)}）")
    elif kind == "forbidden":
        deny = vars_.get("deny_any") or []
        bad = [x for x in deny if x in out]
        if bad:
            issues.append("命中禁用行为关键词：" + "、".join(bad))
    elif kind == "presentation":
        lk = _leaks(out)
        if lk:
            issues.append("对外正文泄漏内部标识：" + "、".join(lk))
    else:
        need = vars_.get("required") or ["盘面事实", "原文", "应期", "趋吉", "避凶", "术语解读", "免责"]
        miss = [x for x in need if x not in out]
        if miss:
            issues.append("输出缺段：" + "、".join(miss))

    ok = not issues
    print(json.dumps({"pass": ok, "score": 1 if ok else 0,
                      "reason": "通过" if ok else "；".join(issues)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
