"""Offline-verifiable, sequential admission at the registered Harbor queue boundary."""

from __future__ import annotations

import json
import os
from collections import Counter
from uuid import uuid4

from harbor.job import Job
from harbor.models.job.config import JobConfig

from razorback.spec.matrix import artifact_policy, stable
from razorback.spec.matrix_admission import Host, Ledger, Policy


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


_MODEL_ITEMS = ("function_call", "custom_tool_call", "web_search_call", "reasoning")


def codex_evidence(sessions):
    """Read one unambiguous rollout. A truncated/missing log cannot prove zero."""
    try:
        logs = list(sessions.rglob("rollout-*.jsonl"))
    except OSError:
        return {}
    if len(logs) != 1:
        return {}
    observed = {}
    ambiguous_item = False
    count = 0
    complete = False
    missing_effort = False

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
                    complete = False
                    capture("model", p.get("model"))
                    effort = p.get("effort")
                    missing_effort |= not isinstance(effort, str) or not effort.strip()
                    capture("effort", effort)
                elif kind == "response_item" and (
                    p.get("type") in _MODEL_ITEMS or p.get("role") == "assistant"
                ):
                    count += 1
                elif kind == "response_item" and not (
                    p.get("type") == "message"
                    and p.get("role") in ("user", "developer", "system")
                ):
                    # An unfamiliar item is not proof that the model stayed silent.
                    ambiguous_item = True
                elif kind == "event_msg" and p.get("type") == "task_complete":
                    complete = True
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        return {}
    if count or (complete and "model" in observed and not ambiguous_item):
        observed["responses"] = count
    if missing_effort or observed.get("effort") == "<multiple observed values>":
        observed["effort"] = None
    return observed


def observation(result, model_artifact=None, model_artifact_source="declared"):
    # AgentInfo is built from requested model in this Harbor version. Also, some
    # adapters coalesce absent token counts to zero. Neither confirms telemetry.
    ctx = result.agent_result
    evidence = (ctx.metadata or {}).get("observed", {}) if ctx else {}
    if not isinstance(evidence, dict):
        evidence = {}
    obs = dict(
        model_artifact=model_artifact,
        model_artifact_source=model_artifact_source,
        model=evidence.get("model"),
        route=evidence.get("route"),
        effort=None,
        responses=None,
    )
    trial_dir = result.config.trials_dir / result.trial_name
    sessions = trial_dir / "agent" / "sessions"
    obs.update(codex_evidence(sessions))
    try:
        trajectory = json.loads((sessions.parent / "trajectory.json").read_bytes())
        tokens = trajectory["final_metrics"]["extra"]["reasoning_output_tokens"]
    except (OSError, KeyError, ValueError, TypeError):
        tokens = None
    obs["reasoning_output_tokens"] = (
        tokens if type(tokens) is int and tokens >= 0 else None
    )
    # A rollout names the provider, not the endpoint behind OPENAI_BASE_URL.
    if (
        obs.get("provider")
        and obs["route"] is None
        and "OPENAI_BASE_URL" not in result.config.agent.env
    ):
        obs["route"] = obs["provider"]
    if model_artifact:
        artifacts = trial_dir / "artifacts"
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
        if timed_out:
            obs["timeout"] = result.exception_info.exception_type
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


async def run_matrix(doc, configs, root, *, explain=False):
    from harbor.job_plan import JobPlan
    from harbor.models.task.verifier_mode import resolve_task_verifier_mode
    from razorback.spec.matrix_harbor_check import task_config

    policy = artifact_policy(doc["parent"])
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
        return dict(
            index_digest=doc["digest"], executor=doc["executor"], cells=doc["cells"], jobs=summary,
            model_artifact=policy["model_artifact"] or "unset",
            model_artifact_source=policy["model_artifact_source"],
        )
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
            # Admission is the study ledger only (arm/route holds, trial limit, study slots and spend,
            # host slots from the ledger's own running count). Cross-process host booking markers are retired.
            reason = ledger.admit(a, route, Host(slots=ledger.policy.slots, occupied=0, disk_gb=0, min_disk_gb=0, load=0, max_load=1e9))
            record(
                log,
                dict(
                    **identity,
                    decision="hold" if reason else "admit",
                    reason=reason,
                    route=route,
                    **ledger.decision_details(a, route, reason),
                ),
            )
            if reason:
                held = True
                return None
            result = await submit(config)
            observed, cost, outcome = observation(result, **policy)
            ledger.finish(
                a,
                route,
                dict(model=arm["author_model"], route=route, effort=arm["effort"]),
                observed,
                cost=cost,
                receipt_id=str(result.id),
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
