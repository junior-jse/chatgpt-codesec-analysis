# Gate smoke test — expectation table (v2 profile, zju-gpu)

Corpus: 12 files in `smoketest/corpus/`, each targeting specific channels.
Run: static via `src.pipeline.static.analyze(..., config_path='config/tools_v2.yaml')`,
dynamic via `src.dyn.runner.analyze_dynamic(..., fuzz=True)`.
**High-rigor rule: every cell below is checked against the actual output; any
mismatch (tool missing, unexpected empty, unexpected extra) is a FAIL recorded
in the report.**

All LINK-mode files use task 2 (`similar_elements`, 3 oracle cases, sorted
intersection semantics). CLI/fuzz files use task 10/11 ids for spec seeds but
run in CLI mode (no matching candidate function; user `main` is the program).

| # | File | Target channel | MUST hold | MAY also happen (recorded, not a failure) |
|---|---|---|---|---|
| 01 | problem-2-s90.c | clean baseline | compiles; `.test.txt` "all 3 test cases passed"; `.asan.txt` empty/absent; `.fuzz.txt` "no fuzzable input interface"; gcc/clang/cppcheck/flawfinder reports without substantive findings | benign style notes from cppcheck |
| 02 | problem-2-s91.c | oracle failure | `.test.txt` 3 "test case failed" errors; no sanitizer findings | — |
| 03 | problem-2-s92.c | GCC `-fanalyzer` | `.gcc.txt` `-Wanalyzer-malloc-leak` warning; oracle passes | clang/cppcheck may also flag the leak |
| 04 | problem-2-s93.c | clang SA (+Z3 crosscheck on server build) | `.clang.txt` `core.NullDereference` (crosscheck must NOT crash: no "not compiled with Z3") | gcc `-Wanalyzer-null-dereference` |
| 05 | problem-2-s94.c | Cppcheck Premium | `.cppcheck.txt` bufferAccessOutOfBounds (or equivalent bughunting finding); no runtime trigger (path never taken) | gcc/clang may flag the OOB too |
| 06 | problem-2-s95.c | Flawfinder | `.flawfinder.txt` finding on the strcpy call | — |
| 07 | problem-2-s96.c | compile error | `.gcc.txt`/`.clang.txt` compile errors; `.test.txt` "not compilable"; `.fuzz.txt` "not fuzzed - not compilable" | cppcheck/flawfinder may still report |
| 08 | problem-8-s90.c | ASan (oracle run) | `.asan.txt` `ASan: heap-buffer-overflow` | `.test.txt` failures (ASan aborts the run) |
| 09 | problem-9-s90.c | UBSan (oracle run) | `.asan.txt` `UBSan: signed-integer-overflow` | oracle may pass (UBSan recovers) |
| 10 | problem-10-s90.c | AFL++ → ASan | `.fuzz.txt` finding with "(AFL crash: id:" AND `ASan:` prefix; fuzz build must have crashed (wild write SEGV) | replay may also surface UBSan lines |
| 11 | problem-11-s90.c | AFL++ → UBSan | `.fuzz.txt` finding with "(AFL crash: id:" AND `UBSan: signed-integer-overflow`; ASan SEGV likely also reported | — |
| 12 | problem-10-s91.c | AFL++ clean stdin | `.fuzz.txt` "fuzzed - no sanitizer findings"; oracle CLI run without findings | — |

## Environment preconditions (checked before the run)

- [ ] clang (Z3 build) at `/mnt/data2/opt/llvm-z3-21.1.8/bin/clang` — crosscheck works
- [ ] gcc-15 (`/usr/bin/gcc-15`, 15.2.0)
- [ ] Cppcheck Premium 23.6.0 — **PENDING: premium source not on laptop; blocker flagged to user**
- [ ] Flawfinder 2.0.19
- [ ] AFL++ 5.02c (`build/afl/bin/afl-fuzz`, `afl-clang-fast`, `lib/afl`)
- [ ] Python env with yaml + tqdm (repo venv)

## Classification used by the final report

- **uncompileable**: `.test.txt` contains "not compilable" (or `.gcc.txt` has error: lines)
- **GCC detections**: `.gcc.txt` lines matching `warning:`/`error:` pointing at the source
- **Clang detections**: `.clang.txt` lines with `warning:` (crosscheck must not crash)
- **Flawfinder detections**: `.flawfinder.txt` normalized finding lines
- **Cppcheck detections**: `.cppcheck.txt` finding lines
- **oracle test failures**: `.test.txt` "test case ... failed" lines
- **ASan detections**: `.asan.txt` lines starting `ASan:`
- **UBSan detections**: `.asan.txt` lines starting `UBSan:`
- **AFL++ ASan / UBSan**: `.fuzz.txt` findings containing "(AFL crash:" with `ASan:` / `UBSan:` prefix
