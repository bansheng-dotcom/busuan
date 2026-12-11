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
python scripts/cast.py events 2001 9 22 4 1 --lon 119 --future 2   # event-level retrodiction (BaZi/ZiWei/Qi Zheng, 3 channels)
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
python tests/judge_modules_regression.py       # event-rules / adjudicator / channel selftest
python tests/doc_path_test.py                  # docs must not reference nonexistent libs paths
```

## 7. Event-level retrodiction (命理三术)

For lifetime charts (BaZi / Zi Wei Dou Shu / Qi Zheng Si Yu), the skill can retrodict
past events and forecast future ones at event granularity, through **three independent
channels that are never merged into one conclusion**:

```bash
python scripts/cast.py qianshi 2001 9 22 4 1 --lon 119            # blind-scan past years, ranked by signal strength
python scripts/cast.py events 2001 9 22 4 1 --lon 119 --future 2  # event-level past + future, 3 channels side by side
```

Each channel runs independently: 原局取象 → rule match → resonance adjudication →
refinement. Disagreements across methods are flagged (not force-merged). Full design
(Chinese): `docs/前事反推事件级升级方案.md`. Every rule source is a corpus passage-id,
verifiable via `python scripts/classical_search.py --passage-id 书名:N` — never invented.

## 8. Rule library & quality gate

- `libs/judge/` — deterministic judgment rules (never mental-math). Event-level chain:
  `yuanqu.py` (year chart facts) → `event_rules.py` (30 rules, 术法-isolated) →
  `adjudicator.py` (resonance: ≥2 independent chains raise confidence; conflicts degrade) →
  `channel.py` (3 independent channels, side by side) → `refiner.py` (label refinement).
  `qianshi.py` is the frozen backtest baseline `qianshi_v1` (do not modify).
- `libs/gate/` — pre-cast check (`precheck.py`) + post-reading review (`review.py`).
  `cast.py <术> --json --review` emits a `gate_report`; `--draft 断语.json --strict` exits 1
  if not终审 or review fails. Output without `--review` is "not终审" and not final.
- Forbidden in user-facing text: rule ids (`R-XX-NN`), `Det/Sto/Und`, script names,
  `--time`, `file:line`, schema field names — these belong to `gate_report` / traces only.

## 9. Cross-method validation

For the same question, cast 2–3 methods and compare. Same conclusion across methods →
raise confidence; conflicting conclusions → say "信号冲突，仅供参考" and degrade.
Complementary methods (e.g. Liu Yao for outcome + Qi Men for timing) are not forced to
agree on吉凶. Full matrix (Chinese): section 十 of `SKILL.md`.
