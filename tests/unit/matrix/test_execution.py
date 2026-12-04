from copy import deepcopy

from razorback.spec.matrix_admission import Host, Ledger, Policy
from razorback.spec.matrix_receipts import reconcile


def test_study_and_host_limits():
    p = Policy(max_trials=2, max_usd=2, reserve_usd=1, slots=2)
    host = Host(slots=2, occupied=0, disk_gb=10, min_disk_gb=5, load=1, max_load=3)
    for changes, reason in [
        ({"occupied": 2}, "host slots"),
        ({"disk_gb": 4}, "disk"),
        ({"load": 4}, "load"),
    ]:
        ledger = Ledger(p)
        assert reason in ledger.admit("alpha", "r", host.model_copy(update=changes))
        assert ledger.admitted == 0
    ledger = Ledger(p)
    assert ledger.admit("alpha", "r", host) is None
    assert "host slots" in ledger.admit(
        "v0", "r", host.model_copy(update={"occupied": 1})
    )
    ledger.finish("alpha", "r", {}, {}, cost=None)
    assert ledger.admit("v0", "r", host) is None
    ledger.finish("v0", "r", {}, {}, cost=1)
    assert "trial" in ledger.admit("alpha", "r", host)
    for changes, reason in [({"slots": 1}, "study slots"), ({"max_usd": 1}, "spend")]:
        ledger = Ledger(p.model_copy(update=changes))
        ledger.admit("alpha", "r", host)
        assert reason in ledger.admit("v0", "r", host)


def test_stops_are_scoped():
    ledger = Ledger(Policy(max_trials=30, max_usd=30, reserve_usd=1, slots=2))
    host = Host(slots=3, occupied=0, disk_gb=10, min_disk_gb=5, load=0, max_load=2)

    def event(arm, route, **obs):
        assert ledger.admit(arm, route, host) is None
        ledger.finish(arm, route, {"effort": "high"}, obs, cost=1)

    for arm in ("a", "b"):
        event(arm, "r", responses=0, effort="high")
    event("a", "r", effort="high")  # unknown breaks consecutiveness
    event("a", "r", responses=0, effort="high")
    event("a", "r", responses=0, effort="high")
    assert "zero" in ledger.admit("a", "r", host)
    event("a", "s", responses=1, effort="low")
    assert "effort" in ledger.admit("a", "s2", host)
    event("b", "s", effort="high")
    ledger.policy.require_telemetry = True
    event("b", "s")
    assert "unknown" in ledger.admit("b", "s", host)


def test_receipt_index_membership_not_execution():
    parent = {
        "study": "s",
        "setting": "condition",
        "contrasts": [["a", "b"]],
        "arms": {"a": {"author_model": "m"}, "b": {"author_model": "m"}},
    }
    full = dict(
        parent=parent,
        parent_hash="rev",
        digest="full",
        purpose="full",
        cells=[["a", "1", 1], ["b", "1", 1], ["a", "2", 1], ["b", "2", 1]],
    )
    smoke = dict(full, digest="smoke", purpose="contributing")
    qual = dict(full, digest="qual", purpose="qualification")

    def receipt(i, source, arm, task, outcome):
        return dict(
            receipt_id=i,
            index_digest=source,
            parent_hash="rev",
            study="s",
            setting="condition",
            arm=arm,
            task=task,
            attempt=1,
            outcome=outcome,
        )

    r = receipt("r", "smoke", "a", "1", "timeout-with-model")
    receipts = [
        r,
        r,
        receipt("r2", "full", "b", "1", "unparsed"),
        receipt("r3", "qual", "a", "2", "completed"),
        receipt("r4", "full", "b", "2", "infrastructure"),
    ]
    rows, pairs = reconcile(full, [full, smoke, qual], receipts)
    assert [row["outcome"] for row in rows] == [
        "timeout-with-model",
        "unparsed",
        "missing",
        "infrastructure",
    ]
    assert len(pairs) == 2 and rows[0]["receipts"] == [r]
    rows, _ = reconcile(
        full, [full, smoke], receipts + [dict(r, receipt_id="different")]
    )
    assert rows[0]["outcome"] == "conflict"
    changed = deepcopy(full)
    changed["parent"]["arms"]["b"]["author_model"] = "other"
    assert not reconcile(changed, [changed], [])[1]


def test_run_creates_one_job_per_arm_and_reserves_before_submit(
    declaration, monkeypatch, tmp_path
):
    import asyncio
    import json
    import time
    from harbor.models.trial.result import TrialResult
    from harbor.trial.queue import TrialQueue
    from razorback.spec import matrix
    from razorback.spec.matrix_run import run_matrix
    import pytest

    path, data = declaration
    data["policy"]["max_trials"] = 1
    index = matrix.freeze(data, path.parent, "pilot", tmp_path / "bundle")
    doc, children = matrix.verified_children(index)
    host = tmp_path / "host.json"
    host.write_text(
        json.dumps(
            dict(
                slots=2,
                occupied=1,
                min_disk_gb=0,
                max_load=1e6,
                valid_until=time.time() + 60,
            )
        )
    )
    submitted = []

    async def fake(self, config):
        submitted.append(config.task.path.name)
        return TrialResult(
            task_name=config.task.path.name,
            trial_name=config.trial_name,
            trial_uri=(config.trials_dir / config.trial_name).as_uri(),
            task_id=config.task.get_task_id(),
            task_checksum="test",
            config=config,
            agent_info={"name": "nop", "version": "test"},
            agent_result={"cost_usd": 1},
            verifier_result={"rewards": {"reward": 0}},
        )

    monkeypatch.setattr(TrialQueue, "submit", fake)
    with pytest.raises(ValueError, match="admissions held"):
        asyncio.run(run_matrix(doc, children, tmp_path / "runs", host))
    root = tmp_path / "runs" / doc["parent"]["study"] / doc["digest"]
    assert all((root / a / "result.json").exists() for a in ("alpha", "v0"))
    assert submitted == ["model-051"]
    receipts = [
        json.loads(s) for s in (root / "receipts.jsonl").read_text().splitlines()
    ]
    assert [(r["arm"], r["outcome"]) for r in receipts] == [("alpha", "completed")]
    decisions = [
        json.loads(s) for s in (root / "admissions.jsonl").read_text().splitlines()
    ]
    assert [(d["arm"], d["decision"], d["reason"]) for d in decisions] == [
        ("alpha", "admit", None),
        ("v0", "hold", "study trial limit"),
    ]


def test_turn_context_and_response_counts_are_observations(tmp_path):
    import json
    from razorback.spec.matrix_run import codex_evidence

    raw = tmp_path / "rollout-1.jsonl"
    events = [
        dict(type="session_meta", payload={"model_provider": "openai"}),
        dict(type="turn_context", payload={"effort": "low", "model": "m"}),
        dict(type="response_item", payload={"type": "function_call"}),
    ]

    def write():
        raw.write_text("".join(json.dumps(e) + "\n" for e in events))

    write()
    assert codex_evidence(tmp_path) == dict(
        effort="low", model="m", route="openai", responses=1
    )
    events.pop()
    write()
    assert "responses" not in codex_evidence(tmp_path)  # incomplete, not zero
    events.append(dict(type="event_msg", payload={"type": "task_complete"}))
    write()
    assert codex_evidence(tmp_path)["responses"] == 0
    events.append(
        dict(type="response_item", payload={"type": "message", "role": "assistant"})
    )
    write()
    assert codex_evidence(tmp_path)["responses"] == 1


def test_reconciliation_only_accepts_actual_revision_and_declared_source_cells():
    parent = {
        "study": "s",
        "setting": "a",
        "arms": {"x": {"author_model": "m"}, "y": {"author_model": "m"}},
        "contrasts": [["x", "y"]],
    }
    full = dict(
        parent=parent,
        parent_hash="p",
        digest="d",
        purpose="full",
        cells=[["x", "1", 1], ["y", "1", 1]],
    )
    smoke = dict(full, digest="smoke", purpose="contributing", cells=[["x", "1", 1]])
    changed = dict(full, digest="changed", parent_hash="revision")
    r = dict(
        receipt_id="r",
        index_digest="smoke",
        parent_hash="p",
        study="s",
        setting="a",
        arm="x",
        task="1",
        attempt=1,
        outcome="completed",
    )
    receipts = [
        dict(r, arm="y"),
        dict(r, index_digest="unknown"),
        dict(r, setting="b"),
        dict(r, parent_hash="revision", index_digest="changed"),
    ]
    rows, pairs = reconcile(full, [full, smoke, changed], receipts)
    assert [r["outcome"] for r in rows] == ["missing", "missing"] and len(pairs) == 1


def test_timeout_with_model_means_saved_build_not_model_tokens(tmp_path):
    from types import SimpleNamespace as NS
    from razorback.spec.matrix_run import observation

    result = NS(
        config=NS(trials_dir=tmp_path),
        trial_name="trial",
        exception_info=NS(exception_type="AgentTimeoutError"),
        agent_result=NS(metadata={}, n_output_tokens=200, cost_usd=None),
    )
    assert observation(result, "work/model.mpd")[2] == "infrastructure"
    model = tmp_path / "trial/artifacts/work/model.mpd"
    model.parent.mkdir(parents=True)
    model.write_text("build")
    assert observation(result, "work/model.mpd")[2] == "timeout-with-model"
