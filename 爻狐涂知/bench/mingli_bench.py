# -*- coding: utf-8 -*-
"""MingLi-Bench 断卦评测 harness（可跑模型，P1-2）。

数据源: https://github.com/DestinyLinker/MingLi-Bench （全球算命师大赛 2022-2025 真题 160 题，四选一）
说明: 该基准只测「推理」不测「排盘」——排盘由本技能 cast.py 自行起盘，再作答。

用法:
  python bench/mingli_bench.py --summary                    # 类别/题量总览
  python bench/mingli_bench.py --dump 5                     # 打印前 5 题（供人工作答）
  python bench/mingli_bench.py --score answers.json         # 按给定答案算准确率
  python bench/mingli_bench.py --run --provider "cmd:my-llm {prompt}" [--cot] [--astro] [--shuffle]

跑法约定:
  --provider "cmd:<命令>"  每条题拼好 prompt 后调用外部命令，stdout 取第一个 A/B/C/D 字母为答案。
                          （不内置任何模型客户端；没有模型就如实报「未配置 provider」）
  --cot                    要求先写推理再给答案（prompt 加 CoT 指令）
  --astro                  注入 cast.py 预排的八字盘面事实（JSON），抑制排盘幻觉
  --shuffle  <seed>       打乱选项顺序（防位置偏置），评分时还原
产物（三件套，写 bench/logs/<时间戳>/）:
  results.json  逐题结果    summary.md  分品类命中率    responses.jsonl  原始回答
"""
import json
import os
import random
import shlex
import subprocess
import sys
import datetime as dt

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mingli_bench_data.json")
LOGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
LETTERS = "ABCD"

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass


def load():
    with open(DATA, encoding="utf-8") as f:
        return json.load(f)["questions"]


def summary(qs):
    from collections import Counter
    cats = Counter(q["category"] for q in qs)
    has = sum(1 for q in qs if q.get("has_answer"))
    print(f"总题数: {len(qs)}  有标准答案: {has}")
    print("类别分布:")
    for c, n in cats.most_common():
        print(f"  {c}: {n}")


def dump(qs, n):
    for q in qs[:n]:
        bi = q["birth_info"]
        print(f"\n【{q['id']}】 {q['question']}  (类别:{q['category']}, 答案:{q.get('answer','?')})")
        print(f"  出生: {bi.get('raw')}  性别:{bi.get('gender')}")
        print(f"  排盘参数: {bi.get('year')}/{bi.get('month')}/{bi.get('day')} {bi.get('hour')}:{bi.get('minute')}")
        for o in q["options"]:
            print(f"    {o['letter']}. {o['text']}")


def _astro(q):
    """用 cast.py 预排八字，返回盘面事实层 JSON（失败则返回 None，不编造）。"""
    bi = q.get("birth_info") or {}
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                        "scripts", "libs"))
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                        "scripts"))
        from pan import bazi_json
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            return bazi_json.cast_json(bi["year"], bi["month"], bi["day"],
                                       bi.get("hour", 12), bi.get("minute", 0), 0,
                                       1 if str(bi.get("gender", "男")).startswith("男") else 0)
    except Exception:  # noqa: BLE001
        return None


def build_prompt(q, cot=False, astro=False, order=None):
    """拼 prompt。order 为选项展示顺序（打乱时用），答案字母仍按原 letter 判定。"""
    lines = ["你是传统命理师。请阅读下面的八字命例与选择题，只输出一个选项字母（A/B/C/D）。", ""]
    bi = q.get("birth_info") or {}
    lines.append(f"出生信息：{bi.get('raw')}  性别：{bi.get('gender')}")
    if astro:
        pan = _astro(q)
        if pan:
            lines.append("已核定盘面事实（勿再自行排盘）：")
            lines.append(json.dumps({"四柱": pan.get("四柱"), "日主": pan.get("日主")},
                                    ensure_ascii=False))
    lines.append(f"问题：{q['question']}")
    opts = q["options"] if not order else [q["options"][i] for i in order]
    for o in opts:
        lines.append(f"  {o['letter']}. {o['text']}")
    if cot:
        lines.append("\n请先简要推理（不超过 120 字），再另起一行写「答案：X」。")
    else:
        lines.append("\n只输出字母，不要解释。")
    return "\n".join(lines)


def _call_provider(template, prompt):
    """调用外部命令：模板里 {prompt} 会被替换成 prompt 文本。

    支持前缀 `cmd:`（显式外部命令）与 `sh:`（POSIX 分词），前缀会被剥掉再执行。
    """
    t = template.strip()
    if t.startswith("cmd:"):
        t = t[4:].strip()
    elif t.startswith("sh:"):
        t = t[3:].strip()
    cmd = t.replace("{prompt}", prompt)
    if os.name == "nt":
        out = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                             encoding="utf-8", errors="ignore")
    else:
        out = subprocess.run(shlex.split(cmd), capture_output=True, text=True,
                             encoding="utf-8", errors="ignore")
    return (out.stdout or "").strip(), (out.stderr or "").strip()


def _parse_answer(text):
    """取回答里最后一个 A-D 字母（CoT 里常有多个字母，取「答案：X」优先）。"""
    import re
    m = re.findall(r"答案\s*[:：]\s*([ABCD])", text)
    if m:
        return m[-1]
    m = re.findall(r"\b([ABCD])\b", text)
    return m[-1] if m else ""


def run(qs, provider, cot=False, astro=False, shuffle_seed=None):
    """跑模型并落三件套。返回 {总分, 明细}。"""
    if not provider:
        print("未配置 --provider，无法跑模型。用法：--provider \"cmd:<命令带 {prompt}>\"")
        return None
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    outdir = os.path.join(LOGS, stamp)
    os.makedirs(outdir, exist_ok=True)
    rng = random.Random(shuffle_seed) if shuffle_seed is not None else None

    results, responses = [], []
    for q in qs:
        order = list(range(len(q["options"])))
        if rng:
            rng.shuffle(order)
        prompt = build_prompt(q, cot=cot, astro=astro, order=order if rng else None)
        raw, err = _call_provider(provider, prompt)
        ans = _parse_answer(raw)
        gold = q.get("answer", "")
        ok = bool(gold) and ans == gold
        results.append({"id": q["id"], "category": q["category"],
                        "gold": gold, "got": ans, "ok": ok,
                        "has_answer": bool(q.get("has_answer"))})
        responses.append({"id": q["id"], "prompt": prompt, "raw": raw, "stderr": err,
                          "parsed": ans})
        print(f"  {q['id']} [{q['category']}] 标准={gold} 得={ans or '?'} {'✓' if ok else '✗'}")

    scored = [r for r in results if r["has_answer"] and r["got"]]
    correct = sum(1 for r in scored if r["ok"])
    total = len(scored)
    acc = round(correct / total * 100, 1) if total else 0.0

    with open(os.path.join(outdir, "results.json"), "w", encoding="utf-8") as f:
        json.dump({"accuracy": acc, "correct": correct, "total": total,
                   "cot": cot, "astro": astro, "shuffle": shuffle_seed,
                   "results": results}, f, ensure_ascii=False, indent=2)
    with open(os.path.join(outdir, "responses.jsonl"), "w", encoding="utf-8") as f:
        for r in responses:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    from collections import Counter
    cats = Counter(r["category"] for r in scored)
    lines = [f"# MingLi-Bench 结果 {stamp}", "",
             f"- 总分：{correct}/{total} = {acc}%（随机线约 25%）",
             f"- 选项：cot={'on' if cot else 'off'} astro={'on' if astro else 'off'} "
             f"shuffle={shuffle_seed}", "", "| 品类 | 命中/总数 | 命中率 |", "|---|---|---|"]
    for c in sorted(cats):
        sub = [r for r in scored if r["category"] == c]
        c_ok = sum(1 for r in sub if r["ok"])
        lines.append(f"| {c} | {c_ok}/{len(sub)} | {round(c_ok / len(sub) * 100, 1)}% |")
    with open(os.path.join(outdir, "summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print(f"\n总分 {correct}/{total} = {acc}%")
    print(f"三件套已写入 {outdir}")
    return {"accuracy": acc, "correct": correct, "total": total}


def score(qs, answers):
    correct = 0
    total = 0
    detail = []
    for q in qs:
        if not q.get("has_answer"):
            continue
        a = answers.get(q["id"])
        if a is None:
            continue
        total += 1
        if a.upper() == q["answer"]:
            correct += 1
        else:
            detail.append((q["id"], q["category"], q["answer"], a))
    print(f"答对 {correct}/{total} = {correct/total*100:.1f}%（随机线约 25%）" if total
          else "无可评分题目")
    if detail:
        print("答错明细:")
        for i, c, g, a in detail:
            print(f"  {i} [{c}] 标准={g} 你的={a}")


def main():
    qs = load()
    argv = sys.argv[1:]
    if "--summary" in argv:
        summary(qs)
    elif "--dump" in argv:
        dump(qs, int(argv[argv.index("--dump") + 1]))
    elif "--score" in argv:
        with open(argv[argv.index("--score") + 1], encoding="utf-8") as f:
            score(qs, json.load(f))
    elif "--run" in argv:
        provider = None
        if "--provider" in argv:
            provider = argv[argv.index("--provider") + 1]
        seed = None
        if "--shuffle" in argv:
            i = argv.index("--shuffle")
            seed = int(argv[i + 1]) if i + 1 < len(argv) and argv[i + 1].isdigit() else 42
        run(qs, provider, cot="--cot" in argv, astro="--astro" in argv, shuffle_seed=seed)
    else:
        summary(qs)


if __name__ == "__main__":
    main()
