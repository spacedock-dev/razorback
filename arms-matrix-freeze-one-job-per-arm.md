---
title: "Arms: rk freeze expands arms into one Harbor job per arm (matrix and named subsets); first consumer BrickBench"
status: ideation
source: "CL/Deputy 2026-12-04: Harbor spike owner as RK FO for BrickBench-facing work; manager terms (agent-message 20a96d35); decision authoring-release-and-run-path.md @ Studfleet 5ce83a49"
id: k6c93h8a4wy6zm6q93sc2gz7
gates:
    version: 1
    records:
        - id: gate:k6c93h8a4wy6zm6q93sc2gz7:backlog
          stage: backlog
          attempts:
            - id: gate-attempt:k6c93h8a4wy6zm6q93sc2gz7-backlog-1
              briefing:
                id: briefing:k6c93h8a4wy6zm6q93sc2gz7:backlog:attempt-1:revision-1
                digest: sha256:98b064d0602e1b6bf2e51d152d61bf9700f4816c26219ddeb89a06030ea7255f
                room-ref: '@review/backlog/briefing-1'
              resolution:
                type: Resolution
                id: resolution:spacedock:k6c93h8a4wy6zm6q93sc2gz7:backlog:1
                briefing: briefing:k6c93h8a4wy6zm6q93sc2gz7:backlog:attempt-1:revision-1
                by: person:captain
                at: "2026-12-04T21:33:39.776755625Z"
                decision: approve
                reason: 'CL in chat: ''proceed'' (approve the four RK tasks into ideation)'
              application:
                target-stage: ideation
                state: consumed
        - id: gate:k6c93h8a4wy6zm6q93sc2gz7:ideation
          stage: ideation
          attempts:
            - id: gate-attempt:k6c93h8a4wy6zm6q93sc2gz7-ideation-1
              briefing:
                id: briefing:k6c93h8a4wy6zm6q93sc2gz7:ideation:attempt-1:revision-1
                digest: sha256:742d2e6ce66894bfce75093aa993f035017a075ec5944a94fad6aa1fd7534e23
                room-ref: '@review/ideation/briefing-1'
              withdrawal:
                by: agent:first-officer
                at: "2026-12-04T21:43:44.852942399Z"
                reason: 'report-incomplete: stage report lacks a ''## Acceptance criteria'' section (merged with the test plan); AC scan cannot bind evidence'
            - id: gate-attempt:k6c93h8a4wy6zm6q93sc2gz7-ideation-2
              briefing:
                id: briefing:k6c93h8a4wy6zm6q93sc2gz7:ideation:attempt-2:revision-1
                digest: sha256:dc42eb45b7c468fe2a40fdf8683842bac61e1391699ef8a8885dfae7eebbe0bb
                room-ref: '@review/ideation/briefing-2'
              withdrawal:
                by: agent:first-officer
                at: "2026-12-04T22:19:09.65453484Z"
                reason: review feedback from the Studfleet manager (e5b9b2da) requires design changes before approval; revision dispatched
started: 2026-12-04T21:33:44Z
---
# Arms: rk freeze expands arms into one Harbor job per arm (matrix and named subsets)

## Problem

A treatment can change the prompt and installed kit as well as the model. If two treatments share a Harbor job, both agents get both task variants. The extra trials look legitimate but measure the wrong treatment. BrickBench needs a 100-task comparison and a small, reproducible smoke selection from that same comparison. Published builds are comparison data, not a third agent.

## Proposed approach

- Add an opt-in matrix form to `rk freeze`; leave the no-`arms:` path alone. Declare study/setting, pinned ordered canonical task catalog, uniquely named arms, attempts, and named selections once. Each runnable arm fixes agent kind, model/route, requested effort, kit release version and SHA, private image digest, prompt hashes and eligible canonical IDs. A release reuses one image across tasks; the adapter supplies release-specific task variants, not the scheduling identity. Published is a dataset player with no runnable arm.
- Compute the full eligible ordered cell list `(arm, canonical ID, attempt)` first. Proposed `--subset NAME` intersects with it: select arms and filter their ordered eligible canonical IDs by Harbor include globs, exclude globs, then limit; alternatively list exact arm/task pairs, retaining their declared attempts. Do not turn pairs into independent lists. Reject unknown names, explicit ineligible pairs, duplicate identities and empty results before materializing anything. Preview and freeze use this same resolver.
- Write a versioned index recording parent matrix hash (independent of subset), selector/name, exact ordered cells and count, and relative paths and content hashes for one existing-style frozen spec per **selected runnable arm**. Bind each canonical ID to the exact arm-specific materialization, digest and prompt hashes. Validate variant metadata against the pins before admission; refuse drift. No second smoke spec and no live resolution of a broader dataset during run.
- `rk run <index>` verifies the index and child inputs, translates each child into one single-agent JobConfig with explicit selected variant tasks and the arm’s sample count. For v1 run jobs sequentially with the common trial cap and **one** budget ledger across arms (no fresh allowance per job). Check remaining allowance at admission; exhaustion prevents further admissions. Preserve `(study, setting, canonical task ID, arm, attempt)` in receipts and use the parent identity to distinguish previously completed smoke cells from new attempts; do not silently rerun or double-count them. A preview is not authorization for any other cell.
- Simplest alternative rejected: add all variants to `tasks` and both agents to `agents` in one config. Harbor has no per-agent eligibility edge there. Separate hand-authored full and smoke specs avoid that cross product but let treatment pins and eligibility diverge.

## Risk evidence (read-only, no jobs launched)

| Probe | Observed result and consequence |
|---|---|
| Harbor 0.27.0, `JobConfig.model_fields` and `JobPlan.build_trial_configs` with tasks `release-alpha, release-v0`, agents `nop, oracle`, `n_samples=2` | `tasks` and `agents` are lists, `environment` a single config. Returned all four task/agent combinations twice (8 trials), not two intended combinations twice (4). Splitting before translation matters. |
| RK `33e8481`, parse `examples/specs/nop.yaml` and call `spec_to_job_config(..., job_name='probe', jobs_dir=Path('unscheduled'))` | Returned one `nop` agent, one `hello-world` task and `n_attempts=1`. RK pins Harbor **0.6.6**; the 0.27 probe is separate, not proof that RK runs on 0.27. Keep the pinned translator as the child path; if moving pins, prove attempts/concurrency mapping explicitly rather than passing old fields through. |
| Harbor 0.27.0 `DatasetConfig._filter_task_ids` over `LocalTaskId(path=Path(f'model-{i:03}'))` for `i=1..100` in order | Include `model-05[1-4]`, exclude `model-052`, limit 2 returned `051,053` (IDs prefixed `model-`). Enumerating both arms at attempt 1 produced 200 full cells, 4 filtered cells. Taking only `(alpha,051),(v0,053)` gave 2; verified sparse ⊆ filtered ⊆ full. This exercised the counting rule, **not** an existing RK matrix CLI. |

The first and third probes require an isolated `harbor==0.27.0` Python environment; the second uses the normal RK lock. Neither requires registry access, private images, a solver or a running daemon after dependencies are installed.

## Expected surface and tolerance

Estimated changed lines (additions + deletions): schema/parser and new matrix planner/index under `src/razorback/spec/` 180–300; freeze writer and CLI entry points 80–150; `cli/run.py`, child translation, budget/receipt integration 100–200; `tests/` plus an `examples/specs/` matrix fixture 200–350. Allow ~25% outside these ranges for existing conventions; return to design if this requires a Harbor upgrade, scheduler rewrite or changes to legacy spec semantics. No variant builder or BrickBench-specific solver logic here.

## Acceptance criteria

All criteria are **offline**. No interactive AC: actual model quality, pulling private images, and paid runs do not prove matrix selection.

**AC-1 — Freeze is reproducible and arm-isolated.** Verified by: freeze the example twice from identical inputs, compare stable parent/child hashes and ordered cells, parse each selected child and translate it.

**AC-2 — Named selections narrow the same matrix.** Verified by: CLI previews and freezes of the one fixture produce exactly 200/4/2 and the expected ordered tuples for full/glob/sparse; preview matches the persisted index (same parent hash, recorded selector).

**AC-3 — Invalid selection cannot admit compute.** Verified by: table-driven CLI cases for an unknown subset, arm, explicit task or ineligible pair, unmatched include and all-excluded/zero-limit result.

**AC-4 — Execution respects selection, shared limits and identity.** Verified by: drive `rk run` with a recording local job runner and deterministic budget charges; assert dispatched task/attempt identities equal those in the selected index, observed peak within the common cap, and exhaustion in arm one stops further admission.

## Test plan

- **AC-1:** Assert one config per participating arm, one agent per config, exact variant paths, release/image/prompt pins, requested effort and sample counts. Vary a pin and check identity changes; tamper with a child/variant and assert refusal before launch. Published yields no child or cell. A legacy nop spec still follows its original single-spec path.
- **AC-2:** Add asymmetric eligibility and multiple attempts to catch accidental Cartesian expansion or counting tasks instead of attempts.
- **AC-3:** Assert nonzero exit, offending selector in diagnostic, no runnable index published, and zero materializer and dispatcher calls. Never fall back to full.
- **AC-4:** Inspect per-attempt receipts for all five identity fields despite different variant directory names. Reconcile smoke then full against the same parent and assert no completed identity counts twice.

## Dependencies and exclusions

Studfleet decision `authoring-release-and-run-path.md` at `5ce83a49`; translator reference RK `33e8481`; coordinate identity fields with bc and comparable run dirs with gn. The adapter/release publisher owns variant contents and evidence for Published. Agent binaries, image builds, paid runs, Harbor changes and paired-diff implementation are out of scope.

## Stage Report: ideation

- DONE: Design in the entity body.
  Selected one child and one job per runnable arm; specified exact-cell selection, shared limits, scope tolerance, offline ACs and refusal tests.
- DONE: Record the probe evidence in the entity so the gate can judge the approach; no production code.
  Exercised Harbor’s eight-trial cross product, RK’s one-agent translator and Harbor filtering yielding the 200/4/2 counting oracle in separate pinned environments.
- DONE: Leave the entity clean with the design committed on main via the stage report.
  Only this entity body is in the stage commit.

### Summary

Freeze owns selection; run consumes only verified children named by the index. The probes support this division without claiming compatibility between the two Harbor versions or a successful live benchmark.

### Feedback Cycles
- Cycle 1: manager review 2026-12-04 (agent-message e5b9b2da): no architectural objection; incorporate the listed clarifications (see the revision assignment) before the captain's approval. Stage: ideation.
