# -*- coding: utf-8 -*-
"""爻狐涂知 MCP server（stdio，JSON-RPC 2.0，零三方依赖）。

暴露工具：
  cast_bazi / cast_ziwei / cast_liuyao / cast_qimen / cast_liuren / cast_meihua
  search_classics / review_output

设计原则：
- 只返回**盘面事实层 JSON**（与 cast.py --json 同 schema），断语仍由调用方模型生成，
  server 不替模型下吉凶判断（避免把「盘」和「断」混成不可核验的一坨）；
- 所有工具入参有 JSON Schema，出错返回 JSON-RPC error，不吐堆栈给用户。

用法：
  python scripts/mcp_server.py            # stdio 模式（Claude Desktop / Cursor 用）
  在客户端配置里写：
    {"mcpServers": {"yaohu-tuzhi": {"command": "python", "args": ["<repo>/爻狐涂知/scripts/mcp_server.py"]}}}
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "libs"))

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROTOCOL = "2024-11-05"
SERVER_INFO = {"name": "yaohu-tuzhi", "version": "0.2.0"}

TOOLS = [
    {"name": "cast_bazi", "description": "八字四柱排盘（盘面事实层 JSON）",
     "inputSchema": {"type": "object", "required": ["y", "m", "d"],
                     "properties": {"y": {"type": "integer"}, "m": {"type": "integer"},
                                    "d": {"type": "integer"}, "h": {"type": "integer", "default": 12},
                                    "mi": {"type": "integer", "default": 0},
                                    "ss": {"type": "integer", "default": 0},
                                    "gender": {"type": "integer", "default": 1,
                                               "description": "1男 0女"},
                                    "lon": {"type": "number", "description": "出生地经度，真太阳时校正"}}}},
    {"name": "cast_ziwei", "description": "紫微斗数命盘（盘面事实层 JSON）",
     "inputSchema": {"type": "object", "required": ["y", "m", "d", "h"],
                     "properties": {"y": {"type": "integer"}, "m": {"type": "integer"},
                                    "d": {"type": "integer"}, "h": {"type": "integer"},
                                    "gender": {"type": "integer", "default": 1}}}},
    {"name": "cast_liuyao", "description": "六爻摇卦 + 纳甲装卦（盘面事实层 JSON）",
     "inputSchema": {"type": "object",
                     "properties": {"question": {"type": "string", "default": "通用"},
                                    "seed": {"type": "integer", "description": "随机种子，可复现同一卦"},
                                    "time": {"type": "string", "description": "占时 YYYY-MM-DD HH:MM"}}}},
    {"name": "cast_qimen", "description": "奇门遁甲时家盘（盘面事实层 JSON）",
     "inputSchema": {"type": "object",
                     "properties": {"time": {"type": "string", "description": "占时 YYYY-MM-DD HH:MM"}}}},
    {"name": "cast_liuren", "description": "大六壬四课三传（盘面事实层 JSON）",
     "inputSchema": {"type": "object",
                     "properties": {"time": {"type": "string", "description": "占时 YYYY-MM-DD HH:MM"}}}},
    {"name": "cast_meihua", "description": "梅花易数时间起卦（盘面事实层 JSON）",
     "inputSchema": {"type": "object",
                     "properties": {"time": {"type": "string", "description": "占时 YYYY-MM-DD HH:MM"},
                                    "nums": {"type": "array", "items": {"type": "integer"},
                                             "description": "数字起卦，给 1-3 个数"}}}},
    {"name": "search_classics", "description": "典籍原文检索（返回书名:行号，可复核）",
     "inputSchema": {"type": "object", "required": ["query"],
                     "properties": {"query": {"type": "string"},
                                    "book": {"type": "string"},
                                    "limit": {"type": "integer", "default": 5}}}},
    {"name": "review_output", "description": "断语结构化质检（证据可回查 + 展示层泄漏）",
     "inputSchema": {"type": "object", "required": ["payload"],
                     "properties": {"payload": {"type": "object",
                                                "description": "duan-v1 结构化断语"},
                                    "pan_json": {"type": "object", "description": "盘面事实层 JSON"}}}},
]


def _time(s):
    import datetime as dt
    if not s:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(s, fmt)
        except ValueError:
            continue
    raise ValueError(f"时间格式不支持：{s}")


def _ctx():
    """起盘时屏蔽脚本的散文打印，只取结构化 JSON。"""
    import contextlib
    import io
    return contextlib.redirect_stdout(io.StringIO())


def _cast(name, args):
    import contextlib
    import io

    if name == "cast_bazi":
        from pan import bazi_json
        return bazi_json.cast_json(args["y"], args["m"], args["d"],
                                   args.get("h", 12), args.get("mi", 0), args.get("ss", 0),
                                   args.get("gender", 1), lon=args.get("lon"))
    if name == "cast_ziwei":
        from pan import zhiwei
        with contextlib.redirect_stdout(io.StringIO()):
            r = zhiwei.cast(args["y"], args["m"], args["d"], args["h"], args.get("gender", 1))
        return {"schema": "ziwei-panfact-v1", **r}
    if name == "cast_liuyao":
        from pan import liuyao
        q = args.get("question", "通用")
        with contextlib.redirect_stdout(io.StringIO()):
            ben, bian, dong, r = liuyao.cast(_time(args.get("time")), question=q,
                                             seed=args.get("seed"))
        return liuyao.pan_json(ben, bian, dong, r, q)
    if name == "cast_qimen":
        from pan import qimen
        with contextlib.redirect_stdout(io.StringIO()):
            return qimen.pan_json(qimen.cast(_time(args.get("time"))))
    if name == "cast_liuren":
        from pan import liuren
        with contextlib.redirect_stdout(io.StringIO()):
            return liuren.pan_json(liuren.cast(_time(args.get("time"))))
    if name == "cast_meihua":
        from pan import meihua
        with contextlib.redirect_stdout(io.StringIO()):
            if args.get("nums"):
                r = meihua.cast_num(args["nums"])
            else:
                r = meihua.cast_time(_time(args.get("time")))
        return meihua.pan_json(r)
    if name == "search_classics":
        from util import corpus as _corpus
        root = _corpus.txt_dir() if hasattr(_corpus, "txt_dir") else None
        hits = _search(args["query"], args.get("book"), args.get("limit", 5), root)
        return {"query": args["query"], "hits": hits}
    if name == "review_output":
        from gate import review
        return review.review_structured(args["payload"], pan_json=args.get("pan_json"))
    raise ValueError(f"未知工具：{name}")


def _search(query, book, limit, root):
    """在本地语料 txt 里做子串检索，返回带 书名:行号 的命中。"""
    out = []
    if not root or not os.path.isdir(root):
        return [{"error": "知识库未就位（设置 YAOHU_CORPUS 指向仓库根目录）"}]
    for dirpath, _dirs, files in os.walk(root):
        for fn in files:
            if not fn.endswith(".txt"):
                continue
            stem = fn[:-4]
            name = stem
            if stem.startswith("[") and "]" in stem:
                name = stem.split("]", 1)[1].strip()
            if book and book not in name:
                continue
            try:
                with open(os.path.join(dirpath, fn), encoding="utf-8", errors="ignore") as f:
                    for i, line in enumerate(f, 1):
                        if query in line:
                            out.append({"book": name, "line": i,
                                        "ref": f"{name}:{i}", "text": line.strip()[:200]})
                            if len(out) >= limit:
                                return out
            except OSError:
                continue
    return out


def handle(req):
    """处理单条 JSON-RPC 请求，返回响应 dict。"""
    rid = req.get("id")
    method = req.get("method")
    params = req.get("params") or {}

    def ok(result):
        return {"jsonrpc": "2.0", "id": rid, "result": result}

    def err(code, msg):
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": msg}}

    if method == "initialize":
        return ok({"protocolVersion": PROTOCOL, "serverInfo": SERVER_INFO,
                   "capabilities": {"tools": {}}})
    if method in ("notifications/initialized", "initialized"):
        return None
    if method == "tools/list":
        return ok({"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            result = _cast(name, args)
        except KeyError as e:
            return err(-32602, f"缺参数：{e}")
        except Exception as e:  # noqa: BLE001
            return err(-32603, f"{name} 执行失败：{e}")
        return ok({"content": [{"type": "text",
                                "text": json.dumps(result, ensure_ascii=False, default=str)}],
                   "structuredContent": result})
    return err(-32601, f"未实现的方法：{method}")


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": None,
                                         "error": {"code": -32700, "message": "JSON 解析失败"}},
                                        ensure_ascii=False) + "\n")
            sys.stdout.flush()
            continue
        resp = handle(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False, default=str) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
