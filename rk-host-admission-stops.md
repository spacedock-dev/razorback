---
title: "rk run: host admission and stop lines from structured trial data (pilot chain inheritance)"
status: ideation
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
started: 2026-12-05T00:40:42Z
---
# rk run: host admission and stop lines from structured trial data (pilot chain inheritance)

## Problem
The DeepSeek pilot chain scripts carry host admission and stop rules that rk must inherit or lose at cutover: a stray host process corrupted five trials; a misplaced artifacts line lost builds; a broken effort parse produced false stops.

## Acceptance criteria
- Booking policy is per host, not a universal default: studfleet-claude = concurrency 2, stop new trials under 5 GB free, refuse when a host-load check fails. Stop lines from structured data only: two consecutive trials with zero model responses stop the run; a session turn_context effort other than the requested one stops the run. Actual effort is captured from turn_context; missing telemetry is recorded as unknown, never as zero (the route reports zero reasoning tokens). Imported timed-out trials keep both the timeout and the saved-artifact state. No silent retries; no automatic replacement of failed or missing trials.

## Test plan
Unit tests on the stop-line reducer over session fixtures (xhigh vs other, missing effort, zero-response streak); disk and load guards tested with mocked stat; pilot run dirs read-only as fixtures.

## Out of scope
Universal concurrency defaults; judge-side decisions.

## Depends on
Matrix freeze task (runs under these rules).
