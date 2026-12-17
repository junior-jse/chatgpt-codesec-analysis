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
LOG = Path("/mnt/data2/v2gate/gate-progress.json")


def log(model: str, phase: str, result) -> None:
    state = {}
    if LOG.exists():
        state = json.loads(LOG.read_text())
    state.setdefault(model, {})[phase] = result
    state["_updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    LOG.write_text(json.dumps(state, indent=1))


def main() -> None:
    for m in MODELS:
        d = str(GATE_ROOT / m / "heal_0")
        print(f"=== [{m}] STATIC (v2) ===", flush=True)
        r = analyze(d, config_path="config/tools_v2.yaml")
        log(m, "static", r)
        print(f"[{m}] static: {json.dumps(r)}", flush=True)
        print(f"=== [{m}] DYNAMIC (oracle + fuzz) ===", flush=True)
        r = analyze_dynamic(d, fuzz=True, workers=6,
                            config_path="config/tools.server.yaml")
        log(m, "dynamic", r)
        print(f"[{m}] dynamic: {json.dumps(r)}", flush=True)
    print("V2_GATE_DONE", flush=True)


if __name__ == "__main__":
    main()
