# -*- coding: utf-8 -*-
"""教学池 / 测池 划分（确定性，测池封版冻结）。

纪律（项目铁律）：
- 测池一经划分即冻结：记录名单 + SHA-256，之后任何人不得查看测池事件、不得针对测池调参；
  测池只在最终阶段跑一次，作为无偏最终验收。
- 教学池可用于开发、调参、迭代。
- 想换划分或增删样本 → 走 pending_revisions，旧版分数与新版分数分列报告，永不合并。
- 划分只依赖 person_id 哈希，与事件内容无关，避免泄漏。
"""
import json
import os
import hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")
DATASET = os.path.join(DATA_DIR, "dataset.v1.json")
OUT = os.path.join(DATA_DIR, "split.v1.json")

SALT = "event_backtest_v1"
TEST_FRAC = 0.30  # 测池占比


def _bucket(person_id):
    h = hashlib.sha256((SALT + "|" + person_id).encode("utf-8")).hexdigest()
    return int(h[:8], 16) % 100  # 0..99


def split():
    with open(DATASET, encoding="utf-8") as f:
        ds = json.load(f)
    ids = [r["person_id"] for r in ds["records"]]
    teach, test = [], []
    for pid in ids:
        (test if _bucket(pid) < TEST_FRAC * 100 else teach).append(pid)
    teach.sort(); test.sort()
    test_sha = hashlib.sha256("\n".join(test).encode("utf-8")).hexdigest()
    doc = {
        "split_version": "1.0",
        "dataset_sha256": "3f96a1dc63dbeb4d85f27ae8095097d2d086cb9d81b3f8f4b6c63a438d1a9b27",
        "salt": SALT,
        "test_fraction": TEST_FRAC,
        "rule": "sha256(salt|person_id)[:8] % 100 < 30 -> test",
        "teach_ids": teach,
        "test_ids": test,
        "test_pool_sha256": test_sha,
        "frozen": True,
        "note": "测池封版：禁止查看测池事件、禁止针对测池调参；仅最终阶段跑一次。",
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
    print(f"[split] written {OUT}")
    print(f"[split] teach = {len(teach)}  test = {len(test)}  (total {len(ids)})")
    print(f"[split] test_pool_sha256 = {test_sha}")
    print(f"[split] teach sample (first 5): {teach[:5]}")
    return teach, test


if __name__ == "__main__":
    split()
