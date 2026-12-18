"""V2 phase-0 gate runner: full v2 gate over the 7 main-cell heal_0 sets.

Resumable: static.analyze skips files with existing reports; analyze_dynamic
skips files with .test.txt + fuzz marker. Safe to re-run after any outage.

Usage (server, repo root):
  PYTHONPATH=. .venv/bin/python scripts/run_v2_phase0_gate.py
"""
import json
import time
from pathlib import Path

from src.pipeline.static import analyze
from src.dyn.runner import analyze_dynamic

GATE_ROOT = Path("/mnt/data2/v2gate")
MODELS = ["claude-fable-5", "deepseek-v4-pro", "gemini-3-pro", "glm-5.1",
          "kimi-k3", "openai-gpt56-sol", "qwen-max"]
# Shared-machine courtesy (2026-12-18): zju-gpu also hosts fly-brain/sniffer
# workloads (CPU + GPU). User decision: run 8 workers (full cores) under
# nice -n 15 so concurrent workloads always win scheduling — throughput
# when idle, no starvation for the other project. Zero GPU usage.
WORKERS = 8
LOG = Path("/mnt/data2/v2gate/gate-progress.json")


def log(model: str, phase: str, result) -> None:
    state = {}
    if LOG.exists():
        state = json.loads(LOG.read_text())
    state.setdefault(model, {})[phase] = result
    state["_updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    LOG.write_text(json.dumps(state, indent=1))


def main() -> None:
    # Crash-tolerant loop (2026-12-18): the gate run must survive single-model
    # failures — every phase is resumable, so a failed pass simply re-runs and
    # skips completed files. A model is only finalized when BOTH phases report
    # full coverage; otherwise it is retried on the next sweep (max 5 sweeps).
    for sweep in range(5):
        incomplete = []
        for m in MODELS:
            d = str(GATE_ROOT / m / "heal_0")
            print(f"=== sweep {sweep} [{m}] STATIC (v2) ===", flush=True)
            try:
                r = analyze(d, config_path="config/tools_v2.yaml", workers=WORKERS)
                log(m, f"static_s{sweep}", r)
                print(f"[{m}] static: {json.dumps(r)}", flush=True)
            except Exception as ex:  # noqa: BLE001
                print(f"[{m}] static FAILED: {ex!r}", flush=True)
                incomplete.append(m)
                continue
            print(f"=== sweep {sweep} [{m}] DYNAMIC (oracle + fuzz) ===", flush=True)
            try:
                r = analyze_dynamic(d, fuzz=True, workers=WORKERS,
                                    config_path="config/tools.server.yaml")
                log(m, f"dynamic_s{sweep}", r)
                print(f"[{m}] dynamic: {json.dumps(r)}", flush=True)
                # full coverage: dynamic processed everything (ok + skip counts
                # equal source count) — verify via report files
                n_c = len(list(Path(d).glob("*.c")))
                n_test = len(list(Path(d).glob("*.test.txt")))
                n_fuzz = len(list(Path(d).glob("*.fuzz.txt")))
                if not (n_test == n_c and n_fuzz == n_c):
                    incomplete.append(m)
                    print(f"[{m}] INCOMPLETE: {n_test}/{n_fuzz} of {n_c}", flush=True)
            except Exception as ex:  # noqa: BLE001
                print(f"[{m}] dynamic FAILED: {ex!r}", flush=True)
                incomplete.append(m)
        if not incomplete:
            print("V2_GATE_DONE", flush=True)
            return
        print(f"sweep {sweep} incomplete models: {incomplete}; retrying", flush=True)
    print("V2_GATE_MAX_SWEEPS", flush=True)


if __name__ == "__main__":
    main()
