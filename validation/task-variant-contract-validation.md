# Validation — task-variant-contract-validation

**Gate recommendation: REJECTED.** Against candidate `f9e6720` (base `fcf23e3`), the 39 acceptance tests pass offline, but the actual CLI also accepts an unapproved one-arm time budget and an invalid author image reference. Neither requires changing a trusted byte. These are false structural successes, not claims that RK dispatched a job.

| Criterion | Result | Independent evidence |
|---|---|---|
| AC-1: explicit trust, identity and comparability | **FAIL** | Both ENTRY IDs survive the same display name; approved differences and distinct splits pass. Missing trust input, changed catalog, duplicate key and two producer-rehashed briefs refuse. But the same bundle certifies two different author time budgets (F1). |
| AC-2: canonical bytes and substitutions | **PASS** | Multiline brief, repeated slot and deliverable pass; literal/brief edits with new producer hashes, reversed spans, changed deliverable bytes, range/count, whole digest and argv boundary fail. Question graph and bound stock changed on both arms refuse. Null/null and independently bound stock pass; half-null or omitted fields fail. |
| AC-3: Harbor view | **FAIL** | Misplaced artifacts, shared verifier, extra/missing/symlinked files, changed COPY/helper bytes, author context, bad version/release/platform/digest, equivocation across task keys, absent field, unsupported schema and the pilot-shaped fixture all refuse. A malformed reference with the correct digest suffix nevertheless passes both the schema check and RK (F2). |
| AC-4: evidence without permission | **PASS** | `test_evidence_not_admission` passes all six receipt/qualification/digest cases, including the synthetic alpha.3 draft. Wrong or absent receipt leaves attestation unknown; exact receipt attests; qualification remains failed when applicable, null final digest fails structure, and dispatch stays false. |

## Blocking review findings

**F1 — Different agent budgets pass as comparable** (`src/razorback/task_variant/harbor.py:53–63`). User/workflow: a study operator runs `rk variant validate` before comparing two generated views. Harm: only entry-A declares a one-second author deadline, yet both receive identical success evidence. Boundary: `value-ac[AC-1]` the independent inputs should determine comparability; this is not an approved arm/release substitution. Trigger: `timeout` below differs from `control` only in one `task.toml`; both exit 0. **Material, owned; proposed fix:** refuse unmodeled execution-budget overrides in v1, or validate them against independently pinned policy. Checking that both neighbors agree would not establish authorization. Add a one-arm mutation test.

**F2 — Invalid image name passes as a digest-qualified image** (`src/razorback/task_variant/harbor.py:68–70`). User/workflow: the generator supplies an author image reference for the operator to validate. Harm: RK certifies a syntactically unusable image, although the exact defect is decidable offline. Boundary: `value-ac[AC-3]` requires a digest-qualified author image, not just a matching digest suffix. Trigger: `image` below passes; `docker image inspect 'https://badimage@sha256:1111111111111111111111111111111111111111111111111111111111111111'` returns `Error response from daemon: invalid reference format` (local inspection only). **Material, owned; proposed fix:** validate the repository-reference syntax as well as the exact digest, offline; test malformed schemes and valid registry/port paths.

No additional non-blocking findings. Proposed dispositions are advisory; no candidate edits or gate state changes made.

## Reproduction

Clean branch at start; Python 3.12.3. The documented Harbor 0.28.0 schema tool was already cached. From the worktree root:

```sh
unshare -Urn env UV_OFFLINE=true uv run pytest tests/task_variant -v
```

```text
tests/task_variant/test_contract.py::test_cli_and_harbor_lint PASSED     [  2%]
tests/task_variant/test_contract.py::test_manifest_claims[brief_range-value0] PASSED [  5%]
tests/task_variant/test_contract.py::test_manifest_claims[counts-value1] PASSED [  7%]
tests/task_variant/test_contract.py::test_manifest_claims[substitutions-value2] PASSED [ 10%]
tests/task_variant/test_contract.py::test_manifest_claims[instruction_sha256-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa] PASSED [ 12%]
tests/task_variant/test_contract.py::test_manifest_claims[run_command-value4] PASSED [ 15%]
tests/task_variant/test_contract.py::test_manifest_claims[question_graph_sha256-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa] PASSED [ 17%]
tests/task_variant/test_contract.py::test_manifest_claims[inventory_sha256-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb] PASSED [ 20%]
tests/task_variant/test_contract.py::test_manifest_claims[release_manifest_sha256-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa] PASSED [ 23%]
tests/task_variant/test_contract.py::test_manifest_claims[author_platform-linux/arm64] PASSED [ 25%]
tests/task_variant/test_contract.py::test_manifest_claims[final_image_digest-sha256:2222222222222222222222222222222222222222222222222222222222222222] PASSED [ 28%]
tests/task_variant/test_contract.py::test_manifest_claims[release_version-draft] PASSED [ 30%]
tests/task_variant/test_contract.py::test_manifest_claims[schema-other] PASSED [ 33%]
tests/task_variant/test_contract.py::test_manifest_claims[author_inputs-value12] PASSED [ 35%]
tests/task_variant/test_contract.py::test_actual_view[literal-literal] PASSED [ 38%]
tests/task_variant/test_contract.py::test_actual_view[duplicate-duplicate] PASSED [ 41%]
tests/task_variant/test_contract.py::test_actual_view[catalog-catalog] PASSED [ 43%]
tests/task_variant/test_contract.py::test_actual_view[extra-tests/extra] PASSED [ 46%]
tests/task_variant/test_contract.py::test_actual_view[missing-check.py] PASSED [ 48%]
tests/task_variant/test_contract.py::test_actual_view[copy-Dockerfile] PASSED [ 51%]
tests/task_variant/test_contract.py::test_actual_view[escape-symlink] PASSED [ 53%]
tests/task_variant/test_contract.py::test_actual_view[context-environment] PASSED [ 56%]
tests/task_variant/test_contract.py::test_actual_view[shared-environment_mode] PASSED [ 58%]
tests/task_variant/test_contract.py::test_actual_view[artifacts-artifacts] PASSED [ 61%]
tests/task_variant/test_contract.py::test_actual_view[tag-docker_image] PASSED [ 64%]
tests/task_variant/test_contract.py::test_actual_view[schema-schema] PASSED [ 66%]
tests/task_variant/test_contract.py::test_actual_view[harbor-invalid-task.toml] PASSED [ 69%]
tests/task_variant/test_contract.py::test_actual_view[pilot-environment_mode] PASSED [ 71%]
tests/task_variant/test_contract.py::test_distinct_split_and_bound_stock PASSED [ 74%]
tests/task_variant/test_contract.py::test_evidence_not_admission[None-True-False] PASSED [ 76%]
tests/task_variant/test_contract.py::test_evidence_not_admission[wrong-True-False] PASSED [ 79%]
tests/task_variant/test_contract.py::test_evidence_not_admission[exact-True-False] PASSED [ 82%]
tests/task_variant/test_contract.py::test_evidence_not_admission[exact-False-False] PASSED [ 84%]
tests/task_variant/test_contract.py::test_evidence_not_admission[None-True-True] PASSED [ 87%]
tests/task_variant/test_contract.py::test_evidence_not_admission[None-False-True] PASSED [ 89%]
tests/task_variant/test_contract.py::test_catalog_question_graph_is_independent PASSED [ 92%]
tests/task_variant/test_contract.py::test_release_platform_cannot_equivocate PASSED [ 94%]
tests/task_variant/test_contract.py::test_schema_tool_unavailable PASSED [ 97%]
tests/task_variant/test_contract.py::test_ambiguous_verifier_path_even_if_pinned PASSED [100%]

============================= 39 passed in 32.21s ==============================
```

Additional CLI probes, each with fresh synthetic inputs. The output columns are case, CLI status, group result, reported IDs and first error; the no-bundle case instead prints whether stderr names the missing option.

```sh
unshare -Urn env UV_OFFLINE=true uv run python - <<'PY'
import json, subprocess, tempfile
from pathlib import Path
from tests.task_variant.conftest import study, get, put, sha

for case in ('control', 'no-bundle', 'bad-catalog', 'duplicate', 'slot-order', 'slot-byte', 'stock', 'missing-stock', 'helper', 'timeout', 'image'):
    with tempfile.TemporaryDirectory() as tmp:
        b, ds = study.__wrapped__(Path(tmp))
        for d in ds:
            m = get(d/'manifest.json')
            if case == 'slot-order': m['substitutions'].reverse()
            if case == 'slot-byte':
                p = d/'instruction.md'; raw = p.read_bytes(); raw = raw[:18]+b'bad'+raw[21:]; p.write_bytes(raw); m['instruction_sha256'] = sha(raw)
            if case == 'stock': m.update(set_id='s2', inventory_sha256='7'*64)
            if case == 'missing-stock': del m['inventory_sha256']
            if case == 'helper':
                p = d/'tests/check.py'; p.write_bytes(b'# edited\n'); m['verifier']['tests/check.py'] = sha(p.read_bytes())
            put(d/'manifest.json', m)
        if case == 'duplicate': ds.append(ds[0])
        if case == 'bad-catalog': (b.parent/'catalog').write_bytes(b'{}')
        p = ds[0]/'task.toml'; text = p.read_text()
        if case == 'timeout': p.write_text(text+'\n[agent]\ntimeout_sec = 1\n')
        if case == 'image': p.write_text(text.replace('study/kit@','https://badimage@'))
        args = ['rk','variant','validate'] + ([] if case=='no-bundle' else ['--trusted-inputs',str(b)]) + list(map(str, ds))
        cp = subprocess.run(args,capture_output=True,text=True)
        if case=='no-bundle': print(case, cp.returncode, '--trusted-inputs' in cp.stderr); continue
        r = json.loads(cp.stdout); errors = r['errors'] + [e for v in r['variants'] for e in v['errors']]; print(case, cp.returncode, r['manifest_matches_pins'], [v['arm_id'] for v in r['variants'] if 'arm_id' in v],errors[0].splitlines()[0] if errors else '-')
PY
```

```text
control 0 True ['entry-A', 'entry-B'] -
no-bundle 2 True
bad-catalog 1 False [] trusted_inputs: catalog catalog sha256: missing, unsupported or differs from trusted input
duplicate 1 False ['entry-A', 'entry-B', 'entry-A'] duplicate arm/task key: missing, unsupported or differs from trusted input
slot-order 1 False ['entry-A', 'entry-B'] substitutions: missing, unsupported or differs from trusted input
slot-byte 1 False ['entry-A', 'entry-B'] instruction slot at byte 18: missing, unsupported or differs from trusted input
stock 1 False ['entry-A', 'entry-B'] set_id: missing, unsupported or differs from trusted input
missing-stock 1 False [] 1 validation error for Manifest
helper 1 False ['entry-A', 'entry-B'] verifier tests/check.py: missing, unsupported or differs from trusted input
timeout 0 True ['entry-A', 'entry-B'] -
image 0 True ['entry-A', 'entry-B'] -
```

## Regression suite

`uv run pytest` (exit 1):

```text
FAILED tests/integration/test_spacedock_solver_freeze_dir_mechanism.py::test_codex_runtime_dispatch_constructs_inner_agent
FAILED tests/integration/test_worktree_teardown_preserves_runs.py::test_worktree_remove_force_does_not_destroy_runs
FAILED tests/unit/test_generate_matrix_specs.py::test_matrix_specs_carry_query_mode_batch
FAILED tests/unit/test_rk_research_new.py::test_rk_research_new_creates_scaffold_tree
====== 4 failed, 912 passed, 12 skipped, 116 warnings in 89.56s (0:01:29) ======
```

The two unit failures are the declared exclusions. I also reran the two failing integration node IDs in a detached base checkout at `fcf23e3` with base `src` on `PYTHONPATH` and the same Python environment: `2 failed in 1.41s`. The same environment errors occur there: absent `RAZORBACK_SPACEDOCK_PLUGIN_DIR` and absent Claude credentials. Neither integration failure is attributed to this candidate. Surface: 10 files, +836/−0, within the stated upper tolerance (670 × 1.25 = 837.5); no AC narrowed.

Exact acceptance invocation: `unshare -Urn env UV_OFFLINE=true uv run pytest tests/task_variant` → `39 passed in 12.55s` (exit 0).
