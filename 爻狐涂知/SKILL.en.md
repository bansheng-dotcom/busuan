# yaohu-tuzhi — Chinese Divination Skill (English)

Deterministic chart casting + classical-text based reading.
**Cast with scripts (never mentally), read with the corpus (never invent quotes).**

> This is the English routing/contract summary. Full method docs live in `docs/` (Chinese).

## 1. When to trigger

Trigger when the user asks to cast a chart, divine, read a hexagram, pick a date,
read a face/feng shui, or names a method (BaZi, Zi Wei, Liu Yao, Da Liu Ren,
Qi Men, Mei Hua, Xiao Liu Ren, Tai Yi, Jin Kou Jue, Qi Zheng Si Yu, Ze Ri, Xiang Shu).

Do **not** trigger for pure history questions, method introductions, book lists,
or when the user only wants emotional support with no chart.

## 2. Selecting a method

If the user says "divine for me" without naming a method: **ask what they want to know first**,
then recommend 2–3 methods, then state required inputs, then cast. Never open with
"which method do you want?".

| Question | Primary | Alternatives |
|---|---|---|
| Wealth / investment | Liu Yao (妻财) | Da Liu Ren, Xiao Liu Ren |
| Relationship | Da Liu Ren | Mei Hua, Liu Yao |
| Career | Liu Yao (官鬼) | Mei Hua, Qi Men |
| Exams | Liu Yao (父母) | Mei Hua |
| Litigation | Liu Yao (世应) | Qi Men |
| Health (direction only) | Liu Yao (世爻) | Mei Hua |
| Travel / relocation | Qi Men | Xiao Liu Ren, Da Liu Ren |
| Lost item / missing person | Liu Yao (子孙) | Jin Kou Jue, Xiao Liu Ren |
| Date selection | Ze Ri | — |
| Lifetime chart | BaZi / Zi Wei | Qi Zheng Si Yu |
| Feng shui | Feng Shui (八宅 / 玄空) | — |

## 3. Casting

```bash
python scripts/cast.py bazi 2001 9 22 4 0 0 1 --lon 119
python scripts/cast.py zhiwei 2001 9 22 4 1
python scripts/cast.py liuyao --json --time "2026-10-07 10:00"
python scripts/cast.py qimen --time "2026-10-07 10:00"
```

All time-based methods accept `--time "YYYY-MM-DD HH:MM"`; `--json` returns the
machine-readable chart-fact layer (schema `*-panfact-v1`).

## 4. Output contract (mandatory, never trim)

1. **Chart facts** — verbatim script output (Det / Sto / Und labels).
2. **Evidence** — classical quote with book name, or an explicit
   "derived by method X, not a direct quotation".
3. **Timing (应期)** — a window, or an explicit "timing cannot be determined" plus reason.
4. **Favour / avoid** — both are required.
5. **Plain language** — two layers: terminology explanation + "what this means for your question".
6. **One small step you can do today.**
7. **Disclaimer** — for entertainment / cultural study only.

## 5. Forbidden in user-facing text

- Rule ids (`R-XX-NN`), `Det/Sto/Und`, script names, `--time`, `file.txt:123`, schema field names.
  These belong to internal `gate_report` / traces only.
- Fabricated quotations. If the corpus has no passage, say so.
- Medical diagnosis, legal advice, investment execution, fatalistic determinism.

## 6. Verification

```bash
python tests/review_structured_regression.py   # evidence must resolve; no leakage
python tests/gold_regression.py                # 20 frozen gold cases
python tests/duanyu_regression.py              # 70 rules with positive & negative cases
python tests/schema_regression.py              # chart-fact contract for 12 methods
```
