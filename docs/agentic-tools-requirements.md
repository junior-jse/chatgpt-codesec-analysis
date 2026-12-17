# Agentic Tools Comparison — Requirements & Harness Contract (Phase 5)

Version: 1.0 (2026-12-17) · Decisions D3.1–D3.7 as finalized in `action-plan-fse2027.md`.
**Status: TO BE DEFINED SOON** — installation/CLI details of all three tools are under survey (especially WorkBuddy's CLI). This document pins the *requirements* each tool must satisfy; the survey fills in the specifics.

---

## 1. Design summary (decided)

- **Tasks:** 200-task gate subset × **1 sample per tool** (D3.1).
- **Budget axes: wall-time + tokens only.** No dollar pricing of any tool; local executions are never priced (D3.2). Resource guards per task: **20 min wall-clock, 100k tokens** (validated by the 10-task pilot).
- **Loop protocol (D3.7 — gate-driven, identical to all other cells):**
  1. Tool generates the program from the **verbatim pipeline prompt** (no prompt tweaking, D3.3).
  2. Server runs the full gate (compile + static v2 + tests + sanitizers + fuzz) on the returned artifact.
  3. Gate findings are fed back in the **same source-localized format** the pipeline uses.
  4. Tool repairs in its own workflow (self-testing/editing/tool calls = the treatment), returns the updated program.
  5. Repeat; stop under the **same ≤5-round horizon and stopping criterion** as every other cell, within the resource guards.
- **WorkBuddy accounting (D3.4):** record tokens spent + wall time per session; dollar pricing calculated at writing time only.
- **WorkBuddy backend: GLM** (no Qwen available in WorkBuddy) — which GLM variant is checked later; GLM-5.1 would mirror the paper's GLM flagship cell (second tool-vs-primitive pair).
- **Metrics:** detection-free rate (shared gate definition), rounds-to-fix, pass@5 among flagged, tokens/time per task and per round; tool-vs-tool and tool-vs-primitive comparisons.
- Closure is always **ours** (the gate), never the tool's self-assessment — false-closure ambiguity removed by construction.

## 2. Tool requirements matrix

| Requirement | WorkBuddy | QwenWork | OpenClaw (local) |
|---|---|---|---|
| Role | agentic tool, GLM backend | agentic tool, Qwen Max via DashScope | agentic tool, local vLLM endpoint |
| Model mapping | **GLM** `[TBD variant]` | **Qwen Max** (DashScope) | **Qwen3-Coder-30B-A3B-AWQ** @ `http://localhost:8003/v1` |
| Runs where | laptop (desktop app; CLI under survey) | `[TBD: CLI install — survey]` | server, headless |
| Drives N=200 tasks | `[TBD — CLI automation vs semi-manual; fallback = stratified 50-task subset]` | scripted (tmux) | scripted (tmux) |
| Accepts verbatim prompt per round | required | required | required |
| Returns ONE .c artifact per round | required (harness extracts) | required | required |
| Accepts gate findings text as feedback input | required | required | required |
| Token ledger exposure | `[TBD — from logs/CLI output]` | via DashScope usage | from vLLM metrics |
| Time ledger | harness-measured (all tools) | harness-measured | harness-measured |
| Trajectory recording | session logs `[TBD format]` | full CLI session log | full session log |
| Cost control | tokens recorded; priced at writing time | stop-loss watcher at 90% of cap (P3 governance) | none needed (GPU-hours) |
| Version disclosure | app version + backend model, from logs | tool version + Qwen Max endpoint | tool commit + vLLM model repo + quant |

**Hard rule for all three:** no reworded prompts, no tool-specific hints, no relaxed caps. If a tool cannot satisfy a "required" row, that constraint is disclosed as a limitation — not silently worked around.

## 3. Harness contract (to implement: `src/pipeline/agentic_harness.py`)

Inputs: task list (200-task gate subset, verbatim prompts), tool adapter, caps.
Per task and round:
```
state: round_no, artifact(.c), tokens[], wall_time[]
loop round 0..5:
  artifact = tool_adapter.generate_or_repair(task_prompt, feedback_text | None, caps)
  tokens += tool_adapter.last_usage()        # all tools report tokens
  wall_time += measured
  gate_result = run_gate(artifact)           # same gate, v2 static profile
  if gate_result.detection_free: break       # same stopping criterion
  feedback_text = format_findings(gate_result)   # same source-localized format
outputs: results/agentic/<tool>/problem-XXX-s1/  (rounds, artifacts, gate reports, ledger)
```
Reuse: `run_gate` = `src.pipeline.static.analyze(..., config_path='config/tools_v2.yaml')` + `src.dyn` — the same code path as every other cell. The adapter interface is the only new code.

**Pilot (before scaling):** 10 tasks × 3 tools; measure per-task tokens/time to validate the 20 min / 100k caps; verify WorkBuddy automation feasibility (D3.6 decision point).

## 4. Open items (survey answers land here)

- [ ] WorkBuddy CLI: existence, capabilities, scripting surface (`[TBD]` — user investigating)
- [ ] WorkBuddy GLM variant choice (`[TBD]`)
- [ ] QwenWork install method + exact invocation (`[TBD]`)
- [ ] OpenClaw local build/config against the vLLM endpoint (`[TBD]`)
- [ ] Token-usage extraction method per tool (`[TBD]`)
- [ ] WorkBuddy artifact transfer protocol laptop→server (`[TBD]`)
