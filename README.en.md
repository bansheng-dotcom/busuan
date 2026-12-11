# yaohu-tuzhi · Chinese Divination Engine

Deterministic chart casting for traditional Chinese divination (BaZi, Zi Wei Dou Shu,
Liu Yao, Da Liu Ren, Qi Men Dun Jia, Mei Hua Yi Shu, Tai Yi, etc.), plus a classical-text
corpus and a structured reading workflow with evidence that can be machine-verified.

> **Disclaimer**: This project is for the study of traditional culture only. Nothing here
> constitutes medical, legal, financial or any other professional advice.

## Why this project

Most "AI fortune telling" projects let the model invent both the chart and the reading.
This project separates the two:

| Layer | What it is | Can it be wrong? |
|---|---|---|
| **Chart facts** (`cast.py --json`) | Plates computed by code: four pillars, hexagrams, three transmissions, nine palaces… | Only factually — a wrong chart is a bug |
| **Rules** (`judge/`) | Judgment rules bound to classical sources (`书名:行号`) | Only by rule/source mismatch |
| **Reading** (prose) | Interpretation for the user | Interpretation layer, explicitly labeled |

Every claim must carry evidence of one of three kinds — a classical passage, a rule id,
or a chart field — and the gate re-checks all three (`gate/review.py`).

## Quickstart

```bash
git clone https://github.com/<owner>/yaohu-tuzhi.git
cd yaohu-tuzhi
pip install -e ".[all]"          # core needs only lunar_python; extras add ephemeris / charts

# cast a chart (BaZi: 2001-09-22 04:00, male, longitude 119)
yaohu-tuzhi bazi 2001 9 22 4 0 0 1 --lon 119

# machine-readable chart facts
yaohu-tuzhi liuyao --json --time "2026-10-07 10:00"

# classical text search (returns book:line, re-checkable)
python 爻狐涂知/scripts/classical_search.py --search 伤官佩印 --limit 5
```

## What's inside

- `爻狐涂知/` — the skill: casting engines (`scripts/libs/pan/`), judgment rules (`judge/`),
  gates (`gate/`), 16 sub-method docs (`docs/`), quick-reference sheets (`references/`).
- `国学czhengli/` — 424 classical texts (public domain), used as the evidence base.
- `爻狐涂知/tests/` — 30+ regression files: chart invariants, gate adversarial sets,
  20 frozen gold cases, rule specs, schema contracts.

## Verification you can run

```bash
python 爻狐涂知/tests/regression_test.py              # full regression
python 爻狐涂知/tests/gold_regression.py              # 20 frozen gold cases + 10 adversarial + 10 leakage
python 爻狐涂知/tests/review_structured_regression.py # structured gate: evidence must resolve
python 爻狐涂知/tests/duanyu_regression.py            # 70 judgment rules, each with a positive & negative case
python 爻狐涂知/tests/schema_regression.py            # chart-fact contract for 12 methods
```

## Status (honest)

- Chart casting + rules for 12 methods: implemented and regression-covered.
- Judgment quality is **not** benchmarked against ground truth yet; the MingLi-Bench harness
  (`bench/mingli_bench.py --run`) is wired but no model results have been published.
- Calibration curves require real outcome samples; without them the tool reports
  "insufficient samples" instead of a fake curve.

## License

MIT.
