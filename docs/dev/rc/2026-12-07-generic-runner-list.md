# RK release candidate: generic runner only (CL 3b668ec2, 2026-12-07)

Branch `rc/generic-runner-2026-12-07`, parent `5436dc1` (current main lineage). Owner: Harbor FO. Status: candidate; no main write, push, tag, release or deployed pin change without the separate approvals.

## Moved (code destination: studfleet-main, commit `2dbddf0c`, `tools/rk-ops`)
| From RK | To | Tests |
|---|---|---|
| `src/razorback/cli/status.py` (`rk status`, `rk status watchdog`) | `studfleet-main/tools/rk-ops/src/rk_ops/status.py` | `test_cli_status.py`, `test_cli_watchdog_observation.py` moved; 11 passed in the destination |

Studfleet-specific operations code and the watchdog are no longer part of RK.

## Deleted (dead machinery; not transplanted)
| Item | Why |
|---|---|
| `src/razorback/_legacy/` (v1 holding tank: legacy CLI spec/validate, observers/channel drainer, runtime reconcile, DAB prepare/reset/verify/aggregate, compat harbor_0_6_6, manifest, legacy run) + `tests/_legacy/` | dead ticket/dispatcher/watcher machinery; 38 files |
| `src/razorback/spec/matrix_host.py` (`book_trial`, `RK_HOST_BOOKING_DIR`, host booking markers) + `test_spike_host_floor_bytes.py`, `test_spike_host_policy_governs.py`, `tests/unit/matrix/test_host_admission.py` | host booking; admission is now the study ledger only (`matrix_run.py`, `Host(slots=policy.slots, …)`) |
| `--host-policy` option and requirement (`cli/run.py`, `spec/matrix.py execute`, `spec/matrix_harbor_check.py`) | booking input |
| `src/razorback/audit/dispatch_manifests.py` + `tests/unit/audit/test_rk_audit_cli.py` | dispatcher manifests; `rk audit` keeps its taint/codex/claude-code scans |
| 21 tests under `collect_ignore_glob` in `tests/conftest.py` (v1 surfaces already classified DROP) | dead with `_legacy` |
| `src/razorback/cli/status.py` registration in `cli/__init__.py` | moved |

## Not moved (dependency of shipped core; flagged for CL's decision)
- `packages/razorback-plugin-dab` (DAB task generator plugin) and the DAB agent `agents/spacedock_solver.py`: an attempted move of the plugin to `examples/` failed the suite (44 failures: the `dab` spec kind, the `razorback.plugin_args` `dab` entry, the DAB dataset definitions and the benchmark spec generators are imported by shipped core and by 40+ core tests), so the plugin stays a workspace member. Retiring DAB from the core spec is a separate change, not part of this candidate.

## Kept (generic runner)
- Matrix, pins and Harbor job configs: `spec/*` (matrix, admission, receipts, run, harbor_check, schema, freeze, parse, agent_kwargs, plugin_args), `provenance/*`, `registry/store.py`, `translate.py`, `run_ordering.py`, `harbor_tasks/*`, `task_variant/*`, `environments/docker.py`, `cli/{run,runs,registry,score,run_explain,baseline,constraints,research,task_variant}.py`, `runs/*`, `budget.py`, `diff/*`, `constraints/*`, `score/*`.
- Agents and runtime: `agents/{_runtime/{codex,claude,pi},auth,proxy,registry,seal,claude_invoke,public_lookup_guard,subagent_traces,subagent_smoke,spacedock_solver}.py`. `spacedock_solver` and the benchmark plugins (`benchmarks/ade_bench`, `benchmarks/spider2_dbt`, entry points `ade-bench`, `spider2`) stay for now: they are imported by `translate.py`, `spec/schema.py`, `spec/freeze.py`, `cli/run_explain.py`, `agents/registry.py` and the runtime adapters, so moving them is a runner change, not a deletion. Flagged for CL's decision.
- `audit/{taint,subagent_traces,claude_code,harbor_codex,cli}.py`: `taint` is imported by the generic `public_lookup_guard`, so it is core; the audit CLI remains a generic trace audit.
- Examples and workflows under `examples/` are unchanged apart from the plugin move.

## Checks
- Full unfiltered suite: see the validation record (target: zero failures).
- Command surface: `rk --help` lists `audit`, `baseline`, `constraints`, `freeze`, `registry`, `research`, `run`, `runs`, `score`, `variant` (no `status`).
- Package/dependency: unchanged (workspace member `razorback-plugin-dab` kept); `uv sync --frozen` clean.

## Not in this candidate
- Watchdog candidate 2 (`fix2/watchdog-window`, worktree `~/rk-fix1`): not a runner landing; its subject moved to Studfleet.
