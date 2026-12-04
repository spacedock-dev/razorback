---
title: "Task-variant contract: RK consumes and validates generator manifests (first consumer: the BrickBench study generator)"
status: ideation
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
started: 2026-12-04T21:33:44Z
---

# Task-variant contract: RK consumes and validates manifests

## Problem

A kit change legitimately changes `instruction.md`; a different task brief or verifier invalidates a comparison. Hashing the whole directory cannot distinguish the two. Nor does a valid file hash mean Harbor will collect `/work`: Harbor ignores `artifacts` under `[task]`. RK needs to refuse an invalid generated view before it becomes runnable, without taking ownership of prompt generation.

**Authority:** Studfleet `5ce83a49`, `docs/dev/design-notes/authoring-release-and-run-path.md` §2; public adapter `harbor-upstream` `5a6d5fc9`; RK pilot base `local/glm54-docker-pilot@33e8481`. RK reference `9dba619` is a prototype, not an accepted contract: it permits a tag-only image match and compares reported brief hashes, not brief bytes. The arm-matrix task consumes this validator, not vice versa.

## Proposed approach

- Provide one offline `validate(variant_dirs, trusted_inputs)` entry point and a thin `rk variant validate` CLI. Return validated identities or per-arm/task/field refusals; no Docker, Harbor submission, registry lookup or generator execution. Matrix freeze calls the same entry point on the selected group before writing runnable jobs. Existing ordinary Harbor tasks are not implicitly enrolled.
- Pin a versioned `manifest.json` format with canonical task ID, split, arm, brief and final instruction SHA-256, template commit, guide and kit archive SHA-256, release version + manifest SHA, image reference + platform digest, verifier relative-path → SHA-256 map, run command, and named substitution counts. Require typed non-empty fields, valid digests and expected counts (including the deliverable); reject unknown schema versions, ambiguous paths, symlinks escaping the root and missing or extra verifier files. Match directory basename and final component of Harbor task name to canonical ID. Commands are data, never executed.
- Compare to independent inputs: a pinned canonical record supplies exact brief bytes, template identity and expected verifier inventory; a verified release supplies guide/archive, command and prebuilt platform-image identity. For v1 request byte ranges from the generator for the brief and named replacement regions. Verify the brief slice against the canonical bytes; check ordered non-overlapping replacements against approved release values and compare untouched literal spans to the pinned template projection. Require the count per slot to match that projection. This checks actual differences without teaching RK how to generate a BrickBench prompt. The producer and consumer must agree on byte ranges and trusted projection at the gate; hashes or counts asserted by the same manifest alone are not evidence. No implicit line-ending conversion.
- Parse raw TOML for key placement and load the pinned Harbor task schema for effective settings. Require root `artifacts = ["/work"]`, no `[task].artifacts`, separate verifier, and exact digest-qualified author image. Match the entire `tests/` inventory including the verifier Dockerfile to the approved bundled verifier (known COPY rules and dependency pins); don't try to interpret arbitrary Dockerfiles. Author inputs are limited to approved instruction spans and release author context; keep verifier files and questions out of those inputs. Private host image/layer attestation and proof an ended trial actually yielded `/work` belong to release qualification/admission, not this offline check.
- Group by canonical ID across selected arms: split, brief, template, questions identity and verifier inventory are invariant. Only declared release kit/guide, digest-bound image, run command, and their verified instruction substitutions may differ (workflow seal is arm metadata where assigned). Same release/platform must resolve to the same author image across tasks. Refuse the group on any mismatch. Do not copy Studfleet scripts, questions, private assets or kit archives into RK.

**Simplest alternative rejected:** accept producer-declared hashes and compare just the two `brief_sha256` strings. Two arms can agree on the same false digest, omit the same verifier helper or keep a mutable image tag. Conversely, requiring identical full instructions would reject honest kit changes.

## Risk evidence: historical pilot is a negative replay

Read-only Python probe on Studfleet `5ce83a49` paths `experiments/brickbench-harness-comparison/harbor/tasks/{tasks-studfleet-kit,tasks-studfleet-kit-v0}/model-051`. Parsed TOML with `tomllib`; parsed this deliberately partial hand-written JSON witness with `json.loads` (not generator output or a valid v1 manifest):

```json
{"canonical_task_id":"model-051","split":"model","instruction_sha256":"c159651548a85c0ce04f2f53c368ac6753b8d0fe4acad5767f9828be73330ac4","verifier":{"tests/test.sh":"45862647a44638ecc7911ecefff00e79f80f359fef30bb2be05bfccd009604d7"}}
```

Compared each field above to the directory basename, parsed metadata and SHA-256 of the raw named files. Alpha matched both file hashes; v0 matched `tests/test.sh` but not the instruction. Replacing the instruction digest with 64 zeros in memory failed the comparison. The second line of each instruction (without terminator) was the same 244 bytes, SHA-256 `1b5e7f63f995ff089c2b8cc486b18148eae8749f5919aef98c87ce318f29b69a`; this locates the candidate brief for this example only, not a general parsing rule. Both had the correct root artifacts but no verifier environment mode and only a tag for the author image. Enumerating regular files recursively under `tests/` found 29 in alpha vs 4 in v0. Checking `test.sh` alone would miss that difference. Neither historical directory qualifies for admission; never invent missing digests or patch the pilot. No container started.

## Expected surface and tolerance

Estimated 5–8 implementation paths: `src/razorback/task_variant/` (schema, single/group checks, ~200–320 lines); `src/razorback/cli/{task_variant,__init__}.py` (~25–50); contract documentation (~40–70); focused tests plus tiny synthetic fixture builder (~140–230). Target ~405–670 added/changed lines, ±25%; revisit scope before adding a Dockerfile interpreter, generator or external service. No change to scoring, Harbor, historical records or existing spec semantics. Matrix wiring and live trial collection remain separate deliverables.

## Acceptance criteria

All criteria are **offline**. No interactive AC or paid run for this entity.

**AC-1 — A valid pair with the same brief/verifier and different approved kit/image/run substitutions validates as one comparable group.**

Verified by: CLI exits zero and returns both canonical/arm identities; use a multiline brief so a second-line heuristic cannot pass.

**AC-2 — Invalid or incomplete variants cannot produce a validated group.**

Verified by: omit each required field, supply wrong type/version/count, change one instruction byte, change the brief and update *both* declared digests, and replace a literal outside the declared spans. Assert nonzero status and field-specific refusals even when both manifests agree. Exercise path escapes and empty/partial verifier maps.

**AC-3 — No wrong-image, uncollected-artifact or unbundled/shared verifier task passes offline validation.**

Verified by: move artifacts under `[task]`, omit separate mode, substitute a tag or different platform digest, change/remove an approved COPY rule or helper, or move question material into the author context. Each mutation fails the API and representative CLI cases; no Docker or dispatch required.

**AC-4 — Individually well-formed arms cannot silently substitute different common inputs.**

Verified by: compare a pair with divergent trusted task revisions (split/template/verifier) for the same ID, and a set with inconsistent image identity for one release/platform. Refuse the batch; allow differences only at approved slots. Replay the pilot-shaped negative with its tag/missing mode using synthetic bytes; the pinned historical observation above is the worked external example, not a green fixture.

## Test plan

Use a checked-in, synthetic two-arm fixture with independently pinned canonical/release values and byte-exact expected outputs; do not require the external pilot checkout for CI. Run `uv run pytest tests/task_variant` and invoke the CLI on fixture directories.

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
- Cycle 1: manager review 2026-12-04 (agent-message e5b9b2da): no architectural objection; incorporate the listed clarifications (see the revision assignment) before the captain's approval. Stage: ideation.
