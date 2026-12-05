"""One lifetime ledger for the sequential jobs of a frozen comparison."""

from collections import Counter
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Policy(Strict):
    max_trials: int = Field(ge=0)
    max_usd: Decimal = Field(ge=0)
    reserve_usd: Decimal = Field(gt=0)
    slots: int = Field(gt=0)
    require_telemetry: bool = False


class Host(Strict):
    slots: int = Field(ge=0)
    occupied: int = Field(ge=0)
    disk_gb: float = Field(ge=0)
    min_disk_gb: float = Field(ge=0)
    load: float = Field(ge=0)
    max_load: float = Field(ge=0)


class Ledger:
    def __init__(self, policy: Policy):
        self.policy = policy
        self.admitted = self.running = 0
        self.spend = Decimal(0)
        self.arm_holds = {}
        self.route_holds = {}
        self.zeros = Counter()
        self.finished = set()
        self.triggers = {}

    def check(self, arm: str, route: str, host: Host) -> str | None:
        for blocked, reason in (
            (arm in self.arm_holds, self.arm_holds.get(arm)),
            ((arm, route) in self.route_holds, self.route_holds.get((arm, route))),
            (self.admitted >= self.policy.max_trials, "study trial limit"),
            (self.running >= self.policy.slots, "study slots"),
            (
                self.spend + self.policy.reserve_usd > self.policy.max_usd,
                "study spend limit",
            ),
            (host.occupied + self.running >= host.slots, "host slots"),
            (host.disk_gb < host.min_disk_gb, "host disk"),
            (host.load > host.max_load, "host load"),
        ):
            if blocked:
                return reason
        return None

    def admit(self, arm, route, host):
        reason = self.check(arm, route, host)
        if not reason:
            self.reserve()
        return reason

    def reserve(self):
        self.admitted += 1
        self.running += 1
        self.spend += self.policy.reserve_usd

    def finish(self, arm, route, requested, observed, *, cost, receipt_id):
        if receipt_id in self.finished:
            return
        self.finished.add(receipt_id)
        self.running -= 1
        if cost is not None:
            charge = Decimal(str(cost))
            if not charge.is_finite() or charge < 0:
                raise ValueError("invalid observed charge")
            self.spend += charge - self.policy.reserve_usd
        key = arm, route

        def hold(store, scope_key, reason):
            if scope_key not in store:
                store[scope_key] = reason
                self.triggers[scope_key] = receipt_id

        for field, expected in requested.items():
            if observed.get(field) is not None and observed[field] != expected:
                hold(self.arm_holds, arm, f"arm {arm}: confirmed {field} mismatch")
            elif observed.get(field) is None and (
                self.policy.require_telemetry or field == "effort"
            ):
                hold(self.route_holds, key, f"route {arm}/{route}: unknown {field}")
        output = observed.get("responses")
        self.zeros[key] = (
            self.zeros[key] + 1 if type(output) is int and output == 0 else 0
        )
        if self.zeros[key] >= 2:
            hold(
                self.route_holds,
                key,
                f"route {arm}/{route}: consecutive zero responses",
            )
        elif output is None and self.policy.require_telemetry:
            hold(self.route_holds, key, f"route {arm}/{route}: unknown response count")
        if observed.get("reasoning_output_tokens") is None:
            hold(
                self.route_holds,
                key,
                f"route {arm}/{route}: unknown reasoning_output_tokens",
            )

    def decision_details(self, arm, route, reason):
        if not reason:
            return {}
        if reason == self.arm_holds.get(arm):
            return dict(scope="arm", trigger_receipt_id=self.triggers[arm])
        if reason == self.route_holds.get((arm, route)):
            return dict(scope="arm/route", trigger_receipt_id=self.triggers[arm, route])
        return dict(scope="study" if reason.startswith("study ") else "host")
