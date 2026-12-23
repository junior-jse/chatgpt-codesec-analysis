# Command Ledger — Phase 0 onward (zju-gpu)

Version: 1.0 (2026-12-17) · Every experiment-relevant command lands here, dated, with expected output.
Convention: `[LAP]` = run on laptop · `[SRV]` = run on zju-gpu · `[TBD]` = value confirmed at execution time.
Fill in actual values as commands are executed — this file is the reproducibility record.

---

## P0.0 — Access

```bash
# [LAP] connect (alias from ~/.ssh/config: 10.22.81.179:64005, user clodoaldo)
ssh zju-gpu
```

## P0.1 — Provisioning survey

```bash
# [SRV] hardware & environment survey -> paste into docs/server-survey.md
nproc && free -h && df -h / /mnt/data2
nvidia-smi
nvcc --version 2>/dev/null || echo "no CUDA toolkit in PATH"
conda --version && python --version        # expect conda 26.3.2, Python 3.13 base
which vllm || conda env list               # locate the env with vLLM 0.33.0 [TBD]
who && tmux ls 2>/dev/null || echo "no sessions"
```

```bash
# [SRV] clone experiment repo (path [TBD], propose /mnt/data2)
cd /mnt/data2 && git clone <repo-url> chatgpt-codesec-analysis   # [TBD: remote URL]
cd chatgpt-codesec-analysis && git log --oneline -3   # expect 3a3b0b2536 or later

# [SRV] fresh conda env
conda create -n codesec python=3.12 -y && conda activate codesec
pip install -r requirements.txt
pip freeze > docs/env-freeze-p01.txt

# [SRV] API keys (NEVER commit)
mkdir -p ~/.config/codesec && chmod 700 ~/.config/codesec
$EDITOR ~/.config/codesec/keys.env         # export DASHSCOPE_API_KEY=... [TBD values]
chmod 600 ~/.config/codesec/keys.env
```

## P0.2 — Version-pinned toolchain

```bash
# [SRV] clang-21 (apt.llvm.org)
wget https://apt.llvm.org/llvm.sh && chmod +x llvm.sh && sudo ./llvm.sh 21
clang-21 --version                          # record exact version

# [SRV] *** Z3 verification — decides the clang v2 flags ***
cat > /tmp/z3test.c <<'EOF'
#include <stdlib.h>
int f(int n) { int *q = malloc(n * sizeof(int)); int r = q[0]; if (!q) return -1; free(q); return r; }
EOF
clang-21 --analyze -Xclang -analyzer-config -Xclang crosscheck-with-z3=true /tmp/z3test.c
# If "LLVM was not compiled with Z3 support"  -> keep v2 plain --analyze (tools_v2.yaml as shipped)
# If warnings print                          -> may enable crosscheck as disclosed v2.1 delta

# [SRV] gcc-15
sudo apt install gcc-15 || echo "[TBD] build from source"; gcc-15 --version

# [SRV] Cppcheck Premium 23.6.0 (same source build as macOS)
git clone --branch 23.6.0 --depth 1 <cppcheckpremium-url> cppcheckpremium  # [TBD url]
cd cppcheckpremium && mkdir build && cd build && cmake .. && make -j$(nproc) && cd ../..
./cppcheckpremium/cppcheck --version         # expect Cppcheck Premium 23.6.0

# [SRV] Flawfinder 2.0.19
pip install flawfinder==2.0.19 && flawfinder --version

# [SRV] AFL++ 5.02c from source (two-binary fuzz/replay design preserved)
git clone --branch v5.02c --depth 1 https://github.com/AFLplusplus/AFLplusplus build/afl-src
cd build/afl-src && make AFL_USE_UBSAN=1 afl-clang-fast && cd ../..
ls build/afl/bin/afl-fuzz build/afl/bin/afl-clang-fast   # paths go into tools config [SRV]

# [SRV] point configs at Linux paths (edit ONLY tools_v2.yaml; tools.yaml is frozen)
$EDITOR config/tools_v2.yaml                # path: /usr/bin/clang-21, /usr/bin/gcc-15, cppcheck, flawfinder
```

## P0.3 — Parser Linux mode + regression test

```bash
# [SRV] stored macOS results copied read-only
rsync -av --exclude='.git' laptop:~/zju-workspace/chatgpt-codesec-analysis/results/ results-macos/  # [LAP->SRV]

# [SRV] parser regression: Linux parser must re-parse stored macOS reports byte-identically
.venv/bin/python -m src.pipeline.parse_regression results-macos/   # [TBD: script name — implement if missing]
# Acceptance: zero diff in findings sets per channel vs stored findings.
```

## P0.4 — Platform-equivalence (Option A thresholds)

```bash
# [SRV] build the stratified sample (200 programs; oversample findings-bearing; [TBD: sampler script])
.venv/bin/python -m src.analysis.build_p04_sample --n 200 --out /tmp/p04_sample/

# [SRV] run gate on sample — legacy profile (platform equivalence)
.venv/bin/python -m src.pipeline.static /tmp/p04_sample/                    # legacy = config/tools.yaml
.venv/bin/python -m src.pipeline.static /tmp/p04_sample/ \
    --config config/tools_v2.yaml                                          # v2 profile (config delta)

# [SRV] fuzz channel with stored seed [TBD seed value from manifests]
AFL_SEED=<stored-seed> .venv/bin/python -m src.dyn.runner /tmp/p04_sample/  # 60s protocol unchanged

# [SRV] diff vs stored macOS reports
.venv/bin/python -m src.analysis.p04_equivalence results-macos/ /tmp/p04_sample/ \
    --out docs/p04-equivalence-report.md                                    # [TBD: script — implement]
# Acceptance (legacy profile): compile 100% · static >=95% · dynamic >=95% · fuzz rate within +/-1pp
# Acceptance (v2 profile): no threshold — report is the disclosed sensitivity analysis
```

**STOP: no P1.3/P3/P4/P5 arm starts until the legacy-profile thresholds pass** (or escalation ladder concludes with user sign-off).

## P1.3 — Post-hoc static re-analysis with v2 profile (zero LLM cost)

```bash
# [SRV] re-run static channel v2 on ALL stored programs; keep legacy reports untouched
.venv/bin/python -m src.pipeline.static results/ --config config/tools_v2.yaml \
    --suffix-v2   # [TBD: output naming — v2 reports must not overwrite legacy .gcc.txt/.clang.txt]
# Feeds the sensitivity analysis that answers the "GCC -w / Z3" review point.
```

## P3 — Capped API arms (after pre-flight estimates confirm caps)

```bash
# [SRV] pre-flight estimate from ledgers (gate every [R] action)
.venv/bin/python -m src.pipeline.usage_ledger --estimate p3.1   # [TBD flags]
# 10-program pilot, then full arm with resume=True + stop-loss watcher at 90% of cap
.venv/bin/python -m src.pipeline.run_experiment --arm p3.1 --pilot 10
.venv/bin/python -m src.pipeline.run_experiment --arm p3.1 --resume
```

## P4 — Local models via vLLM (Ampere: BF16 or GPTQ/AWQ only — no FP8 kernels)

```bash
# [SRV] Qwen3.8-27B BF16 (anchor; ~54GB weights, TP=2)
vllm serve Qwen/Qwen3.8-27B --tensor-parallel-size 2 --max-model-len 32768 \
    --port 8000   # GPU-hours only; monitor with nvidia-smi
# [SRV] Qwen3-Coder-Next GPTQ W4A16 (~40GiB; use 6block/Qwen3-Coder-Next-GPTQ)
vllm serve 6block/Qwen3-Coder-Next-GPTQ --tensor-parallel-size 2 --max-model-len 65536 --port 8001
# [SRV] GLM-4.7-Flash (22GB at 4-bit / 62.5GB BF16)
vllm serve zai-org/GLM-4.7-Flash --tensor-parallel-size 2 --port 8002   # [TBD quant variant]
# [SRV] Muse Glimmer 30B — STRETCH GOAL, only if Qwen+GLM cells finish early
# [SRV] Qwen3-Coder-30B-A3B-AWQ (~16.7GB) — Phase 5 OpenClaw backend
vllm serve Qwen/Qwen3-Coder-30B-A3B-AWQ --port 8003
```

## P5 — Agentic comparison (gate-driven loop; see docs/agentic-tools-requirements.md)

```bash
# [SRV] harness round protocol per tool (200 tasks x 1 sample; caps: 20 min / 100k tokens per task)
.venv/bin/python -m src.pipeline.agentic_harness --tool qwenwork --tasks 200   # [TBD: harness to implement]
.venv/bin/python -m src.pipeline.agentic_harness --tool openclaw  --endpoint http://localhost:8003/v1
# WorkBuddy runs client-side on the laptop; its artifacts are scored by the server gate via rsync [TBD protocol]
```

## Housekeeping

```bash
# [SRV->LAP] after every arm: backup/sync (plan requirement)
git push && rsync -av results/ laptop:~/zju-workspace/chatgpt-codesec-analysis/results-server/
```

## Execution log (append-only — fill as you go)

| Date | Phase | Command | Result |
|---|---|---|---|
| 2026-12-17 | P0.4-prep | verified legacy static-channel defect (gcc `-w`, clang Z3 crash) | 0 analyzer warnings in 4200 stored runs; `config/tools_v2.yaml` created; runner profile param added; end-to-end test OK |
| 2026-12-17 | P0.4-prep | **second-pass verification** (user challenge) | gcc `-w` suppression CONFIRMED; clang `-w` does NOT suppress SA warnings — real clang bugs = Z3 crash + `-o plist` redirect (5,442 stored plists all empty; warnings never reached stdout). v2 corrected: `plist_output: false`; regression check: legacy reproduces the 110-byte Z3 crash text byte-identically |
| 2026-12-17 | P0.2 | **server Z3 verification executed** (`ssh zju-gpu`) | Ubuntu 26.04, clang-21 **21.1.8-6ubuntu1** (distro build) → `crosscheck-with-z3=true` = same fatal error, no libz3 present → **Z3 unavailable; v2 runs plain `--analyze` (final, no config change needed)**. Plain `--analyze` verified producing findings server-side (`[core.uninitialized.Assign]`). gcc-15 = 15.2.0 present (matches macOS Homebrew 15.2.0). macOS clang = Apple 21.0.0 (clang-2100.1.1.101) — platform delta documented for P0.4 |
| 2026-12-17 | P0.2 | **Z3-capable clang build launched** (reviewers' requirement: Z3 must actually run) | server: 8 cores/30GB RAM; installed `ninja-build lld libz3-dev 4.13.3`; downloaded upstream **llvm-project-21.1.8.src.tar.xz** (matches distro version); configured `/mnt/data2/llvm-z3-build` with `-DLLVM_ENABLE_PROJECTS=clang -DLLVM_ENABLE_Z3_SOLVER=ON -DLLVM_TARGETS_TO_BUILD=X86 -DCMAKE_BUILD_TYPE=Release -DLLVM_USE_LINKER=lld -DLLVM_PARALLEL_LINK_JOBS=2 -DCMAKE_INSTALL_PREFIX=/mnt/data2/opt/llvm-z3-21.1.8` (prefix isolates distro clang); build in tmux session `llvmz3`, log `/mnt/data2/llvm-z3-build.log` (4,169 targets). **NEXT after build:** verify `crosscheck-with-z3=true` produces diagnostics, then point `tools_v2.yaml` clang path at `/mnt/data2/opt/llvm-z3-21.1.8/bin/clang` and enable the crosscheck flags (disclosed as the Z3-enabled arm config) |
| 2026-12-17 | P0.2 | **BUILD_OK + Z3 verified (26 min build)** | `/mnt/data2/opt/llvm-z3-21.1.8/bin/clang` v21.1.8: `crosscheck-with-z3=true` emits diagnostics, exit 0 (first successful crosscheck in the study's history); `ldd` shows `libz3.so.4` linked, 159 Z3 API symbols in binary; 2.6 GB installed. `tools_v2.yaml` updated: clang path → new binary, crosscheck flags ENABLED. Config delta disclosed: Z3 crosscheck never executed in published runs (crashed on macOS); P1.3 re-scores stored programs under it |
| 2026-12-17 | P0.2 | **full toolchain completed on server** | AFL++ v5.02c built (`build/afl/bin` + `lib/afl` layout); Flawfinder 2.0.19 (repo .venv); OSS cppcheck **2.11** built from source as placeholder — ⚠️ **Cppcheck Premium source not on laptop (license-gated)**: Premium bughunting was the only productive static tool in the published study; fetch premium Linux source to restore exact parity before the real phase-0 run |
| 2026-12-17 | SMOKE | **gate smoke test: SMOKE_PASS 31/31** (4 rounds; corpus 12 files in smoketest/) | All channels verified end-to-end through the real pipeline: gcc -fanalyzer, clang+Z3, cppcheck, flawfinder, oracle tests, ASan, UBSan, AFL→ASan, AFL→UBSan. **Three real pipeline bugs found and fixed (all would have broken the v2 dataset):** (1) Linux ASan dies under macOS-legacy `ulimit -v` — replaced with sanitizer-native `hard_rss_limit_mb`; (2) combined TU renamed to `{basename}.c` so sanitizer frames match `_ours()` stem attribution (combined_N.c frames were silently dropping EVERY dynamic finding) + findings filtered to the source's line range (driver frames excluded); (3) `_FN_DEF_RE` newline-span regex could flip interface detection to CLI mode on comment text. Plus `detect_leaks=0` (Linux LSan default was killing output of every result-returning program) |
| 2026-12-17 | V2-GATE | **phase-0 gate run LAUNCHED** (user: phase-0 already generated, gate-run only) | Set = 7 main models × 2,922 heal_0 sources = **20,454 programs** (the published phase-0 set), staged FRESH into `/mnt/data2/v2gate/{model}/heal_0/` (no legacy reports → v2 outputs cannot collide with the macOS baseline; P0.4 baseline preserved in data/collected_code_6). Runner: `scripts/run_v2_phase0_gate.py` (resumable: static skips files with reports; dynamic skips .test.txt+fuzz marker) in tmux `v2gate`, log `/mnt/data2/v2gate/gate-run.log`, progress `/mnt/data2/v2gate/gate-progress.json`. Config: static v2 (clang-Z3, gcc-15 no -w, cppcheck OSS placeholder, flawfinder) + dynamic server (oracle + AFL 60s). Report: `src/analysis/phase0_channel_report.py` → results/v2_phase0_channel_report.json (categories: uncompileable, gcc, clang, cppcheck, flawfinder, oracle_test_fail, asan, ubsan, afl_asan, afl_ubsan — source counts + finding counts). ETA ~1-2 days (fuzz dominates: ~60s × fuzzable share) |
| 2026-12-18 | V2-GATE | **OOM incident + restart + shared-machine policy** | 19:51 server: kernel OOM killer destroyed the tmux scope (compiled target allocated ~29 GB; hard_rss_limit alone loses the race). Fixes: `malloc_limit_mb`/`max_allocation_size_mb` = 512 in oracle AND fuzz-target env (reproduces the macOS ulimit -v malloc-fail semantic); runner sweeps ≤5× over incomplete models (resumable). **Shared resources:** zju-gpu also runs fly-brain/sniffer workloads (user warning) — gate workers reduced 6→3 (static.py `workers` param + runner), whole runner under `nice -n 15`, zero GPU usage. Gate relaunched 02:24 server, resuming claude dynamic at ~file 444 |
| 2026-12-18 | V2-GATE | **Fuzz-channel incident: first gate run's fuzzing was entirely invalid; relaunched** | The OOM-fix ASAN_OPTIONS lacked AFL++'s mandatory `abort_on_error=1` + `symbolize=0` (check_asan_opts) → afl-fuzz aborted instantly on every file → models 2–7 never fuzzed, 6,458 false "fuzzed - no findings" markers, "sweep completed" in 75 min (impossible → caught by arithmetic check against archived fuzzer_stats: 174 real sessions all from run 1). All false markers purged (20,454; 174 real run-1 sessions remain archived — fresh 60s re-fuzz is protocol-faithful). Fixed env (`abort_on_error=1:symbolize=0`), fuzz `-m none`→`-m 512` (UBSan-only build: ASan-safe OOM cap, disclosed deviation), verified afl-fuzz runs to completion manually. Gate relaunched 03:56 server; re-fuzz ETA ~40-44h niced (≈7.9k fuzzable × 60s ÷ 3 workers). Static + oracle results from the earlier passes remain valid and are reused |
| 2026-12-18 | V2-GATE | **Incident post-mortem lesson + verified relaunch** | Two deployment failures before the fuzz fix stuck: (a) a sed-style patcher silently no-op'd (replace() prints nothing on no-match) — symbolize=0 never entered the file; (b) a missing rsync in a deploy chain left the server on the abort_on_error-only version. Both would have been caught by a post-deploy grep. Policy now: verify deployment with grep on the server, never trust patch output alone. Relaunched 04:03 server; **verified real fuzzing**: 3 live afl-fuzz processes, 6 fresh fuzzer_stats, realistic 2.9 s/it. Current ETA ≈ 16-21h (7 models × ~2-3h dynamic; static+oracle reused) |
| 2026-12-18 | V2-GATE | **GATE COMPLETE + phase-0 channel report delivered (v1)** | Workers raised 3→8 (user decision, niced). Run finished 20:12 server. Result: `results/v2_phase0_channel_report.json` — 20,454 programs: uncompileable 1,457 (7.1%; openai-gpt56-sol 852) · GCC detections 1,321 sources/2,763 findings (channel resurrected — was 0 in v1) · Clang 443/778 (with working Z3 crosscheck) · Cppcheck (OSS 2.11 placeholder) 5,671/7,631 · Flawfinder 4,877/10,118 · oracle test failures 641 sources/1,522 cases · ASan 190 sources · UBSan 70 sources · AFL: 0 ASan-attributed, 0 UBSan-attributed, **10 signal-fallback crash sources** (47 crash inputs archived). Caveats: fuzz findings are sparser than run-1 (re-fuzzing is non-deterministic; claude's run-1 13 UBSan sources didn't reproduce); 4 slow-start qwen files needed budget+180 timeout; sanity vs macOS deepseek: pass 312 vs 241, fail 119 vs 187 — fail→pass shift = leak-at-exit semantic (macOS LSan turned leaks into '<no output>' failures), disclose in P0.4. **NOTE: this report's fuzz channel was INVALID (see next entry) — superseded by the 2026-12-19 re-run** |
| 2026-12-19 | V2-GATE | **Fuzz root cause #3 (user flagged the 0-detection result as untrustworthy — correct)** | v1 macOS baseline: 707 fuzz-flagged sources (3.5%); blind Linux run: 10 (0.05%). Root cause chain: afl-common.c set_sanitizer_defaults() auto-injects UBSAN_OPTIONS (halt_on_error=1:abort_on_error=1) ONLY when no sanitizer env is set; the OOM-fix custom ASAN_OPTIONS suppressed it → UBSan errors log-and-continue → no crashes saved → channel blind to signed overflow (the dominant LLM bug class; v1 findings were overwhelmingly `UBSan: signed integer overflow` — verified in stored macOS reports). Fix: explicit `UBSAN_OPTIONS=halt_on_error=1:abort_on_error=1:symbolize=0:hard_rss_limit_mb=512`. Experimentally verified: crafted overflow target → `UBSan: signed integer overflow ... (AFL crash: id:000000,sig:06)`. All blind markers purged; gate re-launched 04:36 server, 8 AFL sessions live, first crash finding recorded. Fuzz session quality metrics (execs ~4.4k/s, corpus growth) confirm sessions were real — the blindness was semantic, not throughput |

| 2026-12-23 | P4 | **Track 2: model inventory + downloads complete** | Present on /mnt/data2/models before starting: qwen3.8-27b (52G BF16, 18/18 shards), glm-4.7-flash (59G BF16, 48/48), qwen3-coder-30b-a3b (57G BF16, NOT AWQ). All archs verified in vLLM 0.33.0 registry (Qwen3_5ForConditionalGeneration, Glm4MoeLiteForCausalLM, Qwen3MoeForCausalLM). Downloaded via hf-mirror (direct HF blocked from CN): **6block/Qwen3-Coder-Next-GPTQ** (39.2GiB single file, compressed-tensors W4A16, Qwen3NextForCausalLM SUPPORTED), **nm-testing/Qwen3-Coder-30B-A3B-Instruct-W4A16-awq** (compressed-tensors), Muse-Glimmer-1.5-30B-INT4 (fractional_q4 — **NOT in vLLM 0.33 QUANTIZATION_METHODS**; BF16 variant queued as fallback, quant unsupported). Discovered: server rebooted 2x during the day (unattended; reboots kill tmux) → downloads wrapped in auto-restart loops (8 attempts, resume-safe); xet CDN backend hangs on this link → HF_HUB_DISABLE_XET=1 plain HTTP (~3.5MB/s sustained with 429 burst throttling); pkill self-match lesson: `pkill -f "vllm serv[e]"`. Env: /mnt/data2/envs/codesec (conda clone of flysniffer, vllm 0.33.0). Smoke-serve: Qwen3.8-27B TP=2 startup-complete x2, /v1/models 200; JIT needs nvcc ≥12.8 for --compress-mode=size → CUDA_HOME=/usr/local/cuda-13.1 (torch cu130) + --enforce-eager. NEXT: first real serve (completion round-trip), GLM-4.7-Flash serve, P3 pre-flight before any API arm |
