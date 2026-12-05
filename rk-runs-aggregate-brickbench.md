---
title: "rk runs aggregate and diff over Harbor run dirs (BrickBench arms)"
status: ideation
source: "CL/Deputy 2026-12-04: Harbor spike owner as RK FO for BrickBench-facing work; manager terms (agent-message 20a96d35); decision authoring-release-and-run-path.md @ Studfleet 5ce83a49"
id: 0zwz5n9d3q1qe2x8j09sb9r7
gates:
    version: 1
    records:
        - id: gate:0zwz5n9d3q1qe2x8j09sb9r7:backlog
          stage: backlog
          attempts:
            - id: gate-attempt:0zwz5n9d3q1qe2x8j09sb9r7-backlog-1
              briefing:
                id: briefing:0zwz5n9d3q1qe2x8j09sb9r7:backlog:attempt-1:revision-1
                digest: sha256:49f9e0ab3abf1e6538104344378e6b97f7830f99a300a9a622451972bee95030
                room-ref: '@review/backlog/briefing-1'
              resolution:
                type: Resolution
                id: resolution:spacedock:0zwz5n9d3q1qe2x8j09sb9r7:backlog:1
                briefing: briefing:0zwz5n9d3q1qe2x8j09sb9r7:backlog:attempt-1:revision-1
                by: person:captain
                at: "2026-12-04T21:33:40.092929649Z"
                decision: approve
                reason: 'CL in chat: ''proceed'' (approve the four RK tasks into ideation)'
              application:
                target-stage: ideation
                state: consumed
        - id: gate:0zwz5n9d3q1qe2x8j09sb9r7:ideation
          stage: ideation
          attempts:
            - id: gate-attempt:0zwz5n9d3q1qe2x8j09sb9r7-ideation-1
              briefing:
                id: briefing:0zwz5n9d3q1qe2x8j09sb9r7:ideation:attempt-1:revision-1
                digest: sha256:014ec54900b7fc3867a7fbdc8830b0dcb51a5145ddc110d4f51928f7815e5c72
                room-ref: '@review/ideation/briefing-1'
              withdrawal:
                by: agent:first-officer
                at: "2026-12-05T00:43:08.350546426Z"
                reason: 'report-incomplete: acceptance criteria merged with the test plan; AC scan binds nothing'
            - id: gate-attempt:0zwz5n9d3q1qe2x8j09sb9r7-ideation-2
              briefing:
                id: briefing:0zwz5n9d3q1qe2x8j09sb9r7:ideation:attempt-2:revision-1
                digest: sha256:278bc18ab333f99382bf1d9fc34e9f135c9631b4fd56d7d0a68ae85b7d955a55
                room-ref: '@review/ideation/briefing-2'
started: 2026-12-05T00:40:47Z
---
# rk runs aggregate and diff over Harbor run dirs (BrickBench arms)

## Problem

Which canonical tasks did each arm actually finish, what did those attempts consume, and did they leave usable builds? Today an operator must align ENTRY files and Harbor directories by hand. A saved MPD does not prove completion; an absent reward is not zero. Published builds are comparison data, not evidence of a Harbor execution.

## Proposed approach

- Add `rk runs aggregate --index INDEX --inputs MAP --out DIR` and an additive `rk runs diff --index INDEX --inputs MAP --left ID --right ID` mode; retain the two-positional-run paired-statistics interface ([gn](phase4b-rk-diff-paired-stats.md)). Both modes consume the same projection, not two independent scans. Preserve [bc canonical task identity](score-task-identity-strata.md).
- The explicit input map binds frozen source indexes and receipts to read-only job roots. For pre-index pilots require a reviewed mapping from ENTRY attempt/job/trial to the target cell; preserve ENTRY provenance and exclusions, reject ambiguous bindings, never infer identity from a directory name. Normalize legacy evidence into receipt inputs, then call `matrix_receipts.from_artifacts` or its reconciler with verified inputs. Do not change admission, eligibility, deduplication or outcome semantics. Enrich accepted receipts by trial ID; never select a winner for conflicting receipts.
- Write versioned `manifest.json` (input identities/digests, field units, price basis), `per_trial_outcomes.json` (stable order by parent hash, setting, canonical task, immutable arm_id, attempt), and `summary.json` (per-arm table) only to a separate output directory. Count scheduled, observed and each outcome separately. Show reward mean over scored observations, final MPD part count from bound evidence, input/output token sums, elapsed trial-minutes, agent turns, timeout and saved-final counts. Show known/eligible counts for each measure; unknown is null, not zero. Timeout flag follows the observed exception even when reconciliation calls it infrastructure. Track final/interim/missing/unknown independently from validity. Estimate cost only from compatible usage buckets × pinned model list rates; label rate source/version/currency, don't silently substitute billed cost.
- Diff on the same parent, setting, task, attempt across declared comparable arms: expose both outcomes, validity, reward, saved hash/state, token and minute totals; delta only for two known comparable values. Keep incomplete pairs visible. Primary contrast is Kit vs same-model Published; alpha vs v0 is secondary. Published is a separate data player: bind local `kulits/BrickBench-Runs` revision `feecb33e7f2aa9d35e6e894c7333d44602c12ca0`, samples.parquet SHA-256 `ba89d27d26aadd7458bc20ecda2259915c671a51e7277c6a0dc865caca84015e`, author model, Codex, split (`alt-build` → `alt`), canonical task and original MPD hash. Reuse the one matched reference across attempts, never multiply the Published count. Reject bad pin/hash or ambiguous match; retain missing matches. No Published trial, receipt, token or elapsed-time observations.
- Rejected simplest alternative: run the existing positional diff over two pilot directories. It cannot represent scheduled-but-missing attempts or compare against Published without inventing a run. Studfleet's `gallery/combined_manifest.py` remains responsible for display-safe joins, rendering handoff and publication. Offer its owner the canonical task/system, immutable ENTRY id, trial status and final MPD digest mapping; do not emit `combined.json`, judge scores or public ELO.

## Risk evidence (read-only)

At `67ec80d`, the actual modules are `spec/matrix_receipts.py` (reconciliation) and `spec/matrix_run.py` (observation), not `spec/receipts.py`. `uv run --frozen pytest -q tests/unit/matrix/test_execution.py` passed 10 cases, including source membership, retained timeout build and parse failure. The gallery generator's private key omits attempt; do not use it as a trial key. A local read of `ENTRY-pilot-051-kit100alpha1-sol61-codex172-harbor027-v1.json` found a retained trial `model-051__XZtPve6` explicitly excluded for pre-parity prompting: presence is not eligibility. Read-only SSH to studfleet-claude was refused; no claim of a live replay. Real run access or owner-provided redacted snapshots is required before signoff.

## Expected surface and tolerance

Production: `cli/runs.py` (+50–90 lines), new `runs/matrix_report.py` and BrickBench reader (+220–370 total). Tests, synthetic manifests and CLI usage example (+180–320). Estimates ±30%; revisit design if admission, schema of legacy outputs, execution, or Studfleet publication code must change. No paid inference, writes under input roots, or judge work.

## Acceptance criteria

**AC-1 — Aggregate reflects the frozen matrix, not directory presence.** Verified by: (offline) compare the aggregate CLI output to hand-authored matrix expectations in both input orders.

**AC-2 — Arm table preserves measured zero, missing values, units and independent timeout/artifact states.** Verified by: (offline) check table values and coverage against fixture arithmetic and verify input and output isolation.

**AC-3 — Arm diff exposes asymmetric failures and both sides' resources without manufacturing deltas or crossing attempts.** Verified by: (offline) compare paired rows to literal expectations and exercise rejection and positional compatibility cases.

**AC-4 — Published supplies matched builds and contributes exactly zero runnable or observed trials.** Verified by: (offline) compare catalog bindings, matched builds and trial counts with and without Published.

**AC-5 — Retained pilot facts and gallery handoff agree with their owners.** Verified by: (interactive) reconcile retained pilot data with ENTRY records and obtain gallery-owner signoff.

## Test plan

- AC-1 (offline): CLI fixture with two arms, two tasks, two attempts, duplicate contributing receipt, wrong-parent receipt and conflicting receipts. Compare sorted keys and outcome counts to hand-authored expectations; reverse input order and expect identical rows.
- AC-2 (offline): Compare all table columns and coverage to literal arithmetic on a small fixture with zero reward, completed, timeout-with-model, infrastructure timeout without model, unparsed and missing; include a known rate and an unpriced model. Hash input trees before/after; verify separate output files and reject output nested under inputs.
- AC-3 (offline): Assert literal paired rows including missing, conflict and timeout with a saved MPD; reject mismatched parents/models; run existing positional diff tests unchanged.
- AC-4 (offline): Small synthetic catalog with explicit test binding, check the production binding against the preregistered literals above, vary model/split/task/digest individually, and compare trial counts before/after adding Published; a missing match remains missing and an invalid digest fails closed.
- AC-5 (interactive): On studfleet-claude or an owner-supplied read-only snapshot, replay `pilot-kit-alpha-*` and `pilot-kit-v0-*` into a fresh destination; reconcile per-attempt rows and totals against ENTRY records, documenting exclusions, unknowns and discrepancies. Have the Studfleet gallery owner check a task/arm/hash/status crosswalk including a timeout with saved output. Record fixture digests and signoff, not private paths or artifacts. No automated gallery or remote-host harness.

## Stage Report: ideation

- DONE: Design in the entity body, re-scoped against main 67ec80d.
  Proposed approach and AC-1–5 specify the verified receipt boundary, data-only Published player, table/diff contracts and separate owner replay.
- DONE: Record probe evidence in the entity; no production code.
  Ten existing execution tests passed; the pre-parity ENTRY and gallery key expose two concrete false-join risks. Remote replay was not available.
- DONE: Commit in the state checkout; leave git clean.
  Entity-only state change; unrelated pre-existing main checkout uv.lock modification left untouched.

### Summary

The design adds reporting over existing reconciliation, not another execution or admission path. Offline checks cover identity, metrics and failure semantics; the retained pilot replay and Studfleet crosswalk are explicit acceptance dependencies. State push refused (GitHub SSH public-key authentication); commit is local.
