---
title: "Arms: rk freeze expands arms into one Harbor job per arm (matrix and named subsets); first consumer BrickBench"
status: done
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
            - id: gate-attempt:k6c93h8a4wy6zm6q93sc2gz7-ideation-3
              briefing:
                id: briefing:k6c93h8a4wy6zm6q93sc2gz7:ideation:attempt-3:revision-1
                digest: sha256:5debdc6e93e5351ff315d1fcf5736dbabf036eedb21f3bcf8e5cde2e7d2bf2f4
                room-ref: '@review/ideation/briefing-3'
              resolution:
                type: Resolution
                id: resolution:spacedock:k6c93h8a4wy6zm6q93sc2gz7:ideation:3
                briefing: briefing:k6c93h8a4wy6zm6q93sc2gz7:ideation:attempt-3:revision-1
                by: person:captain
                at: "2026-12-04T23:10:21.952042893Z"
                decision: approve
                reason: 'CL in chat: ''approve'' (both revised ideation designs; 0.28 constraints to be attached as implementation scope notes)'
              application:
                target-stage: implementation
                state: consumed
        - id: gate:k6c93h8a4wy6zm6q93sc2gz7:validation
          stage: validation
          attempts:
            - id: gate-attempt:k6c93h8a4wy6zm6q93sc2gz7-validation-1
              briefing:
                id: briefing:k6c93h8a4wy6zm6q93sc2gz7:validation:attempt-1:revision-1
                digest: sha256:05b7dd0357891eacc5f13808a6173317321571c1926312e4c78ae1aa14d13010
                room-ref: '@review/validation/briefing-1'
              resolution:
                type: Resolution
                id: resolution:spacedock:k6c93h8a4wy6zm6q93sc2gz7:validation:1
                briefing: briefing:k6c93h8a4wy6zm6q93sc2gz7:validation:attempt-1:revision-1
                by: person:captain
                at: "2026-12-05T00:30:43.13667392Z"
                decision: approve
                reason: 'CL in chat: ''approve both'' (validation gates, cycle 2, fresh re-reviews PASSED)'
              application:
                target-stage: done
                state: consumed
started: 2026-12-04T21:33:44Z
worktree: /home/exedev/razorback-refit/.worktrees/spacedock-ensign-arms-matrix-freeze-one-job-per-arm
mod-block:
verdict: PASSED
completed: 2026-12-05T00:32:35Z
pr: "local-merge 67ec80d (CL 2026-12-05: merge locally, no PR)"
archived: 2026-12-05T00:40:24Z
---
# Arms: rk freeze expands arms into one Harbor job per arm (matrix and named subsets)

## Problem

A treatment can change the prompt and installed kit as well as the model. If two treatments share a Harbor job, both agents get both task variants. The extra trials look legitimate but measure the wrong treatment. BrickBench needs a 100-task comparison and a small, reproducible smoke selection from that same comparison. Published builds are comparison data, not a third agent.

## Proposed approach

1. **Register the comparison, not the release.** Opt-in `arms:` leaves legacy freeze unchanged. One parent revision describes one registered comparison/cohort in one setting; link the existing preregistration/assignment entry rather than creating another study manifest. The parent binds the ordered canonical task catalog, declaration of contrasts, study policy, attempts, named selections and immutable arm IDs. BrickBench v0 and approved alpha are distinct arms in this parent, each binding its own kit release version/SHA, private image digest, prompt hashes, agent, author model/route, effort and eligibility. Use one image for the same release across tasks; `set_id` is job/task metadata, not a release or pairing key. Published is comparison data, not a runnable arm. Any changed pin creates a new parent revision; never migrate a running pilot retroactively.
2. **Select once.** For a matched subset, start from the shared ordered catalog, apply include, then exclude, then limit **once**, before intersecting that list with each requested arm’s eligibility. Keep missing counterparts missing; never backfill. For an exact-pair subset retain only the specified eligible `(arm_id, canonical task ID)` pairs. Expand only declared attempts. Preview and freeze call the same resolver; reject unknown names, explicit ineligible pairs, duplicate identities and an empty selection before materialization.
3. **Freeze one execution and aggregation artifact.** The versioned matrix index links the registration and carries two identities: a subset-independent parent hash over the canonical comparison declaration and pins; and a digest over the exact frozen index payload (excluding its own digest), including selector, purpose, ordered cells, relative child paths and content hashes. Bind canonical IDs to materialized variant digests and prompt hashes. Write one existing-style frozen spec per participating arm. `rk run <index>` checks both identities and child pins, translates only explicit selected variants, and admits no job for Published or an unselected arm. No live dataset expansion or separate smoke manifest.
4. **Admission across children.** Start with sequential arm jobs; reserve authorized spend and trial capacity from one matrix ledger before each attempt. Count declared attempts only; disable silent retries. Check requested and observed model/route/effort against policy. A confirmed effort mismatch halts **new** admissions for the affected arm. Count two consecutive confirmed zero responses per arm/route (not host-wide or across arms); halt new admissions for that arm/route at threshold. Missing telemetry is unknown, not zero or mismatch; hold new admissions for review when required. Record reason and scope, preserving trials already running. Host policy independently tracks shared occupancy, disk and CPU/load; two slots and a 5 GB disk threshold are specific to studfleet-claude. A host veto or study veto blocks admission; where caps overlap the stricter wins.
5. **Reconcile observed runs, not intended runs.** Join receipts to index cells by `(parent hash, study, setting, canonical task ID, immutable arm_id, attempt)`; index membership alone proves no execution. Retain source index digest and receipt identity. Deduplicate the same receipt across smoke/full; include smoke in full analysis only if predeclared and pins unchanged. Qualification-only stays separate. Never conflate conflicting receipts for one cell with a legitimate second attempt; flag for review. For a declared contrast pair only within the same setting, canonical task and author model; keep attempts identifiable, do not pool authors or settings. Keep missing, timeout-with-model, unparsed and infrastructure outcomes distinct, including unmatched sides. This stage defines the index/receipt contract, not a new diff engine.

- Simplest alternative rejected: add all variants to `tasks` and both agents to `agents` in one config. Harbor has no per-agent eligibility edge there. Separate hand-authored full and smoke specs avoid that cross product but let treatment pins and eligibility diverge.

## Risk evidence (read-only, no jobs launched)

| Probe | Observed result and consequence |
|---|---|
| Harbor 0.27.0, `JobConfig.model_fields` and `JobPlan.build_trial_configs` with tasks `release-alpha, release-v0`, agents `nop, oracle`, `n_samples=2` | `tasks` and `agents` are lists, `environment` a single config. Returned all four task/agent combinations twice (8 trials), not two intended combinations twice (4). Splitting before translation matters. |
| RK `33e8481`, parse `examples/specs/nop.yaml` and call `spec_to_job_config(..., job_name='probe', jobs_dir=Path('unscheduled'))` | Returned one `nop` agent, one `hello-world` task and `n_attempts=1`. RK pins Harbor **0.6.6**; the 0.27 probe is separate, not proof that RK runs on 0.27. Keep the pinned translator as the child path; if moving pins, prove attempts/concurrency mapping explicitly rather than passing old fields through. |
| Harbor 0.27.0 `DatasetConfig._filter_task_ids` over `LocalTaskId(path=Path(f'model-{i:03}'))` for `i=1..100` in order | Include `model-05[1-4]`, exclude `model-052`, limit 2 returned `051,053` (IDs prefixed `model-`). Enumerating both arms at attempt 1 produced 200 full cells, 4 filtered cells. Taking only `(alpha,051),(v0,053)` gave 2; verified sparse ⊆ filtered ⊆ full. This exercised the counting rule, **not** an existing RK matrix CLI. |

The first and third probes require an isolated `harbor==0.27.0` Python environment; the second uses the normal RK lock. Neither requires registry access, private images, a solver or a running daemon after dependencies are installed.

Cycle 2 target-version probe: with `uv run --frozen python`, parse the tracked nop example with `trials: 2`, translate to a temporary jobs directory, and `await Job.create(config)` without starting it. Installed Harbor **0.6.6** generated two `hello-world`/`nop` trial configs. This checks actual expansion for a legacy child, not the proposed matrix feature. The 0.27 selector probe above has symmetric eligibility: it cannot detect applying the limit per arm. The asymmetric oracle below can.

## Expected surface and tolerance

Estimated changed lines (additions + deletions): schema, resolver and index under `src/razorback/spec/` 220–340; freeze writer/preview and CLI 80–150; run, translation, ledger, host-policy and receipt integration 160–300; tests and `examples/specs/` fixture 300–480. Allow ~25% variance. Revisit design before changing Harbor pins, building a scheduler or diff engine, or changing legacy semantics. Reuse admission and receipt interfaces where available; do not build a second study registry.

## Acceptance criteria

All criteria are offline. No human quality judgment or live model run is required.

**AC-1 — One registered parent, exact frozen index, isolated children.** Verified by: repeat freeze, compare identities across subsets and revisions, translate each child, and attempt to run a tampered index/child.

**AC-2 — Selection and effective attempts match exactly.** Verified by: compare preview and index against hand-enumerated ordered cells, then inspect actual generated Harbor plans on the target lock, including asymmetric eligibility and sparse pairs.

**AC-3 — Invalid selection never admits compute.** Verified by: invalid CLI cases report the offending selector without a runnable index or any materialization or dispatch.

**AC-4 — Study and host limits constrain every admission.** Verified by: drive run with controlled charges, occupied slots, disk/load and telemetry events across children; observe admitted attempts, running trials and scoped hold reasons.

**AC-5 — Receipt reconciliation preserves the declared comparison.** Verified by: consume frozen indexes and synthetic receipts through the aggregation boundary and compare cell identities, outcome classes and contrast eligibility with an explicit expected table.

## Test plan

- **AC-1:** Freeze full twice byte-stably; smoke shares its parent but not its index digest. Resolve the registration reference. Assert one child/job per selected runnable arm, one agent and pinned release/image per child across distinct task `set_id`s, no Published child. Change a release/image or prompt pin: new parent, original pilot unchanged. Mutate a cell, child or variant after freeze: refuse before launch. Legacy nop remains a single spec.
- **AC-2:** Two arms × 100 tasks × one attempt: expect 200 full, 4 matched (`051,053` per arm), 2 sparse (`alpha:051,v0:053`). Make `051` ineligible for alpha: after shared limit two, expect alpha `053` only and v0 `051,053`, never alpha `054`. Repeat with two attempts and assert multiplicity per variant/agent in each child’s effective `Job.create` trial configs on 0.6.6, not just a YAML count. If the target changes, exercise that version’s actual JobPlan and admission mapping before claiming parity.
- **AC-3:** Unknown subset, arm or explicit task; ineligible explicit pair; duplicate cell; unmatched include; all excluded; zero-limit empty selection. Expect nonzero exit and zero materializer/runner calls, never fallback to full.
- **AC-4:** Consume matrix trial or spend allowance in child one; child two cannot refresh it. Inject retryable failure: no undeclared attempt. Apply stricter host and study limits in both directions, including unrelated occupied host slots, low disk and excessive load. Interleave zeros across distinct arms/routes: no pooled stop; two confirmed consecutive zeros on one route stop that scope. Inject unknown telemetry separately from confirmed effort mismatch and wrong identity; verify unknown never increments zero count or establishes mismatch, required unknown holds, and confirmed mismatch stops further admission for that arm. Confirm in-flight work survives and decisions carry reason/scope.
- **AC-5:** Supply a full index with an absent receipt, repeated smoke receipt, qualification-only run, changed-pin run, multiple authors/settings and timeout-with-model, unparsed and infrastructure receipts. Verify predeclared same-pin smoke contributes once, undeclared smoke and qualification do not contribute; changed revision never joins. Expect missing distinct from the three observed failures and no cross-author/setting, undeclared or substituted pair.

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
- Cycle 2: validation REJECTED (F1 AC-4: provider-only evidence from a supported OPENAI_BASE_URL override falsely stops the next trial; F2 AC-5: malformed verifier output classified as infrastructure instead of unparsed) — correction dispatched to implementation.
- Cycle 1: manager review 2026-12-04 (agent-message e5b9b2da): no architectural objection; incorporate the listed clarifications (see the revision assignment) before the captain's approval. Stage: ideation.

Manager clarification (verbatim):

> Use the matrix index as the single execution/aggregation artifact; link it to the existing preregistration/assignment entry, do not invent a second study manifest. Keep both a subset-independent parent hash and an exact frozen selection/index digest. Aggregate by parent + study/setting + canonical task ID + immutable arm_id + attempt; use receipts to establish which cells actually ran. For diff, pair on same setting/task/author model and the declared contrast; retain missing, timeout-with-model, unparsed and infrastructure outcomes as distinct. Do not pool authors/settings. Deduplicate the same receipt across smoke/full, but include smoke in the full analysis only if predeclared and pins unchanged; qualification-only stays separate. For shared task filters, define and test whether limit is applied globally before each arm eligibility intersection: for matched comparisons one selected ordered list then intersect, never silently fill a missing counterpart with another task. Keep exact sparse pairs sparse. Keep the 0.6.6 vs 0.27 distinction: test the effective generated JobPlan/attempt count with the target Harbor version, not only the YAML or an isolated selector test. No matrix per release: one parent per registered comparison/cohort and setting; v0 and approved alpha are separate arms with separate release/image pins in that parent; same image for the same release across tasks; set_id belongs to the job/task. Changed pins create a new parent revision, never a retroactive migration of a running pilot. Matrix-wide policy: total authorized spend/trial cap across children, declared attempts, no silent retries, strict identity/effort checks, halt further admissions for the affected arm on confirmed effort mismatch. Host policy (shared occupancy, disk, CPU/load) is separate; 2 slots and 5 GB are studfleet-claude values only. Define the two-zero-response counter per arm/route, not across unrelated arms/hosts. Missing telemetry is unknown, not a zero or an effort mismatch; hold admission for review if required. Preserve running trials and record reason/scope. Strictest applicable host/study cap wins.

## Stage Report: ideation (cycle 2)

- DONE: Revise the design in the entity body to incorporate every clarification in the manager review (Feedback Cycles cycle 1); keep the Problem, update Proposed approach, Risk evidence, Expected surface, Acceptance criteria (AC-N with Verified by) and Test plan accordingly.
  The shared-limit asymmetric fixture exposes backfill, the receipt fixture distinguishes selection from execution, and the local 0.6.6 probe observed two generated attempts without starting a trial.
- DONE: No production code; commit the revised entity in the state checkout; leave git clean.
  The revision changes this entity body only; frontmatter and prior stage history are preserved.

### Summary

The matrix index links the existing registration and distinguishes parent identity from exact selection. The five offline criteria cover selection, pinned Harbor expansion, admission and receipt reconciliation; matrix behavior is proposed, not claimed implemented.

State committed locally; push to the HTTPS origin failed because no GitHub credentials were available. The first officer can sync from an authenticated checkout.

## Implementation summary

`rk freeze SPEC --subset NAME [--preview]` uses `spec/matrix.py` for registration, shared selection, ordered cells, parent/index identities and atomic bundle publication. `rk run BUNDLE/matrix.json [--explain]` verifies all children before admission. `spec/matrix_run.py` translates `harbor-local` children and submits individual planned trials through Harbor's queue; `matrix_admission.py` owns one ledger per invocation. `matrix_receipts.from_artifacts` checks source bundles before reconciling receipts. The synthetic BrickBench declaration, inputs and operating instructions are under `examples/specs/arms/`; no pilot registration, private pin or historical receipt was modified.

Compatibility and boundaries (Proposed approach §§3–5 and Risk evidence): the project lock stays **0.6.6**; the 0.28.0 task-schema/lint subprocess is separate. Unknown schema and fields ignored by the older executor refuse freeze. A green Harbor lint is not an RK treatment validation. The modern-version probes establish plan multiplicity, not live runtime compatibility. The first implementation uses sequential jobs/trials with an exclusive host lease and an expiring operator-owned unrelated-occupancy snapshot; slots are ceilings. A reservation limits admissions, not a provider's eventual charge. No new scheduler, provider adapter, live image lookup or diff CLI. Child specs are run only through the index. The run directory retains the index snapshot; preserve the original bundle to verify inputs during aggregation.

## Stage Report: implementation

- DONE: TDD deliverable for the opt-in matrix form in rk freeze: failing tests first, then implementation, then green. `b921d8c` is the red contract (matrix resolver and admission module not present); `69c8129` implements the candidate. `uv run --frozen pytest -q tests/unit/matrix`: 21 passed.
  `git log -2 --oneline` shows the matrix contract tests at `b921d8c` immediately before the implementation at `69c8129`.
- AC-1/2: `test_exact_bundle_and_effective_jobs` freezes full twice, compares exact bytes and subset identities, inspects both actual 0.6.6 `Job.create` plans at two attempts and tampers with three artifact layers. `test_selection` distinguishes 200 full, four shared-filter and two exact cells; backfill after asymmetric eligibility would fail.
- AC-3: invalid named, matched and exact selectors fail in the CLI before bundle creation. `test_revisions_leave_pilot_intact` also refuses direct execution of an otherwise valid child.
- AC-4: `test_run_creates_one_job_per_arm_and_reserves_before_submit` executes Harbor's Job lifecycle with a fake submit boundary: two job results, one receipt, second arm held. Reducer tests distinguish host/study limits, scoped zero streaks, mismatch and unknown; rollout tests distinguish missing logs from confirmed zero.
- AC-5: receipt tests keep qualification and changed revisions out, deduplicate, flag conflicts and preserve unmatched/failure classes; a separately measured author is not paired. Saved output, not generated tokens, establishes timeout-with-model.
- DONE: Implementation summary naming modules, CLI/Harbor surfaces and deviations. Isolated JobPlan probes found **0.27.0 uses `n_attempts`**, while **0.28.0 uses `n_samples`** (passing `n_samples` on 0.27 silently dropped the second attempt). Each version generated two attempts per selected variant, concurrency ceiling one, retries zero. `harbor lint --json` returned `[]` for a separate-verifier task that RK rejects because 0.6.6 would ignore `verifier.environment_mode`.
  `git show --format= --name-only 69c8129` lists the freeze, run, admission and receipt modules named in the implementation summary.
- DONE: Full unit/CLI/translate suite except the two declared base failures; atomic commits and clean code worktree. Supplementary `-m 'not integration'` also collected two unmarked integration cases that require a configured Spacedock plugin directory and Claude credentials; those environment-dependent cases failed, not the matrix suite.
  `git status --porcelain` in the code worktree returned no entries; HEAD remains the tested candidate `69c8129`.

### Summary

Candidate `69c8129`, 22 files and 1,545 changed lines versus 760–1,270 estimated (+22% over the upper estimate, within the stated ~25% tolerance). No paid runs. State is committed locally; this VM's SSH key is not authorized to push to the GitHub origin.

## Stage Report: validation

- DONE: Independent validation from a clean checkout of `69c8129`; reproduced the five verified-by clauses.
  `validation/arms-matrix-freeze-one-job-per-arm.md` records commands, outputs, and standalone offline probes. AC-1/2/3 pass; the locked job and both modern Harbor JobPlan probes passed with two attempts.
- DONE: Write PASS/FAIL per AC with command output, findings and gate decision.
  AC-4 fails on a confirmed mismatch derived from provider-only telemetry; AC-5 fails on a real Harbor reward-parse exception recorded as infrastructure. Both are owned Material findings; recommend REJECTED pending FO disposition.
- DONE: No production code; entity left clean.
  The candidate HEAD remains `69c8129`. Only the path-scoped validation report and this stage record were committed in the state checkout; no frontmatter changed.

### Summary

The 21 matrix tests passed, but two independent queue-to-aggregation checks found user-visible failures. No paid jobs or candidate fixes; the two known base-suite failures remain out of scope. State is local; the SSH origin rejects this VM's key.

## Stage Report: implementation (cycle 2)

- DONE: F1 (AC-4) — distinguish provider evidence from an observed endpoint for direct Codex arms.
  The override regression first failed with `confirmed route mismatch`; at `ae79f75`, the same provider-only rollout holds attempt two for `unknown route` when telemetry is required and admits it when optional.
- DONE: F2 (AC-5) — retain verifier reward parse errors as `unparsed` through aggregation.
  The queue-to-aggregation regression first returned `infrastructure` for nonnumeric `reward.txt`; at `ae79f75`, Harbor's real parser exception produces `unparsed`, while a disk error still produces `infrastructure`.
- DONE: Run the offline suite and check for regressions outside the two known base failures.
  `uv run --frozen pytest -q tests/unit tests/cli tests/translate`: 831 passed; only `test_matrix_specs_carry_query_mode_batch` and `test_rk_research_new_creates_scaffold_tree` failed.

### Summary

Code commit `ae79f75` fixes both findings without changing admission policy, receipt schema requirements, or Harbor pins. The cumulative change is 22 files and 1,642 changed lines versus the 1,270-line upper estimate (+29.3%, above the stated ~25% tolerance); this needs captain-visible design review before gate advancement. State is committed locally; the GitHub SSH origin rejects this VM's key.

## Stage Report: validation (cycle 2)

- DONE: Fresh re-review of the corrected candidate (`ae79f75`): reproduce each AC's Verified by clause from a clean checkout; re-test F1 and F2; full suite.
  All five AC passed. Provider-only evidence admitted attempt two when optional and held it as unknown when required; a real Harbor reward parse exception remained `unparsed` through aggregation, while an I/O error remained `infrastructure`.
- DONE: Rewrite `validation/arms-matrix-freeze-one-job-per-arm.md` as the cycle-2 validation report: PASS/FAIL per AC with command output, findings blocking/non-blocking, gate decision.
  The report records selection/plan comparisons, refusal before compute, admission and reconciliation outcomes; 24 matrix tests passed. The full suite had four failures, each independently reproduced on `fcf23e3`.

### Summary

Technical validation recommends PASSED, with no further code correction. Gate advancement requires captain design review: 1,642 changed lines versus a 1,270 upper estimate (+29.3%, beyond ~25%). State is local; the SSH origin rejects this VM's key.
