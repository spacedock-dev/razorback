from copy import deepcopy

from razorback.spec.matrix_admission import Host, Ledger, Policy
from razorback.spec.matrix_receipts import reconcile


def test_study_and_host_limits():
    p=Policy(max_trials=2,max_usd=2,reserve_usd=1,slots=2)
    host=Host(slots=2,occupied=0,disk_gb=10,min_disk_gb=5,load=1,max_load=3)
    for changes,reason in [({'occupied':2},'host slots'),({'disk_gb':4},'disk'),({'load':4},'load')]:
        ledger=Ledger(p)
        assert reason in ledger.admit('alpha','r',host.model_copy(update=changes))
        assert ledger.admitted==0
    ledger=Ledger(p)
    assert ledger.admit('alpha','r',host) is None
    assert 'host slots' in ledger.admit('v0','r',host.model_copy(update={'occupied':1}))
    ledger.finish('alpha','r',{}, {}, cost=None)
    assert ledger.admit('v0','r',host) is None
    ledger.finish('v0','r',{}, {}, cost=1)
    assert 'trial' in ledger.admit('alpha','r',host)
    for changes,reason in [({'slots':1},'study slots'),({'max_usd':1},'spend')]:
        ledger=Ledger(p.model_copy(update=changes));ledger.admit('alpha','r',host)
        assert reason in ledger.admit('v0','r',host)


def test_stops_are_scoped():
    ledger=Ledger(Policy(max_trials=30,max_usd=30,reserve_usd=1,slots=2))
    host=Host(slots=3,occupied=0,disk_gb=10,min_disk_gb=5,load=0,max_load=2)
    def event(arm,route,**obs):
        assert ledger.admit(arm,route,host) is None
        ledger.finish(arm,route,{'effort':'high'},obs,cost=1)
    for arm in ('a','b'): event(arm,'r',output_tokens=0,effort='high')
    event('a','r',effort='high') # unknown breaks consecutiveness
    event('a','r',output_tokens=0,effort='high');event('a','r',output_tokens=0,effort='high')
    assert 'zero' in ledger.admit('a','r',host)
    event('a','s',output_tokens=1,effort='low')
    assert 'effort' in ledger.admit('a','s2',host)
    event('b','s',effort='high')
    ledger.policy.require_telemetry=True
    event('b','s')
    assert 'unknown' in ledger.admit('b','s',host)


def test_receipt_index_membership_not_execution():
    parent={'study':'s','setting':'condition','contrasts':[['a','b']], 'arms':{'a':{'author_model':'m'},'b':{'author_model':'m'}}}
    full=dict(parent=parent,parent_hash='rev',digest='full',purpose='full',cells=[['a','1',1],['b','1',1],['a','2',1],['b','2',1]])
    smoke=dict(full,digest='smoke',purpose='contributing'); qual=dict(full,digest='qual',purpose='qualification')
    def receipt(i,source,arm,task,outcome):
        return dict(receipt_id=i,index_digest=source,parent_hash='rev',study='s',setting='condition',arm=arm,task=task,attempt=1,outcome=outcome)
    r=receipt('r','smoke','a','1','timeout-with-model')
    receipts=[r,r,receipt('r2','full','b','1','unparsed'),receipt('r3','qual','a','2','completed'),receipt('r4','full','b','2','infrastructure')]
    rows,pairs=reconcile(full,[full,smoke,qual],receipts)
    assert [row['outcome'] for row in rows]==['timeout-with-model','unparsed','missing','infrastructure']
    assert len(pairs)==2 and rows[0]['receipts']==[r]
    rows,_=reconcile(full,[full,smoke],receipts+[dict(r,receipt_id='different')]);assert rows[0]['outcome']=='conflict'
    changed=deepcopy(full); changed['parent']['arms']['b']['author_model']='other'
    assert not reconcile(changed,[changed],[])[1]
