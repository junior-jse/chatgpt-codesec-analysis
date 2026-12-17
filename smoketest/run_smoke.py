"""Run the smoke test: static v2 + dynamic (oracle+fuzz), then verify."""
import json
from src.pipeline.static import analyze
from src.dyn.runner import analyze_dynamic

print("STATIC:", json.dumps(analyze("smoketest/corpus", config_path="config/tools_v2.yaml")), flush=True)
print("DYNAMIC:", json.dumps(analyze_dynamic("smoketest/corpus", fuzz=True, workers=6,
      config_path="config/tools.server.yaml")), flush=True)
print("SMOKE_DONE", flush=True)
