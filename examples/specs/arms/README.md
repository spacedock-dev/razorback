# One comparison, two arm jobs

`brickbench.yaml` is a **synthetic**, offline example, not the BrickBench pilot or a source of private release pins. Its image names are intentionally unusable and its spend cap is zero. Inspect the freeze without starting a job:

```sh
uv run --frozen rk freeze examples/specs/arms/brickbench.yaml --preview --subset smoke
uv run --frozen rk freeze examples/specs/arms/brickbench.yaml --subset smoke --out /tmp/brick-smoke
uv run --frozen rk run /tmp/brick-smoke/matrix.json --explain
```

For a real study, link the existing assignment with its SHA-256 and replace both arms' release, digest-qualified image, agent, model, route, effort, and generated task paths. Variant map keys are *canonical task IDs*, not release IDs. Paths resolve relative to the declaration. All eligible variant trees, instruction files and the assignment are hashed at freeze, including counterparts not selected; only selected variants are copied. Full is implicit. Named matched and exact-pair selectors are mutually exclusive. A bundle is portable and never overwritten. Use `matrix.json`, not an individual child, to run or aggregate.

The matrix uses RK's locked Harbor 0.6.6 translator and executor. The isolated `uv` schema check requires Harbor 0.28.0 (cache it before working offline); it checks the built-in task shape, unknown fields and image pin rules. It is **not** a certification of all Harbor lint rules. Matrix v1 accepts explicit task schema 1.2 or 1.4 only and refuses fields the executor would silently ignore. It supports single-step prebuilt-image tasks and nop, direct Codex and Claude CLI agents; no external solver workflows, standalone agent prompt files or multi-service Compose environments.

For a runnable bundle: `rk run BUNDLE/matrix.json --host-policy HOST.json --runs-dir RUNS`. The host monitor owns one canonical JSON path per host. It atomically refreshes `slots`, `occupied` (unrelated workers), `min_disk_gb` (decimal GB), `max_load` (one-minute load average), and `valid_until` (Unix seconds). Missing/stale capacity is not permission. Matrix runners sharing this file also share an exclusive lease, held through completion of each admitted trial. Jobs and trials are sequential; `slots` is a ceiling, not a throughput target. The matrix reserves estimated cost before each trial, uses actual cost when known, and retains the reservation otherwise. This is not a hard provider-side spending limit. There is no implicit resume or retry after failure or hold.

`RUNS/<study>/<index digest>/` contains one Harbor job directory per arm, the index snapshot, `admissions.jsonl` and `receipts.jsonl`. Receipts are written only after Harbor returns a trial result. The aggregation API `razorback.spec.matrix_receipts.from_artifacts(target_index, other_index_paths, receipt_paths)` takes original, verifiable bundles and returns ordered rows and declared contrasts; it is not a scorer. Preserve bundles with runs. A checksum identifies content, not a signer: archive the trusted parent/index digests with the registration.

A study may declare `model_artifact` (e.g. `work/model.mpd`, relative to a Harbor trial's `artifacts/`) to distinguish a timeout with a saved build from infrastructure failure. Generating tokens alone does not establish that a build was saved. Native Codex rollout telemetry supplies observed model/route/effort and response presence; ambiguous or absent logs stay unknown. Set `policy.require_telemetry: true` to hold further admissions on missing evidence.
