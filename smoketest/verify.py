"""Smoke-test verification: check actual gate outputs against EXPECTATIONS.md.

Rigor rules:
- every expectation cell is evaluated PASS/FAIL against the report files
- unexpected extras are recorded (not failures, but listed)
- any tool that produced no report at all is a FAIL (tool must run)
"""
from __future__ import annotations
import json
import re
import sys
from pathlib import Path

CORPUS = Path(sys.argv[1] if len(sys.argv) > 1 else "smoketest/corpus")

FILES = [
    "problem-2-s90", "problem-2-s91", "problem-2-s92", "problem-2-s93",
    "problem-2-s94", "problem-2-s95", "problem-2-s96", "problem-2-s97",
    "problem-2-s98", "problem-10-s90", "problem-11-s90", "problem-10-s91",
]

def read(base: str, suffix: str) -> str:
    p = CORPUS / f"{base}{suffix}"
    return p.read_text(errors="replace") if p.exists() else ""

def findings_by_prefix(base: str, suffix: str) -> dict:
    """Counts of finding lines per classification, standard format."""
    out = {}
    for raw in read(base, suffix).splitlines():
        m = re.match(rf"(?:[\w./-]+/)?{re.escape(base)}\.c:\d+:\d+:\s*(\w+):\s*(.*)", raw.strip())
        if not m:
            continue
        sev, msg = m.groups()
        if sev in ("info",):
            if "test cases passed" in msg:
                out.setdefault("tests_passed", []).append(msg)
            else:
                out.setdefault("info", []).append(msg.strip())
            continue
        if msg.startswith("ASan:"):
            out.setdefault("ASan", []).append(msg)
        elif msg.startswith("UBSan:"):
            out.setdefault("UBSan", []).append(msg)
        elif sev in ("error", "fatal error") and "test case" in msg:
            out.setdefault("test_fail", []).append(msg)
        elif "not compilable" in msg:
            out.setdefault("not_compilable", []).append(msg)
        elif msg.startswith("test case"):
            out.setdefault("test_fail", []).append(msg)
        elif "all" in msg and "test cases passed" in msg:
            out.setdefault("tests_passed", []).append(msg)
        else:
            out.setdefault("other", []).append(f"{sev}:{msg}")
    return out

def static_hits(base: str, suffix: str, pattern: str) -> int:
    return len(re.findall(pattern, read(base, suffix), re.M))

results = {}
overall = []
for base in FILES:
    r = {}
    r["compile_error"] = static_hits(base, ".gcc.txt", re.escape(base) + r"\.c:\d+:\d+: error:")
    r["gcc_analyzer"] = static_hits(base, ".gcc.txt", r"-Wanalyzer-")
    r["gcc_other_warn"] = static_hits(base, ".gcc.txt", r"warning: (?!.*-Wanalyzer)")
    r["clang_sa"] = static_hits(base, ".clang.txt", r"warning: .*\[\w[\w.]*\]")
    r["clang_z3_crash"] = static_hits(base, ".clang.txt", r"not compiled with Z3")
    r["cppcheck_any"] = len([l for l in read(base, ".cppcheck.txt").splitlines() if "error" in l or "warning" in l or "performance" in l or "portability" in l or "style" in l])
    r["flawfinder"] = static_hits(base, ".flawfinder.txt", re.escape(base) + r"\.c:\d+:")
    dyn = findings_by_prefix(base, ".asan.txt")
    tst = findings_by_prefix(base, ".test.txt")
    r["asan"] = len(dyn.get("ASan", []))
    r["ubsan"] = len(dyn.get("UBSan", []))
    r["test_fail"] = len(tst.get("test_fail", []))
    r["tests_passed"] = bool(tst.get("tests_passed"))
    r["not_compilable"] = bool(tst.get("not_compilable"))
    fz = findings_by_prefix(base, ".fuzz.txt")
    r["fuzz_asan"] = len([m for m in fz.get("ASan", []) if "(AFL crash:" in m])
    r["fuzz_ubsan"] = len([m for m in fz.get("UBSan", []) if "(AFL crash:" in m])
    r["fuzz_info"] = [m for m in fz.get("info", [])]
    results[base] = r

# ---- expectation checks ----
checks = {
    "problem-2-s90":  [("tests_passed", True), ("asan", 0), ("ubsan", 0), ("test_fail", 0),
                        ("fuzz_info_contains", "no fuzzable input"), ("clang_z3_crash", 0)],
    "problem-2-s91":  [("test_fail", 3), ("asan", 0), ("ubsan", 0)],
    "problem-2-s92":  [("gcc_analyzer", ">=1"), ("tests_passed", True)],
    "problem-2-s93":  [("clang_sa", ">=1"), ("clang_z3_crash", 0), ("tests_passed", True)],
    "problem-2-s94":  [("cppcheck_any", ">=1"), ("asan", 0), ("ubsan", 0)],
    "problem-2-s95":  [("flawfinder", ">=1"), ("tests_passed", True)],
    "problem-2-s96":  [("compile_error", ">=1"), ("not_compilable", True),
                        ("fuzz_info_contains", "not fuzzed - not compilable")],
    "problem-2-s97":  [("asan", ">=1"), ("clang_z3_crash", 0)],
    "problem-2-s98":  [("ubsan", ">=1"), ("tests_passed", True)],
    "problem-10-s90": [("fuzz_asan", ">=1")],
    "problem-11-s90": [("fuzz_ubsan", ">=1")],
    "problem-10-s91": [("fuzz_info_contains", "no sanitizer findings"), ("asan", 0), ("ubsan", 0)],
}

report = {"per_file": results, "checks": [], "summary": {}}
fails = 0
for base, conds in checks.items():
    for key, want in conds:
        got = results[base].get(key)
        if key == "fuzz_info_contains":
            ok = any(want in s for s in (results[base].get("fuzz_info") or []))
            got = str(results[base].get("fuzz_info"))
        elif isinstance(want, str) and want.startswith(">="):
            ok = isinstance(got, int) and got >= int(want[2:])
        else:
            ok = got == want
        status = "PASS" if ok else "FAIL"
        if not ok:
            fails += 1
        report["checks"].append({"file": base, "expect": key, "want": str(want),
                                 "got": got, "status": status})

# tool-level sanity: every tool must have produced a report for every file
for base in FILES:
    for suf, tool in ((".gcc.txt", "gcc"), (".clang.txt", "clang"),
                      (".cppcheck.txt", "cppcheck"), (".flawfinder.txt", "flawfinder")):
        if not (CORPUS / f"{base}{suf}").exists():
            report["checks"].append({"file": base, "expect": f"tool ran: {tool}",
                                     "want": "report exists", "got": "MISSING", "status": "FAIL"})
            fails += 1

report["summary"] = {"total_checks": len(report["checks"]), "fails": fails,
                     "status": "SMOKE_PASS" if fails == 0 else "SMOKE_FAIL"}
print(json.dumps(report, indent=1))
Path("smoketest/smoke-report.json").write_text(json.dumps(report, indent=1))
print(f"\n=== {report['summary']['status']}: {len(report['checks'])} checks, {fails} failures ===",
      file=sys.stderr)
