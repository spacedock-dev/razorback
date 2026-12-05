"""Host-wide, crash-conservative admission at the matrix submit boundary."""

import fcntl
import json
import os
from pathlib import Path
import shutil
import time
from uuid import uuid4

from pydantic import Field

from razorback.spec.matrix_admission import Host, Strict


class HostPolicy(Strict):
    host: str
    slots: int = Field(gt=0, strict=True)
    occupied: int = Field(ge=0, strict=True)
    min_disk_gb: float = Field(ge=0, strict=True)
    max_load: float = Field(ge=0, strict=True)
    valid_until: float = Field(strict=True)


def book_trial(path, runs_dir, ledger, arm, route, identity):
    """Return a marker or a refusal. Caller unlinks only after a durable receipt."""
    directory = os.environ.get("RK_HOST_BOOKING_DIR")
    if not directory or not Path(directory).is_absolute():
        return None, "host booking directory unknown"
    root = Path(directory)
    try:
        with (root / "booking.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            p = HostPolicy.model_validate_json((root / "host.json").read_bytes())
            if (
                p.host != os.uname().nodename
                or HostPolicy.model_validate_json(path.read_bytes()) != p
            ):
                return None, "host identity or current policy differs"
            managed = sum(name.startswith("trial-") for name in os.listdir(root))
            # The host policy file governs (CL sets slots per host); no host-specific cap is baked into code.
            host = Host(
                slots=p.slots,
                # markers still present in the shared directory minus this ledger's own running trials
                # (a marker is unlinked once its receipt is durable, so never below zero)
                occupied=p.occupied + max(0, managed - ledger.running),
                min_disk_gb=max(p.min_disk_gb, 5),
                max_load=p.max_load,
                # GiB, not GB: the floor is min_disk_gb GiB in exact bytes (5 GiB = 5,368,709,120 B), not 5e9.
                disk_gb=shutil.disk_usage(runs_dir).free / 2**30,
                load=os.getloadavg()[0],
            )
            if p.valid_until <= time.time():
                return None, "host occupancy unknown: expired snapshot"
            reason = ledger.check(arm, route, host)
            if reason:
                return None, reason
            marker = root / f"trial-{uuid4()}.json"
            file = marker.open("x")
            try:
                with file:
                    json.dump(dict(identity, run=str(runs_dir)), file)
                    file.flush()
                    os.fsync(file.fileno())
                fd = os.open(root, os.O_DIRECTORY)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
            except OSError:
                # No submit occurred. A crash, in contrast, leaves its marker.
                marker.unlink()
                raise
            ledger.reserve()
            return marker, None
    except (OSError, ValueError) as exc:
        return None, f"host admission unknown: {exc}"
