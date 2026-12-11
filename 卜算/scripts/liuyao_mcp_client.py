#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""云端驱动 liuyao MCP（王虎应体系）的 stdio 客户端。

六爻主断的默认路径：不依赖客户端是否注册了 liuyao MCP，直接在 shell 里用
uvx 拉起 liuyao-mcp（STDIO），完成 initialize 握手后调用其工具。
云端可用时优先用它排盘 / 检索理法象法 / 回查原文；脚本非零退出即视为
「云端不可用」，由调用方回退到 skills 内置离线流程（cast.py liuyao）。

用法：
    python scripts/liuyao_mcp_client.py tools
    python scripts/liuyao_mcp_client.py chart --values "0 1 1 2 1 1" \
        --question "当前项目前景如何" --time "2026-09-05 01:27"
    python scripts/liuyao_mcp_client.py search --query "用神旺衰" --method lifa --limit 5
    python scripts/liuyao_mcp_client.py source --id "zengshan_buyi.manual.L02014.rule"
    python scripts/liuyao_mcp_client.py topics
    python scripts/liuyao_mcp_client.py outline --limit 20
    python scripts/liuyao_mcp_client.py call --tool inspect_chart --args-json '{"line_values":[0,1,1,2,1,1]}'

退出码：
    0  成功
    2  云端不可用（uvx 缺失 / 无网络 / 下载超时 / 服务退出 / JSON-RPC 报错），调用方应回退离线
"""

from __future__ import annotations

import argparse
import json
import os
import select
import subprocess
import sys
import tempfile
import time

DEFAULT_WHEEL = (
    "https://github.com/zhishengyk/liuyao/releases/download/"
    "v1.0.8/liuyao_mcp-1.0.8-py3-none-any.whl"
)
DEFAULT_TIMEOUT = 180
PROTOCOL_VERSION = "2024-11-05"


class McpUnavailable(RuntimeError):
    """云端 MCP 不可用，调用方应回退离线流程。"""


def _build_command(offline: bool) -> list[str]:
    uvx = os.environ.get("LIUYAO_UVX", "uvx")
    wheel = os.environ.get("LIUYAO_MCP_FROM", DEFAULT_WHEEL)
    python = os.environ.get("LIUYAO_MCP_PYTHON", "3.11")
    cmd = [uvx, "--python", python, "--from", wheel, "liuyao-mcp"]
    if offline:
        cmd.insert(1, "--offline")
    return cmd


class Session:
    def __init__(self, timeout: int = DEFAULT_TIMEOUT, offline: bool = False):
        self.timeout = timeout
        self._next_id = 0
        self._stderr = tempfile.TemporaryFile(mode="w+t", encoding="utf-8", errors="replace")
        try:
            self.proc = subprocess.Popen(
                _build_command(offline),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=self._stderr,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
        except FileNotFoundError as exc:
            raise McpUnavailable(
                f"找不到 launcher（{exc.filename or 'uvx'}）；请先安装 uv 或改用离线流程"
            ) from exc
        except OSError as exc:
            raise McpUnavailable(f"无法启动 liuyao-mcp：{exc}") from exc

    def _send(self, payload: dict) -> None:
        if self.proc.stdin is None:
            raise McpUnavailable("MCP 进程 stdin 已关闭")
        try:
            self.proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
            self.proc.stdin.flush()
        except (BrokenPipeError, OSError) as exc:
            raise McpUnavailable(f"写入 MCP 进程失败：{exc}") from exc

    def _stderr_tail(self, limit: int = 1200) -> str:
        try:
            self._stderr.flush()
            self._stderr.seek(0)
            text = self._stderr.read()
        except Exception:
            return ""
        text = (text or "").strip()
        return text[-limit:]

    def _read_message(self, deadline: float) -> dict:
        assert self.proc.stdout is not None
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise McpUnavailable(
                    f"等待 MCP 响应超时（{self.timeout}s）；首次运行需下载运行时与知识库，"
                    "可联网重试，或直接走离线流程"
                )
            ready, _, _ = select.select([self.proc.stdout], [], [], remaining)
            if not ready:
                raise McpUnavailable(f"MCP 在 {self.timeout}s 内未响应")
            line = self.proc.stdout.readline()
            if not line:
                code = self.proc.poll()
                tail = self._stderr_tail()
                raise McpUnavailable(
                    f"liuyao-mcp 提前退出（exit={code}）" + (f"：{tail}" if tail else "")
                )
            line = line.strip()
            if not line:
                continue
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                # 忽略非 JSON 的噪声行（部分 launcher 会打印提示）
                continue

    def request(self, method: str, params: dict | None = None) -> dict:
        self._next_id += 1
        req_id = self._next_id
        self._send(
            {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}}
        )
        deadline = time.monotonic() + self.timeout
        while True:
            msg = self._read_message(deadline)
            if msg.get("id") != req_id:
                continue
            if "error" in msg:
                raise McpUnavailable(
                    f"MCP 返回错误：{json.dumps(msg['error'], ensure_ascii=False)}"
                )
            return msg.get("result") or {}

    def initialize(self) -> dict:
        result = self.request(
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "busuan-skill", "version": "1.0"},
            },
        )
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return result

    def call_tool(self, name: str, arguments: dict) -> dict:
        return self.request("tools/call", {"name": name, "arguments": arguments})

    def close(self) -> None:
        try:
            if self.proc.poll() is None:
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
        except Exception:
            pass
        finally:
            try:
                self._stderr.close()
            except Exception:
                pass


def _parse_values(raw: str) -> list[int]:
    cleaned = raw.replace(",", " ").replace("，", " ").strip()
    if " " not in cleaned and len(cleaned) == 6:
        parts = list(cleaned)
    else:
        parts = cleaned.split()
    try:
        values = [int(x) for x in parts]
    except ValueError:
        raise SystemExit("--values 需为 6 个 0/1/2/3 的整数，如 \"0 1 1 2 1 1\"")
    if len(values) != 6 or any(v < 0 or v > 3 for v in values):
        raise SystemExit("--values 需为 6 个 0/1/2/3 的整数（初爻→上爻）")
    return values


def _compact(**kwargs) -> dict:
    return {k: v for k, v in kwargs.items() if v is not None}


def _print_result(result: dict, as_json: bool) -> None:
    if as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    structured = result.get("structuredContent") or {}
    display = structured.get("display") or {}
    markdown = display.get("markdown")
    if markdown:
        # 排盘优先展示可直接阅读的六神/世应/本变卦表
        print(markdown)
        return
    texts = [
        item.get("text", "")
        for item in (result.get("content") or [])
        if item.get("type") == "text" and item.get("text")
    ]
    if texts:
        print("\n".join(texts))
        return
    if structured:
        print(json.dumps(structured, ensure_ascii=False, indent=2))
        return
    print(json.dumps(result, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="云端驱动 liuyao MCP（王虎应体系）；失败退出码 2，调用方回退离线流程。"
    )
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT,
                        help=f"启动/握手/调用的等待秒数（默认 {DEFAULT_TIMEOUT}）")
    parser.add_argument("--offline", action="store_true",
                        help="给 uvx 加 --offline（依赖本机已有缓存，缺缓存会快速失败）")
    parser.add_argument("--json", action="store_true", help="输出原始 JSON 结果")
    sub = parser.add_subparsers(dest="action", required=True)

    sub.add_parser("tools", help="列出 MCP 工具（兼作连通性自检）")

    chart = sub.add_parser("chart", help="排盘 build_chart")
    chart.add_argument("--values", required=True, help="六爻爻值，初爻→上爻，如 \"0 1 1 2 1 1\"")
    chart.add_argument("--question", help="占问")
    chart.add_argument("--time", dest="cast_time", help="起卦时间，如 \"2026-09-05 01:27\"")
    chart.add_argument("--timezone", default="Asia/Shanghai")
    chart.add_argument("--month-branch", help="历史盘：月支")
    chart.add_argument("--day-ganzhi", help="历史盘：日干支")
    chart.add_argument("--detail", choices=["compact", "full"], default="compact")
    chart.add_argument("--yongshen-positions", type=int, nargs="+",
                       help="用神爻位（1=初爻…6=上爻）")
    chart.add_argument("--yongshen-scope", choices=["primary", "hidden", "changed"],
                       default="primary")

    inspect = sub.add_parser("inspect", help="条件核查 inspect_chart")
    inspect.add_argument("--values", required=True)
    inspect.add_argument("--question")
    inspect.add_argument("--time", dest="cast_time")
    inspect.add_argument("--timezone", default="Asia/Shanghai")
    inspect.add_argument("--month-branch")
    inspect.add_argument("--day-ganzhi")
    inspect.add_argument("--max-review-checks", type=int, default=10)

    search = sub.add_parser("search", help="理法/象法/卦例检索 search_knowledge")
    search.add_argument("--query", required=True)
    search.add_argument("--kind", choices=["rule", "case"], default="rule")
    search.add_argument("--method", choices=["all", "lifa", "xiangfa"], default="all")
    search.add_argument("--topic")
    search.add_argument("--author")
    search.add_argument("--limit", type=int)
    search.add_argument("--retrieval-mode", choices=["bm25", "hybrid", "hybrid_rerank"])
    search.add_argument("--max-chars", type=int, default=40000)

    source = sub.add_parser("source", help="回查原文 get_source")
    source.add_argument("--id", dest="evidence_id", required=True)
    source.add_argument("--context-lines", type=int, default=0)
    source.add_argument("--offset", type=int, default=0)
    source.add_argument("--max-chars", type=int, default=40000)
    source.add_argument("--text-version", choices=["corrected", "original"], default="corrected")

    topics = sub.add_parser("topics", help="事项分类 get_topics")
    topics.add_argument("--topic")

    outline = sub.add_parser("outline", help="书籍/人工单元导航 get_outline")
    outline.add_argument("--source-id")
    outline.add_argument("--parent-id")
    outline.add_argument("--limit", type=int, default=50)
    outline.add_argument("--offset", type=int, default=0)

    call = sub.add_parser("call", help="通用调用（逃生口）")
    call.add_argument("--tool", required=True)
    call.add_argument("--args-json", default="{}", help="工具参数 JSON")

    return parser


def run(args: argparse.Namespace) -> int:
    session = Session(timeout=args.timeout, offline=args.offline)
    try:
        session.initialize()
        if args.action == "tools":
            result = session.request("tools/list")
            names = [f"- {t['name']}: {t.get('description', '').splitlines()[0] if t.get('description') else ''}"
                     for t in result.get("tools", [])]
            print("\n".join(names) if names else json.dumps(result, ensure_ascii=False))
            return 0

        if args.action == "chart":
            arguments = _compact(
                line_values=_parse_values(args.values),
                question=args.question,
                cast_time=args.cast_time,
                timezone=args.timezone,
                month_branch=args.month_branch,
                day_ganzhi=args.day_ganzhi,
                detail=args.detail,
                yongshen_positions=args.yongshen_positions,
                yongshen_scope=args.yongshen_scope,
            )
            tool = "build_chart"
        elif args.action == "inspect":
            arguments = _compact(
                line_values=_parse_values(args.values),
                question=args.question,
                cast_time=args.cast_time,
                timezone=args.timezone,
                month_branch=args.month_branch,
                day_ganzhi=args.day_ganzhi,
                max_review_checks=args.max_review_checks,
            )
            tool = "inspect_chart"
        elif args.action == "search":
            arguments = _compact(
                query=args.query,
                kind=args.kind,
                method=args.method,
                topic=args.topic,
                author=args.author,
                limit=args.limit,
                retrieval_mode=args.retrieval_mode,
                max_chars=args.max_chars,
            )
            tool = "search_knowledge"
        elif args.action == "source":
            arguments = _compact(
                evidence_id=args.evidence_id,
                context_lines=args.context_lines,
                offset=args.offset,
                max_chars=args.max_chars,
                text_version=args.text_version,
            )
            tool = "get_source"
        elif args.action == "topics":
            arguments = _compact(topic=args.topic)
            tool = "get_topics"
        elif args.action == "outline":
            arguments = _compact(
                source_id=args.source_id,
                parent_id=args.parent_id,
                limit=args.limit,
                offset=args.offset,
            )
            tool = "get_outline"
        elif args.action == "call":
            try:
                arguments = json.loads(args.args_json)
            except json.JSONDecodeError as exc:
                raise SystemExit(f"--args-json 不是合法 JSON：{exc}")
            tool = args.tool
        else:  # pragma: no cover
            raise SystemExit(f"未知动作：{args.action}")

        _print_result(session.call_tool(tool, arguments), args.json)
        return 0
    finally:
        session.close()


def main() -> int:
    args = build_parser().parse_args()
    try:
        return run(args)
    except McpUnavailable as exc:
        print(f"[liuyao-mcp] 云端不可用：{exc}", file=sys.stderr)
        print("[liuyao-mcp] 请回退内置离线流程：python scripts/cast.py liuyao ...", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
