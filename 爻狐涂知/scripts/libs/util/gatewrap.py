# -*- coding: utf-8 -*-
"""cast.py 交付 gate 包装：默认附 gate 行；--review/--draft/--pan/--corpus/--strict 出信封。

用法:
  python cast.py xiaoliuren --time "2026-12-11 11:44"                  # 默认：末尾附 [gate] 行（未终审）
  python cast.py xiaoliuren --json --review --time "2026-12-11 11:44"  # 出 cast-gate-v1 信封
  python cast.py xiaoliuren --json --review --draft draft.json --strict --corpus ../国学czhengli
  python cast.py xiaoliuren --no-gate                                  # 完全透传（旧行为）

规则:
  - **默认即带 gate**（status=未终审），模型不加 flag 也绕不过去；--no-gate 才彻底关闭；
  - 未带 --draft 时 gate_report.status = 未终审；
  - --strict 下「未终审」视为失败（退出码 1），防止未终审交付；
  - 带 --draft 时调用 review.review_structured，证据必须可回查；
  - 显式 gate 参数下输出统一为 cast-gate-v1 信封，含 cast / prose / gate_report。
"""
import contextlib
import hashlib
import io
import json
import sys


def _split(argv):
    """剥离 gate 参数，其余原样交给 cast.main()。"""
    rest, opts = [], {"review": False, "strict": False, "draft": None, "pan": None,
                      "corpus": None, "nogate": False}
    i = 0
    while i < len(argv):
        t = argv[i]
        if t == "--review":
            opts["review"] = True
            i += 1
        elif t == "--strict":
            opts["strict"] = True
            i += 1
        elif t == "--no-gate":
            opts["nogate"] = True
            i += 1
        elif t in ("--draft", "--pan", "--corpus"):
            if i + 1 < len(argv):
                opts[t[2:]] = argv[i + 1]
                i += 2
            else:
                i += 1
        else:
            rest.append(t)
            i += 1
    return rest, opts


def _extract_json(text):
    """从 cast 输出里提取盘面 JSON：整段 / 「【盘面事实层 JSON】」之后 / 最后一个可解析对象。"""
    s = (text or "").strip()
    if s.startswith("{"):
        try:
            return json.loads(s)
        except ValueError:
            pass
    marker = "JSON】"
    if marker in s:
        try:
            return json.loads(s.split(marker, 1)[1].strip())
        except ValueError:
            pass
    for i in range(len(s) - 1, -1, -1):
        if s[i] == "{":
            try:
                return json.loads(s[i:])
            except ValueError:
                continue
    return None


def _prose(text):
    """保留散文部分，去掉盘面 JSON 块。"""
    s = (text or "").strip()
    marker = "JSON】"
    if marker in s:
        return s.split(marker, 1)[0].strip()
    return "" if s.startswith("{") else s


def _report(cmd, pan, review_result, strict):
    """生成 gate_report；id 为内容哈希，可复现。"""
    if review_result is None:
        status = "未终审"
    else:
        status = "通过" if review_result.get("pass") else "需补"
    rep = {
        "schema": "gate-v1",
        "command": cmd,
        "pan_json": pan is not None,
        "review": review_result,
        "status": status,
        "strict": strict,
        "rule_version": "duan-v1/R-RV-01~08",
    }
    raw = json.dumps(rep, ensure_ascii=False, sort_keys=True)
    rep["id"] = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]
    return rep


def run(main_fn):
    """入口：默认附 gate 行；显式 gate 参数出信封；--no-gate 才完全透传。"""
    argv = sys.argv[1:]
    rest, opts = _split(argv)
    if opts["nogate"]:
        return main_fn()

    explicit = opts["review"] or opts["strict"] or opts["draft"] or opts["pan"] or opts["corpus"]

    sys.argv = [sys.argv[0]] + rest
    buf = io.StringIO()
    code = 0
    try:
        with contextlib.redirect_stdout(buf):
            main_fn()
    except SystemExit as e:
        code = int(e.code or 0)
    finally:
        sys.argv = [sys.argv[0]] + argv

    text = buf.getvalue()
    pan = _extract_json(text)
    review_result = None
    if opts["draft"]:
        from gate import review as review_mod
        with open(opts["draft"], encoding="utf-8") as f:
            draft = json.load(f)
        pan_ref = pan
        if opts["pan"]:
            with open(opts["pan"], encoding="utf-8") as f:
                pan_ref = json.load(f)
        review_result = review_mod.review_structured(
            draft, pan_json=pan_ref, corpus_dir=opts["corpus"])

    cmd = rest[0] if rest else "meihua-time"
    report = _report(cmd, pan, review_result, bool(opts["strict"]))

    if explicit:
        envelope = {"schema": "cast-gate-v1", "cast": pan, "prose": _prose(text),
                    "gate_report": report}
        print(json.dumps(envelope, ensure_ascii=False, indent=2))
    else:
        # 默认路径：主输出一个字不改（stdout 保持纯净，仍可直接 json.loads），
        # gate 记录只写 stderr —— 既让调用方看得见「未终审」，又不污染机器可读输出。
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
        line = (f"[gate] id={report['id']} status={report['status']} "
                f"pan_json={'有' if report['pan_json'] else '无'}"
                f"（未跑 review；要终审加 --draft，要信封加 --review，要关闭加 --no-gate）")
        sys.stderr.write(line + "\n")
        sys.stderr.flush()

    if opts["strict"] and report["status"] != "通过":
        code = code or 1
    if code:
        sys.exit(code)
