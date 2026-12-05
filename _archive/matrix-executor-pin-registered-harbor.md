---
title: "Matrix freeze/run: route through the registered Harbor executor (0.27.0@fc5ab8e) instead of the hard-coded 0.6.6"
status: validation
source: "CL/manager 2026-12-05 (161950da): live blocker found in the offline dry run of plan parent-deepseek-compact-ffi-4-36-model-051-060"
id: 32enbkc4qvssn9gpx9z7ftg4
gates:
    version: 1
    records:
        - id: gate:32enbkc4qvssn9gpx9z7ftg4:backlog
          stage: backlog
          attempts:
            - id: gate-attempt:32enbkc4qvssn9gpx9z7ftg4-backlog-1
              briefing:
                id: briefing:32enbkc4qvssn9gpx9z7ftg4:backlog:attempt-1:revision-1
                digest: sha256:e026bc81eb8ee46fbf416550968d358c55a7d124f706f3d8ef452d29d108b646
                room-ref: '@review/backlog/briefing-1'
              resolution:
                type: Resolution
                id: resolution:spacedock:32enbkc4qvssn9gpx9z7ftg4:backlog:1
                briefing: briefing:32enbkc4qvssn9gpx9z7ftg4:backlog:attempt-1:revision-1
                by: person:captain
                at: "2026-12-05T01:20:15.243812849Z"
                decision: approve
                reason: 'CL in chat: ''Inline'' (approve; tiny task, inline plan; executor = registered 0.27.0@fc5ab8e unless changed)'
              application:
                target-stage: ideation
                state: consumed
        - id: gate:32enbkc4qvssn9gpx9z7ftg4:ideation
          stage: ideation
          attempts:
            - id: gate-attempt:32enbkc4qvssn9gpx9z7ftg4-ideation-1
              briefing:
                id: briefing:32enbkc4qvssn9gpx9z7ftg4:ideation:attempt-1:revision-1
                digest: sha256:587709f8ff0f3c49da7f2613cd9b4e428a17d5c9978b1f13ef9ecf4261655764
                room-ref: '@review/ideation/briefing-1'
              resolution:
                type: Resolution
                id: resolution:spacedock:32enbkc4qvssn9gpx9z7ftg4:ideation:1
                briefing: briefing:32enbkc4qvssn9gpx9z7ftg4:ideation:attempt-1:revision-1
                by: person:captain
                at: "2026-12-05T01:31:43.771860961Z"
                decision: approve
                reason: 'CL in chat: ''Approve 32e'' (inline ideation design; executor Harbor 0.28.0)'
              application:
                target-stage: implementation
                state: consumed
        - id: gate:32enbkc4qvssn9gpx9z7ftg4:validation
          stage: validation
          attempts:
            - id: gate-attempt:32enbkc4qvssn9gpx9z7ftg4-validation-1
              briefing:
                id: briefing:32enbkc4qvssn9gpx9z7ftg4:validation:attempt-1:revision-1
                digest: sha256:c10d7874c9ad67a5b8564efb450280404640f0ee97bb4557721ba2581ec0f984
                room-ref: '@review/validation/briefing-1'
              resolution:
                type: Resolution
                id: resolution:spacedock:32enbkc4qvssn9gpx9z7ftg4:validation:1
                briefing: briefing:32enbkc4qvssn9gpx9z7ftg4:validation:attempt-1:revision-1
                by: person:captain
                at: "2026-12-05T01:52:19.268488091Z"
                decision: approve
                reason: 'CL in chat: ''approve'' (executor pin; explain-credentials friction filed as follow-up)'
              application:
                target-stage: done
                state: pending
started: 2026-12-05T01:20:23Z
worktree: /home/exedev/razorback-refit/.worktrees/spacedock-ensign-matrix-executor-pin-registered-harbor
mod-block: merge:pr-merge
pr: local-merge 312178f (CL 2026-12-05)
archived: 2026-12-05T01:52:36Z
---

# Matrix executor pin

## Problem and methodology
Matrix freeze validates task TOML using Razorback’s in-process Harbor 0.6.6 model, and matrix run imports that same Job class. The 0.28.0 subprocess today is only a linter. Changing the version label would leave both execution paths wrong.

New parent methodology note: the pilot baseline used Harbor 0.27.0@fc5ab8e; this comparison registers Harbor 0.28.0. Treat the executor change as a difference between studies. Do not rewrite the pilot registration, bundles or results.

## Proposed approach
- Add a matrix-only `executor` input defaulting to `0.28.0`; accept that registered release only for now. Resolve it to an isolated host environment, not an arbitrary command in the declaration. Provision with `uv tool install --python 3.12 'harbor==0.28.0'` or a dedicated venv with `python -m pip install 'harbor==0.28.0'`. Never upgrade `rk`’s locked environment.
- Before freeze writes output, ask the selected environment for Harbor’s actual distribution version and executable identity and parse the variants with its TaskConfig. Persist the resolved release and a verifiable binary/build fingerprint in the hashed index, propagate the release to child provenance, and keep linter provenance distinct. Avoid treating an absolute cache path as an identity; normalize any launcher shebang before hashing so equivalent installs can relocate.
- Resolve and check the frozen identity again before explain or run. Use the selected interpreter for both JobConfig construction and the actual matrix Job/queue boundary; keep the existing admission/receipt checks. Explain stops after planning, before any submit. No fallback to ambient Harbor or the chain scripts.

## Risk evidence
`uv tool list` reported no permanent installation here. `uv tool run --offline --python 3.12 --from harbor==0.28.0 harbor --version` returned `0.28.0` from the uv cache. Under the same tool environment, `TaskConfig.model_validate(tomllib.load(...), extra="forbid")` on the host’s `tasks-studfleet-bare/model-052/task.toml` returned task version `1.0.0`, verifier mode `SEPARATE` and root artifacts `['/work']`. This is schema evidence, not a completed matrix run. A fresh host must provision the release first; the proof fixture must not depend on `/tmp/dsync`.

## Expected surface and tolerance
Estimate 100–180 changed production lines (±50), principally `spec/matrix.py` (Comparison, freeze, index and child verification), `spec/matrix_harbor_check.py` or one adjacent isolated worker, `spec/matrix_run.py` and `cli/run.py` (plan/execute boundary). Add roughly 60–110 lines (±30) under `tests/unit/matrix/`. Keep the project dependency lock and single-arm translator unchanged. No new scheduler, admission policy or live canary.

## Acceptance criteria
**AC-1 — Matrix registration is explicit and reproducible (offline).** Verified by: freeze the same local fixture with omitted and explicit `0.28.0`; both select the same release, fingerprint and child provenance; relocating an equivalent install does not change identity. Linter remains separately recorded.

**AC-2 — The registered executor owns planning and submission (offline).** Verified by: freeze a two-arm pilot-shaped fixture and explain it with ambient Harbor 0.6.6; observe one 0.28.0 JobConfig per arm, separate verifier mode and root artifacts, zero submits. Drive the same run path with a recording queue instead of compute; assert the executor’s version and the admitted trial identities at submit.

**AC-3 — Missing, wrong or incompatible executors fail closed (offline).** Verified by: exercise missing installation, wrong version and invalid task field at freeze (exit 10, actionable version or field, no bundle); swap the recorded build before run and assert refusal before admission or submission.

**AC-4 — Legacy single-arm execution stays on 0.6.6 (offline).** Verified by: existing single-arm freeze/translate tests pass unchanged in the locked project environment, with no modern executor provisioned on that path.

## Test plan
Use a repo-owned local stand-in with `[task].version`, a separate verifier and root `artifacts`; assert real probe/JobConfig behavior in the exact provisioned release. Use small fakes only for negative identity cases and the final queue boundary. Run focused matrix and legacy freeze/translate tests with `uv run pytest`, then the full suite. All ACs are offline; no interactive AC or paid dispatch.

## Out of scope
Changing Harbor; chain-script fallback; the canary itself.

## Depends on
Arms matrix freeze (merged 67ec80d); the parent plan's live run.

### Feedback Cycles
- Cycle 1: CL 2026-12-05 — register Harbor 0.28.0 as the executor (not 0.27.0); the pilot baseline ran on 0.27.0@fc5ab8e, recorded as a methodology note on the new parent; a1 stopped, a2 dispatched with the corrected scope.

## Stage Report: ideation

- DONE: Inline plan, expected surface, acceptance criteria and test plan.
  AC-1 through AC-4 specify offline evidence for identity, execution routing, refusal and legacy isolation; no separate plan file.
- DONE: Read-only host probe of the registered release.
  The uv-cached 0.28.0 model parsed a real separate-verifier variant with root artifacts; the pilot release is documented only as historical methodology.

### Summary
The new matrix parent registers Harbor 0.28.0 for freeze, explain and run. No runtime code or pilot artifacts changed at ideation.
The state commit is local: push to origin failed with SSH public-key authentication denied.

## Stage Report: implementation

- DONE: TDD deliverable: registered executor input, host probe, frozen identity and child provenance.
  `test_registered_executor` initially failed on 0.6.6 rejecting `task.version` and `verifier.environment_mode`; it now freezes byte-identical default/explicit bundles and checks child provenance and the separate verifier with `/work` artifacts in the two-arm explain plan.
- DONE: Use the registered executor for planning and submission, preserving admission checks.
  `test_run_creates_one_job_per_arm_and_reserves_before_submit` drives `rk run` with a recording queue: both arm jobs exist, but only `0.28.0 / alpha / model-051` reaches submit under a one-trial limit; the second arm has a hold decision and no receipt.
- DONE: Refuse missing, wrong or incompatible executors before publishing or admitting.
  `test_bad_executor_never_publishes` checks exit 10 and no bundle for four refusal cases; `test_swapped_build_before_run` explains from a relocated installation, modifies its launcher, then observes `executor.sha256`, exit 10 and no runs directory.
- DONE: Keep the 0.6.6 single-arm path unchanged; run the full unit suite.
  With `RK_MATRIX_PYTHON=/nonexistent`, 12 single-arm freeze/translation tests passed; offline `uv run --frozen pytest -q tests/unit` returned 826 passed, with only the two base failures (`test_matrix_specs_carry_query_mode_batch`, `test_rk_research_new_creates_scaffold_tree`).
- DONE: Atomic commits; clean worktree.
  Deliverable `9d54b51` is committed on the assigned branch with a clean worktree; no lockfile, single-arm translator, pilot artifacts or workflow history changed.

### Summary
Matrix freeze, explain and run use isolated Harbor 0.28.0, identified by distribution version and a relocation-independent digest of the package and launcher. Testing moved existing queue scenarios into a subprocess fixture rather than mocking the executor; production diff is +231/-98 lines, tests +226/-83, larger than estimated with AC unchanged. State is committed locally; the origin is unavailable from this worker (SSH public-key authentication denied).

## Stage Report: validation

- DONE: Independent validation from clean candidate `9d54b51`; reproduce each AC’s Verified by clause.
  `validation/matrix-executor-pin-registered-harbor.md` records matching default/explicit and relocated identities, two separate-verifier arm plans, one admitted recording-queue submit, four exit-10 refusals, and 40 legacy tests with the executor disabled.
- FAILED: Freeze the supplied stand-in with `--subset first`, then explain its frozen index.
  Preview selects one cell. Freeze exits 10 on `model-051` image mismatch; no index, executor identity, jobs, submissions, or containers. Explain exits 2. No pilot data modified.
- DONE: Record PASS/FAIL per AC, commands, friction, findings and gate recommendation; leave candidate unchanged.
  Detailed report distinguishes passing controls from the failed operator proof and notes five full-suite failures, including the two known base failures.

### Summary

REJECTED for operator acceptance. Hold the candidate unchanged and route the stand-in snapshot mismatch to its owner; do not relax registration. State is local: origin rejects SSH public-key authentication.
