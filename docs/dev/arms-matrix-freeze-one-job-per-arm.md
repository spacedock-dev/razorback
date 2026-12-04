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
started: 2026-12-04T21:33:44Z
---
# Arms: rk freeze expands arms into one Harbor job per arm (matrix and named subsets)

## Problem
Generic: any study whose arms differ in task variant (image, prompt), not only in agent or model. Harbor 0.27.0@fc5ab8e crosses tasks × agents with one job-level environment (job_plan.py:145–173), so arms that differ in image or prompt need their own task variant and their own JobConfig; the Studfleet decision (authoring-release-and-run-path.md @ 5ce83a49) is one job per runnable arm with named smoke subsets. Today rk builds one JobConfig with one agent (translate.py on local/glm54-docker-pilot@33e8481).

## Acceptance criteria
- An arm = model/route, requested effort, agent kind, release version+SHA, eligible tasks, attempts. `rk freeze` expands `arms:` into one frozen spec per arm plus a matrix index; `rk run` consumes the index under one concurrency/budget limit; no implicit task × wrong-release combination. Each arm's task variant binds its image by digest (one private image per kit release, reused across tasks) and its prompt hashes. Published builds are a dataset player and schedule zero trials. Receipts keep (study, setting, canonical task ID, arm, attempt). First acceptance: one matrix, 2 arms × 100 tasks × 1 attempt; dry preview shows 200 cells, 4 for both arms × 2 selected tasks, 2 for an explicit sparse pair; an invalid or empty selector refuses before any dispatch. Harbor include globs → exclude → limit apply to canonical IDs before materialization. No separate smoke matrix.

## Test plan
Unit tests on freeze expansion and the index (no Harbor dispatch); dry preview counts 200/4/2 and refusal cases; a fixture spec in examples/specs/.

## Out of scope
Agent binary or image building; paid runs; changing Harbor.

## Depends on
Studfleet decision authoring-release-and-run-path.md @ 5ce83a49; RK base 33e8481. Related: bc task identity strata (receipts), gn paired diff.
