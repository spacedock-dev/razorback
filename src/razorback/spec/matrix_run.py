"""Offline-verifiable, sequential admission at the registered Harbor queue boundary."""

from __future__ import annotations

import fcntl
import json
import os
import shutil
import time
from collections import Counter
from contextlib import contextmanager
from uuid import uuid4

from harbor.job import Job
from harbor.models.job.config import JobConfig
from pydantic import Field

from razorback.spec.matrix import stable
from razorback.spec.matrix_admission import Host, Ledger, Policy, Strict


class HostPolicy(Strict):
    slots: int = Field(gt=0)
    occupied: int = Field(ge=0)
    min_disk_gb: float = Field(ge=0)
    max_load: float = Field(ge=0)
    valid_until: float


@contextmanager
def host_capacity(path, runs_dir):
    # Cooperating matrix runners share one conservative lease. The host monitor
    # reports all other occupied slots. Never lock the atomically replaced snapshot.
    with path.with_suffix(path.suffix + ".lock").open("a") as lease:
        try:
            fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield None, "host admission lease busy"
            return
        p = HostPolicy.model_validate_json(path.read_bytes())
        if p.valid_until < time.time():
            yield None, "host occupancy unknown: expired snapshot"
        else:
            yield (
                Host(
                    slots=p.slots,
                    occupied=p.occupied,
                    min_disk_gb=p.min_disk_gb,
                    max_load=p.max_load,
                    disk_gb=shutil.disk_usage(runs_dir).free / 1e9,
                    load=os.getloadavg()[0],
                ),
                None,
            )


def requested(config):
    a = config.agents[0]
    if a.name == "nop":
        return dict(model="nop", route="local", effort="none")
    # Route is the translated endpoint, not the label asserted in the index.
    if "OPENAI_BASE_URL" in a.env:
        route = a.env["OPENAI_BASE_URL"]
    else:
        route = (
            "openai"
            if "OPENAI_API_KEY" in a.env or "CODEX_AUTH_JSON_PATH" in a.env
            else "anthropic"
        )
    return dict(
        model=a.model_name, route=route, effort=a.kwargs.get("reasoning_effort")
    )


def codex_evidence(sessions):
    """Read one unambiguous rollout. A truncated/missing log cannot prove zero."""
    logs = list(sessions.rglob("rollout-*.jsonl"))
    if len(logs) != 1:
        return {}
    observed = {}
    count = 0
    complete = False

    def capture(key, value):
        if isinstance(value, str) and value:
            if key in observed and observed[key] != value:
                observed[key] = "<multiple observed values>"
            else:
                observed[key] = value

    try:
        with logs[0].open() as f:
            for line in f:
                event = json.loads(line)
                p = event["payload"]
                kind = event["type"]
                if kind == "session_meta":
                    capture("provider", p.get("model_provider"))
                elif kind == "turn_context":
                    capture("model", p.get("model"))
                    capture("effort", p.get("effort"))
                elif kind == "response_item" and (
                    p.get("type") in ("function_call", "custom_tool_call", "reasoning")
                    or p.get("role") == "assistant"
                ):
                    count += 1
                elif kind == "event_msg" and p.get("type") == "task_complete":
                    complete = True
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        return {}
    if count or (complete and "model" in observed):
        observed["responses"] = count
    return observed


def observation(result, model_artifact=None):
    # AgentInfo is built from requested model in this Harbor version. Also, some
    # adapters coalesce absent token counts to zero. Neither confirms telemetry.
    ctx = result.agent_result
    evidence = (ctx.metadata or {}).get("observed", {}) if ctx else {}
    obs = {k: evidence.get(k) for k in ("model", "route", "effort", "responses")}
    sessions = result.config.trials_dir / result.trial_name / "agent" / "sessions"
    obs.update(codex_evidence(sessions))
    # A rollout names the provider, not the endpoint behind OPENAI_BASE_URL.
    if (
        obs.get("provider")
        and obs["route"] is None
        and "OPENAI_BASE_URL" not in result.config.agent.env
    ):
        obs["route"] = obs["provider"]
    if obs["responses"] is None and ctx and (ctx.n_output_tokens or 0) > 0:
        obs["responses"] = 1  # lower bound; sufficient to break a zero streak
    if model_artifact:
        artifacts = sessions.parent.parent / "artifacts"
        candidate = artifacts / model_artifact
        obs["saved_model"] = (
            candidate.resolve().is_relative_to(artifacts.resolve())
            and candidate.is_file()
        )
    if (
        result.exception_info
        and result.exception_info.exception_type == "VerifierOutputParseError"
    ):
        outcome = "unparsed"
    elif result.exception_info:
        timed_out = "timeout" in result.exception_info.exception_type.lower()
        outcome = (
            "timeout-with-model"
            if timed_out and obs.get("saved_model")
            else "infrastructure"
        )
    elif not result.verifier_result or not result.verifier_result.rewards:
        outcome = "unparsed"
    else:
        outcome = "completed"
    return obs, ctx.cost_usd if ctx else None, outcome


class MatrixJob(Job):
    """Use Harbor's normal job/result lifecycle; gate just before Queue.submit."""

    async def _run_trials_with_queue(self, *args):
        results = []
        for config, key in self.planned:
            result = await self.admit_trial(config, key, self._trial_queue.submit)
            if result is not None:
                results.append(result)
        return results


async def run_matrix(doc, configs, root, host_policy, *, explain=False):
    from harbor.job_plan import JobPlan
    from harbor.models.task.verifier_mode import resolve_task_verifier_mode
    from razorback.spec.matrix_harbor_check import task_config

    jobs = {}
    summary = {}
    for a, raw in configs.items():
        cfg = JobConfig.model_validate(raw, extra="forbid")
        arm = doc["parent"]["arms"][a]
        if requested(cfg) != dict(
            model=arm["author_model"], route=arm["route"], effort=arm["effort"]
        ):
            raise ValueError(
                f"{a}: requested model/route/effort differs from translation"
            )
        jobs[a] = cfg
        tasks = {t.path: task_config(t.path) for t in cfg.tasks}
        if explain:
            trials = JobPlan.build_trial_configs(cfg, cfg.tasks, job_id=uuid4())
            summary[a] = []
            for trial, (_, t, n) in planned_trials(doc, a, trials):
                task = tasks[trial.task.path]
                summary[a].append(
                    dict(
                        task=t,
                        attempt=n,
                        verifier=resolve_task_verifier_mode(task),
                        artifacts=task.model_dump(mode="json")["artifacts"],
                    )
                )
    if explain:
        return dict(index_digest=doc["digest"], cells=doc["cells"], jobs=summary)
    if host_policy is None:
        raise ValueError("--host-policy is required")
    host_policy = host_policy.resolve(strict=True)
    # No implicit replay/resume: a crash can leave a reservation without a receipt.
    root.mkdir(parents=True, exist_ok=False)
    (root / "matrix.json").write_bytes(stable(doc))
    ledger = Ledger(Policy.model_validate(doc["parent"]["policy"]))
    held = False
    with (
        (root / "admissions.jsonl").open("x") as log,
        (root / "receipts.jsonl").open("x") as receipts,
    ):

        def record(file, row):
            file.write(json.dumps(row) + "\n")
            file.flush()
            os.fsync(file.fileno())

        async def admit_trial(config, key, submit):
            nonlocal held
            a, t, n = key
            arm = doc["parent"]["arms"][a]
            route = arm["route"]
            identity = dict(
                parent_hash=doc["parent_hash"],
                index_digest=doc["digest"],
                study=doc["parent"]["study"],
                setting=doc["parent"]["setting"],
                arm=a,
                task=t,
                attempt=n,
            )
            with host_capacity(host_policy, root) as (host, reason):
                reason = reason or ledger.admit(a, route, host)
                record(
                    log,
                    dict(
                        **identity,
                        decision="hold" if reason else "admit",
                        reason=reason,
                    ),
                )
                if reason:
                    held = True
                    return None
                result = await submit(config)
                observed, cost, outcome = observation(
                    result, doc["parent"].get("model_artifact")
                )
                ledger.finish(
                    a,
                    route,
                    dict(model=arm["author_model"], route=route, effort=arm["effort"]),
                    observed,
                    cost=cost,
                )
                record(
                    receipts,
                    dict(
                        **identity,
                        receipt_id=str(result.id),
                        trial=result.trial_name,
                        outcome=outcome,
                        observed=observed,
                        cost_usd=cost,
                    ),
                )
                return result

        prepared = []
        for a, cfg in jobs.items():
            job = await MatrixJob.create(cfg)
            job.planned = planned_trials(doc, a, job._trial_configs)
            job.admit_trial = admit_trial
            prepared.append(job)
        for job in prepared:
            await job.run()
    if held:
        raise ValueError(f"matrix admissions held; see {root}/admissions.jsonl")


def planned_trials(doc, arm, trials):
    counts = Counter()
    planned = []
    for trial in trials:
        t = trial.task.path.name
        counts[t] += 1
        planned.append((trial, (arm, t, counts[t])))
    if {key for _, key in planned} != {tuple(c) for c in doc["cells"] if c[0] == arm}:
        raise ValueError(f"{arm}: effective Harbor plan differs from index")
    return planned
