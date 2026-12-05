import json
import multiprocessing as mp
import os
import shutil
import time
from types import SimpleNamespace as NS

import pytest

from razorback.spec.matrix_admission import Host, Ledger, Policy
from razorback.spec.matrix_run import observation


def ledger():
    return Ledger(Policy(max_trials=8, slots=4, max_usd=8, reserve_usd=1))


@pytest.fixture
def policy(tmp_path, monkeypatch):
    monkeypatch.setenv('RK_HOST_BOOKING_DIR', str(tmp_path))
    path = tmp_path / 'host.json'
    path.write_text(json.dumps(dict(host=os.uname().nodename, occupied=1, slots=2,
                                    min_disk_gb=0, max_load=1e6, valid_until=time.time()+90)))
    return path


def book(path, ledger):
    from razorback.spec.matrix_host import book_trial
    return book_trial(path, path.parent, ledger, 'a', 'r', {'study': path.name})


def race(path, start, release, results):
    start.wait(10)
    reservation, reason = book(path, ledger())
    results.put(reason)
    if reservation:
        release.wait(10)
        reservation.unlink()


def test_last_slot_race(policy):
    copy = policy.with_name('second.json')
    shutil.copy(policy, copy)
    start, release, results = mp.Barrier(2), mp.Event(), mp.Queue()
    processes = [mp.Process(target=race, args=(p,start,release,results)) for p in (policy,copy)]
    for proc in processes:
        proc.start()
    try:
        assert {results.get(timeout=12), results.get(timeout=12)} == {None, 'host slots'}
    finally:
        release.set()
        for proc in processes:
            proc.join(15)
    assert book(copy, ledger())[1] is None


@pytest.mark.parametrize('change,free,load,reason', [({}, 5e9, 2, None), ({}, 5e9-1, 1,'host disk'),
    ({}, 5e9, 2.1, 'host load'), ({'valid_until':0},5e9,1,'expired'), ({'host':'elsewhere'},5e9,1,'identity'),
    ({},None,0,'unknown')])
def test_live_probe(policy, monkeypatch, change, free, load, reason):
    data = dict(json.loads(policy.read_text()), min_disk_gb=5, max_load=2)
    policy.write_text(json.dumps(data | change))
    def disk(_):
        if free is None:
            raise OSError('probe failed')
        return NS(free=free)
    monkeypatch.setattr(shutil,'disk_usage',disk)
    monkeypatch.setattr(os,'getloadavg',lambda: (load,0,0))
    study = ledger()
    reservation, decision = book(policy,study)
    if reason:
        assert reason in decision and reservation is None
        assert not study.admitted and not study.spend and not list(policy.parent.glob('trial-*.json'))
    else:
        assert reservation.exists() and decision is None


@pytest.mark.parametrize('efforts,tokens,expected', [(['xhigh'],0,'xhigh'), (['low'],12,'low'),
    (['low','xhigh'],None,None), ([],False,None)])
@pytest.mark.parametrize('required',[False,True])
def test_terminal_provenance(tmp_path, efforts, tokens, expected, required):
    agent = tmp_path/'trial/agent'; sessions = agent/'sessions'; sessions.mkdir(parents=True)
    events = [dict(type='turn_context',payload=dict(effort=e,model='m')) for e in efforts]
    (sessions/'rollout-test.jsonl').write_text('\n'.join(map(json.dumps,events)))
    (agent/'trajectory.json').write_text(json.dumps(dict(final_metrics=dict(extra=dict(reasoning_output_tokens=tokens)))))
    result = NS(config=NS(trials_dir=tmp_path), trial_name='trial', exception_info=None, verifier_result=None,
                agent_result=NS(metadata={'observed':{'effort':'misleading','responses':0}},cost_usd=None,n_output_tokens=0))
    observed, _, _ = observation(result)
    assert observed['effort'] == expected and observed['responses'] is None
    assert observed['reasoning_output_tokens'] == (tokens if type(tokens) is int else None)
    study = ledger(); study.policy.require_telemetry = required
    host = Host(slots=4,occupied=0,disk_gb=10,min_disk_gb=0,load=0,max_load=2)
    assert study.admit('a','r',host) is None
    study.finish('a','r',{'effort':'xhigh'},observed,cost=None,receipt_id='one')
    assert ('a' in study.arm_holds) == (expected == 'low')
    if not expected:
        assert 'unknown' in study.admit('a','r',host)
        assert study.admit('a','other',host) is None


@pytest.mark.parametrize('saved',[True,False])
def test_hold_while_trial_outstanding(policy, saved):
    from razorback.spec.matrix_receipts import reconcile
    policy.write_text(json.dumps(dict(json.loads(policy.read_text()),slots=4)))
    study=ledger()
    delayed, _ = book(policy,study)
    def zero(receipt):
        study.finish('a','r',{}, {'responses':0, 'reasoning_output_tokens':0},cost=1,receipt_id=receipt)
    for i in ('first','second'):
        marker, reason = book(policy,study)
        assert marker and reason is None
        zero(i); zero(i)  # replay cannot affect capacity, cost or streak
        marker.unlink()
    assert book(policy,study)[1] == 'route a/r: consecutive zero responses'
    assert study.running == 1 and delayed.exists()
    root = policy.parent
    if saved:
        artifact=root/'delayed/artifacts/model'; artifact.parent.mkdir(parents=True); artifact.touch()
    result=NS(config=NS(trials_dir=root),trial_name='delayed',exception_info=NS(exception_type='AgentTimeoutError'),agent_result=None)
    observed,cost,outcome=observation(result,'model')
    assert observed['timeout'] == 'AgentTimeoutError' and observed['saved_model'] == saved
    study.finish('a','r',{},observed,cost=cost,receipt_id='delayed')
    delayed.unlink()
    index=dict(parent=dict(study='s',setting='x',contrasts=[]),digest='d',parent_hash='p',purpose='qualification',cells=[['a','t',i] for i in (1,2,3,4)])
    receipts=[dict(study='s',setting='x',arm='a',task='t',attempt=i,index_digest='d',parent_hash='p',receipt_id=r,outcome=o) for i,(r,o) in enumerate([('delayed',outcome),('first','completed'),('second','completed')],1)]
    rows,_=reconcile(index,[index],receipts)
    assert [r['outcome'] for r in rows]==['timeout-with-model' if saved else 'infrastructure','completed','completed','missing']
    assert rows[0]['receipts'] == receipts[:1]
