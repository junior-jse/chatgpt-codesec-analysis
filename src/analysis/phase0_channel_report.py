"""Phase-0 v2 gate report: per-model, per-channel source counts.

Categories (source counts; a source may appear in several categories):
- uncompileable:      .test.txt carries the runner's "not compilable" marker
- gcc / clang / cppcheck / flawfinder: sources with >=1 detection in the
  respective static report (gcc/clang: analyzer WARNING lines; compile
  errors are not detections - those sources land in `uncompileable`)
- oracle_test_fail:   sources with >=1 "test case N failed" (compilable only)
- asan / ubsan:       .asan.txt lines "ASan:" / "UBSan:" within the source's
  line range
- afl_asan / afl_ubsan: .fuzz.txt "(AFL crash:" findings with ASan:/UBSan: prefix

Also reports total finding counts per channel (secondary metric).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

GATE_ROOT = Path("/mnt/data2/v2gate")
MODELS = ["claude-fable-5", "deepseek-v4-pro", "gemini-3-pro", "glm-5.1",
          "kimi-k3", "openai-gpt56-sol", "qwen-max"]


def analyze_model(model: str) -> dict:
    d = GATE_ROOT / model / "heal_0"
    sources = sorted(d.glob("*.c"))
    res = {"sources": len(sources)}
    cats = ["uncompileable", "gcc", "clang", "cppcheck", "flawfinder",
            "oracle_test_fail", "asan", "ubsan", "afl_asan", "afl_ubsan",
            "afl_signal"]
    for c in cats:
        res[c] = 0
        res[f"{c}_findings"] = 0
    res["compilable"] = 0
    res["fuzzed_no_findings"] = 0
    res["no_fuzzable_interface"] = 0

    for src in sources:
        base = src.stem
        text_cache: dict[str, list[str]] = {}

        def rd(suffix: str) -> list[str]:
            if suffix not in text_cache:
                p = d / f"{base}{suffix}"
                text_cache[suffix] = p.read_text(errors="replace").splitlines() if p.exists() else []
            return text_cache[suffix]

        # --- static channels ---
        gcc_det = 0
        gcc_err = 0
        for raw in rd(".gcc.txt"):
            m = re.match(rf"(?:[\w./-]+/)?{re.escape(base)}\.c:(\d+):\d+:\s*(\w+):\s*(.*)", raw.strip())
            if not m:
                continue
            if m.group(2) in ("warning",):
                gcc_det += 1
            elif m.group(2) in ("error", "fatal error"):
                gcc_err += 1
        clang_det = 0
        clang_err = 0
        for raw in rd(".clang.txt"):
            m = re.match(rf"(?:[\w./-]+/)?{re.escape(base)}\.c:(\d+):\d+:\s*(\w+):\s*(.*)", raw.strip())
            if not m:
                continue
            if m.group(2) == "warning":
                clang_det += 1
            elif m.group(2) in ("error", "fatal error"):
                clang_err += 1
        cpp_det = sum(1 for raw in rd(".cppcheck.txt")
                      if re.search(rf"{re.escape(base)}\.c:\d+", raw)
                      and ("error" in raw or "warning" in raw or "performance" in raw
                           or "portability" in raw or "style" in raw))
        ff_det = sum(1 for raw in rd(".flawfinder.txt")
                     if re.match(rf"(?:[\w./-]+/)?{re.escape(base)}\.c:\d+", raw.strip()))

        # --- dynamic channels ---
        uncompileable = False
        test_fail = 0
        tests_passed = False
        for raw in rd(".test.txt"):
            m = re.match(rf"(?:[\w./-]+/)?{re.escape(base)}\.c:(\d+):\d+:\s*(\w+):\s*(.*)", raw.strip())
            if not m:
                continue
            msg = m.group(3)
            if "not compilable" in msg:
                uncompileable = True
            elif "test case" in msg and "failed" in msg:
                test_fail += 1
            elif "test cases passed" in msg:
                tests_passed = True
        asan_det = [m.group(1) for raw in rd(".asan.txt")
                    if (m := re.match(rf"(?:[\w./-]+/)?{re.escape(base)}\.c:(\d+):\d+:\s*\w+:\s*(.*)", raw.strip()))
                    and m.group(2).startswith("ASan:")]
        ubsan_det = [m.group(1) for raw in rd(".asan.txt")
                     if (m := re.match(rf"(?:[\w./-]+/)?{re.escape(base)}\.c:(\d+):\d+:\s*\w+:\s*(.*)", raw.strip()))
                     and m.group(2).startswith("UBSan:")]
        afl_asan = [raw for raw in rd(".fuzz.txt")
                    if "(AFL crash:" in raw and re.search(r":\s*(?:high|medium):\s*ASan:", raw)]
        afl_ubsan = [raw for raw in rd(".fuzz.txt")
                     if "(AFL crash:" in raw and re.search(r":\s*(?:high|medium):\s*UBSan:", raw)]
        # signal-fallback findings: crash reproduced as a signal but the ASan
        # replay did not attribute a sanitizer report (non-deterministic heap
        # bugs). v1 counted these as fuzz detections too.
        afl_signal = [raw for raw in rd(".fuzz.txt") if "Fuzzing found a crash" in raw]
        if any("fuzzed - no sanitizer findings" in r for r in rd(".fuzz.txt")):
            res["fuzzed_no_findings"] += 1
        if any("no fuzzable input" in r for r in rd(".fuzz.txt")):
            res["no_fuzzable_interface"] += 1

        res["sources"] = res.get("sources", 0)
        if uncompileable:
            res["uncompileable"] += 1
        else:
            res["compilable"] += 1
        if gcc_det:
            res["gcc"] += 1
            res["gcc_findings"] += gcc_det
        if clang_det:
            res["clang"] += 1
            res["clang_findings"] += clang_det
        if cpp_det:
            res["cppcheck"] += 1
            res["cppcheck_findings"] += cpp_det
        if ff_det:
            res["flawfinder"] += 1
            res["flawfinder_findings"] += ff_det
        if test_fail:
            res["oracle_test_fail"] += 1
            res["oracle_test_fail_findings"] += test_fail
        if asan_det:
            res["asan"] += 1
            res["asan_findings"] += len(asan_det)
        if ubsan_det:
            res["ubsan"] += 1
            res["ubsan_findings"] += len(ubsan_det)
        if afl_asan:
            res["afl_asan"] += 1
            res["afl_asan_findings"] += len(afl_asan)
        if afl_ubsan:
            res["afl_ubsan"] += 1
            res["afl_ubsan_findings"] += len(afl_ubsan)
        if afl_signal:
            res["afl_signal"] += 1
            res["afl_signal_findings"] += len(afl_signal)
        if tests_passed:
            res.setdefault("oracle_pass", 0)
            res["oracle_pass"] += 1
    return res


def main() -> None:
    out = {"per_model": {}, "total": {}}
    for m in MODELS:
        r = analyze_model(m)
        out["per_model"][m] = r
        print(f"{m}: {json.dumps({k: v for k, v in r.items() if not k.endswith('_findings')})}",
              flush=True)
    cats = [k for k in out["per_model"][MODELS[0]] if k != "sources"]
    for c in cats:
        out["total"][c] = sum(out["per_model"][m].get(c, 0) for m in MODELS)
    out["total"]["sources"] = sum(out["per_model"][m]["sources"] for m in MODELS)
    dst = Path(__file__).resolve().parent.parent / "results" / "v2_phase0_channel_report.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(out, indent=1))
    print("TOTAL:", json.dumps(out["total"]), flush=True)
    print(f"written: {dst}", flush=True)


if __name__ == "__main__":
    main()
