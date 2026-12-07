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
| `src/razorback/_legacy/` (v1 holding tank: legacy CLI spec/validate, observers/channel drainer, runtime reconcile, DAB prepare/reset/verify/aggregate, compat harbor_0_6_6, manifest, legacy run; 21 files) + `tests/_legacy/` (8 files) | dead ticket/dispatcher/watcher machinery; 29 files |
| `src/razorback/spec/matrix_host.py` (`book_trial`, `RK_HOST_BOOKING_DIR`, host booking markers) + `test_spike_host_floor_bytes.py`, `test_spike_host_policy_governs.py`, `tests/unit/matrix/test_host_admission.py` | host booking; admission is now the study ledger only (`matrix_run.py`, `Host(slots=policy.slots, …)`) |
| `--host-policy` option and requirement (`cli/run.py`, `spec/matrix.py execute`, `spec/matrix_harbor_check.py`) | booking input |
| `src/razorback/audit/dispatch_manifests.py` + `tests/unit/audit/test_rk_audit_cli.py` | dispatcher manifests; `rk audit` keeps its taint/codex/claude-code scans |
| 19 tests under `collect_ignore_glob` in `tests/conftest.py` (v1 surfaces already classified DROP; two glob entries matched no file) | dead with `_legacy` |
| `src/razorback/audit/cli.py` (-7 lines: dispatch-manifest import, trial-root discovery loop and scan call) | dispatcher manifests removed from `rk audit` |
| `tests/unit/matrix/conftest.py` (autouse host disk fixture) and `tests/unit/matrix/test_execution.py` (`--host-policy` argument) | host booking removed |
| `src/razorback/spec/matrix_run.py` (`book_trial` import, `host_policy` parameter and requirement, marker unlink; admission = `ledger.admit(..., Host(slots=policy.slots, occupied=0, ...))`) | host booking removed |
| `src/razorback/cli/status.py` registration in `cli/__init__.py` | moved |

## Moved out of shipped core (DAB reference plugin; opt-in example)
| Item | Destination | Proof |
|---|---|---|
| `packages/razorback-plugin-dab` (DAB task generator plugin: `razorback_plugin_dab`, its `razorback.plugin_args` `dab` entry, CLI, 37 own tests) | `examples/packages/razorback-plugin-dab` (own pyproject; dev group adds `razorback` from this repo by path; `uv.lock` local to the example) | opt-in run from the repo root: `uv run --project examples/packages/razorback-plugin-dab pytest -c examples/packages/razorback-plugin-dab/pyproject.toml examples/packages/razorback-plugin-dab/tests` -> 253 passed, 4 skipped |
| Core tests whose subject is DAB or the DAB plugin (moved with it): `test_codex_benchmark_spec_generator`, `test_claude_benchmark_spec_generator`, `test_dab_spec_parse`, `test_dab_retirement`, `test_aggregate_goal1_stratified_verdict`, `test_aggregate_goal1_from_definition`, `test_generate_dab_paper_matrix_from_definition`, `test_dab_paper_matrix_spec_generator`, `test_generate_matrix_specs_per_variant_kind`, `test_generate_matrix_specs`, `test_spacedock_registry`, `tests/translate/test_dab_dispatch*`, `tests/integration/test_freeze_idempotency_pkg8` | `examples/packages/razorback-plugin-dab/tests` (repo-relative paths updated) | as above |
| Workspace membership: removed from `[tool.uv.workspace]`, `[tool.uv.sources]` and the dev dependency group; `uv.lock` regenerated | - | `uv sync --frozen` clean |

Packaging facts: DAB was a dev dependency and workspace member, never a project runtime dependency; shipped core (`src/razorback`) has zero imports of `razorback_plugin_dab`. The coupling was through the entry-point group (a `plugin: dab` spec needs the plugin installed) and through test fixtures.

Plugin-contract coverage kept in core, re-pointed from `dab` to the shipped `ade-bench` plugin: `test_plugin_args_registry` (entry-point discovery, typed model, unknown name), `test_harbor_block_plugin_args` (typed args accepted/rejected), `test_run_plugin_drift_wired` (frozen plugin inventory drift). `test_cli_run_default_runs_dir` now uses the plugin-free `examples/specs/_generic-smoke.yaml` (local hello-world task); the DAB smoke spec stays unchanged at `examples/specs/_deterministic-smoke.yaml` (needs the DAB plugin).

Isolated core proof (no dev group, plugin absent): `uv run --frozen --no-dev rk --help` and `rk freeze --help` work; the generic smoke spec parses; the DAB smoke spec is refused with "no razorback plugin registered as 'dab'" (opt-in by install).

Integration tests still naming the DAB smoke spec (`tests/integration/test_rk_run_deterministic_smoke.py`, `test_budget_gate_two_invocations.py`, `test_spacedock_solver_deterministic_smoke.py`) are live integration tests, not part of the unit suite; they require the plugin installed and are noted for the DAB owner.

## Moved out of shipped core in this candidate (isolated branch `rc/generic-runner-alt-benchmarks`)
| Item | Destination | Proof |
|---|---|---|
| `benchmarks/ade_bench`, `benchmarks/spider2_dbt` (typed plugin args, views, preflight, verify), `harbor_tasks/leakage.py`'s SWE-bench-Pro part, the spider2-dbt and swe-bench-pro view-materialization branches of `translate.py` | `examples/packages/razorback-benchmarks` (`razorback_benchmarks`): entry points `razorback.plugin_args` (`ade-bench`, `spider2`) and `razorback.harbor_families` (`spider2-dbt`, `swe-bench-pro`) | opt-in run: `uv run --project examples/packages/razorback-benchmarks pytest -c examples/packages/razorback-benchmarks/pyproject.toml examples/packages/razorback-benchmarks/tests` -> 156 passed, 1 skipped |
| 18 tests + 3 fixture trees for those families | the example's `tests/` | as above (157 passed, 1 skipped in the independent run) |
| `src/razorback/benchmarks/__init__.py` (deleted with the package); `spec/schema.py` docstring now points at `razorback_benchmarks.ade_bench.tasks`; `tests/unit/test_translate_harbor_block.py` uses the example's local task tree as a generic sample | - | - |
| `tests/unit/test_ade_bench_translator_test_sh_gating.py` | deleted (it was in the DROP-classified `collect_ignore_glob` set), not moved | - |
| Core entry points `ade-bench`/`spider2` removed from `pyproject.toml` | - | `uv lock` regenerated |

Generic seam added to core: `src/razorback/harbor_tasks/families.py` resolves a dataset's view family through the `razorback.harbor_families` entry-point group and fails closed (`SpecError`) when a dataset names a known plugin family (`spider2-dbt`, `swe-bench-pro`, `ade-bench`) whose plugin is not installed. The generic `LeakageError`, `matches_denied_path`, `assert_no_denied_paths` and the generic materializer stay in core. Core plugin-contract tests now use a test-only `contract-plugin` registered in `tests/unit/conftest.py` (no shipped plugin needed).

## Still shipped in core (NOT moved; CL decision pending)
- The DAB solver agent `agents/spacedock_solver.py` (spec kind `spacedock_solver`) and its glue: `SpacedockSolverAgentBlock` in `spec/schema.py`, the solver branch of `translate.py` (`_build_agent_config`), `spec/freeze.py` (`_freeze_spacedock_solver`), `spec/agent_kwargs.py`, `agents/registry.py`, `agents/seal.py`, `provenance/freeze_cmd.py` (sealed-field stamping), `cli/run_explain.py`, and the DAB-aware staging in the live runtime adapters `agents/_runtime/{codex,claude}.py` (`spacedock_plugin_dirs`). These adapters are the live author runtime for W8-W10; splitting the solver out of them is a behavior-preserving refactor of live code and was not attempted under time pressure.
- `runs/aggregate.py` goal1 stratified aggregation and the research/benchmark spec generators in `cli/research.py` (DAB-origin, used as generic stratified tools).
Plan for each: an opt-in `razorback.agent_kinds` entry-point seam mirroring the families seam (schema union gains an open external-agent block; freeze/translate/explain call the registered kind's hooks; the runtime adapters lose their spacedock staging into the solver plugin), with the 18 solver tests moving to the DAB example. Not done in this candidate.

## Kept (generic runner)
- Matrix, pins and Harbor job configs: `spec/*` (matrix, admission, receipts, run, harbor_check, schema, freeze, parse, agent_kwargs, plugin_args), `provenance/*`, `registry/store.py`, `translate.py`, `run_ordering.py`, `harbor_tasks/*`, `task_variant/*`, `environments/docker.py`, `cli/{run,runs,registry,score,run_explain,baseline,constraints,research,task_variant}.py`, `runs/*`, `budget.py`, `diff/*`, `constraints/*`, `score/*`.
- Agents and runtime: `agents/{_runtime/{codex,claude,pi},auth,proxy,registry,seal,claude_invoke,public_lookup_guard,subagent_traces,subagent_smoke,spacedock_solver}.py`. `spacedock_solver` stays for now: it is woven into `translate.py`, `spec/schema.py`, `spec/freeze.py`, `provenance/freeze_cmd.py`, `cli/run_explain.py`, `agents/registry.py`, `agents/seal.py` and the live runtime adapters; moving it is a runner change, not a deletion (see the alt-branch section). The benchmark plugins moved out on the alt branch (below).
- `audit/{taint,subagent_traces,claude_code,harbor_codex,cli}.py`: `taint` is imported by the generic `public_lookup_guard`, so it is core; the audit CLI remains a generic trace audit.
- Examples and workflows under `examples/` are unchanged apart from the plugin move.

## Checks
- Full unfiltered suite: see the validation record (target: zero failures).
- Command surface: `rk --help` lists `audit`, `baseline`, `constraints`, `freeze`, `registry`, `research`, `run`, `runs`, `score`, `variant` (no `status`).
- Package/dependency: `razorback-plugin-dab` removed from the workspace, the dev group and `uv.lock`; core `uv sync --frozen` clean; `uv run --frozen --no-dev` works without it.

## Not in this candidate
- Watchdog candidate 2 (`fix2/watchdog-window`, worktree `~/rk-fix1`): not a runner landing; its subject moved to Studfleet.

## Fresh independent validation (798720db; superseded by the alt branch below)
Suite 850 passed / 12 skipped / exit 0; static checks pass; isolated core (`--no-dev`) runs `rk --help`, `rk freeze --help`, parses the generic spec and refuses the DAB spec without the plugin; opt-in DAB example 253 passed / 4 skipped; destination `tools/rk-ops` 11 passed. Findings were documentation-only (counts, four unnamed files, one stale path in a shipped template README) and are corrected in the next commit.

## Generic freeze/run check (no model)
Executed 2026-12-07 in the candidate worktree with the plugin absent:

```
uv run --frozen --no-dev rk freeze examples/specs/nop.yaml --allow-missing   # nop agent has no model/image/cli to pin
uv run --frozen --no-dev rk run examples/specs/nop.frozen.yaml --runs-dir /tmp/rk-generic-run
```

Result: run `m1-nop/7454eae9524204d2` with one Harbor trial `hello-world__wM6zTMB`, agent `nop`, reward 1, no exception, no model call. (Frozen outputs were removed afterwards so the tree stays clean.)
