# 贡献指南（CONTRIBUTING）

## 三条红线（改代码前必读）

1. **起盘不许心算**：任何盘面必须由 `scripts/cast.py` 算出；改排盘必须附回归用例。
2. **断语不许杜撰**：每条吉凶必须能落到「典籍原文 / 规则编号 / 盘面字段」三类证据之一；
   找不到原文就写「依 XX 法推演，非直接引文」。
3. **不砍输出结构**：盘面事实 / 原文 / 应期 / 趋吉 / 避凶 / 白话两层 / 免责，只增不减。

## 提交前必须跑

```bash
python 爻狐涂知/tests/architecture_test.py      # 依赖只向内
python 爻狐涂知/tests/doc_path_test.py          # 文档死引用必须为 0
python 爻狐涂知/tests/regression_test.py        # 全量回归
python 爻狐涂知/tests/gold_regression.py        # 金标冻结哈希必须匹配
python 爻狐涂知/tests/review_structured_regression.py
python 爻狐涂知/tests/duanyu_regression.py
python 爻狐涂知/tests/schema_regression.py
```

## 新增一条断语规则

1. 在对应模块加规则函数，返回含 `judgment` 的 dict；
2. 在规则表登记：`R 编号 / 名称 / 正例 / 反例 / 期望 / 出处（书名:行号）`；
3. 正反例必须是**同一函数、不同入参**，结论必须不同；
4. 同步 `docs/RULE_SPEC_*.md`；
5. 跑 `tests/duanyu_regression.py`，70 条全绿后再提。

## 新增典籍

1. 放入 `国学czhengli/txt/`，命名 `[类别] 书名.txt`；
2. 跑 `python 爻狐涂知/scripts/classical_search.py --build-index --validate`；
3. 若被 `evidence` 引用，必须能被 `gate/review.py` 的 `_resolve_classic` 回查命中。

## 翻车了怎么办

按 `爻狐涂知/cases/errorlib.py` 的五类错因（盘错 / 取象错 / 规则错 / 表述错 / 信息不足）入库：

```bash
python 爻狐涂知/cases/errorlib.py --stats
python 爻狐涂知/cases/errorlib.py --check   # fixed 项必须挂真实回归
```

## 提交信息

`type(scope): 说明`，type ∈ feat / fix / docs / test / refactor / chore。
涉及规则变更的，commit 正文必须写「改前结论 → 改后结论 → 依据」。
