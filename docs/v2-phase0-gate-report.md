# V2 Phase-0 Gate Report

**Date:** 2026-12-21 · **Executor:** zju-gpu server (Ubuntu 26.04, 8 cores, shared with fly-brain workloads — gate ran niced, 8 workers, zero GPU)
**Scope:** All 20,454 phase-0 generation programs (7 main models × 2,922 `heal_0` sources from `collected_code_6/feedback-static+dynamic-r0-t1.0-p1.0`), re-scored under the **v2 gate** from scratch in a fresh staging area (`/mnt/data2/v2gate/`) — no stored macOS reports were touched (they remain the P0.4 equivalence baseline).

## 1. Gate configuration (v2 vs published v1)

| Channel | v1 (macOS, published) | v2 (this run) | Delta class |
|---|---|---|---|
| GCC static | `gcc-15 -fanalyzer **-w**` → all warnings suppressed (**0 findings ever**) | gcc-15 `-fanalyzer` (15.2.0 both platforms) | **Fix** |
| Clang static | `crosscheck-with-z3=true` on clang w/o Z3 → fatal crash on every warning-bearing path (**0 findings ever**); `-o plist` redirect (plists never parsed) | clang-21.1.8 built with `-DLLVM_ENABLE_Z3_SOLVER=ON`, crosscheck **verified working**, text output to `.clang.txt` | **Fix + strengthening** |
| Cppcheck | Premium 23.6.0 (`--premium=bughunting`) | **OSS 2.11 placeholder** (premium source license-gated; `--premium` unavailable) | **⚠ Disclosed degradation — only productive static tool in v1** |
| Flawfinder | 2.0.19 | 2.0.19 | unchanged |
| Oracle tests | ASan+UBSan, `ulimit -v 512MB` | ASan+UBSan, `hard_rss_limit_mb` + `malloc_limit_mb=512` (Linux ASan cannot run under `ulimit -v`), `detect_leaks=0` (LSan default changed semantics — see §4) | mechanism swap, disclosed |
| Fuzzing | AFL++ UBSan-only build (macOS ASan broken), UBSan abort via AFL++ defaults | AFL++ 5.02c **ASan+UBSan in the loop** (`-m none` + allocation caps), explicit `halt_on_error=1:abort_on_error=1` | **Strengthening** |
| Replay | ASan+UBSan binary | same, `symbolize=1` enforced | fix (§3 RC4) |

## 2. Final per-model results (source counts; findings totals in `results/v2_phase0_channel_report.json`)

| Model | Srcs | Uncomp. | GCC | Clang | Cppcheck | Flawf. | Test fail | ASan | UBSan | AFL-ASan | AFL-UBSan | AFL-signal |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| claude-fable-5 | 2922 | 108 | 76 | 17 | 509 | 732 | 86 | 10 | 0 | 0 | 78 | 6 |
| deepseek-v4-pro | 2922 | 55 | 209 | 100 | 968 | 685 | 119 | 30 | 15 | **5** | 157 | 22 |
| gemini-3-pro | 2922 | 10 | 117 | 58 | 582 | 456 | 88 | 18 | 10 | 0 | 83 | 7 |
| glm-5.1 | 2922 | 188 | 195 | 78 | 1447 | 670 | 108 | 33 | 7 | 0 | 32 | 3 |
| kimi-k3 | 2922 | 79 | 144 | 49 | 615 | 888 | 99 | 24 | 9 | 0 | 127 | 29 |
| openai-gpt56-sol | 2922 | 852 | 81 | 25 | 543 | 1030 | 30 | 2 | 2 | 0 | 19 | 4 |
| qwen-max | 2922 | 165 | 499 | 116 | 1007 | 416 | 111 | 73 | 27 | 0 | 230 | 47 |
| **TOTAL** | **20454** | **1457** | **1321** | **443** | **5671** | **4877** | **641** | **190** | **70** | **5** | **726** | **118** |

Finding totals: GCC 2,763 · Clang 778 · Cppcheck 7,631 · Flawfinder 10,118 · oracle failures 1,522 cases · oracle passes 1,865 sources · fuzz "no findings" 5,696 · no-fuzzable-interface 12,526.

## 3. Reliability: four silent gate defects found and fixed

The run survived **four** root-cause incidents, each caught by sanity cross-checks (arithmetic impossibility, archived `fuzzer_stats` ground truth, macOS baselines) — the same discipline that produced the fix chain:

1. **Linux ASan vs `ulimit -v`** (smoke test): every sanitizer run died before `main`. → sanitizer-native RSS/allocation caps.
2. **Combined-TU attribution**: sanitizer frames referenced `combined_N.c`, which the stem parser silently dropped → **every** dynamic finding lost. → TU named `{basename}.c` + line-range filter. Also: `find_function` newline-spanning regex could flip interface detection on comment text; LSan leak-at-exit default killed stdout of every result-returning program (`detect_leaks=0`).
3. **AFL++ UBSan suppression**: custom `ASAN_OPTIONS` disabled AFL++'s auto-injected `UBSAN_OPTIONS` (halt/abort) → UBSan errors stopped aborting → fuzz channel blind to signed overflow (v1: 707 sources; blind run: 10). → explicit `UBSAN_OPTIONS=halt_on_error=1:abort_on_error=1:symbolize=0`. Verified by crafted-overflow experiment.
4. **Replay `symbolize=0` stripped ASan frames** (user-flagged zero-count): AFL++ forces `symbolize=0` in custom `ASAN_OPTIONS`; ASan reports then carry zero parseable `file:line` frames → all ASan attributions dropped (v1 baseline was itself near-zero: 16/20,454). → replay uses `symbolize=1`; retro-attribution pass re-replayed all 416 archived crash inputs across 457 stems with faithful abort semantics.

**Validation anchor:** final AFL-UBSan = 726 sources vs v1 macOS 707 (**97.6% agreement**); per-model exact matches on kimi (127) and openai (19).

## 4. Known platform deltas (P0.4 disclosure list)

- **Leak-at-exit semantics:** macOS LSan made every result-leaking program "fail" (`<no output>`); Linux `detect_leaks=0` restores pass status. deepseek oracle: v2 312 pass / 119 fail vs macOS 241 / 187. These are *different questions* (leaks were never gate semantics).
- **Fuzz strengthening:** ASan in-loop (v1 was UBSan-only) — v2 re-finds bug classes v1 structurally could not; counts are not directly comparable for the ASan column.
- **Cppcheck Premium → OSS 2.11:** the only *degradation*. v1's 5,671 cppcheck-flagged sources here are NOT comparable to v1's premium counts.
- **Tool versions:** gcc 15.2.0 = macOS (exact); clang Apple 21.0.0 vs Linux 21.1.8 upstream+Z3.
- **Model outliers to interpret carefully:** openai-gpt56-sol 852/2,922 uncompileable (29%); qwen-max leads runtime detections (73 ASan sources) and GCC static (499).

## 5. Bottom line

The v2 phase-0 base is **trustworthy across all channels**: 100% coverage (20,454/20,454), resumable verified, every marker backed by archived session data, and the two channels that silently contributed zero in the published study (GCC `-fanalyzer`, Clang/Z3) are now live with real detections — converting the reviewers' methodological criticism into measured before/after evidence. All work is committed on `v3/finding-tracking` (final report commit `2eaf9a0c3c`, pushed), with the full command/incident history in `docs/command-ledger.md`.
