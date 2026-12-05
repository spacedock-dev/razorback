# One comparison, two arm jobs

`brickbench.yaml` is a **synthetic**, offline example, not the BrickBench pilot or a source of private release pins. Its image names are intentionally unusable and its spend cap is zero. Inspect the freeze without starting a job:

```sh
uv run --frozen rk freeze examples/specs/arms/brickbench.yaml --preview --subset smoke
uv run --frozen rk freeze examples/specs/arms/brickbench.yaml --subset smoke --out /tmp/brick-smoke
uv run --frozen rk run /tmp/brick-smoke/matrix.json --explain
```

For a real study, link the existing assignment with its SHA-256 and replace both arms' release, digest-qualified image, agent, model, route, effort, and generated task paths. Variant map keys are *canonical task IDs*, not release IDs. Paths resolve relative to the declaration. All eligible variant trees, instruction files and the assignment are hashed at freeze, including counterparts not selected; only selected variants are copied. Full is implicit. Named matched and exact-pair selectors are mutually exclusive. A bundle is portable and never overwritten. Use `matrix.json`, not an individual child, to run or aggregate.

Run `uv run --frozen rk` from the checkout: `rk` uses Harbor 0.28.0 from its own virtual environment for matrix translation, schema checks and execution. No separate checker cache or `RK_MATRIX_PYTHON` setting is needed. The schema check covers the built-in task shape, unknown fields and image pin rules. It is **not** a certification of all Harbor lint rules. Matrix v1 accepts explicit task schema 1.2 or 1.4 only and refuses fields the executor would silently ignore. It supports single-step prebuilt-image tasks and nop, direct Codex and Claude CLI agents; no external solver workflows, standalone agent prompt files or multi-service Compose environments.

### Host admission

Provision **one** local directory per physical worker, writable by trusted matrix
runners and visible at the same location (with working `flock`) to every job and
study on that worker. Set `RK_HOST_BOOKING_DIR` to its absolute path in the
launcher environment, **not** per study. All launchers must see the same host
name (`uname -n`). Do not use separate container-local directories or hostnames.

The host monitor atomically replaces `$RK_HOST_BOOKING_DIR/host.json`, e.g.:

```json
{"host":"studfleet-claude","slots":2,"occupied":1,"min_disk_gb":5,"max_load":4,"valid_until":1796515200}
```

`valid_until` is a Unix timestamp; the example is not a permanent grant.
`occupied` counts only *external* work; never count RK reservation markers here.
Just before queue submission RK checks expiry, identity, free decimal GB on
the runs filesystem and the live one-minute load average. On `studfleet-claude`
it never exceeds two slots or admits below 5 GB; other workers use their own
limits. The study's slot, lifetime trial and estimated spend caps also apply.

Run `rk run BUNDLE/matrix.json --host-policy "$RK_HOST_BOOKING_DIR/host.json" --runs-dir RUNS`.
An exact policy copy is accepted only while it matches the host monitor. The
short lock covers checking and creating a `trial-<uuid>.json` reservation, not
running the trial. Jobs in one matrix still execute sequentially. Never remove
`booking.lock` or prune markers by age: after a crash, reconcile the marker's
run and cell against Harbor and the receipts, and remove it only when the work
is known to have stopped. Unknown charge retains the estimated cost; this is
not a hard provider spending limit. There is no implicit resume or retry.

`RUNS/<study>/<index digest>/` contains one Harbor job directory per arm, the index snapshot, `admissions.jsonl` and `receipts.jsonl`. Receipts are written only after Harbor returns a trial result. The aggregation API `razorback.spec.matrix_receipts.from_artifacts(target_index, other_index_paths, receipt_paths)` takes original, verifiable bundles and returns ordered rows and declared contrasts; it is not a scorer. Preserve bundles with runs. A checksum identifies content, not a signer: archive the trusted parent/index digests with the registration.

A study may override `model_artifact` (default `work/model.mpd`, relative to a Harbor trial's `artifacts/`; set to `null` to disable) to distinguish a timeout with a saved build from infrastructure failure. Generating tokens alone does not establish that a build was saved. Native Codex rollout telemetry supplies observed model/route/effort and response presence; ambiguous or absent logs stay unknown. Effort comes only from consistent session turn contexts, reasoning tokens only from `agent/trajectory.json` (`final_metrics.extra.reasoning_output_tokens`, including zero). Missing effort or reasoning tokens holds the arm/route for review regardless of `require_telemetry`; that flag additionally requires model, route and response evidence. A confirmed effort mismatch holds the arm; two consecutive distinct complete zero-response trials hold their arm/route. Holds do not cancel already admitted work or create a receipt for a missing cell. Admission rows name the scope and, for evidence holds, the triggering receipt.
