---
title: "Matrix freeze/run: route through the registered Harbor executor (0.27.0@fc5ab8e) instead of the hard-coded 0.6.6"
status: ideation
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
started: 2026-12-05T01:20:23Z
---

# Matrix executor pin

## Problem
`src/razorback/spec/matrix.py` pins `EXECUTOR = "0.6.6"` and `LINTER = "0.28.0"`. The registered executor for BrickBench studies is Harbor 0.27.0@fc5ab8e (a pinned uv tool on the hosts), whose task schema (`[task] version`, separate-verifier semantics, `artifacts` at the TOML root) the pilot's task variants carry. A real `rk freeze` of those variants fails with "executor 0.6.6 does not support … task.version … extra_forbidden", so the new run path cannot launch the registered study; running under 0.6.6 or falling back to the chain scripts is prohibited.

## Proposed approach
Make the executor an explicit, versioned input of the matrix spec (default = the registered executor revision), resolved to a concrete Harbor binary/uv tool on the host and verified before freeze (schema probe against that exact version); keep the linter pin separate and recorded. Simplest alternative rejected: editing the constant to 0.27.0 — it would hide the version dependency and break the 0.6.6 tasks that still exist.

## Risk evidence
Read-only probe done (plan friction log, item 6): freeze under 0.6.6 refuses the pilot variants; preview counts are unaffected. Exercise: a throwaway freeze of the stand-in spec against the 0.27.0 uv tool must succeed and `rk run --explain` must translate with separate-verifier semantics and no dispatch.

## Expected surface and tolerance
Estimate: +80–150 lines across `spec/matrix.py`, `matrix_harbor_check.py`, the spec schema and tests. Semantics: none for Harbor; the matrix bundle records the executor revision.

## Acceptance criteria
**AC-1 — The executor is a recorded spec input.** Verified by: a matrix spec without an executor field freezes against the registered default, and the bundle records the executor revision and binary identity.
**AC-2 — Pilot-shaped variants freeze under the registered executor.** Verified by: the plan's stand-in spec freezes without the task.version error; `rk run --explain` shows one JobConfig per arm with separate verifier and root artifacts, and dispatches nothing.
**AC-3 — A mismatched executor refuses before compute.** Verified by: pointing the spec at an executor that lacks the task schema refuses with the named field, exit 10, no bundle.
**AC-4 — 0.6.6 tasks still work.** Verified by: the existing unit suite for single-arm freeze/translate passes unchanged.

## Test plan
Unit tests with a fake executor probe; one offline freeze/explain against the 0.27.0 uv tool on the host; no paid run.

## Out of scope
Changing Harbor; chain-script fallback; the canary itself.

## Depends on
Arms matrix freeze (merged 67ec80d); the parent plan's live run.

### Feedback Cycles
- Cycle 1: CL 2026-12-05 — register Harbor 0.28.0 as the executor (not 0.27.0); the pilot baseline ran on 0.27.0@fc5ab8e, recorded as a methodology note on the new parent; a1 stopped, a2 dispatched with the corrected scope.
