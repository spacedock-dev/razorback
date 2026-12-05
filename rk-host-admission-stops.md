---
title: "rk run: host admission and stop lines from structured trial data (pilot chain inheritance)"
status: implementation
source: "CL/Deputy 2026-12-04: Harbor spike owner as RK FO for BrickBench-facing work; manager terms (agent-message 20a96d35); decision authoring-release-and-run-path.md @ Studfleet 5ce83a49"
id: fw41c4dq01b02vb5fcts808z
gates:
    version: 1
    records:
        - id: gate:fw41c4dq01b02vb5fcts808z:backlog
          stage: backlog
          attempts:
            - id: gate-attempt:fw41c4dq01b02vb5fcts808z-backlog-1
              briefing:
                id: briefing:fw41c4dq01b02vb5fcts808z:backlog:attempt-1:revision-1
                digest: sha256:d2eb34947db080a7918190daa63c463c47d295cfee69e339ddd38b8bdca64237
                room-ref: '@review/backlog/briefing-1'
              resolution:
                type: Resolution
                id: resolution:spacedock:fw41c4dq01b02vb5fcts808z:backlog:1
                briefing: briefing:fw41c4dq01b02vb5fcts808z:backlog:attempt-1:revision-1
                by: person:captain
                at: "2026-12-04T21:33:39.90326374Z"
                decision: approve
                reason: 'CL in chat: ''proceed'' (approve the four RK tasks into ideation)'
              application:
                target-stage: ideation
                state: consumed
        - id: gate:fw41c4dq01b02vb5fcts808z:ideation
          stage: ideation
          attempts:
            - id: gate-attempt:fw41c4dq01b02vb5fcts808z-ideation-1
              briefing:
                id: briefing:fw41c4dq01b02vb5fcts808z:ideation:attempt-1:revision-1
                digest: sha256:61d5f0f25a6556b0ff95ecff0572adaddad37354cc082c54b2e88d14012619ac
                room-ref: '@review/ideation/briefing-1'
              resolution:
                type: Resolution
                id: resolution:spacedock:fw41c4dq01b02vb5fcts808z:ideation:1
                briefing: briefing:fw41c4dq01b02vb5fcts808z:ideation:attempt-1:revision-1
                by: agent:first-officer
                at: "2026-12-05T02:14:38.351766764Z"
                decision: approve
                reason: 'CL delegated the conn to the Studfleet manager (message 83682909): APPROVE moving through RK''s pilot-critical gates; the host admission/stop-lines design (fw41c4dq) is pilot-critical and its fresh-reviewed ideation passed; dispatching implementation.'
                conn:
                    quote: 'Gate decision: APPROVE moving through Harbor/RK''s pilot-critical gates to the first live new-author-image pilot. Proceed with the host admission/stop-lines design (fw41c4dq) and the recorded executor/route path needed for DeepSeek xhigh model-053; consume the relevant gate(s) in your FO workflow.'
                    source: Studfleet manager agent 89615344, message 83682909-267c-447b-b84a-54d2ec042a7e, relaying CL's delegated conn (2026-12-05)
              application:
                target-stage: implementation
                state: consumed
started: 2026-12-05T00:40:42Z
worktree: /home/exedev/razorback-refit/.worktrees/spacedock-ensign-rk-host-admission-stops
---
# rk run: host admission and stop lines from structured trial data (pilot chain inheritance)

## Problem

At pilot cutover, two independent studies on the same worker must not both book its last slot. A broken effort parser must not turn missing telemetry into a claim that the model ignored its setting. Both mistakes affect which trials are comparable. The stop action is to refuse **new** matching submissions, not to cancel trials or fill holes in the frozen index.

## Risk evidence (read-only probe, main 67ec80d)

- `uv run --frozen --no-sync pytest -q -p no:cacheprovider tests/unit/matrix/test_execution.py`: 10 passed. In particular, the current ledger already checks trial/spend reservations, local concurrency, external occupancy, disk and load; `test_stops_are_scoped` already distinguishes `(arm, route)` streaks and arm mismatches. `codex_evidence` already reads turn context and distinguishes a complete zero-response rollout from a truncated one. Keep the F1 distinction: provider identity alone is not evidence of a custom endpoint.
- Tested `host_capacity` without launching jobs: in a temporary runs directory, write identical valid snapshots A and B (`slots=2`, `occupied=0`, `min_disk_gb=0`, future expiry); hold `host_capacity(A, dir)` and enter again with A, then B. Reasons were `None | host admission lease busy | None`. The whole-trial lock serializes users of one pathname but a copied snapshot bypasses it. Neither is a two-slot host booking policy.
- `observation` in `matrix_run.py` seeds effort from adapter metadata, and `Ledger.finish` gates absent effort on `require_telemetry`. Neither establishes the required pilot review hold independent of that flag. Trajectory reasoning tokens are not currently recorded. The matrix validation `receipts.py` control already demonstrates timeout-with-model, infrastructure, unparsed and missing outcomes; reuse `matrix_receipts.py`, not a parallel importer.

## Proposed approach

1. Bind every participating runner on a physical worker to one operator-provisioned host booking directory, independent of spec, snapshot path, job and runs directory. Require a matching host identity and fail closed on missing/stale/unreadable policy, occupancy, load or disk samples. `studfleet-claude` has **2 slots** and **5 decimal GB free** as the floor (exactly 5 is admissible); other hosts supply their own policy. Do not silently default to the pilot host. Where both study and host constrain an admission, require both; no study override can relax a host limit.
2. Replace the snapshot-path whole-trial lock with atomic check-and-book under a short host-wide lock. Track unique trial reservations until completion; occupancy = other monitored work (explicitly excluding managed reservations) + all live reservations on this host. Feed the existing ledger other occupancy excluding its own `running` to avoid double counting. Reserve only on admission; release after receipt, not on another trial's hold. An ambiguous post-crash reservation remains occupied for operator reconciliation, never reclaimed by age alone. No scheduler rewrite or parallelization inside one matrix job. Rejected simpler alternative: raise `slots` in the snapshot and keep the file lock. The probe shows that either the second slot stays unusable or independent paths bypass the cap.
3. Keep the existing per-study `(arm, route)` counter in completion order. Consume each terminal observation once. Positive or unknown breaks consecutiveness; two proven zero-response completions hold that route only. A missing/truncated rollout, zero tokens, verifier output and requested settings cannot prove zero responses. Compare requested effort only to unambiguous session `turn_context.payload.effort`: confirmed difference holds the arm across its routes; absent, conflicting or unreadable evidence records unknown and holds the route for review. Read `trajectory.final_metrics.extra.reasoning_output_tokens` separately: preserve an explicit integer including 0; absent/invalid is unknown and requires route review, not a confirmed mismatch. Never infer effort or response count from reasoning tokens. Preserve provider/endpoint handling.
4. Record triggering receipt identity, reason and affected scope (host, study, arm or arm/route) with the admission decision. Holds gate the next matching submission; running trials complete and keep their original receipt, timeout detail and saved-model flag. No retry, replacement or synthetic receipt for a held cell. Keep existing outcome vocabulary, including `timeout-with-model`; keep timeout evidence separate from file presence for a timeout without a model.

## Expected surface and tolerance

Estimate changed lines, not quotas: `src/razorback/spec/matrix_run.py` 60–110 (booking boundary, observation, decisions); one host-booking helper 70–130; `matrix_admission.py` 10–35 (typed reason/scope, evidence-only review); host policy example/operator docs 25–50; `tests/unit/matrix/` 130–230. Allow ±30% or a different helper split. No new daemon, DB service, judge policy, scoring contract or receipt taxonomy. Host provisioning and policy visibility across processes are deployment prerequisites; if launchers cannot share a host root, return to design rather than falling back to per-run locks.

## Acceptance criteria

**AC-1 — (offline) Distinct jobs/studies on one host share slots, including external occupancy; independent hosts do not. The tighter study or host limit wins.** **Verified by:** race independent processes with copied snapshots for one remaining slot; exactly one admits, with capacity restored only on release.
**AC-2 — (offline) Host-specific disk/load/health checks and existing study caps refuse new work without consuming reservations.** **Verified by:** two host policies, just below/at the 5 GB floor, exceeded load and failed probe, expired snapshot, exhausted study budget/trial cap; assert both decision and unchanged occupancy.
**AC-3 — (offline) Only two consecutive, distinct, proven zero-response trials on the same arm/route trigger its zero stop.** **Verified by:** interleave keys, inject duplicate finish, positive and unknown counts, and assert which subsequent submissions reach the queue.
**AC-4 — (offline) Actual effort and reasoning tokens retain independent provenance. Unknown evidence yields review, never an arm mismatch.** **Verified by:** compare xhigh/matching, low/mismatching, missing and conflicting turn contexts against present 0, positive and absent trajectory metrics, including misleading adapter metadata. Check receipt values and reason/scope, with telemetry flag off as well as on.
**AC-5 — (offline) A new hold leaves running work alone, explains what it blocks and leaves unsubmitted cells missing.** **Verified by:** delay one admitted result across a hold, complete it with a timeout and saved artifact, then reconcile the original receipts. Assert no cancel, extra submit, replacement receipt or relabeling; repeat without saved artifact.

## Test plan

Use anonymous temporary host roots and independent subprocesses synchronized at booking (AC-1); inject filesystem/load readings and clock into the existing pre-submit check (AC-2). Drive prepared Harbor results, minimal JSONL rollouts and trajectory JSON through observation → ledger → queue spy, checking both raw receipt values and downstream admission (AC-3/4). Use a blocked fake submission and the existing receipt aggregator for AC-5; include missing, unparsed and infrastructure controls from `receipts.py`. Run `uv run pytest tests/unit/matrix` including existing provider-only/endpoint regressions. No live credentials or pilot data required. All ACs are offline; optional operator inspection of a real host policy is not a proof dependency.

## Depends on

Frozen matrix and one-job-per-arm queue boundary (shipped on main).

## Stage Report: ideation

- DONE: Design in the entity body, re-scoped against what already shipped on main (commit 67ec80d).
  AC-1 through AC-5 specify queue-visible proofs; the proposed approach retains ledger limits, rollout reducer and receipt reconciliation.
- DONE: Record probe evidence in the entity; no production code.
  The nested lease probe exposed both same-path serialization and copied-path bypass; the 10 existing execution tests establish the baseline, not proof of the proposed changes.

### Summary

Design changes are confined to host-wide booking and evidence/hold semantics at submission and completion. All five end-state properties have offline proofs; no pilot run, implementation or retry was commissioned.

Publication note: state commit is local; batch-mode push to `origin spacedock-state/dev` was denied (SSH public key). The pre-existing main-checkout `uv.lock` modification was left untouched.

## Stage Report: implementation

- DONE: TDD deliverable per the approved design.
  Red tests in `4980eae` failed on missing host booking and evidence semantics; implementation and queue-boundary proofs are in `da3a302` on `rk-host-admission-stops`.
- DONE: Host-wide booking with shared slots including external occupancy; failed live probes and study caps do not spend reservations.
  `test_last_slot_race` admits exactly one independent process using copied policies for the last slot and re-admits after release; `test_live_probe`, `test_pilot_floor_and_ceiling_do_not_leak_to_other_hosts` and `test_study_and_host_limits` discriminate expiry, probe failure, floor equality, host identity/limits and study limits.
- DONE: Zero-response stop only on two consecutive distinct proven zero-response trials per arm/route.
  `test_stops_are_scoped`, `test_duplicate_terminal_observations` and the rollout parser test reject cross-key accumulation, duplicate decrements, streaks surviving positive/unknown evidence, and zero inferred from a truncated rollout.
- DONE: Effort and reasoning-token provenance with unknown = review.
  `test_terminal_provenance` ignores misleading adapter metadata, distinguishes consistent and conflicting turn contexts, and tests zero, positive and unknown trajectory reasoning tokens with either telemetry setting; endpoint regression tests preserve the distinction between provider and route.
- DONE: Holds leave running work alone and explain scope.
  `test_receipt_after_hold` delays one registered queue submission across another's review hold; it asserts exactly two alpha submits, the triggering receipt ID on the refused third cell, and original timeout-with-model versus infrastructure receipts according to actual artifact presence, through existing reconciliation.
- DONE: Full unit suite green except the two base failures; atomic commits; clean worktree.
  `uv run --frozen pytest -q tests/unit` at `da3a302`: 849 passed; only `test_matrix_specs_carry_query_mode_batch` and `test_rk_research_new_creates_scaffold_tree` failed. Removed the test-generated lockfile rewrite; `git status --short` empty, `git diff --check 98462d1..HEAD` clean.

### Summary

The operator provisions one booking root for every launcher on a host; ambiguous reservations survive crashes for manual reconciliation. The study ledger and receipt aggregator are reused, with no scheduler, retry or scoring changes (7 files, 638 changed lines versus 295–555 estimated, inside the 30% tolerance). Split-root state is committed locally; this worker has no authenticated SSH access to origin.

### Feedback Cycles
- Cycle 1: validation REJECTED (AC-3: a completed native Codex web search is treated as proof of no response; two such receipts suppress the next submission) — correction dispatched to implementation.
