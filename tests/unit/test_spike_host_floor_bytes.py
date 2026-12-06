"""Spike: the host disk floor is enforced in exact bytes (GiB), with shared capacity across processes."""
import json, os, time
import pytest
from razorback.spec import matrix_host
from razorback.spec.matrix_admission import Host, Ledger, Policy

GIB = 2 ** 30


def _host(free_bytes):
    return Host(slots=4, occupied=0, disk_gb=free_bytes / 2**30, min_disk_gb=5, load=0, max_load=3)


@pytest.mark.parametrize("delta,ok", [(-1, False), (0, True), (1, True)])
def test_floor_minus_exact_plus_one_byte(delta, ok):
    ledger = Ledger(Policy(max_trials=99, max_usd=99, reserve_usd=1, slots=4))
    free = 5 * GIB + delta
    reason = ledger.check("arm", "route", _host(free))
    assert (reason is None) is ok, reason


def test_four_admitted_fifth_refused_by_shared_booking(tmp_path, monkeypatch):
    """Four trials book into the shared directory; the fifth is refused on host slots (policy governs, no cap)."""
    book = tmp_path / "booking"; book.mkdir()
    (book / "host.json").write_text(json.dumps({"host": os.uname().nodename, "slots": 4, "occupied": 0, "min_disk_gb": 5,
                                                "max_load": 6.0, "valid_until": time.time() + 600}))
    policy = book / "host.json"
    monkeypatch.setenv("RK_HOST_BOOKING_DIR", str(book))
    monkeypatch.setattr(matrix_host.shutil, "disk_usage", lambda p: type("U", (), {"free": 20 * GIB})())
    # Exercise the slot cap, not this machine's instantaneous load.
    monkeypatch.setattr(matrix_host.os, "getloadavg", lambda: (0.0, 0.0, 0.0))
    ledger = Ledger(Policy(max_trials=99, max_usd=99, reserve_usd=1, slots=4))
    results = []
    for i in range(5):
        marker, reason = matrix_host.book_trial(policy, tmp_path, ledger, "arm", "route", {"task": f"t{i}"})
        results.append((marker is not None, reason))  # book_trial's ledger counts running/admitted itself
    assert [r[0] for r in results] == [True, True, True, True, False]
    assert results[4][1] in ("study slots", "host slots")  # policy slots = 4 governs both
