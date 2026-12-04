## Stage Report: validation (cycle 2)

**Technical recommendation: PASSED. Delivery: HOLD for captain design review.** Both cycle-1 false successes now refuse in the installed CLI, and all four ACs pass. The corrected implementation exceeds its approved size tolerance; a technical pass does not authorize a tolerance change.

Reviewed `2144aa9` on `task-variant-contract-validation` against base `fcf23e3`. Started from a clean assigned checkout. The real Harbor 0.28.0 schema tool was cached as documented. Network isolation was enforced by `unshare -Urn`, not inferred from lack of network calls. Used synthetic inputs; no private release, registry or live job was needed.

| Acceptance criterion | Result and observed evidence |
|---|---|
| AC-1 — independent identity and comparability | **PASS.** Two ENTRY IDs with the same display name and task key passed as `entry-A`, `entry-B`. CLI probes below refused missing bundle (usage exit 2), damaged catalog, duplicate key and bilateral brief edits even after both local hashes were regenerated. `test_distinct_split_and_bound_stock` passed for the same arm and task ID in different splits. One-arm time-budget mutation now refuses. |
| AC-2 — canonical bytes and authorized slots | **PASS.** Multiline CRLF/UTF-8 brief, repeated kit slot and deliverable passed the control. Literal/brief edits, range, reversed spans, count, slot value, final instruction hash and argv regrouping failed. Both-arm question-file edits with regenerated manifest graph hashes failed (`test_catalog_question_graph_is_independent`); bilateral set/inventory replacement failed against the original catalog. The null/null and bound-set controls passed; half-null and omitted stock fields refused. |
| AC-3 — collection, verifier and release | **PASS.** `test_actual_view` refused misplaced artifacts, shared verifier, extra/missing/symlinked files, changed Dockerfile, questions in author context, tag-only image and unsupported TOML schema. Independently changing both helper files and regenerating the manifest hashes still failed. Changed version, release SHA, platform, final digest and unsupported manifest version failed; missing required inventory field failed. `test_release_platform_cannot_equivocate` refused two pinned releases claiming different digests for the same version/platform across task keys. Scheme-prefixed image refused despite an exact digest; registry-with-port and tag plus digest passed. |
| AC-4 — evidence, not dispatch permission | **PASS.** All six `test_evidence_not_admission` parameterizations passed. Without a receipt, structural success retained unknown attestation; a wrong-digest receipt did not upgrade it; an exact receipt attested. Failed qualification with matching bytes preserved the failure; a null final digest failed structure alone and together with failed qualification. All six kept dispatch authorization false. `test_actual_view[pilot-environment_mode]` refused the synthetic pilot-shaped view. |

### Reproduction and output

- `unshare -Urn env UV_OFFLINE=true uv run pytest tests/task_variant` → `42 passed in 34.56s` (exit 0). Separate verbose run → `42 passed in 15.00s`. Includes the native Harbor lint control, pinned schema path and missing-schema-tool refusal.
- Additional end-to-end probes used temporary fixture directories and the real `rk` executable. Commands and stdout follow; the first boolean for `no-bundle` means stderr named `--trusted-inputs`, not structural success. For other rows the boolean is group `manifest_matches_pins`.

```sh
unshare -Urn env UV_OFFLINE=true uv run python - <<'PY'
import json, subprocess, tempfile
from pathlib import Path
from tests.task_variant.conftest import study, get, put, sha

for case in ('control', 'brief', 'no-bundle', 'bad-catalog', 'duplicate', 'slot-order', 'slot-byte', 'stock', 'missing-stock', 'helper', 'timeout', 'image'):
    with tempfile.TemporaryDirectory() as tmp:
        b, ds = study.__wrapped__(Path(tmp))
        for d in ds:
            m = get(d/'manifest.json')
            if case == 'brief':
                p = d/'instruction.md'; raw = p.read_bytes().replace(b'Build.', b'BuilX.'); p.write_bytes(raw); m.update(brief_sha256=sha(raw[2:13]), instruction_sha256=sha(raw))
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
brief 1 False ['entry-A', 'entry-B'] instruction brief at byte 2: missing, unsupported or differs from trusted input
no-bundle 2 True
bad-catalog 1 False [] trusted_inputs: catalog catalog sha256: missing, unsupported or differs from trusted input
duplicate 1 False ['entry-A', 'entry-B', 'entry-A'] duplicate arm/task key: missing, unsupported or differs from trusted input
slot-order 1 False ['entry-A', 'entry-B'] substitutions: missing, unsupported or differs from trusted input
slot-byte 1 False ['entry-A', 'entry-B'] instruction slot at byte 18: missing, unsupported or differs from trusted input
stock 1 False ['entry-A', 'entry-B'] set_id: missing, unsupported or differs from trusted input
missing-stock 1 False [] 1 validation error for Manifest
helper 1 False ['entry-A', 'entry-B'] verifier tests/check.py: missing, unsupported or differs from trusted input
timeout 1 False ['entry-A', 'entry-B'] task.toml unsupported agent fields
image 1 False ['entry-A', 'entry-B'] environment.docker_image must bind the final platform digest
```

### Regression suite

`uv run pytest` exited 1:

```text
FAILED tests/integration/test_spacedock_solver_freeze_dir_mechanism.py::test_codex_runtime_dispatch_constructs_inner_agent
FAILED tests/integration/test_worktree_teardown_preserves_runs.py::test_worktree_remove_force_does_not_destroy_runs
FAILED tests/unit/test_generate_matrix_specs.py::test_matrix_specs_carry_query_mode_batch
FAILED tests/unit/test_rk_research_new.py::test_rk_research_new_creates_scaffold_tree
====== 4 failed, 915 passed, 12 skipped, 116 warnings in 89.28s (0:01:29) ======
```

Re-ran these exact four node IDs with `PYTHONPATH=<base>/src uv run --no-project --python <candidate-venv>/bin/python python -m pytest <node-ids>` in a detached checkout of `fcf23e3`: `4 failed in 4.65s`. Both runs reported the missing Spacedock plugin directory, missing Claude credentials, missing `data_root` key and absent scaffold `runs/.gitignore`, respectively. No new failure observed; these are non-blocking for this candidate, not a claim that the full suite is green.

### Findings and disposition

- **Resolved Material F1 (AC-1)**: With only entry-A changed to `[agent] timeout_sec = 1`, CLI exit changed from the cycle-1 false zero to 1, naming `agent`. Unmodified group still returns 0.
- **Resolved Material F2 (AC-3)**: With only entry-A changed to `https://badimage@<correct digest>`, CLI exit changed from the cycle-1 false zero to 1, naming `environment.docker_image`.
- **Blocking for delivery — Needs decision (surface, not a code defect).** User/workflow: captain deciding whether to accept the corrected candidate. Observable harm from automatic advancement: bypassing the agreed design-review limit. Boundary: `contract[docs/dev/.spacedock-state/task-variant-contract-validation.md#expected-surface-and-tolerance]` declares 405–670 changed lines ±25%; only the captain may accept more. Trigger: `git diff --numstat fcf23e3..2144aa9` totals 10 files, +860/−0; 28.4% over 670, outside the upper bound of 837.5. No AC narrowed. Proposed disposition: route the surface to the captain; no further code fix requested by this review.
- **Non-blocking:** four full-suite failures reproduced on the base as above. No new technical blocking findings.

### Summary

- DONE: Re-ran all four Verified-by clauses, both rejected reproductions, and the full suite on the corrected candidate.
- DONE: Recorded per-AC evidence and classified findings. Recommend technical pass; do not advance without the captain's surface decision. Candidate and entity unchanged. State sync could not authenticate to origin (`Permission denied (publickey)`); report available in local state checkout.
