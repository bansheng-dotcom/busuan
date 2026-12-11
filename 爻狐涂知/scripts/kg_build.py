# -*- coding: utf-8 -*-
"""知识图谱种子构建（P2）：从现有规则/用神/类象数据生成 节点 + 出处边。

节点类型：术法 / 用神 / 神煞天将 / 八卦类象 / 规则 / 典籍
边类型：  用神(术法→用神) / 出处(用神→典籍) / 判定(规则→术法) / 依据(规则→典籍) / 类象(信号→面)

设计纪律：
- 只从**已有数据结构**抽取，不新增未经核对的断言；
- 每条边都带 source（书名:行号 或 模块名），可回查；
- 生成物 `data/kg_seed.jsonl` 可重现（同输入同输出，排序稳定）。

用法：
  python scripts/kg_build.py --build     # 生成 data/kg_seed.jsonl
  python scripts/kg_build.py --stats     # 统计节点/边
  python scripts/kg_build.py --check     # 与现有数据一致性自检
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "libs"))

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

OUT = os.path.join(ROOT, "data", "kg_seed.jsonl")


def _nodes_edges():
    from judge import rules as R
    from judge import duanyu_extra as D

    nodes, edges = {}, []

    def node(nid, ntype, name):
        nodes.setdefault(nid, {"id": nid, "type": ntype, "name": name})

    def edge(f, rel, t, source):
        edges.append({"from": f, "rel": rel, "to": t, "source": source})

    # ① 术法 → 用神 → 典籍
    for shufa, table in R._YONGSHEN_TABLE.items():
        node(f"术:{shufa}", "术法", shufa)
        for wenshi, (ys, src) in table.items():
            yn = f"用神:{shufa}:{wenshi}"
            node(yn, "用神", f"{ys}（{wenshi}）")
            edge(f"术:{shufa}", "用神", yn, src)
            for book, line in re.findall(r"《([^》]+)》:(\d+)", src):
                bid = f"典:{book}:{line}"
                node(bid, "典籍", f"《{book}》第{line}行")
                edge(yn, "出处", bid, f"{book}:{line}")

    # ② 规则 → 术法 → 典籍
    for r in D.RULES:
        node(f"规则:{r['id']}", "规则", r["name"])
        node(f"术:{r['术']}", "术法", r["术"])
        edge(f"规则:{r['id']}", "判定", f"术:{r['术']}", r["id"])
        for book, line in re.findall(r"《([^》]+)》:(\d+)", str(r["出处"])):
            bid = f"典:{book}:{line}"
            node(bid, "典籍", f"《{book}》第{line}行")
            edge(f"规则:{r['id']}", "依据", bid, f"{book}:{line}")

    # ③ 类象：信号 → 面
    from judge import xiang
    for table, dom in ((xiang._BAGUA, "八卦"), (xiang._WUXING, "五行"), (xiang._TIANJIANG, "天将")):
        for sig, faces in table.items():
            sn = f"象:{dom}:{sig}"
            node(sn, "八卦类象" if dom == "八卦" else ("神煞天将" if dom == "天将" else "类象"), sig)
            for face, content, src in faces:
                fn = f"面:{dom}:{sig}:{face}"
                node(fn, "类象面", f"{sig}·{face}")
                edge(sn, "类象", fn, src)

    return nodes, edges


def build():
    nodes, edges = _nodes_edges()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    rows = [{"kind": "node", **nodes[k]} for k in sorted(nodes)]
    rows += [{"kind": "edge", **e} for e in sorted(edges, key=lambda x: (x["from"], x["rel"], x["to"]))]
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    return len(nodes), len(edges)


def stats():
    nodes, edges = _nodes_edges()
    from collections import Counter
    by_type = Counter(n["type"] for n in nodes.values())
    by_rel = Counter(e["rel"] for e in edges)
    print(f"节点 {len(nodes)}，边 {len(edges)}")
    print("  节点类型：" + "、".join(f"{k} {v}" for k, v in by_type.most_common()))
    print("  边类型：" + "、".join(f"{k} {v}" for k, v in by_rel.most_common()))
    no_src = [e for e in edges if not str(e.get("source") or "").strip()]
    print(f"  无边出处：{len(no_src)}")
    return len(nodes), len(edges), len(no_src), by_type


def check():
    """一致性自检：边两端节点必须存在、边必须有 source。"""
    nodes, edges = _nodes_edges()
    bad = []
    for e in edges:
        if e["from"] not in nodes:
            bad.append(f"边起点不存在：{e['from']}")
        if e["to"] not in nodes:
            bad.append(f"边终点不存在：{e['to']}")
        if not str(e.get("source") or "").strip():
            bad.append(f"边无出处：{e['from']}-{e['rel']}->{e['to']}")
    return bad


def main():
    if "--build" in sys.argv:
        n, e = build()
        print(f"已生成 {OUT}：节点 {n}，边 {e}")
    elif "--stats" in sys.argv:
        stats()
    elif "--check" in sys.argv:
        bad = check()
        if bad:
            print("自检失败：")
            for b in bad[:10]:
                print("  - " + b)
            sys.exit(1)
        print("自检通过")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
