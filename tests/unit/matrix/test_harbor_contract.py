"""Version probes run in isolated environments, never rebinding RK's runtime lock."""

import json
import subprocess

import pytest

from razorback.spec import matrix


@pytest.mark.parametrize("version", ["0.27.0", "0.28.0"])
def test_modern_harbor_generates_isolated_jobs(version, declaration):
    path, data = declaration
    data["attempts"] = 2
    cells = matrix.resolve(data, "smoke")
    script = """
import json, sys
from uuid import uuid4
from importlib.metadata import version
from harbor.job_plan import JobPlan
from harbor.models.job.config import JobConfig
assert version('harbor')==sys.argv[1]
jobs=json.load(sys.stdin)
output=[]
for a,tasks in jobs.items():
    cfg=JobConfig(agents=[{'name':'nop'}],tasks=[{'path':t} for t in tasks], n_concurrent_trials=1,retry={'max_retries':0},**{('n_attempts' if sys.argv[1]=='0.27.0' else 'n_samples'):2})
    assert cfg.retry.max_retries==0 and cfg.n_concurrent_trials==1
    trials=JobPlan.build_trial_configs(cfg,cfg.tasks,job_id=uuid4())
    output.extend([a,t.task.path.name,t.agent.name] for t in trials)
print(json.dumps(output))
"""
    jobs = {
        a: [
            str(path.parent / data["arms"][a]["variants"][t]["path"])
            for arm, t, n in cells
            if arm == a and n == 1
        ]
        for a in data["arms"]
    }
    proc = subprocess.run(
        [
            "uv",
            "run",
            "--isolated",
            "--no-project",
            "--with",
            f"harbor=={version}",
            "python",
            "-c",
            script,
            version,
        ],
        input=json.dumps(jobs),
        capture_output=True,
        text=True,
        check=True,
    )
    assert sorted(json.loads(proc.stdout)) == sorted([a, t, "nop"] for a, t, _ in cells)


def test_harbor_lint_pass_is_not_a_schema_or_executor_pass(declaration):
    path, data = declaration
    task = path.parent / "alpha/model-051"
    config = task / "task.toml"
    config.write_text(
        config.read_text() + '\n[verifier]\nenvironment_mode="separate"\n'
    )
    proc = subprocess.run(
        [
            "uv",
            "run",
            "--isolated",
            "--no-project",
            "--with",
            "harbor==0.28.0",
            "harbor",
            "lint",
            str(task),
            "--json",
        ],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, (proc.stdout, proc.stderr)
    assert json.loads(proc.stdout) == []
    # 0.6.6 would silently ignore the separate verifier, changing the treatment.
    with pytest.raises(ValueError, match=r"(?s)executor.*environment_mode"):
        matrix.freeze(data, path.parent, "pilot", path.parent / "rejected")
    config.write_text(
        config.read_text().split("[verifier]")[0].replace('"1.4"', '"8.9"')
    )
    with pytest.raises(ValueError, match="unknown schema"):
        matrix.freeze(data, path.parent, "pilot", path.parent / "rejected")
    assert not (path.parent / "rejected").exists()
