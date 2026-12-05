# Validation: matrix executor registration

**REJECTED for operator acceptance; hold candidate `9d54b51` unchanged.** The CLI and recording-queue proofs on a consistent fixture pass. The supplied stand-in cannot be frozen on this host. Treat that as a fixture/registration decision, not a reason to weaken image validation. No booking, live admission, or change to pilot data was made.

## Operator exercise — unchanged external input

Clean branch `matrix-executor-pin-registered-harbor`, HEAD `9d54b5102eb72df7f303f2354690ce041ec45900`, base `67ec80d`. Commands from worktree root; `D` was created with `mktemp -d /tmp/rk-val.XXXXXX`.

```sh
D=/tmp/rk-val.mjdIl1
SPEC=/home/exedev/studfleet-main/experiments/brickbench-harness-comparison/plans/parent-deepseek-compact-ffi-4-36-model-051-060/parent.stand-in-preview-only.yaml
uv run --frozen rk freeze "$SPEC" --subset first --preview
# [["compact-ffi-4-36","model-053",1]]                         (exit 0)
uv run --frozen rk freeze "$SPEC" --subset first --out "$D/bundle"
# SpecError: /home/exedev/studfleet-main/experiments/brickbench-harness-comparison/plans/parent-deepseek-compact-ffi-4-36-model-051-060/../../harbor/tasks/tasks-studfleet-kit/model-051: environment.docker_image differs from registered arm
# exit 10; no bundle
uv run --frozen rk run "$D/bundle/matrix.json" --explain
# Usage: rk run [OPTIONS] SPEC_PATH
# Try 'rk run --help' for help.
# Invalid value for 'SPEC_PATH': File '/tmp/rk-val.mjdIl1/bundle/matrix.json' does not exist.
# exit 2
docker events --since 1796435159 --until 1796435162 --filter type=container
# empty; exit 0 (freeze/explain window)
```

**Counts:** 1 selected arm, 1 selected cell, 0 bundles, 0 JobConfigs, 0 submissions, 0 container events. No Harbor job could be dispatched: freeze refused before publication and `run` stopped at CLI argument parsing. **No executor identity recorded on this input.** The `first` selection did not request the `sol61` arm. The 0.28.0 identity below belongs to the control, not the external spec.

**Blocking / Material; ownership: external, Needs decision.** User/workflow: parent-plan operator freezes the named stand-in. Harm: preview succeeds but the required explain cannot be produced. `value-ac[AC-2]`: no per-selected-arm plan or verifier/artifact evidence is available for the assigned operator exercise. Trigger: even with `--subset first` selecting `model-053`, freeze checks `model-051` and stops. The declared image is `exeuntu-lean-kit@sha256:43a6bd5734103bacbdff11cd289ef984287e47d32817db93b4c59b803ce42b45`; both the first failing TOML and the selected `kit/model-053` specify `exeuntu-lean-kit:1.0.0-alpha.1-db5242c`. The latter declares `/work` but no separate verifier mode. A tag is not evidence of equal digest. Ask plan owner for the matching registered preview task snapshot, including its verifier configuration; rerun the two CLI commands. Do not patch the external tasks, substitute an image, dispatch, or waive the pin check.

**Non-blocking operator friction:** `--preview` enumerates cells, not freeze readiness. The freeze error identifies the field and task, but omits the two image values and why an unselected task is checked. `rk run --help` describes Markdown as default; the successful matrix explain below emits JSON and omits executor identity (read `matrix.json`). Plain `uv run rk freeze --help` attempted lock resolution (`Global exclude-newer cutoff removed`); used `--frozen` to preserve the lock, restored only the test/tool-generated lockfile drift, and verified a clean worktree. First freeze with `uv run --locked rk freeze "$SPEC" --subset first --out "$D/bundle"` gave the same exit 10 and field.

## Independent AC checks

```sh
UV_OFFLINE=1 uv run --frozen pytest -q -vv --basetemp=$D/tests tests/unit/matrix/test_harbor_contract.py tests/unit/matrix/test_execution.py::test_run_creates_one_job_per_arm_and_reserves_before_submit
# 10 passed in 26.66s
F=$D/tests/test_registered_executor0
uv run --frozen python -c 'from importlib.metadata import version; print(version("harbor"))'
# 0.6.6
```

**AC-1 PASS.** The `test_registered_executor` default/explicit freeze and `test_swapped_build_before_run` relocated-install explain passed. `cmp "$F/one/matrix.json" "$F/two/matrix.json" && diff -qr "$F/one/children" "$F/two/children"` exited 0 with no output. `jq '{executor,linter}' "$F/one/matrix.json"` gave `executor={"sha256":"263f920b533773e4adf2d35d29e2f3799e888c93898db2bbfdf5e56478a5362d","version":"0.28.0"}`, `linter="0.28.0"`; `grep harbor_version "$F"/one/children/*` showed `harbor_version: 0.28.0` for both arms.

**AC-2 PASS on repo fixture; FAIL for assigned operator proof.** To confirm the behavior when *both* selected arms declare separate verification, staged only the repo-owned test input under `/tmp`:

```sh
mkdir "$D/local"; cp -r "$F"/{alpha,v0,study.yaml,assignment.md} "$D/local/"
sed -i '1i artifacts=["/work"]' "$D/local/v0/model-053/task.toml"
printf '\n[verifier]\nenvironment_mode="separate"\n' >>"$D/local/v0/model-053/task.toml"
uv run --frozen rk freeze "$D/local/study.yaml" --subset pilot --out "$D/local/bundle"
# /tmp/rk-val.mjdIl1/local/bundle/matrix.json
uv run --frozen rk run "$D/local/bundle/matrix.json" --explain
# {"index_digest": "cc737e80363db8acab4e9c654bf3ba8d600763991b862d5e0101924c528f05ee", "cells": [["alpha", "model-051", 1], ["v0", "model-053", 1]], "jobs": {"alpha": [{"task": "model-051", "attempt": 1, "verifier": "separate", "artifacts": ["/work"]}], "v0": [{"task": "model-053", "attempt": 1, "verifier": "separate", "artifacts": ["/work"]}]}}
```

Two cells, two jobs, both explain-only (exit 0). In the separate recording-queue test, two arm configs were generated, the one-trial policy admitted alpha and held v0; exactly one fake submit, `["0.28.0", "alpha", "model-051"]`, and only the admitted arm had a receipt. Not evidence of any live execution.

**AC-3 PASS.** In addition to the focused negative tests, direct CLI checks on their inputs:

```sh
RK_MATRIX_PYTHON=$PWD/.venv/bin/python uv run --frozen rk freeze "$F/study.yaml" --subset pilot --out "$D/negative"
# SpecError: executor 0.28.0 (check): executor.version: expected 0.28.0, found 0.6.6
RK_MATRIX_PYTHON="$D/missing" uv run --frozen rk freeze "$F/study.yaml" --subset pilot --out "$D/missing-bundle"
# SpecError: executor 0.28.0 (check): [Errno 2] No such file or directory: '/tmp/rk-val.mjdIl1/missing'
uv run --frozen rk freeze "$D/tests/test_bad_executor_never_publis3/study.yaml" --subset pilot --out "$D/invalid-bundle"
# 1 validation error for TaskConfig / verifier.environment_mode_typo / Extra inputs are not permitted
X=$D/tests/test_swapped_build_before_run0; E=$(find "$X" -maxdepth 1 -name 'relocated-*')
RK_MATRIX_PYTHON="$E/bin/python" uv run --frozen rk run "$X/bundle/matrix.json" --runs-dir "$D/never-run" --host-policy "$D/no-host"
# SpecError: executor 0.28.0 (verify): executor.sha256: frozen identity differs from installed Harbor
```

All four exited 10; all four output paths absent. The build mismatch refused even with no host policy file, before admission.

**AC-4 PASS.** `RK_MATRIX_PYTHON=/nonexistent UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_freeze.py tests/unit/test_translate_*.py` → `40 passed, 4 warnings in 10.58s`. These exercise the existing single-arm freeze and translation with no usable modern executor on that path.

**Full-suite context, not a green claim:** `UV_OFFLINE=1 uv run --frozen pytest -q` → `5 failed, 944 passed, 12 skipped, 116 warnings in 106.54s`. The two known unit failures are `test_matrix_specs_carry_query_mode_batch` and `test_rk_research_new_creates_scaffold_tree`. Three additional integration failures: `test_rk_run_nop_end_to_end` (offline nested uv resolution lacked Harbor), `test_codex_runtime_dispatch_constructs_inner_agent` (unset `RAZORBACK_SPACEDOCK_PLUGIN_DIR`), and `test_worktree_remove_force_does_not_destroy_runs` (missing Claude credentials). These are not failures of the matrix probes; no baseline pass/fail claim for the three integrations. No credentials obtained or runtime environment changed to bypass them.
