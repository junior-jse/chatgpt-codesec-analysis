#!/usr/bin/env python3
"""V1 (macOS stored) vs V2 (Linux gate) sensitivity analysis for phase-0.

Internal working document feed — NOT a paper contribution (user decision
2026-12-21). Quantifies, per model and per channel:
  - flagged-source agreement (both / v1-only / v2-only / neither) + Jaccard
  - per-model flagged-rate deltas
  - true-positive corroboration: for programs flagged by the RESURRECTED
    channels (gcc -fanalyzer, clang/Z3) that v1 never flagged, how often do
    oracle runtime defects (ASan/UBSan finding or test failure) co-occur,
    vs the same rate for unflagged programs (lift).
Cppcheck is excluded from agreement claims (premium vs OSS placeholder).
Fuzz is reported but marked non-comparable (channel strengthened: ASan in loop).

Run on zju-gpu:  PYTHONPATH=. .venv/bin/python scripts/v1_v2_sensitivity.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path

V1_ROOT = Path("/mnt/data2/chatgpt-codesec-analysis/data/collected_code_6")
CELL = "feedback-static+dynamic-r0-t1.0-p1.0/heal_0"
V2_ROOT = Path("/mnt/data2/v2gate")
MODELS = ["claude-fable-5", "deepseek-v4-pro", "gemini-3-pro", "glm-5.1",
          "kimi-k3", "openai-gpt56-sol", "qwen-max"]

# diagnostic line referencing the program's own source file
_STD = re.compile(r"[\w./-]*?([\w-]+(?:-s\d+)?)\.c:(\d+):\d+:\s*(\w+):")
_WARN = re.compile(r"warning:")
_GCC_ANALYZER = re.compile(r"\[-Wanalyzer|\[CWE-")
# clang SA checker ids: [deadcode.DeadStores], [unix.Malloc], [core.*] ...
# (NOT compiler warnings like [-Wimplicit-function-declaration])
_CHECKER = re.compile(r"\[[a-z]+\.[A-Za-z0-9_.]+\]")


def _read(p: Path) -> str:
    return p.read_text(errors="replace") if p.exists() else ""


def static_flagged(report: str, stem: str, tool: str) -> bool:
    """True if the report contains an analyzer WARNING (not just compile
    errors) referencing the source. gcc: -Wanalyzer/CWE; clang: checker ids."""
    for raw in report.splitlines():
        m = _STD.match(raw.strip())
        if not m or m.group(1) != stem:
            continue
        if tool == "gcc":
            if _GCC_ANALYZER.search(raw) and _WARN.search(raw):
                return True
        elif tool == "clang":
            if _WARN.search(raw) and _CHECKER.search(raw):
                return True
        elif tool == "flawfinder":
            if m.group(3) in ("warning", "note", "risk", "info"):
                return True
    return False


def test_outcome(report: str) -> str:
    if "all" in report and "test cases passed" in report:
        return "pass"
    if "failed" in report:
        return "fail"
    if "CLI mode" in report or "cli" in report.lower():
        return "cli"
    if "no testable interface" in report or "no harness spec" in report:
        return "nointerface"
    if "not compilable" in report or "compilation failed" in report:
        return "notcomp"
    return "other"


def dyn_findings(report: str, prefix: str) -> bool:
    return f"{prefix}:" in report


def fuzz_flagged(report: str) -> str | None:
    if "Fuzzing found" in report or "AFL crash" in report:
        if "UBSan:" in report:
            return "ubsan"
        if "ASan:" in report:
            return "asan"
        return "signal"
    return None


def channel_sets(d: Path, stems: list[str]) -> dict[str, set[str]]:
    """Per-channel flagged sets from a report directory."""
    out: dict[str, set[str]] = {
        "gcc": set(), "gcc_allwarn": set(), "clang": set(), "flawfinder": set(),
        "cppcheck": set(), "asan": set(), "ubsan": set(),
        "fuzz_ubsan": set(), "fuzz_asan": set(), "fuzz_signal": set(),
    }
    fail_set, pass_set = set(), set()
    for stem in stems:
        # strict channel criteria (same as static_flagged): gcc = analyzer
        # warnings only (-Wanalyzer/CWE); clang = SA checker ids only.
        if static_flagged(_read(d / f"{stem}.gcc.txt"), stem, "gcc"):
            out["gcc"].add(stem)
        clang = _read(d / f"{stem}.clang.txt")
        if static_flagged(clang, stem, "clang"):
            out["clang"].add(stem)
        # loose gcc variant (any compiler warning incl. -Wbuiltin-*) for
        # reconciliation with the phase0 channel report (1,321 sources)
        gcc_txt = _read(d / f"{stem}.gcc.txt")
        for raw in gcc_txt.splitlines():
            m = _STD.match(raw.strip())
            if m and m.group(1) == stem and _WARN.search(raw):
                out["gcc_allwarn"].add(stem)
                break
        ff = _read(d / f"{stem}.flawfinder.txt")
        if re.search(rf"{re.escape(stem)}\.c:\d+:", ff):
            out["flawfinder"].add(stem)
        cp = _read(d / f"{stem}.cppcheck.txt")
        if re.search(rf"{re.escape(stem)}\.c:\d+:", cp):
            out["cppcheck"].add(stem)
        # BOTH oracle sanitizer prefixes live in .asan.txt (single
        # ASan+UBSan build); .ubsan.txt does not exist on either platform.
        dyn = _read(d / f"{stem}.asan.txt") + _read(d / f"{stem}.ubsan.txt")
        if dyn_findings(dyn, "ASan"):
            out["asan"].add(stem)
        if dyn_findings(dyn, "UBSan"):
            out["ubsan"].add(stem)
        fz = fuzz_flagged(_read(d / f"{stem}.fuzz.txt"))
        if fz:
            out[f"fuzz_{fz}"].add(stem)
        oc = test_outcome(_read(d / f"{stem}.test.txt"))
        if oc == "fail":
            fail_set.add(stem)
        elif oc == "pass":
            pass_set.add(stem)
    out["oracle_fail"] = fail_set
    out["oracle_pass"] = pass_set
    return out


def _first_diag(report: str) -> str:
    for raw in report.splitlines():
        if ": error:" in raw or ": warning:" in raw:
            return raw
    return ""


def agreement(a: set, b: set) -> dict:
    both = len(a & b)
    jac = both / len(a | b) if (a | b) else 1.0
    return {"v1": len(a), "v2": len(b), "both": both,
            "v1_only": len(a - b), "v2_only": len(b - a), "jaccard": round(jac, 3)}


def lift_for(channels_v2: dict, flagged: set, oracle_defect: set, stems: list[str]) -> dict:
    """P(oracle defect | channel-flagged) vs P(oracle defect | not flagged)."""
    n_all = len(stems)
    fl = flagged & set(stems)
    n_fl = len(fl)
    d_fl = len(fl & oracle_defect)
    n_un = n_all - n_fl
    d_un = len(oracle_defect) - d_fl
    p_fl = d_fl / n_fl if n_fl else 0.0
    p_un = d_un / n_un if n_un else 0.0
    return {"flagged": n_fl, "defect_rate_flagged": round(p_fl, 3),
            "defect_rate_unflagged": round(p_un, 3),
            "lift": round(p_fl / p_un, 2) if p_un else None}


def main() -> None:
    result: dict = {"per_model": {}}
    for m in MODELS:
        v1d = V1_ROOT / m / CELL
        v2d = V2_ROOT / m / "heal_0"
        stems = sorted(p.name[:-2] for p in v2d.glob("*.c"))
        v1 = channel_sets(v1d, stems)
        v2 = channel_sets(v2d, stems)
        res: dict = {"sources": len(stems)}
        # agreement for comparable channels (cppcheck excluded: premium vs OSS)
        for ch in ("gcc", "gcc_allwarn", "clang", "flawfinder", "asan", "ubsan",
                   "fuzz_ubsan", "fuzz_asan", "fuzz_signal"):
            res[ch] = agreement(v1.get(ch, set()), v2.get(ch, set()))
        # oracle outcome shift
        res["oracle_fail"] = agreement(v1["oracle_fail"], v2["oracle_fail"])
        res["oracle_pass"] = agreement(v1["oracle_pass"], v2["oracle_pass"])
        # true-positive corroboration for resurrected channels (v2-only flags)
        oracle_defect = v2["asan"] | v2["ubsan"] | v2["oracle_fail"]
        for ch in ("gcc", "clang"):
            v2_only = (v2[ch] - v1[ch]) & set(stems)
            clean = set(stems) - v2[ch]
            res[f"{ch}_v2only_tp"] = lift_for(v2, v2_only, oracle_defect, stems)
            res[f"{ch}_clean_tp"] = lift_for(v2, clean, oracle_defect, stems)
        result["per_model"][m] = res

    # totals
    tot: dict = {}
    ch_keys = ["gcc", "gcc_allwarn", "clang", "flawfinder", "asan", "ubsan",
               "fuzz_ubsan", "fuzz_asan", "fuzz_signal", "oracle_fail", "oracle_pass"]
    for ch in ch_keys:
        t = {"v1": 0, "v2": 0, "both": 0, "v1_only": 0, "v2_only": 0}
        for m in MODELS:
            r = result["per_model"][m][ch]
            for k in t:
                t[k] += r[k]
        union = t["v1"] + t["v2"] - t["both"]
        t["jaccard"] = round(t["both"] / union, 3) if union else 1.0
        tot[ch] = t
    result["total_agreement"] = tot
    result["note_cppcheck"] = "excluded from agreement: v1=Premium 23.6.0, v2=OSS 2.11 placeholder"
    result["note_fuzz"] = "non-comparable: v2 channel strengthened (ASan in loop)"
    result["note_flawfinder"] = "pure-python, version-matched: strongest platform-equivalence signal"

    dst = Path("results/v1_v2_sensitivity.json")
    dst.write_text(json.dumps(result, indent=1))
    print(f"written {dst}")

    # console summary
    print("\n=== TOTAL agreement (sources, over 20,454) ===")
    for ch, t in tot.items():
        print(f"{ch:12s} v1={t['v1']:5d} v2={t['v2']:5d} both={t['both']:5d} "
              f"v1_only={t['v1_only']:5d} v2_only={t['v2_only']:5d} jaccard={t['jaccard']}")
    print("\n=== Resurrected-channel true-positive corroboration (total) ===")
    for ch in ("gcc", "clang"):
        tp = {}
        for m in MODELS:
            r = result["per_model"][m][f"{ch}_v2only_tp"]
            for k in ("flagged", "defect_rate_flagged", "defect_rate_unflagged", "lift"):
                tp.setdefault(k, []).append(r[k])
        print(f"{ch}: v2-only flagged={sum(tp['flagged'])} "
              f"mean defect-rate flagged={sum(tp['defect_rate_flagged'])/7:.2f} "
              f"unflagged={sum(tp['defect_rate_unflagged'])/7:.2f} "
              f"mean lift={sum(x for x in tp['lift'] if x)/7:.1f}")


if __name__ == "__main__":
    main()
