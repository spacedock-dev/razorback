import json
import os
from copy import deepcopy

import pytest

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
    ledger.finish(
        "alpha", "r", {}, {"reasoning_output_tokens": 0}, cost=None, receipt_id="first"
    )
    assert ledger.admit("v0", "r", host) is None
    ledger.finish(
        "v0", "r", {}, {"reasoning_output_tokens": 0}, cost=1, receipt_id="second"
    )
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
        obs.setdefault("reasoning_output_tokens", 0)
        ledger.finish(
            arm, route, {"effort": "high"}, obs, cost=1, receipt_id=str(ledger.admitted)
        )

    event("a", "r", responses=0, effort="high")
    event("a", "r", responses=1, effort="high")  # positive resets the same route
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


@pytest.fixture
def run_pilot(declaration, monkeypatch, tmp_path):
    import subprocess
    import sys
    import time
    from unittest.mock import patch
    from typer.testing import CliRunner
    from razorback.cli import app
    from pathlib import Path
    from razorback.spec import matrix

    path, data = declaration
    host = tmp_path / "host.json"
    monkeypatch.setenv("RK_HOST_BOOKING_DIR", str(tmp_path))
    host.write_text(
        json.dumps(
            dict(
                host=os.uname().nodename,
                slots=2,
                occupied=1,
                min_disk_gb=0,
                max_load=1e6,
                valid_until=time.time() + 60,
            )
        )
    )

    def run(scenario, *, held=False):
        index = matrix.freeze(data, path.parent, "pilot", tmp_path / "bundle")
        doc = json.loads(index.read_bytes())

        real_run = subprocess.run

        worker = Path(matrix.__file__).with_name("matrix_harbor_check.py")

        def recording_worker(cmd, **kwargs):
            if cmd == [sys.executable, "-I", str(worker), "run"]:
                cmd = [
                    *cmd[:-2],
                    str(Path(__file__).with_name("record_queue.py")),
                    scenario,
                    *cmd[-2:],
                ]
            return real_run(cmd, **kwargs)

        monkeypatch.setattr(subprocess, "run", recording_worker)
        with patch("razorback.cli.run._run_canary"):
            result = CliRunner().invoke(
                app,
                [
                    "run",
                    str(index),
                    "--runs-dir",
                    str(tmp_path / "runs"),
                    "--host-policy",
                    str(host),
                ],
            )
        assert result.exit_code == (10 if held else 0), result.output
        if held:
            assert "admissions held" in result.output
        return index, tmp_path / "runs" / data["study"] / doc["digest"]

    return run


def test_run_creates_one_job_per_arm_and_reserves_before_submit(declaration, run_pilot):
    _, data = declaration
    data["policy"]["max_trials"] = 1
    _, root = run_pilot("reward", held=True)
    for a in ("alpha", "v0"):
        assert (root / a / "result.json").exists()
        cfg = json.loads((root / a / "config.json").read_text())
        assert cfg["n_concurrent_trials"] == 1 and cfg["retry"]["max_retries"] == 0
    assert [
        json.loads(line) for line in (root / "submitted.jsonl").read_text().splitlines()
    ] == [["0.28.0", "alpha", "model-051"]]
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
        effort="low", model="m", provider="openai", responses=1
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


@pytest.mark.parametrize(
    "item, expected",
    [
        ({"type": "web_search_call", "status": "completed"}, 1),
        ({"type": "unrecognized_item"}, None),
        ({"type": "message", "role": "user"}, 0),
    ],
)
def test_completed_native_response_evidence(tmp_path, item, expected):
    from razorback.spec.matrix_run import codex_evidence

    events = [
        ("turn_context", {"model": "m"}),
        ("response_item", item),
        ("event_msg", {"type": "task_complete"}),
    ]
    (tmp_path / "rollout-1.jsonl").write_text(
        "\n".join(
            json.dumps(dict(type=kind, payload=payload)) for kind, payload in events
        )
    )
    assert codex_evidence(tmp_path).get("responses") == expected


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


@pytest.mark.parametrize("required", [True, False])
def test_override_endpoint_requires_comparable_evidence(
    declaration, run_pilot, tmp_path, monkeypatch, required
):
    _, data = declaration
    route = "https://proxy.example.invalid/v1"
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(f"OPENAI_API_KEY=dummy\nOPENAI_BASE_URL={route}\n")
    data["arms"]["alpha"].update(
        agent=dict(kind="codex", model="m", reasoning_effort="low"),
        author_model="m",
        route=route,
        effort="low",
    )
    data["attempts"] = 2
    data["policy"]["require_telemetry"] = required

    _, run = run_pilot(
        "endpoint", held=True
    )  # Nop control has no effort/tokens on its second admission.
    decisions = [
        json.loads(s) for s in (run / "admissions.jsonl").read_text().splitlines()
    ]
    second = next(d for d in decisions if d["arm"] == "alpha" and d["attempt"] == 2)
    assert (second["decision"], second["reason"]) == (
        ("hold", f"route alpha/{route}: unknown route") if required else ("admit", None)
    )


def test_reward_parse_error_survives_receipt_aggregation(run_pilot):
    from razorback.spec.matrix_receipts import from_artifacts

    index, run = run_pilot("parse")
    rows, _ = from_artifacts(index, [], [run / "receipts.jsonl"])
    assert [r["outcome"] for r in rows] == ["unparsed", "infrastructure"]


@pytest.mark.parametrize("saved", [True, False])
def test_receipt_after_hold(run_pilot, declaration, tmp_path, saved):
    from razorback.spec.matrix_receipts import from_artifacts

    _, data = declaration
    data["attempts"] = 3  # exercise the default work/model.mpd in the frozen parent
    data["policy"]["slots"] = 2
    host = tmp_path / "host.json"
    host.write_text(json.dumps(dict(json.loads(host.read_text()), occupied=0)))
    index, run = run_pilot("delayed-saved" if saved else "delayed-empty", held=True)
    rows, _ = from_artifacts(index, [], [run / "receipts.jsonl"])
    first, trigger, held = sorted(
        (r for r in rows if r["arm"] == "alpha"), key=lambda r: r["attempt"]
    )
    (receipt,) = first["receipts"]
    assert first["outcome"] == ("timeout-with-model" if saved else "infrastructure")
    assert (
        receipt["observed"]["timeout"] == "TimeoutError"
        and receipt["observed"]["saved_model"] is saved
    )
    assert receipt["observed"]["model_artifact"] == "work/model.mpd"
    assert receipt["observed"]["model_artifact_source"] == "default"
    assert held["outcome"] == "missing" and not held["receipts"]
    assert (
        sum(
            json.loads(l)[1] == "alpha"
            for l in (run / "submitted.jsonl").read_text().splitlines()
        )
        == 2
    )
    decisions = [
        json.loads(l) for l in (run / "admissions.jsonl").read_text().splitlines()
    ]
    (stop,) = (d for d in decisions if d["arm"] == "alpha" and d["decision"] == "hold")
    assert (stop["scope"], stop["trigger_receipt_id"]) == (
        "arm/route",
        trigger["receipts"][0]["receipt_id"],
    )


@pytest.mark.parametrize("name,reward", [("model-053__TMbNyVX", 0), ("model-054__8mbUWtq", 1)])
def test_retained_timeouts_require_saved_artifact(tmp_path, name, reward):
    from pathlib import Path
    import shutil

    from harbor.models.trial.result import TrialResult
    from razorback.spec.matrix_run import observation

    fixture = Path(__file__).resolve().parents[2] / "fixtures/brickbench_timeouts" / name
    trial = shutil.copytree(fixture, tmp_path / name)
    result = TrialResult.model_validate_json((trial / "result.json").read_bytes())
    result.config.trials_dir = tmp_path  # the retained result names the original host
    artifact = "work/model.mpd"
    assert result.verifier_result.rewards == {"reward": reward}
    observed, _, outcome = observation(result, artifact)
    assert (outcome, observed["saved_model"]) == ("timeout-with-model", True)
    (trial / "artifacts" / artifact).unlink()
    observed, _, outcome = observation(result, artifact)
    assert (outcome, observed["saved_model"]) == ("infrastructure", False)
