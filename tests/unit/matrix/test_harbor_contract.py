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
    # A typo may not silently revert to the default verifier treatment.
    config.write_text(
        config.read_text().replace("environment_mode", "environment_mode_typo")
    )
    with pytest.raises(ValueError, match=r"(?s)executor.*environment_mode"):
        matrix.freeze(data, path.parent, "pilot", path.parent / "rejected")
    config.write_text(
        config.read_text().split("[verifier]")[0].replace('"1.4"', '"8.9"')
    )
    with pytest.raises(ValueError, match="unknown schema"):
        matrix.freeze(data, path.parent, "pilot", path.parent / "rejected")
    assert not (path.parent / "rejected").exists()


def test_registered_executor(declaration, tmp_path):
    from typer.testing import CliRunner
    from razorback.cli import app
    import yaml

    path, data = declaration
    task = path.parent / "alpha/model-051/task.toml"
    task.write_text(
        'artifacts=["/work"]\n'
        + task.read_text().replace("[task]", '[task]\nversion="1.0.0"')
        + '\n[verifier]\nenvironment_mode="separate"\n'
    )
    index = matrix.freeze(data, path.parent, "pilot", tmp_path / "one")
    data["executor"] = "0.28.0"
    explicit = matrix.freeze(data, path.parent, "pilot", tmp_path / "two")
    assert index.read_bytes() == explicit.read_bytes()
    doc = json.loads(index.read_text())
    assert doc["executor"]["version"] == doc["linter"] == "0.28.0"
    assert len(doc["executor"]["sha256"]) == 64
    child = yaml.safe_load(
        (index.parent / doc["children"]["alpha"]["path"]).read_text()
    )
    assert child["provenance"]["harbor_version"] == "0.28.0"
    result = CliRunner().invoke(app, ["run", str(index), "--explain"])
    assert result.exit_code == 0, result.output
    plan = json.loads(result.output)
    assert set(plan["jobs"]) == {"alpha", "v0"}
    assert plan["jobs"]["alpha"][0] == dict(
        task="model-051", attempt=1, verifier="separate", artifacts=["/work"]
    )


@pytest.mark.parametrize(
    "cause,field",
    [
        ("unregistered", "executor"),
        ("missing", "0.28.0"),
        ("legacy", "executor.version"),
        ("invalid", "environment_mode_typo"),
    ],
)
def test_bad_executor_never_publishes(declaration, tmp_path, monkeypatch, cause, field):
    import sys
    from typer.testing import CliRunner
    from razorback.cli import app

    path, _ = declaration
    if cause == "unregistered":
        with path.open("a") as f:
            f.write('executor: "0.27.0"\n')
    elif cause == "invalid":
        with (tmp_path / "alpha/model-051/task.toml").open("a") as f:
            f.write('[verifier]\nenvironment_mode_typo="separate"\n')
    else:
        monkeypatch.setenv(
            "RK_MATRIX_PYTHON",
            sys.executable if cause == "legacy" else str(tmp_path / "absent"),
        )
    output = tmp_path / "bundle"
    result = CliRunner().invoke(
        app, ["freeze", str(path), "--subset", "pilot", "--out", str(output)]
    )
    assert result.exit_code == 10 and field in result.output, result.output
    assert not output.exists()


def test_swapped_build_before_run(declaration, tmp_path, monkeypatch):
    import venv
    from typer.testing import CliRunner
    from razorback.cli import app

    path, data = declaration
    index = matrix.freeze(data, path.parent, "pilot", tmp_path / "bundle")
    # Relocate the provisioned distribution into a private venv (no download).
    env = tmp_path / ("relocated-executor-" * 8)
    venv.create(env, with_pip=False)
    subprocess.run(
        [
            "uv",
            "pip",
            "install",
            "--offline",
            "--python",
            str(env / "bin/python"),
            "harbor==0.28.0",
        ],
        check=True,
    )
    monkeypatch.setenv("RK_MATRIX_PYTHON", str(env / "bin/python"))
    result = CliRunner().invoke(app, ["run", str(index), "--explain"])
    assert result.exit_code == 0, result.output
    with (env / "bin/harbor").open("a") as f:
        f.write("# different build\n")
    runs = tmp_path / "no-run"
    result = CliRunner().invoke(
        app,
        [
            "run",
            str(index),
            "--runs-dir",
            str(runs),
            "--host-policy",
            str(tmp_path / "no-host"),
        ],
    )
    assert result.exit_code == 10 and "executor.sha256" in result.output, result.output
    assert not runs.exists()
