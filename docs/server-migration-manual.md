# zju-gpu Server Migration Manual (Phase 0)

Version: 1.0 (2026-12-17) · Companion to `action-plan-fse2027.md` and `command-ledger.md`
Scope: migrating ALL experiment infrastructure from the macOS laptop to zju-gpu (Phase 0 of the plan). No new experiments run on the laptop after this migration.

---

## 1. Server facts (verified; re-verify at first login)

| Item | Value |
|---|---|
| SSH alias | `zju-gpu` (see `~/.ssh/config` on the laptop) |
| Host:Port | `10.22.81.179:64005` |
| User | `clodoaldo` (key `~/.ssh/id_ed25519`) |
| GPUs | 2× NVIDIA RTX A6000, 49140 MiB each |
| Driver | **595.99.02** (NVIDIA-SMI 595.99.02) — compute capability 8.6 (Ampere) |
| OS | Ubuntu (VM) |
| Python | Conda 26.3.2, base Python 3.13; project envs live on `/mnt/data2` |
| vLLM | 0.33.0 present in an existing env (re-verify which) |
| Boot | Machine last booted 2026-12-03; GPUs were idle at last check (no processes on `/dev/nvidia*`) |

**Hard warnings:**
- **Do NOT chase driver upgrades.** An upgrade to 595.112.07 was attempted and *rejected by the kernel module* (dmesg: API mismatch). The working driver is 595.99.02.
- **Ampere (SM86) has no fast FP8/FP8-kernel path.** Use BF16, GPTQ/AWQ W4A16, or GGUF quants. NVFP4/MXFP4 checkpoints (Blackwell-era) are unusable here.
- PCIe 3.0 x4 link (~22 Gbps usable): model downloads/loads are slower than desktop expectations; plan batch downloads with `huggingface-cli` resume.
- Gate runs are CPU-bound, vLLM is GPU-bound — they must coexist on this VM. Survey `nproc`/RAM before sizing vLLM `--max-num-seqs`.

## 2. What migrates, what stays

| Component | Goes to zju-gpu | Why |
|---|---|---|
| Experiment repo `~/zju-workspace/chatgpt-codesec-analysis` | ✅ clone | all arms |
| Gate toolchain (clang-21, gcc-15, Cppcheck Premium 23.6.0, Flawfinder 2.0.19, AFL++ 5.02c) | ✅ | version-pinned per P0.2 |
| Stored results (macOS reports) | ✅ copy (read-only) | P0.4 equivalence + P1.3 re-analysis |
| vLLM + local models (Phase 4) | ✅ | Qwen3.8-27B, Qwen3-Coder-Next GPTQ, GLM-4.7-Flash, Muse Glimmer 30B (stretch), Coder-30B-AWQ (Phase 5 backend) |
| Paper repo + Overleaf | ❌ stays on laptop | writing only |
| WorkBuddy desktop app | ❌ stays on laptop | Phase 5 client; its artifacts are scored by the server gate |

## 3. P0.1 — Provisioning (acceptance criteria)

1. Survey: `nproc`, free RAM, free disk on `/` and `/mnt/data2`, CUDA toolkit version, `nvidia-smi` clean state. Record everything in `docs/server-survey.md` (create it).
2. Clone the experiment repo into a dedicated workspace dir (e.g. `/mnt/data2/chatgpt-codesec-analysis`).
3. Rebuild the Python env (`requirements.txt`) in a fresh conda env — **do not reuse unrelated envs**; note the env name in the survey doc.
4. API keys (DASHSCOPE/Moonshot) go into the env via a `chmod 600` file sourced by tmux launchers — **never committed**.
5. tmux sessions + a supervisor script replace the laptop's launchd/caffeinate machinery.

## 4. P0.2 — Version-pinned Linux toolchain

Pin exactly (see command-ledger for the commands):
- **clang-21** from apt.llvm.org — then VERIFY Z3 support: `clang-21 --analyze -Xclang -analyzer-config -Xclang crosscheck-with-z3=true` on a test file. If it prints `LLVM was not compiled with Z3 support`, run the v2 profile in plain `--analyze` mode (default in `config/tools_v2.yaml`) and record the result — do NOT silently keep the flag.
- **gcc-15** (distro or built) — `gcc-15 --version` recorded.
- **Cppcheck Premium 23.6.0** — built from source into the repo (`cppcheckpremium/`), same as macOS.
- **Flawfinder 2.0.19** — pip, version recorded.
- **AFL++ 5.02c** — built from source (`afl-clang-fast`, `AFL_USE_UBSAN=1`), two-binary fuzz/replay design preserved exactly. Linux needs no macOS shims (SysV shm works natively; ASan works — the macOS SIGILL/Homebrew problem disappears).

## 5. P0.3 — Pipeline Linux compatibility (before any run)

- **Sanitizer-report parser**: the macOS ASan frame format quirks (no columns, `Path stem == basename`) were load-bearing for stored reports. Add a Linux mode; **the parser must still parse every stored macOS report byte-identically** (test: re-parse stored reports, diff findings sets). This protects all published numbers.
- Verify AFL++ shm/affinity env handling on Linux; re-verify `config/tools.yaml` + `config/tools_v2.yaml` paths.

## 6. P0.4 — Platform-equivalence check (thresholds DECIDED 2026-12-17, Option A)

Run the full gate on ~200 stored programs (stratified by model/round/channel; **oversample programs with findings**) and diff against stored macOS reports, **twice, once per profile**:

| Profile | What it measures | Thresholds |
|---|---|---|
| `config/tools.yaml` (legacy) | **Platform** equivalence (Linux vs macOS, same config) | compile 100% · static ≥95% · dynamic ≥95% · fuzz rate within ±1pp |
| `config/tools_v2.yaml` (v2) | **Config-delta** (fixed static flags vs legacy, same platform) | no threshold — this IS the disclosed sensitivity analysis (P1.3 evidence) |

Rationale on fuzz: a fixed AFL++ seed does NOT make runs deterministic (60 s time budget → different exec counts per machine; feedback loop diverges on timing). Compare finding *rates* within the re-fuzzing noise bound (~0.7 pp); use the same fixed seed as stored runs; never change the 60 s protocol.

**Escalation ladder on any legacy-profile miss:** (1) one tool discrepant → pin closer version, re-check; (2) one channel → document delta, scope claims; (3) widespread → escalate to user (re-run key stored cells on Linux, or present macOS/Linux as separated platforms).

**Deliverables:** `docs/p04-equivalence-report.md` (internal) + a channel × agreement % table for the paper.

## 7. Evidence appendix — why the static profile had to be fixed (verified 2026-12-17)

- Stored `.gcc.txt`: 152/4200 non-empty, **all compile errors, zero analyzer findings** — legacy `-w` suppressed `-fanalyzer` entirely.
- Stored `.clang.txt`: 157/4200 contain `fatal error: error in backend: LLVM was not compiled with Z3 support`; 0 contain analyzer warnings. Apple clang has no Z3 (`clang --analyze -Xclang -analyzer-config -Xclang crosscheck-with-z3=true` → backend fatal error, reproduced 2026-12-17).
- The static channel was therefore Cppcheck Premium + Flawfinder only — this is the reviewers' "GCC -w / Z3 weakness" point, now evidenced.
- Fix: `config/tools_v2.yaml` (gcc: `-w` removed from analyzer flags — **proven**: `-w` suppresses `-fanalyzer` warnings on gcc-15; clang: `crosscheck-with-z3` removed and `plist_output: false` added — **proven**: `-w` does *not* suppress clang SA warnings, but the Z3 crash killed the analyzer before diagnostics and `-o plist` redirected any survivors into plists nothing ever read; clang plain `--analyze` until Z3 verified on clang-21). Verified end-to-end on a defective test program: legacy flags → GCC 0 warnings + clang Z3-crash text reproduced byte-identically; v2 → GCC `[CWE-457] [-Wanalyzer-use-of-uninitialized-value]` + `[-Wanalyzer-possible-null-dereference]`, Clang `[core.uninitialized.Assign]` in `.clang.txt`. The finding parser (`src/pipeline/finding_track.py`) already extracts these formats — no parser change needed for warnings.

## 8. Reproducibility rules (non-negotiable)

1. `config/tools.yaml` is the published profile — **never edit**. All stored-data re-runs use it.
2. Every command that produced or will produce results goes into `command-ledger.md` with date + output fingerprint.
3. Tool versions are pinned and recorded in the survey doc; the ledger lists install commands.
4. Config deltas (legacy→v2, macOS→Linux) are disclosed separately in the paper — never mixed.
5. Results sync back to the laptop (`git push` + `rsync`) after each arm; ledgers are append-only.
