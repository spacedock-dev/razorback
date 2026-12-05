# Host admission and stop lines — independent validation

**Gate: REJECTED.** Candidate `da3a302`, base `312178f`. Four ACs pass. AC-3 fails: RK treats a completed native Codex web search as proof that the agent produced no response. Two such receipts suppress the next submission. No candidate changes.

## Stage Report: validation

- DONE: Reproduce the acceptance checks on the clean candidate. `uv run pytest -q tests/unit/matrix tests/unit/test_spike_codex_config_passthrough.py` → `53 passed, 2 warnings in 66.32s`. Warnings concern Python's multiprocessing fork in the race fixture, not the gate. Additional independent probes and exact commands below.
- DONE: Record per-AC evidence, findings and gate decision. Report only; no edits to entity or production. Two known unrelated base failures outside this focused run were not used in the decision.

| AC | Verdict | Observed evidence |
|---|---|---|
| 1 | PASS | `test_last_slot_race`: with 1 external occupant / 2 slots and two independent processes using different policy paths, exactly one booked and one received `host slots` before release; the copy then booked. `test_pilot_floor_and_ceiling_do_not_leak_to_other_hosts` exercised isolated host roots and different limits; `test_study_and_host_limits` exercised the tighter study limit. |
| 2 | PASS | `test_live_probe` accepted 5e9 bytes at the load ceiling; refused 5e9−1, over-load, expired, wrong host and failed disk read without a marker or spend. Pilot/nonpilot floor and ceiling checks passed. Independent booking probe below: zero trial/spend budgets each preserved running, admitted, spend and marker count. |
| 3 | **FAIL** | `test_stops_are_scoped`, `test_duplicate_terminal_observations` and `test_turn_context_and_response_counts_are_observations` passed for their covered inputs: interleaved keys, duplicate finish, positive/unknown resets, completed empty and incomplete logs. Independent reducer → ledger → booking probe produced a zero stop on two **nonempty** trials; see F1. |
| 4 | PASS | `test_terminal_provenance` and the independent 24-case cross product below checked matching/mismatching/missing/conflicting effort × explicit zero/positive/missing tokens × telemetry flag, with misleading adapter metadata. Only confirmed low effort caused arm mismatch; unknowns required review. `test_override_endpoint_requires_comparable_evidence` passed with both flag settings. Example on-disk alpha receipt from its required run: `{"model":"m","route":null,"effort":"low","responses":1,"provider":"openai","reasoning_output_tokens":0}`. |
| 5 | PASS | Both `test_receipt_after_hold` variants completed a blocked callback across the hold. Exactly two alpha submits; hold identified the trigger receipt and arm/route; third indexed cell remained missing. Original timeout receipt had `TimeoutError` and respectively `true`/`false` saved flag, reconciled to `timeout-with-model`/`infrastructure`. `test_reward_parse_error_survives_receipt_aggregation` preserved unparsed/infrastructure controls. |

### Blocking finding F1 — false zero on native tool response (Material; owned)

- Released user/workflow: operator runs a Codex matrix with structured rollouts; `web_search_call` is a native `response_item` recognized by both Razorback's `audit/harbor_codex.py` and installed Harbor's Codex trajectory converter as a tool call.
- Observable harm: the third matching cell is refused before queue submission, although neither preceding receipt demonstrated zero responses.
- Boundary: `value-ac[AC-3]` only two distinct **proven zero** trials may trigger this hold. A completed search call is positive evidence even if there is no final assistant message.
- Trigger: see replay below. Each trial has a separate directory, receipt ID, consistent turn context, completed search item, task-complete marker and explicit reasoning metric of 0. The reducer ignores the search item and emits 0 on both trials. No missing effort/token hold masks the result.
- Proposed disposition (advisory, not authorization): return to implementation. Count native model-generated tool responses including web search; where an unrecognized response item prevents proving zero, retain unknown instead. Verify the next booking reaches submit for the reproduced pair, while genuinely empty complete trials still stop and replayed finishes do not advance the streak. No AC change needed.

Non-blocking findings: none. Scope check: 12 files, 578 insertions + 103 deletions = 681 changed lines, within +30% of estimated high end (555); no tolerance decision needed.

### Summary

Booking, resource checks, telemetry provenance and in-flight receipt handling passed offline. Reject on one independently reproduced false stop, despite a green candidate suite. State committed locally; the state push was refused (`Permission denied (publickey)`).

### Independent replay

Run from the candidate worktree; save this block as `/tmp/rk-host-independent.py`, then execute `uv run --frozen --no-sync python /tmp/rk-host-independent.py`.

```python
from itertools import product
import json, tempfile, os, time, shutil
from pathlib import Path
from types import SimpleNamespace as N
from razorback.spec.matrix_admission import Ledger, Policy
from razorback.spec.matrix_host import book_trial
from razorback.spec.matrix_run import observation

def study(**kw):
    return Ledger(Policy(**(dict(max_trials=8,max_usd=8,slots=4,reserve_usd=1)|kw)))
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp); p=d/'host.json'; os.environ['RK_HOST_BOOKING_DIR']=tmp
    p.write_text(json.dumps(dict(host=os.uname().nodename,slots=5,occupied=1,min_disk_gb=0,max_load=1e6,valid_until=time.time()+90)))
    def book(l): return book_trial(p,d,l,'a','r',{})
    for cap in (dict(max_usd=0),dict(max_trials=0)):
        l=study(**cap); marker,why=book(l)
        print(why, (l.admitted,l.running,l.spend),len(list(d.glob('trial-*')))); assert marker is None and (l.admitted,l.running,l.spend)==(0,0,0) and not list(d.glob('trial-*'))
    s=d/'t/agent/sessions'; s.mkdir(parents=True); f=s/'rollout-1.jsonl'; tr=s.parent/'trajectory.json'
    result=N(config=N(trials_dir=d),trial_name='t',agent_result=N(metadata={'observed':{'effort':'low','responses':0}},cost_usd=1),exception_info=None,verifier_result=None)
    def write(events): f.write_text('\n'.join(json.dumps(dict(type=k,payload=v)) for k,v in events))
    for efforts,tokens,required in product((['xhigh'],['low'],[],['low','xhigh']),(0,13,None),(True,False)):
        write([('turn_context',dict(model='m',effort=e)) for e in efforts]); tr.write_text(json.dumps({'final_metrics':{'extra':{} if tokens is None else {'reasoning_output_tokens':tokens}}}))
        obs,_,_=observation(result); exp=efforts[0] if len(efforts)==1 else None
        assert (obs['effort'],obs['reasoning_output_tokens'])==(exp,tokens)
        l=study(require_telemetry=required); m,_=book(l); l.finish('a','r',{'effort':'xhigh'},obs,cost=1,receipt_id='t'); m.unlink(); assert ('a' in l.arm_holds)==(exp=='low'); assert (('a','r') in l.route_holds)==(exp is None or tokens is None or required)
    print('24 provenance/scope cases passed')
    write([('turn_context',dict(model='m',effort='xhigh')),('response_item',dict(type='web_search_call',status='completed',action={'type':'search','query':'test'})),('event_msg',dict(type='task_complete'))]); tr.write_text('{"final_metrics":{"extra":{"reasoning_output_tokens":0}}}')
    l=study()
    for rid in ('first','second'):
        result.trial_name=rid; shutil.copytree(d/'t',d/rid); m,_=book(l); obs,_,_=observation(result); print(rid,'web_search_call -> responses',obs['responses']); l.finish('a','r',{'effort':'xhigh'},obs,cost=1,receipt_id=rid); m.unlink()
    print('next booking:',book(l)[1])

```

Observed stdout:

```text
study spend limit (0, 0, Decimal('0')) 0
study trial limit (0, 0, Decimal('0')) 0
24 provenance/scope cases passed
first web_search_call -> responses 0
second web_search_call -> responses 0
next booking: route a/r: consecutive zero responses
```
