# Consuming a generated task variant

`rk variant validate --trusted-inputs /trusted/bundle.json arm-A/model-051 arm-B/model-051`
checks, but does not generate, freeze, inspect images, or dispatch. The Python API
`razorback.task_variant.validate(variant_dirs, trusted_inputs)` returns the same JSON
object printed by the CLI. Exit 0 means structural agreement; 1 means refusal.

**Before disconnecting:** install the project with `uv sync --frozen` and prime the
isolated schema tool with `uv tool run --from harbor==0.28.0 harbor lint --help`.
Validation runs the real 0.28.0 `TaskConfig` offline (`uv tool run --offline`); an
absent tool, failed invocation or unrecognized schema cannot pass. The existing RK
job runner dependency is unchanged. The pinned schema and native lint serve different
purposes: a task can pass `harbor lint` while silently changing its benchmark brief.

## Inputs and ownership

The study generator supplies `manifest.json` beside `instruction.md`, `task.toml`,
and `tests/`. Obtain the bundle separately from the trusted study authority, **never**
from the generated views. It is the root of trust, not a signature verifier. Files are
assumed immutable for the duration of validation. `tests/task_variant/conftest.py`
contains a complete synthetic worked example; wire types are in `task_variant/records.py`.

* The `trusted-variants/1` bundle pins `catalog`, `entries` (by immutable ENTRY ID),
  and optional `receipts`. Each pin has `path` relative to the bundle's directory
  and lowercase hex `sha256` of the file's exact bytes; the catalog pin also has
  `revision`. No URL resolution, parent traversal, or symlink targets. JSON keys
  must be unique. All hashes except OCI digests are bare lowercase SHA-256 hex.
* The catalog resolves `tasks[split][canonical_task_id]`. Its UTF-8 brief and ordered
  `template` segments (`{"literal":text}`, `{"brief":true}`, `{"slot":name}`) preserve
  line endings. There must be exactly one brief and at least one deliverable slot.
  It binds template revision, expected verifier map, verifier-only question graph,
  and effective stock (`set_id` and `inventory_sha256`, both explicit null if absent).
* The ENTRY supplies the immutable ID, display name, exact argv, approved slot values,
  selected platform and release pin. The release owns its version, qualification,
  component pins (kit, guide, checker, hull, renderer, base) and platform→final-image
  digests. Receipts are independently pinned inspection/build attestations naming
  the platform and final digest, not attestations embedded by a producer.
* The `task-variant/1` manifest identifies the ENTRY/task, catalog revision/hash,
  template revision, release version/hash, platform/final digest and exact argv.
  `brief_range` is a half-open byte range; `substitutions` are ordered
  `[slot,start,end]` triples; `counts` counts occurrences per slot. Brief and whole
  instruction hashes supplement, not replace, byte checks. The verifier map keys
  are task-relative; `tests/questions.json`, `tests/test.sh`, and `tests/Dockerfile`
  are required. Their complete approved bytes include all COPY rules and helpers.
* This profile admits only `author_inputs: ["instruction.md"]`, a single-step Linux
  prebuilt author image, root `/work` collection, and a separate verifier built from
  `tests/`. The image name may include a DNS/IPv4 registry and port or a tag, but
  must end in `@` plus the exact pinned digest. The bundle does not authorize time
  budget overrides; leave agent, verifier, and build timeouts at Harbor defaults.
  Unmodeled task files or TOML execution/context settings are refused. Normal `rk run` tasks do not go through this profile.

## Interpreting a report

Use the **group** `manifest_matches_pins`; one bad view or duplicate key refuses
all of them. `variants` gives per-path identities/evidence or the first discrepancy;
`errors` at the root identifies invalid trust inputs. Attestation is `unknown` without
an exact trusted receipt. A structurally matching release may still have failed
qualification. A draft with no final image always fails structural validation.
`dispatch_authorized` is always false, even for qualified, attested bytes: consumers
must apply their own admission gates. No private checkouts or registry reads are used.
