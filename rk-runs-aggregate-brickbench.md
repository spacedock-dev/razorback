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
started: 2026-12-05T00:40:47Z
---
# rk runs aggregate and diff over Harbor run dirs (BrickBench arms)

## Problem
Per-arm tables (reward, parts, tokens, minutes, turns, timeouts, saved artifacts) are assembled by ad-hoc scripts today; rk's post-Harbor aggregator (runs/aggregate.py: manifest, summary, events, per_trial_outcomes) should read the BrickBench pilot run dirs and diff arms per task.

## Acceptance criteria
- `rk runs aggregate` over a Harbor jobs dir writes manifest.json, summary.json, per_trial_outcomes.json with canonical task ID and arm as strata (pilot run dirs on studfleet-claude used read-only as fixtures); `rk runs diff` pairs arms per task with both sides' validity and token/time totals; timed-out trials show timeout and saved-artifact state; cost from token counts × list price with cost source recorded. Cross-link the existing gn paired diff and bc task identity strata tasks rather than duplicating them.

## Test plan
Replay over pilot-kit-alpha-* and pilot-kit-v0-* run dirs copied as fixtures; compare aggregate output with the hand-assembled per-trial numbers in the ENTRY files.

## Out of scope
Judge-side ELO/VQA; changing the pilot's run dirs.

## Depends on
Admission/stops task (defines the imported states); related gn, bc tasks.
