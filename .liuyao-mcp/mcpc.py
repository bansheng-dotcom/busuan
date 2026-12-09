"""liuyao MCP stdio client (cloud-persistent).
Usage: mcpc.py list | mcpc.py call <tool_name> '<json_args>'
Starts liuyao_mcp.server as a subprocess over stdio JSON-RPC.
The package (incl. knowledge.sqlite) lives in /workspace/.liuyao-mcp/pkg,
so it survives sandbox resets; the `liuyao` wrapper reinstalls it if missing.
"""
import json, os, subprocess, sys, time

PKG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pkg")

env = dict(os.environ)
env["PYTHONPATH"] = PKG + os.pathsep + env.get("PYTHONPATH", "")

proc = subprocess.Popen(
    [sys.executable, "-c", "from liuyao_mcp.server import main; main()"],
    stdin=subprocess.PIPE, stdout=subprocess.PIPE,
    stderr=open('/tmp/liuyao-mcp.log', 'w'), text=True, bufsize=1, env=env)
_id = 0

def send(method, params=None, notify=False):
    global _id
    msg = {"jsonrpc": "2.0", "method": method}
    if not notify:
        _id += 1
        msg["id"] = _id
    if params is not None:
        msg["params"] = params
    proc.stdin.write(json.dumps(msg, ensure_ascii=False) + "\n")
    proc.stdin.flush()
    return _id if not notify else None

def recv(want_id, timeout=180):
    start = time.time()
    while time.time() - start < timeout:
        line = proc.stdout.readline()
        if not line:
            raise RuntimeError("server closed; see /tmp/liuyao-mcp.log")
        try:
            m = json.loads(line)
        except json.JSONDecodeError:
            continue
        if m.get("id") == want_id:
            return m
    raise TimeoutError(f"timeout waiting for id {want_id}")

def call(method, params=None):
    return recv(send(method, params))

call("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                    "clientInfo": {"name": "trae-cloud", "version": "1.0"}})
send("notifications/initialized", notify=True)

if sys.argv[1] == "list":
    r = call("tools/list")
    for t in r["result"]["tools"]:
        print("###", t["name"], "-", (t.get("description") or "")[:120].replace("\n", " "))
elif sys.argv[1] == "call":
    r = call("tools/call", {"name": sys.argv[2], "arguments": json.loads(sys.argv[3])})
    res = r.get("result", r)
    for c in res.get("content", []):
        if c.get("type") == "text":
            print(c["text"])
    if res.get("isError"):
        print("ERROR", res)
proc.terminate()
