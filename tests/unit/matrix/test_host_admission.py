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
    monkeypatch.setenv("RK_HOST_BOOKING_DIR", str(tmp_path))
    path = tmp_path / "host.json"
    path.write_text(
        json.dumps(
            dict(
                host=os.uname().nodename,
                occupied=1,
                slots=2,
                min_disk_gb=0,
                max_load=1e6,
                valid_until=time.time() + 90,
            )
        )
    )
    return path


def book(path, ledger):
    from razorback.spec.matrix_host import book_trial

    return book_trial(path, path.parent, ledger, "a", "r", {"study": path.name})


def race(path, start, release, results):
    start.wait(10)
    reservation, reason = book(path, ledger())
    results.put(reason)
    if reservation:
        release.wait(10)
        reservation.unlink()


def test_last_slot_race(policy):
    copy = policy.with_name("second.json")
    shutil.copy(policy, copy)
    start, release, results = mp.Barrier(2), mp.Event(), mp.Queue()
    processes = [
        mp.Process(target=race, args=(p, start, release, results))
        for p in (policy, copy)
    ]
    for proc in processes:
        proc.start()
    try:
        assert {results.get(timeout=12), results.get(timeout=12)} == {
            None,
            "host slots",
        }
    finally:
        release.set()
        for proc in processes:
            proc.join(15)
    assert book(copy, ledger())[1] is None


@pytest.mark.parametrize(
    "change,free,load,reason",
    [
        ({}, 5 * 2**30, 2, None),
        ({}, 5 * 2**30 - 1, 1, "host disk"),
        ({}, 5 * 2**30, 2.1, "host load"),
        ({"valid_until": 0}, 5 * 2**30, 1, "expired"),
        ({"host": "elsewhere"}, 5 * 2**30, 1, "identity"),
        ({}, None, 0, "unknown"),
    ],
)
def test_live_probe(policy, monkeypatch, change, free, load, reason):
    data = dict(json.loads(policy.read_text()), min_disk_gb=5, max_load=2)
    policy.write_text(json.dumps(data | change))

    def disk(_):
        if free is None:
            raise OSError("probe failed")
        return NS(free=free)

    monkeypatch.setattr(shutil, "disk_usage", disk)
    monkeypatch.setattr(os, "getloadavg", lambda: (load, 0, 0))
    study = ledger()
    reservation, decision = book(policy, study)
    if reason:
        assert reason in decision and reservation is None
        assert (
            not study.admitted
            and not study.spend
            and not list(policy.parent.glob("trial-*.json"))
        )
    else:
        assert reservation.exists() and decision is None


@pytest.mark.parametrize(
    "efforts,tokens,expected",
    [
        (["xhigh"], 0, "xhigh"),
        (["low"], 12, "low"),
        (["low", "xhigh"], None, None),
        ([], False, None),
        (["xhigh"], None, "xhigh"),
    ],
)
@pytest.mark.parametrize("required", [False, True])
def test_terminal_provenance(tmp_path, efforts, tokens, expected, required):
    agent = tmp_path / "trial/agent"
    sessions = agent / "sessions"
    sessions.mkdir(parents=True)
    events = [
        dict(type="turn_context", payload=dict(effort=e, model="m")) for e in efforts
    ]
    (sessions / "rollout-test.jsonl").write_text("\n".join(map(json.dumps, events)))
    (agent / "trajectory.json").write_text(
        json.dumps(dict(final_metrics=dict(extra=dict(reasoning_output_tokens=tokens))))
    )
    result = NS(
        config=NS(trials_dir=tmp_path),
        trial_name="trial",
        exception_info=None,
        verifier_result=None,
        agent_result=NS(
            metadata={"observed": {"effort": "misleading", "responses": 0}},
            cost_usd=None,
            n_output_tokens=0,
        ),
    )
    observed, _, _ = observation(result)
    assert observed["effort"] == expected and observed["responses"] is None
    assert observed["reasoning_output_tokens"] == (
        tokens if type(tokens) is int else None
    )
    study = ledger()
    study.policy.require_telemetry = required
    host = Host(slots=4, occupied=0, disk_gb=10, min_disk_gb=0, load=0, max_load=2)
    assert study.admit("a", "r", host) is None
    study.finish("a", "r", {"effort": "xhigh"}, observed, cost=None, receipt_id="one")
    assert ("a" in study.arm_holds) == (expected == "low")
    if not expected or tokens is None:
        assert "unknown" in study.admit("a", "r", host)
        assert study.admit("a", "other", host) is None


def test_duplicate_terminal_observations(policy, monkeypatch):
    # The host-booking cherry-pick (5d6387b) removes the pilot-specific two-slot clamp.
    host = "terminal-replay-test"
    monkeypatch.setattr(os, "uname", lambda: NS(nodename=host))
    policy.write_text(json.dumps(dict(json.loads(policy.read_text()), host=host, slots=4)))
    study = ledger()
    delayed, _ = book(policy, study)

    def zero(receipt):
        study.finish(
            "a",
            "r",
            {},
            {"responses": 0, "reasoning_output_tokens": 0},
            cost=1,
            receipt_id=receipt,
        )

    for i in ("first", "second"):
        marker, reason = book(policy, study)
        assert marker and reason is None
        zero(i)
        zero(i)  # replay cannot affect capacity, cost or streak
        marker.unlink()
    assert book(policy, study)[1] == "route a/r: consecutive zero responses"
    assert study.running == 1 and delayed.exists()
    assert (
        study.decision_details("a", "r", study.route_holds["a", "r"])[
            "trigger_receipt_id"
        ]
        == "second"
    )


def test_pilot_floor_applies_and_policy_governs_slots(policy, monkeypatch):
    """The 5 GiB floor applies on the pilot host regardless of the policy's lower floor; slots come from the
    policy file (no hard-coded per-host cap), and the floor is exact bytes (GiB)."""
    def install(path, host):
        path.parent.mkdir(exist_ok=True, parents=True)
        monkeypatch.setattr(os, "uname", lambda: NS(nodename=host))
        monkeypatch.setenv("RK_HOST_BOOKING_DIR", str(path.parent))
        path.write_text(json.dumps(dict(host=host, occupied=1, slots=4, min_disk_gb=0, max_load=1e6, valid_until=time.time() + 90)))

    install(policy, "studfleet-claude")
    monkeypatch.setattr(shutil, "disk_usage", lambda _: NS(free=5 * 2**30))
    led = ledger()
    booked = [book(policy, led) for _ in range(3)]  # occupied 1 + own 3 = 4 = policy slots
    assert all(b[0] for b in booked), booked
    assert book(policy, led)[1] in ("host slots", "study slots")
    for stale in policy.parent.glob("trial-*.json"):
        stale.unlink()  # the slot check precedes the disk check: clear the four markers first
    monkeypatch.setattr(shutil, "disk_usage", lambda _: NS(free=5 * 2**30 - 1))
    assert book(policy, ledger())[1] == "host disk"