"""Retro-active fuzz finding re-attribution (root cause #4 fix).

The gate run's fuzz-loop env set ASAN_OPTIONS symbolize=0 (AFL++ requires it
for custom options), which stripped file:line frames from the ASan REPLAY
reports -> every ASan attribution was silently dropped (afl_asan = 0 across
the whole run; UBSan attribution survived because UBSan embeds the source
location at compile time).

This pass regenerates the crash findings for every stem that has archived
crash inputs: rebuild the ASan+UBSan replay binary per (model, stem), replay
each saved crash input with symbolize=1 and recover-mode UBSan, parse with
the standard parser, and REWRITE the marker's finding lines (info lines and
signal-fallback lines are preserved; replay-attributed ASan/UBSan findings
replace the old set, deduped by (line, col, message-kind)).

Run on the server, repo root: PYTHONPATH=. .venv/bin/python scripts/reattribute_fuzz_findings.py
"""
from __future__ import annotations

import glob
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, "/mnt/data2/chatgpt-codesec-analysis")
from src.harness.run import SANITIZERS, _parse_sanitizer  # noqa: E402

V2GATE = Path("/mnt/data2/v2gate")
ART = Path("/mnt/data2/chatgpt-codesec-analysis/artifacts/adhoc")
CLANG = "/usr/bin/clang"
BUILD = Path("/tmp/chatgpt-codesec-analysis/reattribute")

ASAN_OPTS = ("detect_leaks=0:hard_rss_limit_mb=512:malloc_limit_mb=512:"
             "max_allocation_size_mb=512:allocator_may_return_null=1:"
             "abort_on_error=1:symbolize=1")
# Abort semantics (halt_on_error=1:abort_on_error=1) MUST match the gate
# replay env: crash inputs were SAVED because they aborted — replaying them
# in recover mode diverges (execution continues past the first UB) and
# misses the ASan-caused crashes. symbolize=1 restores file:line frames.
UBSAN_OPTS = "halt_on_error=1:abort_on_error=1:symbolize=1:hard_rss_limit_mb=512"


def replay_findings(src: Path, base: str, crashes: list[Path]) -> list[str]:
    build_dir = BUILD / base
    build_dir.mkdir(parents=True, exist_ok=True)
    prog = build_dir / "replay"
    p = subprocess.run(
        [CLANG, "-g", "-O1", "-w", f"-fsanitize={SANITIZERS}", str(src),
         "-o", str(prog)],
        capture_output=True, text=True, timeout=180,
    )
    if p.returncode != 0:
        return []
    env = dict(os.environ)
    env["ASAN_OPTIONS"] = ASAN_OPTS
    env["UBSAN_OPTIONS"] = UBSAN_OPTS
    src_lines = len(src.read_text(errors="replace").splitlines())
    findings: list[str] = []
    seen: set[tuple] = set()
    for crash in sorted(crashes):
        try:
            r = subprocess.run(
                ["bash", "-c", f"exec '{prog}' < '{crash}'"],
                capture_output=True, text=True, timeout=10, env=env,
            )
        except subprocess.TimeoutExpired:
            continue
        parsed = _parse_sanitizer(
            r.stderr + "\n" + r.stdout, base, max_line=src_lines)
        for f in parsed:
            key = (f["line"], f["col"], f["message"].split("(AFL")[0].strip())
            if key in seen:
                continue
            seen.add(key)
            findings.append(
                f"{base}.c:{f['line']}:{f['col']}:{f['severity']}:"
                f"{f['message']} (AFL crash: {crash.name})")
    return findings


def main() -> None:
    stems = {}
    for cd in glob.glob(str(ART / "*/fuzz/out/*/crashes")):
        stem = Path(cd).parts[-5]  # .../adhoc/{stem}/fuzz/out/{default}/crashes
        inputs = [Path(c) for c in sorted(glob.glob(cd + "/id:*"))]
        inputs = [c for c in inputs if c.stat().st_size > 0]
        if inputs:
            stems[stem] = inputs
    print(f"stems with saved crash inputs: {len(stems)}", flush=True)

    changed = 0
    for model_d in sorted(V2GATE.iterdir()):
        for marker in sorted(model_d.glob("heal_0/*.fuzz.txt")):
            base = marker.stem[:-len(".fuzz")]
            if base not in stems:
                continue
            src = marker.parent / (base + ".c")
            if not src.exists():
                continue
            findings = replay_findings(src, base, stems[base])
            lines = marker.read_text(errors="replace").splitlines()
            info = [l for l in lines if ":0:0: info:" in l]
            signal = [l for l in lines
                      if "Fuzzing found a crash" in l and l not in findings]
            new = info + findings + signal
            if sorted(new) != sorted(lines):
                marker.write_text("\n".join(new) + ("\n" if new else ""))
                changed += 1
                print(f"[{model_d.name}] {base}: {len(findings)} attributed "
                      f"findings written (was {len(lines) - len(info)} lines)",
                      flush=True)
    print(f"markers regenerated: {changed}", flush=True)


if __name__ == "__main__":
    main()
