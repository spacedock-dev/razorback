"""Run the real executor worker with only its final submit replaced (no compute)."""

import asyncio
import json
import runpy
import sys
from importlib.metadata import version
from types import SimpleNamespace

from harbor.models.trial.result import ExceptionInfo, TrialResult
from harbor.trial.queue import TrialQueue
from harbor.verifier.verifier import Verifier, VerifierOutputParseError


async def submit(_, cfg):
    trial = cfg.trials_dir / cfg.trial_name
    arm, task = cfg.task.path.parts[-2:]
    with (cfg.trials_dir.parent / "submitted.jsonl").open("a") as log:
        print(json.dumps([version("harbor"), arm, task]), file=log)
    fields = {}
    if scenario.startswith("delayed") and arm == "alpha" and not entered.is_set():
        entered.set()
        await asyncio.wait_for(release.wait(), 5)
        if scenario == "delayed-saved":
            artifact = trial / "artifacts/work/model.mpd"
            artifact.parent.mkdir(parents=True)
            artifact.write_text("build")
        fields["exception_info"] = ExceptionInfo.from_exception(TimeoutError())
    elif scenario == "reward":
        fields["verifier_result"] = {"rewards": {"reward": 0}}
    elif scenario == "endpoint" and cfg.agent.name != "nop":
        assert cfg.agent.env["OPENAI_BASE_URL"] == "https://proxy.example.invalid/v1"
        sessions = trial / "agent/sessions"
        sessions.mkdir(parents=True)
        (sessions.parent / "trajectory.json").write_text(
            json.dumps({"final_metrics": {"extra": {"reasoning_output_tokens": 0}}})
        )
        events = [
            ("session_meta", dict(model_provider="openai")),
            ("turn_context", dict(model="m", effort="low")),
            ("response_item", dict(type="function_call")),
        ]
        (sessions / "rollout-1.jsonl").write_text(
            "\n".join(json.dumps(dict(type=k, payload=v)) for k, v in events)
        )
    elif scenario == "parse":
        reward = trial / "verifier/reward.txt"
        reward.parent.mkdir(parents=True)
        reward.write_text("not-a-number")
        try:
            Verifier._parse_reward_text(
                SimpleNamespace(trial_paths=SimpleNamespace(reward_text_path=reward))
            )
        except VerifierOutputParseError as exc:
            fields["exception_info"] = ExceptionInfo.from_exception(
                exc if arm == "alpha" else OSError("disk unavailable")
            )
    return TrialResult(
        task_name=task,
        trial_name=cfg.trial_name,
        trial_uri=trial.as_uri(),
        task_id=cfg.task.get_task_id(),
        task_checksum="test",
        config=cfg,
        agent_info={"name": "fixture", "version": "test"},
        agent_result={"cost_usd": 1},
        **fields,
    )


if __name__ == "__main__":
    scenario = sys.argv.pop(1)
    sys.argv.pop(0)
    TrialQueue.submit = submit
    if scenario.startswith("delayed"):
        from pathlib import Path

        sys.path.append(str(Path(sys.argv[0]).resolve().parents[2]))
        from razorback.spec.matrix_run import MatrixJob

        # Exercise concurrent callbacks without changing the production scheduler.
        entered, release = asyncio.Event(), asyncio.Event()
        sequential = MatrixJob._run_trials_with_queue

        async def overlapping(job, *args):
            if job.planned[0][1][0] != "alpha":
                return await sequential(job, *args)

            async def one(i):
                return await job.admit_trial(*job.planned[i], job._trial_queue.submit)

            pending = asyncio.create_task(one(0))
            await asyncio.wait_for(entered.wait(), 5)
            try:
                trigger = await one(1)
                assert trigger and await one(2) is None
            finally:
                release.set()
            return [trigger, await pending]

        MatrixJob._run_trials_with_queue = overlapping
    runpy.run_path(sys.argv[0], run_name="__main__")
