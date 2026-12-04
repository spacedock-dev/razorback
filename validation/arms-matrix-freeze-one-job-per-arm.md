# Matrix freeze validation — REJECTED

**Candidate:** `arms-matrix-freeze-one-job-per-arm` at `69c8129` (base `fcf23e3`). Started with no tracked changes. Offline: no provider, registry image, container, or production credentials used. No candidate change authorized or made.

| AC | Result | Independently observed |
|---|---|---|
| AC-1 Registered parent and isolated children | PASS | Repeated full freeze was byte-identical; smoke and pilot shared the parent, not the index. Changing an instruction changed the revision without changing the pilot. Both 0.6.6 child configs generated one arm's tasks and one agent. Index, child and variant mutations refused before the run directory existed. Legacy nop wrote one YAML with `--allow-missing`. |
| AC-2 Exact selection and effective attempts | PASS | Full 200; matched alpha/v0 each 051,053; sparse alpha:051/v0:053; removing alpha:051 left only alpha:053 and v0:051,053 (no backfill). Preview matched the frozen ordered cells. Each translated 0.6.6 job generated two attempts per selected variant. Separate `JobPlan` probes passed for 0.27.0 (`n_attempts`) and 0.28.0 (`n_samples`); those were compatibility probes, not replacement RK executors. |
| AC-3 Invalid selection admits no compute | PASS | All eight invalid CLI cases failed and left no bundle. Additional CLI check for `no-such` printed `SpecError: no-such: unknown selection`, exit 10; output path absent. Resolver rejects before copying variants, lint, or job construction. |
| AC-4 Study/host controls on every admission | FAIL | Trial/spend limits, occupied slots, disk and load all held the second child in controlled runs. Separate scope and zero/unknown tests passed. But a provider label alone was treated as confirmation that the requested endpoint was wrong, holding a permitted second attempt. See F1. |
| AC-5 Reconciliation preserves the comparison | FAIL | Frozen full/smoke/qualification/changed-pin inputs and preclassified receipts produced the expected rows and deduplication. But receipts generated from Harbor's actual malformed-verifier-output exception reported infrastructure, and the wrong classification survived aggregation. See F2. |

## Findings for FO disposition

**F1 — blocking, Material, owned; propose fix.** User/workflow: direct Codex arm using RK's supported `OPENAI_BASE_URL` override. Harm: the first admitted trial's provider-only evidence falsely stops the next trial, even with optional telemetry. Boundary: `value-ac[AC-4]` — a confirmed identity mismatch is not missing endpoint evidence. Trigger: `requested()` treats the base URL as the route; `codex_evidence()` uses `session_meta.model_provider`, which names a provider, not a URL (`matrix_run.py:58–99`). Harbor configures the endpoint as `openai_base_url`, not as a renamed provider. The probe below uses provider `openai`, the matching model and effort, and no observed URL; the ledger records **confirmed route mismatch**. Compare like identities, preserve unknown when no comparable endpoint was observed, and test required vs optional telemetry.

**F2 — blocking, Material, owned; propose fix.** User/workflow: aggregate a completed verifier invocation whose reward cannot be parsed. Harm: output-parse failures count as infrastructure failures; the analyst cannot distinguish them in the outcome column. Boundary: `value-ac[AC-5]` — retain unparsed distinctly from infrastructure. Trigger: Harbor 0.6.6 `Verifier._parse_reward_text` throws `VerifierOutputParseError` for a non-numeric reward. Passing `ExceptionInfo.from_exception` through the actual receipt writer and `from_artifacts` gives `infrastructure` (`matrix_run.py:134–144`). Classify evidenced parse failures before the infrastructure fallback; test the production writer/reader boundary with parse and infrastructure exceptions side by side.

**Non-blocking:** the broad suite had only the two base failures the assignment excludes (`test_matrix_specs_carry_query_mode_batch`, `test_rk_research_new_creates_scaffold_tree`). No change to the thresholds or AC proposed. Surface: 22 files / 1,545 additions + deletions, 21.7% above the 1,270-line upper estimate, inside ~25% tolerance. **Gate recommendation: REJECTED**; no implementation fix or reviewer rerun authorized by this report.

## Commands and output

Run at the candidate root. `uv run --frozen pytest tests/unit/matrix -vv` → `21 passed in 15.63s`. AC-1: `test_exact_bundle_and_effective_jobs`, `test_revisions_leave_pilot_intact`; AC-2: those plus `test_selection` and both `test_modern_harbor_generates_isolated_jobs` parameters; AC-3: eight `test_bad_selection_before_reading_tasks` parameters. `uv run --frozen pytest -q tests/unit tests/cli tests/translate` → `2 failed, 828 passed, 110 warnings in 35.29s` (above). `uv run --frozen rk freeze examples/specs/arms/brickbench.yaml --subset no-such --out "$D/no-such"` → error above (`D` was a fresh temporary directory).

Additional probes (save each block under its indicated filename, then `uv run --frozen python <filename>` from the checkout). The only simulated queue component is submission; Harbor creates the real child plans and job artifacts. Host readings and telemetry are controlled inputs.

### limits.py — every second child held for the correct reason

Output, omitting Harbor progress: `spend [('alpha', 'admit', None), ('v0', 'hold', 'study spend limit')]`; other cases have the same first admission and second hold with `host slots`, `host disk`, `host load` respectively.

```python
import asyncio, json, tempfile, time, yaml
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
from harbor.trial.queue import TrialQueue
from harbor.models.trial.result import TrialResult
from razorback.spec.matrix import freeze, verified_children
from razorback.spec.matrix_run import run_matrix
base = Path('examples/specs/arms'); d = yaml.safe_load((base/'brickbench.yaml').read_text()); d['policy'].update(max_trials=4,max_usd=2)
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp); idx=freeze(d,base,'full',p/'bundle'); doc,kids=verified_children(idx)
    for case in ('spend','occupied','disk','load'):
        host=p/'host'; h=dict(slots=1,occupied=0,min_disk_gb=5,max_load=8,valid_until=time.time()+120); host.write_text(json.dumps(h)); v={'disk':10,'load':1}
        async def submit(_,c):
            if case=='occupied': h['occupied']=1; host.write_text(json.dumps(h))
            if case=='disk': v['disk']=4
            if case=='load': v['load']=9
            return TrialResult(task_name=c.task.path.name,trial_name=c.trial_name,trial_uri=(c.trials_dir/c.trial_name).as_uri(),task_id=c.task.get_task_id(),task_checksum='test',config=c,agent_info=dict(name='nop',version='1'),agent_result=dict(cost_usd=2 if case=='spend' else 0))
        with patch.object(TrialQueue,'submit',submit),patch('razorback.spec.matrix_run.shutil.disk_usage',lambda _: NS(free=v['disk']*1e9)),patch('razorback.spec.matrix_run.os.getloadavg',lambda: (v['load'],0,0)):
            try: asyncio.run(run_matrix(doc,kids,p/case,host))
            except ValueError as e: assert 'admissions held' in str(e)
        decisions=[json.loads(l) for l in (p/case/d['study']/doc['digest']/'admissions.jsonl').read_text().splitlines()]; print(case,[(r['arm'],r['decision'],r['reason']) for r in decisions])
```

### probe.py — both gate blockers

Output (progress omitted):

```text
alpha 1 admit None
alpha 2 hold arm alpha: confirmed route mismatch
v0 1 admit None
v0 2 admit None
outcomes: ['infrastructure', 'missing', 'infrastructure', 'infrastructure'] pairs: 0
```

Expected with optional telemetry, ample allowance and provider-only evidence: four admissions and four `unparsed` outcomes. Zero contrast pairs is correct (different author models).

```python
import asyncio, json, os, tempfile, time
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
import yaml
from harbor.models.trial.result import ExceptionInfo, TrialResult
from harbor.trial.queue import TrialQueue
from harbor.verifier.verifier import Verifier, VerifierOutputParseError
from razorback.spec.matrix import freeze, verified_children
from razorback.spec.matrix_run import run_matrix
from razorback.spec.matrix_receipts import from_artifacts

base = Path('examples/specs/arms').resolve()
d = yaml.safe_load((base/'brickbench.yaml').read_text())
d['attempts'] = 2
d['policy'].update(max_trials=4, max_usd=4)
route = 'https://proxy.example.invalid/v1'
d['arms']['alpha'].update(agent=dict(kind='codex', model='m', reasoning_effort='low'),
                          author_model='m', route=route, effort='low')
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp); os.chdir(root)
    (root/'.env').write_text('OPENAI_API_KEY=dummy\nOPENAI_BASE_URL='+route+'\n')
    idx = freeze(d, base, 'full', root/'bundle'); doc, children = verified_children(idx)
    host = root/'host'; host.write_text(json.dumps(dict(slots=2, occupied=1,
        min_disk_gb=0, max_load=1e6, valid_until=time.time()+60)))
    async def submit(_, cfg):
        sessions = cfg.trials_dir/cfg.trial_name/'agent/sessions'; sessions.mkdir(parents=True)
        events = [('session_meta', dict(model_provider='openai')), ('turn_context', dict(model='m',effort='low'))]
        if cfg.task.path.parent.name == 'alpha':
            (sessions/'rollout-1.jsonl').write_text('\n'.join(json.dumps(dict(type=k,payload=v)) for k,v in events))
        reward = sessions/'reward.txt'; reward.write_text('not-a-number')
        try: Verifier._parse_reward_text(NS(_trial_paths=NS(reward_text_path=reward)))
        except VerifierOutputParseError as exc: info = ExceptionInfo.from_exception(exc)
        return TrialResult(task_name=cfg.task.path.name, trial_name=cfg.trial_name,
            trial_uri=(cfg.trials_dir/cfg.trial_name).as_uri(), task_id=cfg.task.get_task_id(),
            task_checksum='test', config=cfg, agent_info=dict(name='fixture',version='1'),
            agent_result=dict(cost_usd=0), exception_info=info)
    with patch.object(TrialQueue, 'submit', submit):
        try: asyncio.run(run_matrix(doc, children,root/'runs',host))
        except ValueError as exc: assert 'admissions held' in str(exc)
    out = root/'runs'/d['study']/doc['digest']
    for line in (out/'admissions.jsonl').read_text().splitlines():
        r = json.loads(line); print(r['arm'],r['attempt'],r['decision'],r['reason'])
    rows, pairs = from_artifacts(idx, [], [out/'receipts.jsonl'])
    print('outcomes:', [r['outcome'] for r in rows], 'pairs:', len(pairs))
    os.chdir(base)
```

### receipts.py — positive artifact-boundary control

Output: `[('alpha', 1, 'timeout-with-model', 1), ('alpha', 2, 'unparsed', 1), ('v0', 1, 'missing', 0), ('v0', 2, 'infrastructure', 1)]`; `declared pairs: 2`. The final number in each row is the count of distinct receipts. Only preclassified receipts are used in this control.

```python
import json,tempfile,yaml
from pathlib import Path
from razorback.spec.matrix import freeze,verified_children
from razorback.spec.matrix_receipts import from_artifacts
base=Path('examples/specs/arms'); d=yaml.safe_load((base/'brickbench.yaml').read_text()); d['attempts']=2
with tempfile.TemporaryDirectory() as t:
    p=Path(t); idx={}; docs={}
    for s in ['full','smoke','qualification','revision']:
        if s=='revision': d['arms']['v0']['release_sha']='f'*40
        idx[s]=freeze(d,base,'full' if s=='revision' else s,p/s); docs[s]=verified_children(idx[s])[0]
    def r(s,arm,n,out,id):
        doc=docs[s]; return dict(study=d['study'],setting=d['setting'],parent_hash=doc['parent_hash'],index_digest=doc['digest'],arm=arm,task='model-051',attempt=n,outcome=out,receipt_id=id)
    a=r('smoke','alpha',1,'timeout-with-model','a'); rows=[a,a,r('full','alpha',1,'timeout-with-model','a'),r('full','alpha',2,'unparsed','b'),r('qualification','v0',1,'completed','c'),r('revision','v0',1,'completed','d'),r('full','v0',2,'infrastructure','e')]; receipts=p/'rs'; receipts.write_text('\n'.join(map(json.dumps,rows)))
    joined,pairs=from_artifacts(idx['full'],list(idx.values()),[receipts]); print([(x['arm'],x['attempt'],x['outcome'],len(x['receipts'])) for x in joined]); print('declared pairs:',len(pairs)); assert [x['outcome'] for x in joined]==['timeout-with-model','unparsed','missing','infrastructure']
```
