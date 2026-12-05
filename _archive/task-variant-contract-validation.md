---
title: "Task-variant contract: RK consumes and validates generator manifests (first consumer: the BrickBench study generator)"
status: done
source: "CL/Deputy 2026-12-04: Harbor spike owner as RK FO for BrickBench-facing work; manager terms (agent-message 20a96d35); decision authoring-release-and-run-path.md @ Studfleet 5ce83a49"
id: ydjrh5t8af8vw7eqd4ttq183
gates:
    version: 1
    records:
        - id: gate:ydjrh5t8af8vw7eqd4ttq183:backlog
          stage: backlog
          attempts:
            - id: gate-attempt:ydjrh5t8af8vw7eqd4ttq183-backlog-1
              briefing:
                id: briefing:ydjrh5t8af8vw7eqd4ttq183:backlog:attempt-1:revision-1
                digest: sha256:3f361c32e38fed6baf11dfdfb867d13f39b35dfc3b091eb75e6c3f6f78d98d1b
                room-ref: '@review/backlog/briefing-1'
              resolution:
                type: Resolution
                id: resolution:spacedock:ydjrh5t8af8vw7eqd4ttq183:backlog:1
                briefing: briefing:ydjrh5t8af8vw7eqd4ttq183:backlog:attempt-1:revision-1
                by: person:captain
                at: "2026-12-04T21:33:39.596777581Z"
                decision: approve
                reason: 'CL in chat: ''proceed'' (approve the four RK tasks into ideation, contract first)'
              application:
                target-stage: ideation
                state: consumed
        - id: gate:ydjrh5t8af8vw7eqd4ttq183:ideation
          stage: ideation
          attempts:
            - id: gate-attempt:ydjrh5t8af8vw7eqd4ttq183-ideation-1
              briefing:
                id: briefing:ydjrh5t8af8vw7eqd4ttq183:ideation:attempt-1:revision-1
                digest: sha256:fd5984c1b528a867731369e2480a6b9e539e8a2727b8f0f99bcb6e1657ec0b17
                room-ref: '@review/ideation/briefing-1'
              withdrawal:
                by: agent:first-officer
                at: "2026-12-04T21:43:44.785395318Z"
                reason: 'report-incomplete: stage report lacks a ''## Acceptance criteria'' section (merged with the test plan); AC scan cannot bind evidence'
            - id: gate-attempt:ydjrh5t8af8vw7eqd4ttq183-ideation-2
              briefing:
                id: briefing:ydjrh5t8af8vw7eqd4ttq183:ideation:attempt-2:revision-1
                digest: sha256:1007d06cb20b8622f84062137c40f3ccca157f7df785a934c40b37b109273e3e
                room-ref: '@review/ideation/briefing-2'
              withdrawal:
                by: agent:first-officer
                at: "2026-12-04T22:19:08.865207842Z"
                reason: review feedback from the Studfleet manager (e5b9b2da) requires design changes before approval; revision dispatched
            - id: gate-attempt:ydjrh5t8af8vw7eqd4ttq183-ideation-3
              briefing:
                id: briefing:ydjrh5t8af8vw7eqd4ttq183:ideation:attempt-3:revision-1
                digest: sha256:f86b2c6e8582eb6258f776a267ed55c880d412454c196a33b6431ee5dfbac51b
                room-ref: '@review/ideation/briefing-3'
              resolution:
                type: Resolution
                id: resolution:spacedock:ydjrh5t8af8vw7eqd4ttq183:ideation:3
                briefing: briefing:ydjrh5t8af8vw7eqd4ttq183:ideation:attempt-3:revision-1
                by: person:captain
                at: "2026-12-04T23:10:21.256038564Z"
                decision: approve
                reason: 'CL in chat: ''approve'' (both revised ideation designs; 0.28 constraints to be attached as implementation scope notes)'
              application:
                target-stage: implementation
                state: consumed
        - id: gate:ydjrh5t8af8vw7eqd4ttq183:validation
          stage: validation
          attempts:
            - id: gate-attempt:ydjrh5t8af8vw7eqd4ttq183-validation-1
              briefing:
                id: briefing:ydjrh5t8af8vw7eqd4ttq183:validation:attempt-1:revision-1
                digest: sha256:399489be0f6a43537e3ae79de37e545341afd3d73b5dedfef1f0a4441d8e124e
                room-ref: '@review/validation/briefing-1'
              resolution:
                type: Resolution
                id: resolution:spacedock:ydjrh5t8af8vw7eqd4ttq183:validation:1
                briefing: briefing:ydjrh5t8af8vw7eqd4ttq183:validation:attempt-1:revision-1
                by: person:captain
                at: "2026-12-05T00:30:39.960463482Z"
                decision: approve
                reason: 'CL in chat: ''approve both'' (validation gates, cycle 2, fresh re-reviews PASSED)'
              application:
                target-stage: done
                state: consumed
started: 2026-12-04T21:33:44Z
worktree: /home/exedev/razorback-refit/.worktrees/spacedock-ensign-task-variant-contract-validation
mod-block:
verdict: PASSED
completed: 2026-12-05T00:32:34Z
pr: "local-merge fc81eab (CL 2026-12-05: merge locally, no PR)"
archived: 2026-12-05T00:40:21Z
---

# Task-variant contract: RK consumes and validates manifests

## Problem

A kit change legitimately changes `instruction.md`; a different task brief or verifier invalidates a comparison. Hashing the whole directory cannot distinguish the two. Nor does a valid file hash mean Harbor will collect `/work`: Harbor ignores `artifacts` under `[task]`. RK needs to refuse an invalid generated view before it becomes runnable, without taking ownership of prompt generation.

**Authority:** Studfleet `5ce83a49`, `docs/dev/design-notes/authoring-release-and-run-path.md` §2; public adapter `harbor-upstream` `5a6d5fc9`; RK pilot base `local/glm54-docker-pilot@33e8481`. RK reference `9dba619` is a prototype, not an accepted contract: it permits a tag-only image match and compares reported brief hashes, not brief bytes. The arm-matrix task consumes this validator, not vice versa.

## Proposed approach

Studfleet extends its private task generator to write one `manifest.json` per variant; only its generator changes the prompt. RK reads manifests. One offline API, `validate(variant_dirs, trusted_inputs)`, backs `rk variant validate --trusted-inputs BUNDLE DIR...`. The caller supplies the independent bundle from a trusted source. Resolve its pinned records locally and hash their actual bytes; missing, unresolved or mismatched pins are errors. Never use an adjacent variant to establish an expected value. No Docker, registry, generator, Harbor submission or network lookup.

**Small v1 contract.** Require a schema version and the following identities/evidence:

- `arm_id` is the immutable ENTRY ID resolved in the bundle, not a display name. Key a task by `(split, canonical_task_id)`; match its basename and Harbor task-name suffix to the ID. Reject duplicate arm/task keys. Pin a resolvable task-catalog revision **and** digest. Its canonical BrickAgent task sheet/template supplies the brief, named slots, template revision, verifier questions and effective stock selection. Record the question-graph digest on the verifier side only; record effective `set_id` and `inventory_sha256` together (both explicitly null for no set). Never fetch or depend on BrickBench-Runs here. `BrickBench-Runs@feecb33` belongs to the study/analysis adapter for the Published player only. Report source disagreement as drift; do not substitute one source for another.
- Record `release_version`, `release_manifest_sha256`, `author_platform` (e.g. `linux/amd64`) and immutable `final_image_digest` separately. Bind the ENTRY to that release and the selected platform's final image, not an index, base or tag. Resolve kit, guide, checker, hull, renderer and base pins from the release manifest; do not duplicate its bill of materials. The run command is an argv array of strings: compare argument boundaries and bytes to the approved command, never execute or shell-split it.
- Record raw-byte SHA-256 for the brief and whole final instruction, the brief range, named substitution ranges/counts and the full verifier path → SHA-256 map. Check exact instruction bytes: the brief slice must equal the pinned brief; ordered, in-bounds, non-overlapping replacement spans must match approved values and slot counts (including the deliverable); all intervening, leading and trailing bytes must equal the pinned template literals. No newline normalization. Check types, digest syntax, confined unambiguous paths and expected files, including additions and omissions.
- Parse raw TOML and the pinned Harbor schema: root `artifacts = ["/work"]`, no `[task].artifacts`, separate verifier, digest-qualified author image for the selected platform. Compare the actual recursive `tests/` file map to both the manifest and the independent expected map, including `tests/Dockerfile`, its approved COPY rules and pinned helpers. Compare the verifier question graph to the canonical pin; exclude questions and verifier files from declared author inputs/context. This checks the generated task layout, not private image layers.
- Compare arms for the **same task key** against the independent catalog: brief, template, questions, effective inventory and verifier must agree. Only approved arm/release substitutions may differ. A release/platform must resolve to the same final image across tasks; changing stock does not change that image. Return keyed identities and field-level discrepancies; reject the group on structural error. Ordinary Harbor tasks are unaffected.

**Result and handoff.** `manifest_matches_pins` is decidable offline. `image_contents_attested` is unknown without a trusted build/inspection receipt binding the exact final platform image digest; a receipt for another digest supplies no evidence. Structural success is a valid offline result (CLI zero), not dispatch authorization. Report release qualification separately. Missing/null final digest, failed qualification or unknown attestation never yields a runnable handoff; qualification failure is not erased by matching bytes. Freeze/admission consumers must fail closed and apply their other gates; this validator never submits a job.

**Simplest alternative rejected:** matching neighboring manifests lets both arms share a false brief or omit the same helper; comparing entire instructions instead forbids legitimate kit substitutions.

## Risk evidence: historical pilot is a negative replay

Read-only Python probe on Studfleet `5ce83a49` paths `experiments/brickbench-harness-comparison/harbor/tasks/{tasks-studfleet-kit,tasks-studfleet-kit-v0}/model-051`. Parsed TOML with `tomllib`; parsed this deliberately partial hand-written JSON witness with `json.loads` (not generator output or a valid v1 manifest):

```json
{"canonical_task_id":"model-051","split":"model","instruction_sha256":"c159651548a85c0ce04f2f53c368ac6753b8d0fe4acad5767f9828be73330ac4","verifier":{"tests/test.sh":"45862647a44638ecc7911ecefff00e79f80f359fef30bb2be05bfccd009604d7"}}
```

Compared each field above to the directory basename, parsed metadata and SHA-256 of the raw named files. Alpha matched both file hashes; v0 matched `tests/test.sh` but not the instruction. Replacing the instruction digest with 64 zeros in memory failed the comparison. The second line of each instruction (without terminator) was the same 244 bytes, SHA-256 `1b5e7f63f995ff089c2b8cc486b18148eae8749f5919aef98c87ce318f29b69a`; this locates the candidate brief for this example only, not a general parsing rule. Both had the correct root artifacts but no verifier environment mode and only a tag for the author image. Enumerating regular files recursively under `tests/` found 29 in alpha vs 4 in v0. Checking `test.sh` alone would miss that difference. Neither historical directory qualifies for admission; never invent missing digests or patch the pilot. No container started.

A second negative fixture is the manager-identified alpha.3 **draft**, not a release to admit. Preserve the null final image digest and unsuccessful qualification in its offline replay; do not fill the field with a tag, base digest or a later release. Test each disqualifier independently as well as together.

## Expected surface and tolerance

Estimated RK implementation: `src/razorback/task_variant/` (types, bundle resolution, structural/group checks and result, 200–320 lines); `src/razorback/cli/{task_variant,__init__}.py` (25–50); contract docs (40–70); `tests/task_variant/` including synthetic fixtures (140–230). Total 405–670 changed lines, ±25%. The private manifest writer is a Studfleet dependency, not an RK deliverable. No generator, image inspector, Published adapter, scoring, matrix wiring or live trial in this change.

## Acceptance criteria

All criteria are offline. No interactive AC.

**AC-1 — The explicit trust input determines identity and comparability without external services.**

Verified by: run the CLI network-disabled on two ENTRY IDs with identical display names, a shared task key and approved differences. Check the returned IDs and structural success. Omit the bundle, corrupt the catalog bytes, duplicate an ENTRY/task key, or change the brief in both neighbors and rehash them: each refuses with the offending key/field. Distinct splits must not alias.

**AC-2 — Only canonical task bytes and authorized substitutions pass.**

Verified by: use a multiline brief, repeated slot and a deliverable slot. Mutate a literal, brief byte, range boundary/order, count, final digest or argv boundary; recompute producer hashes where applicable. Each fails. Change the verifier question graph or effective set/inventory on both arms against the same trusted catalog; expect drift, not fallback. Test both explicit null/null and a bound set; reject half-null or omitted fields.

**AC-3 — The Harbor view preserves collection, verifier isolation and release identity.**

Verified by: reject misplaced artifacts, shared verifier, extra/missing/escaping files, changed `tests/Dockerfile` or helper, or question material in author context. Against independently pinned release bytes reject a changed version/manifest SHA, tag-only image, wrong platform or final digest, and inconsistent digest for one release/platform across tasks. Reject missing required fields and unsupported versions.

**AC-4 — Offline validation reports evidence without granting permission to dispatch.**

Verified by: assert structural success with unknown attestation and a non-runnable handoff when no receipt exists; wrong-digest receipt cannot upgrade it. Only a trusted receipt for the exact digest establishes attestation. Replay the alpha.3 draft and isolate null digest versus failed qualification: neither is runnable, even with otherwise matching inputs. The historical pilot-shaped negative still fails structural checks.

## Test plan

Run `uv run pytest tests/task_variant` using checked-in synthetic catalog, ENTRY records, release bytes, optional receipts and two task views. Pin expected bytes independently of the variant writer. Exercise AC-1 via the real CLI with `--trusted-inputs`; mutate one input per case for AC-2/3, checking refusal reason through the API and representative CLI exits. For AC-4 assert the individual report fields and eligibility, not just process status. Include pilot-shaped and alpha.3 draft cases without private assets; no Studfleet checkout, BrickBench-Runs, network, image pull or inference required.

## Stage Report: ideation

- DONE: Design in the entity body: Problem, Proposed approach (simplest alternative rejected), Risk evidence, Expected surface and tolerance, ACs with Verified-by clauses, Test plan; cite the Studfleet decision and RK base.
  The proposal distinguishes full instruction integrity from canonical brief equality and identifies the producer agreement needed before implementation.
- DONE: Record the probe evidence in the entity (what was exercised, what it showed) so the gate can judge the approach; no production code, no commits outside the state.
  Read-only alpha/v0 replay matched the hand-written alpha hashes, rejected a substituted digest, and exposed historical verifier and image limitations.
- DONE: Leave the entity clean (git status) with the design committed on main via the stage report.
  Path-scoped entity-only stage commit; no pilot files changed.

### Summary

RK validates generated views and their trusted inputs; Studfleet remains the only prompt generator. The pilot demonstrates why checking a tag, a reported brief hash or just the verifier entry point is insufficient.

### Feedback Cycles
- Cycle 3: validation REJECTED (F1 different author time budgets certified comparable; F2 malformed image reference accepted) — correction dispatched to implementation.
- Cycle 2: stage-report format — DONE items must read '- DONE: <text>'; the AC citation goes inside the text (FO, 2026-12-04).
- Cycle 1: manager review 2026-12-04 (agent-message e5b9b2da): no architectural objection; incorporate the listed clarifications (see the revision assignment) before the captain's approval. Stage: ideation.

Manager review (agent-message e5b9b2da), verbatim:

> Keep v1 small. Use arm_id = immutable ENTRY ID (separate from display name), (split, canonical_task_id), a resolvable trusted task-catalog revision+digest, question-graph digest (verifier side only), effective set_id and inventory SHA or explicit null/null, and run command as an argv array. Separate release_version, release_manifest_sha256, author_platform (e.g. linux/amd64), and immutable final platform image digest. Reference the release manifest for kit/guide/checker/hull/renderer/base pins; do not duplicate its bill of materials. Keep the exact instruction/template/byte-span checks and expected verifier file map including tests/Dockerfile. Provide an explicit CLI input for the independent trust bundle (--trusted-inputs or a digest-bound frozen parent reference); never derive expected values solely from a variant neighbor. Distinguish manifest_matches_pins (decidable offline) from image_contents_attested (unknown unless a trusted build/inspection receipt binds that exact digest). Offline structural success is valid; unknown is not permission to dispatch. A draft with null final_image_digest or failed qualification is non-runnable; the alpha.3 draft is a concrete negative fixture, not a release to admit. The manifest writer is owned on the Studfleet side (extends the private generator); RK validates only. Canonical pinned BrickAgent task sheet/template is the authority for brief/questions; do NOT fetch or depend on BrickBench-Runs during offline validation; BrickBench-Runs@feecb33 is bound in the study/analysis adapter for the Published player only; if sources disagree, surface drift rather than substituting.

## Stage Report: ideation (cycle 2)

- DONE: Revise the design in the entity body to incorporate every clarification in the manager review (Feedback Cycles cycle 1); keep the Problem, update Proposed approach, Risk evidence, Expected surface, Acceptance criteria (AC-N with Verified by) and Test plan accordingly.
  AC-1–4 separate canonical identity, exact bytes, Harbor layout and release evidence. The alpha.3 draft is a negative fixture.
- DONE: No production code; commit the revised entity in the state checkout; leave git clean.
  Entity-only revision on the split-root state branch; the tests above are planned implementation proofs, not claimed implementation results.

### Summary

Studfleet writes manifests; RK validates them against an explicit independent bundle. Matching pins proves structural consistency, not image contents or dispatch eligibility. The state revision is committed locally; push to `origin` failed because HTTPS credentials are unavailable.

## Implementation summary

`f1ff668` (red) and `f9e6720` (green), branch `task-variant-contract-validation`. `razorback.task_variant.records` defines strict v1 wire records; `contract.validate(variant_dirs, trusted_inputs)` checks independent pins, exact template/brief/slot bytes, argv, confined verifier files, group identity and distinct evidence; `harbor` checks raw TOML and the real **Harbor 0.28.0** `TaskConfig` for schema `1.4`. `razorback.cli.task_variant` adds `rk variant validate --trusted-inputs BUNDLE DIR...`. `docs/task-variant-v1.md` documents the wire format, offline prerequisite and exit semantics.

Scope choices against Proposed approach: the schema probe runs via a separately cached, version-pinned `uv tool run --offline` so normal RK 0.6.6 tasks remain unaffected (§ Result and handoff; AC-3). Without the tool or with an unsupported schema it refuses rather than claiming success. The initial v1 author view allows instruction-only, image-only, single-step inputs; unmodeled context settings are refused. Exact trusted `tests/Dockerfile` bytes bind approved COPY rules rather than inventing a general-purpose Dockerfile interpreter. This is not a Studfleet writer or an image inspection tool. Synthetic pilot-shaped/draft negatives reproduce the documented disqualifiers, not private releases. Net surface 10 files / +836 vs 405–670 ±25% (within upper tolerance); extra surface is mostly mutation tests and explicit wire type checks.

## Stage Report: implementation

- DONE: AC-1 — `unshare -Urn env UV_OFFLINE=true uv run --frozen pytest -q tests/task_variant -k 'cli_and_harbor_lint or distinct_split_and_bound_stock'` → `2 passed, 37 deselected in 14.70s`. The CLI returns distinct ENTRY IDs for valid neighbors, rejects a missing trust bundle, and rejects rehashed brief drift that Harbor lint accepts. Distinct splits do not alias.
- DONE: AC-2, AC-3 — `unshare -Urn env UV_OFFLINE=true uv run --frozen pytest -q tests/task_variant -k 'manifest_claims or actual_view or catalog_question_graph or release_platform or schema_tool or ambiguous_verifier'` → `31 passed, 8 deselected in 23.78s`. These mutations check refusal of noncanonical task bytes, substitution or argv drift, verifier and layout violations, and inconsistent release identity. An unavailable Harbor schema tool cannot produce a structural pass.
- DONE: AC-4 — `unshare -Urn env UV_OFFLINE=true uv run --frozen pytest -q tests/task_variant -k evidence_not_admission` → `6 passed, 33 deselected in 8.09s`. Only an exact-digest receipt establishes attestation; a null digest fails structural validation, failed qualification is reported separately, and no case authorizes dispatch.

### Summary

Ready for validation against AC-1–4. The state checkout is committed locally; origin SSH authentication is unavailable on this VM (`Permission denied (publickey)`).

## Stage Report: implementation (cycle 3)

- DONE: Reproduce F1 and F2 with failing tests first.
  On `f9e6720`, the one-arm `agent-budget` and `image-scheme` mutations both failed at `assert not r["manifest_matches_pins"]`: the unchanged bundle certified both invalid views.
- DONE: Refuse unapproved time budgets (F1, AC-1).
  `2144aa9` removes agent, verifier and build timeout overrides from the v1 allowlist; setting only entry-A's deadline to one second now refuses the group without using entry-B as the authority.
- DONE: Validate the repository reference and exact digest (F2, AC-3).
  `2144aa9` rejects `https://badimage` with the correct digest suffix; the positive registry/port/path/tag case with that same digest passes. The existing tag-only case remains a refusal.
- DONE: Run offline acceptance tests and the full suite.
  `unshare -Urn env UV_OFFLINE=true uv run --frozen pytest -q tests/task_variant`: 42 passed. `uv run --frozen pytest`: 915 passed, 12 skipped, 4 failed: the two known matrix/scaffold failures and the same base-reproduced integration failures (missing Spacedock plugin path and Claude credentials) documented in the validation report.

### Summary

Both false successes are corrected in `2144aa9`; no acceptance criterion changed. Cumulative surface is 10 files, +860/−0 versus the 670-line estimate (+28.4%, above the 25% tolerance); this needs captain-visible design review before gate advancement. State sync is local only: origin denies SSH public-key authentication.
