# -*- coding: utf-8 -*-
"""典籍 FTS5 派生索引（P2）：源 txt 仍为真，索引只是派生层，建库带哈希校验。

设计纪律：
- **源 txt 是唯一真值**，索引可随时删了重建；不把索引当语料；
- 建库时记录每个 txt 的 sha256，检索前可校验是否过期；
- 不联网、不写源文件。

用法：
  python scripts/libs/util/fts_index.py --build            # 建 data/fts.db
  python scripts/libs/util/fts_index.py --search 伤官佩印   # 检索（带高亮）
  python scripts/libs/util/fts_index.py --validate          # 校验索引是否过期
"""
import hashlib
import json
import os
import re
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
# 索引是派生数据，不放技能目录（技能会被安装/复制，261MB 索引不该跟着走）
try:
    from util import corpus as _corpus_mod
    _CACHE = _corpus_mod._CACHE
except Exception:  # noqa: BLE001
    _CACHE = os.path.join(os.path.expanduser("~"), ".cache", "yaohu-tuzhi")
DB = os.environ.get("YAOHU_FTS_DB") or os.path.join(_CACHE, "fts.db")

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass


def _corpus_dir():
    try:
        p = _corpus_mod.resolve()
        if p:
            return p
    except Exception:  # noqa: BLE001
        pass
    env = os.environ.get("YAOHU_CORPUS", "").strip()
    if env:
        cand = os.path.join(env, "国学czhengli", "txt")
        for p in (cand, env):
            if os.path.isdir(p):
                return p
    repo = os.path.dirname(ROOT)
    cand = os.path.join(repo, "国学czhengli", "txt")
    return cand if os.path.isdir(cand) else None


def _book(name):
    stem = name[:-4] if name.endswith(".txt") else name
    m = re.match(r"^\[[^\]]+\]\s*(.+)$", stem)
    return m.group(1) if m else stem


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build(corpus=None, db=DB):
    """建 FTS5 索引。返回 {文件数, 段落数, db}。"""
    corpus = corpus or _corpus_dir()
    if not corpus:
        raise SystemExit("知识库未就位：设置 YAOHU_CORPUS 指向仓库根目录")
    os.makedirs(os.path.dirname(db), exist_ok=True)
    if os.path.exists(db):
        os.remove(db)
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT)")
    con.execute("CREATE TABLE src(path TEXT PRIMARY KEY, book TEXT, sha TEXT, lines INT)")
    con.execute("CREATE VIRTUAL TABLE passage USING fts5("
                "book, line UNINDEXED, text, tokenize='unicode61')")
    n_src = n_pass = 0
    for dirpath, _dirs, files in os.walk(corpus):
        for fn in sorted(files):
            if not fn.endswith(".txt"):
                continue
            path = os.path.join(dirpath, fn)
            book = _book(fn)
            try:
                with open(path, encoding="utf-8", errors="ignore") as f:
                    lines = f.read().splitlines()
            except OSError:
                continue
            n_src += 1
            con.execute("INSERT OR REPLACE INTO src VALUES(?,?,?,?)",
                        (path, book, _sha(path), len(lines)))
            for i, ln in enumerate(lines, 1):
                t = ln.strip()
                if len(t) < 4:
                    continue
                con.execute("INSERT INTO passage(book, line, text) VALUES(?,?,?)",
                            (book, i, t))
                n_pass += 1
    con.execute("INSERT OR REPLACE INTO meta VALUES('built_at', datetime('now'))")
    con.execute("INSERT OR REPLACE INTO meta VALUES('files', ?)", (str(n_src),))
    con.commit()
    con.close()
    return {"文件数": n_src, "段落数": n_pass, "db": db}


def search(query, limit=10, book=None, db=DB):
    """FTS5 检索，返回带 书名:行号 与高亮的命中。"""
    if not os.path.exists(db):
        return []
    con = sqlite3.connect(db)
    sql = ("SELECT book, line, snippet(passage, 2, '<b>', '</b>', '…', 12) "
           "FROM passage WHERE passage MATCH ?")
    args = [query]
    if book:
        sql += " AND book = ?"
        args.append(book)
    sql += " LIMIT ?"
    args.append(limit)
    try:
        rows = con.execute(sql, args).fetchall()
    except sqlite3.OperationalError as e:
        con.close()
        return [{"error": str(e)}]
    con.close()
    return [{"book": b, "line": n, "ref": f"{b}:{n}", "snippet": s} for b, n, s in rows]


def validate(corpus=None, db=DB):
    """校验索引是否过期：源文件新增/改动/删除都算过期。返回 issues[]。"""
    corpus = corpus or _corpus_dir()
    if not os.path.exists(db):
        return ["索引未建"]
    if not corpus:
        return ["知识库未就位"]
    con = sqlite3.connect(db)
    old = {p: (b, s) for p, b, s in con.execute("SELECT path, book, sha FROM src")}
    con.close()
    cur, issues = {}, []
    for dirpath, _dirs, files in os.walk(corpus):
        for fn in files:
            if fn.endswith(".txt"):
                p = os.path.join(dirpath, fn)
                cur[p] = _sha(p)
    for p, s in cur.items():
        if p not in old:
            issues.append(f"新增未索引：{os.path.basename(p)}")
        elif old[p][1] != s:
            issues.append(f"已改动：{os.path.basename(p)}")
    for p in old:
        if p not in cur:
            issues.append(f"已删除：{os.path.basename(p)}")
    return issues


def main():
    if "--build" in sys.argv:
        r = build()
        print(f"索引已建：{r['文件数']} 文件 / {r['段落数']} 段落 → {r['db']}")
    elif "--search" in sys.argv:
        q = sys.argv[sys.argv.index("--search") + 1]
        for h in search(q):
            print(f"{h.get('ref')}：{h.get('snippet')}")
    elif "--validate" in sys.argv:
        iss = validate()
        if iss:
            print(f"索引过期（{len(iss)} 项）：")
            for i in iss[:10]:
                print("  - " + i)
            sys.exit(1)
        print("索引与源 txt 一致")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
