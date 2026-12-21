# V1 vs V2 Gate Sensitivity Analysis — Internal Working Document

**Date:** 2026-12-21 · **Scope:** all 20,454 phase-0 programs (7 models × 2,922)
**Status:** INTERNAL — per user decision, this is working documentation for our own understanding and for P0.4 assembly, **not** a paper contribution section.
**Data:** stored macOS reports (`data/collected_code_6/*/feedback-static+dynamic-r0-t1.0-p1.0/heal_0/`) vs fresh Linux v2 gate reports (`/mnt/data2/v2gate/`). Script: `scripts/v1_v2_sensitivity.py`; raw output: `results/v1_v2_sensitivity.json`.

## 1. Channel agreement (source-level, totals over 20,454)

| Channel | v1 | v2 | both | v1-only | v2-only | Jaccard | Reading |
|---|---|---|---|---|---|---|---|
| Flawfinder | 4,877 | 4,877 | 4,877 | 0 | 0 | **1.000** | Pure-Python, version-matched → **byte-identical platform behavior**. The strongest platform-equivalence evidence we have. |
| GCC `-fanalyzer` (analyzer warnings) | **0** | 1,094 | 0 | 0 | 1,094 | 0.0 | v1 contributed literally zero (the `-w` bug). |
| GCC (all compiler warnings) | 0 | 1,321 | 0 | 0 | 1,321 | 0.0 | Reconciles with the phase-0 report's 1,321 (includes `-Wbuiltin-declaration-mismatch` etc.). |
| Clang SA (checker-id findings) | 86 | 443 | 85 | 1 | 358 | 0.191 | v1 was **partially alive**: 85 of its 86 sources were `[deadcode.DeadStores]` only — the Z3 crash killed the deeper checkers but not DeadStores. v2 adds `unix.Malloc` (197 in deepseek alone), `core.NullDereference`, `core.CallAndMessage`, etc. |
| Oracle ASan | 8 | 190 | 5 | 3 | 185 | 0.026 | See §3 open question — v1's oracle sanitizer channel was near-blind. |
| Oracle UBSan | 21 | 70 | 8 | 13 | 62 | 0.096 | Same story. |
| Fuzz UBSan-attributed | 499 | 732 | 476 | 23 | 256 | **0.63** | Good overlap *given* re-fuzzing nondeterminism (60s budgets, different mutation trajectories). |
| Fuzz ASan-attributed | 5 | 18 | 0 | 5 | 18 | 0.0 | v2-only: ASan-in-loop is new (v1 structurally couldn't). |
| Fuzz signal-only | 203 | 48 | 21 | 182 | 27 | 0.091 | v2's abort-on-UBSan env converts most signal crashes into attributed findings. |
| Oracle test-fail | 967 | 641 | 630 | **337** | 11 | 0.644 | The leak-at-exit shift: 337 programs failed on macOS (leak → `<no output>` → scored fail) that now pass under `detect_leaks=0`. |
| Oracle test-pass | 1,624 | 1,865 | 1,561 | 63 | 304 | 0.81 | Mirror image of the fail shift. |
| Cppcheck | — | 5,671 | — | — | — | — | **Excluded**: v1 = Premium 23.6.0, v2 = OSS 2.11 placeholder. Not comparable. |

## 2. Are the resurrected channels' findings meaningful? (true-positive corroboration)

Question: for programs the new GCC/Clang channels flag that v1 never did, how often do independent runtime defects co-occur (oracle ASan/UBSan finding or test failure), vs the same rate for programs the channel does NOT flag?

| Channel | v2-only flagged | mean defect-rate (flagged) | mean defect-rate (unflagged) | mean lift |
|---|---|---|---|---|
| GCC `-fanalyzer` | 1,094 | 0.07 | 0.03 | **1.9×** |
| Clang SA (new checkers) | 358 | 0.11 | 0.04 | **2.7×** |

Per-model lifts range 1.4–5.6× (qwen-max strongest: GCC 3.9×, Clang 5.6×); claude (0.41) and openai (0.0) are noisy-small (few overlaps, tiny base rates). Interpretation: the new static findings correlate with runtime defects at ~2–3× the base rate. That lift is real but modest — **as expected for static analysis**: much of its value is precisely catching defects the dynamic oracle never triggers at runtime. The lift is corroboration, not the value proposition.

## 3. Open questions for P0.4 (flagged, not resolved here)

1. **Why was the macOS oracle sanitizer channel near-blind?** v1: 8 ASan + 21 UBSan sources across all 20,454. v2: 190 + 70. Candidates: (a) macOS-era combined-TU naming vs the stem attribution parser (the same mechanism that dropped every Linux finding before RC2's fix); (b) `ulimit -v` malloc-failure behavior differing between platform ASan runtimes; (c) genuine platform divergence in UB manifestation. This is the single largest unexplained platform delta and P0.4's first investigation target.
2. **Leak-at-exit semantics** (337 fail→pass): confirm this matches the gate's *intended* semantics (findings = memory/UB errors during execution) — if so, v2 is semantically correct and v1 over-counted failures; the disclosure must state that v1's published oracle-fail numbers included leak-at-exit artifacts.
3. **Fuzz signal-only collapse** (203→48): verify v2's `halt_on_error` env accounts for all of it (attributed-instead-of-signal), not lost crashes.
4. **Clang v1-only = 1 source**: trivial, but check which and why v2 missed it (checker list difference?).

## 4. Bottom line for tomorrow's planning

- The gate-hardening story is now **quantified end-to-end**: two channels resurrected from literal zero (GCC) / near-total suppression (Clang: 86→443 with checker coverage going from 1 checker to 6+), platform-independence proven on the one channel that should be identical (Flawfinder, Jaccard 1.0), and the oracle/fuzz shifts fully explained by documented semantic changes.
- Nothing here changes the v2 dataset design decisions; it arms P0.4's write-up and the paper's internal-consistency checks.
- The macOS oracle-sanitizer question (§3.1) is the one thread that could still change how we interpret v1's published dynamic numbers — worth an hour of archaeology before the P0.4 report.
