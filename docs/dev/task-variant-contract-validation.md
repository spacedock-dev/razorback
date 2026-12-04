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
started: 2026-12-04T21:33:44Z
---

# Task-variant contract: RK consumes and validates manifests

## Problem
Generic: RK does not generate task views; it validates any generator's variant directories against a manifest contract. The public Harbor adapter (harbor-upstream, adapters/brickbench, BrickBench-only) owns brief, questions and verifier scripts; the Studfleet study generator owns guide/deliverable substitutions and writes one manifest.json per task variant. RK must not keep a second prompt generator; it consumes the generator's output by a pinned interface and verifies it.

## Acceptance criteria
- Contract: generator input = canonical BrickBench task + verified release + arm kind; output = variant dir + manifest.json with canonical task id, split, brief sha256, instruction sha256, BrickAgent template commit, guide sha, kit archive sha, image reference and digest, verifier file hashes, run command, substitution counts. RK validation: brief sha equal across arms; everything else equal except guide/image/run; task.toml has artifacts=["/work"] at the TOML root and verifier environment_mode=separate with tests bundled; a broken hash is refused; a manifest missing a field is refused before dispatch. Evaluation questions stay off the author surface. RK stays out of tree w.r.t. Studfleet product (generator lives in the Studfleet repo).

## Test plan
Fixture manifests (valid, missing field, wrong brief sha, artifacts inside [task]) validated in unit tests; replay of the pilot kit-alpha model-051 variant as a worked example.

## Out of scope
Owning the substitutions; rebuilding the public adapter.

## Depends on
Matrix freeze task (consumes the manifest); public adapter commit 5a6d5fc9 (harbor-upstream brickbench-adapter).
