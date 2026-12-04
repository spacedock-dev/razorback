---
title: "rk run: host admission and stop lines from structured trial data (pilot chain inheritance)"
status: backlog
source: "CL/Deputy 2026-12-04: Harbor spike owner as RK FO for BrickBench-facing work; manager terms (agent-message 20a96d35); decision authoring-release-and-run-path.md @ Studfleet 5ce83a49"
id: fw41c4dq01b02vb5fcts808z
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
