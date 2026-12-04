---
title: "spacedock_solver as a Harbor agent type (parameterizable, manages Spacedock assets)"
status: backlog
source: "CL 2026-12-04 (chat with RK FO): turn the solver into a Harbor agent type supplied by a local package via Harbor's custom-agent import path"
id: zdt2nt6c5fejgpf1cw1jgk1x
---

# spacedock_solver as a Harbor agent type

## Problem
`spacedock_solver` lives inside rk as a custom agent and is exercised only by DAB and ADE. Harbor 0.27.0@fc5ab8e already accepts a custom agent from an import path (`--agent module.path:ClassName`; `agents/factory.py:250–273`, `cli/jobs.py:610–616`), so the workflow-driven solver can become a standalone, parameterizable agent type that any Harbor job can select, while rk keeps freeze, comparison, admission, scoring and audit. Today the workflow arm of a study cannot be expressed without rk's own agent code.

## Proposed approach
One small package (`razorback-agents`, or a section of the existing package) exporting `SpacedockSolver(BaseAgent)` with an `Options` model: `runtime` (claude|codex|pi), `model`, `sampling`, `solver_workflow` path + `solver_workflow_content_hash`, `sealed_hash`, `spacedock_skill_version`, `max_turns`, `max_budget_usd`, `tools_allowed`/`tools_denied`, `reasoning_effort`, `prompt_content_hashes`. `setup()` installs the pinned Spacedock skill set into the trial container, places the workflow README and its mods/skills, verifies their hashes against the frozen values and refuses the trial on mismatch; `run()` drives the workflow through the chosen runtime with halt/resume across stage boundaries; the trajectory records workflow hash, skill versions and stage evidence. rk's spec `agent.kind: spacedock_solver` translates to the import path in the JobConfig. Simplest alternative rejected: keep it as rk-internal agent code — it ties the workflow arm to rk and hides it from Harbor users.

## Risk evidence
Exercise read-only first: load a trivial `BaseAgent` subclass from an import path through Harbor's factory (`create_agent_from_import_path`) and run the oracle agent's contract against it; then one trial of the DAB solver README (`examples/solver_workflows/dab_paper_matrix`) through the new class on a free oracle task. Measure the solver's own turn/token overhead against a stock agent on the same task before trusting it under a fixed clock.

## Expected surface and tolerance
Estimate: +600 net LOC across 6 files (agent class, options, asset installer, rk translate mapping, tests, README). Semantics this may change: `rk freeze`/`translate` agent mapping (import path instead of catalog name); none for Harbor.

## Acceptance criteria
**AC-1 — A Harbor job can select the solver by import path.**
Verified by: `harbor run --agent <pkg>.spacedock_solver:SpacedockSolver --ak solver_workflow=… --ak solver_workflow_content_hash=…` on an oracle task exits 0 with the agent's logs under the trial dir; `harbor agent schema`-style option validation rejects an unknown option.
**AC-2 — Spacedock assets are verified before the agent starts.**
Verified by: a trial whose `solver_workflow_content_hash` differs from the file's sha256 is refused before any model call (trial log shows the refusal; zero model responses).
**AC-3 — rk specs reach the agent unchanged.**
Verified by: `rk freeze` + `rk run` of a spec with `agent.kind: spacedock_solver` produces a JobConfig carrying the import path and the frozen hashes; a unit test asserts the mapping.
**AC-4 — The solver runs a real workflow end to end.**
Verified by: one trial of the DAB solver README through the new class completes with a stage report in the trajectory and the workflow hash recorded; its turns and tokens are reported next to a stock codex agent on the same task.

## Test plan
Unit tests for the options schema, hash refusal and the rk mapping (no model calls); one oracle-contract check through the factory; one live DAB trial on a free task for AC-4 (cheap model).

## Out of scope
Registering the agent in Harbor's static catalog (an upstream PR later); writing the Lean authoring workflow README (a Studfleet artifact); changing Harbor.

## Depends on
Task-variant contract (variant manifests carry the prompt/workflow hashes the agent verifies); arms matrix freeze (one job per arm selects the agent).
