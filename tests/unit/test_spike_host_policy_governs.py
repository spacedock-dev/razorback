"""Spike: the host policy file governs slots; no hard-coded per-host cap (CL authorized 4 on studfleet-claade)."""
import inspect
from razorback.spec import matrix_host


def test_no_hardcoded_slot_cap():
    src = inspect.getsource(matrix_host.book_trial)
    assert "min(p.slots" not in src and "slots=p.slots" in src
