"""Contract checks against the Harbor distribution locked by rk."""

import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

import pytest
from harbor.job_plan import JobPlan
from harbor.models.job.config import JobConfig

from razorback.spec import matrix


def test_pinned_harbor_generates_isolated_jobs(declaration):
    path, data = declaration
    data["attempts"] = 2
    cells = matrix.resolve(data, "smoke")
    output = []
    for arm, cfg_arm in data["arms"].items():
        tasks = [
            {"path": path.parent / cfg_arm["variants"][t]["path"]}
            for a, t, n in cells if a == arm and n == 1
        ]
        cfg = JobConfig(
            agents=[{"name": "nop"}], tasks=tasks, n_concurrent_trials=1,
            retry={"max_retries": 0}, n_samples=data["attempts"],
        )
        trials = JobPlan.build_trial_configs(cfg, cfg.tasks, job_id=uuid4())
        output.extend((arm, t.task.path.name, t.agent.name) for t in trials)
    assert sorted(output) == sorted((a, t, "nop") for a, t, _ in cells)


def test_harbor_lint_pass_is_not_a_schema_or_executor_pass(declaration):
    path, data = declaration
    task = path.parent / "alpha/model-051"
    config = task / "task.toml"
    config.write_text(
        config.read_text() + '\n[verifier]\nenvironment_mode="separate"\n'
    )
    proc = subprocess.run(
        [
            str(Path(sys.executable).with_name("harbor")),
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
    assert plan["executor"] == doc["executor"]
    assert plan["model_artifact"] == "work/model.mpd"
    assert plan["model_artifact_source"] == "default"
    assert set(plan["jobs"]) == {"alpha", "v0"}
    assert plan["jobs"]["alpha"][0] == dict(
        task="model-051", attempt=1, verifier="separate", artifacts=["/work"]
    )


@pytest.mark.parametrize(
    "cause,field",
    [
        ("unregistered", "executor"),
        ("missing", "0.28.0"),
        ("invalid", "environment_mode_typo"),
    ],
)
def test_bad_executor_never_publishes(declaration, tmp_path, monkeypatch, cause, field):
    from typer.testing import CliRunner
    from razorback.cli import app

    path, _ = declaration
    if cause == "unregistered":
        with path.open("a") as f:
            f.write('executor: "0.27.0"\n')
    elif cause == "invalid":
        with (tmp_path / "alpha/model-051/task.toml").open("a") as f:
            f.write('[verifier]\nenvironment_mode_typo="separate"\n')
    elif cause == "missing":
        monkeypatch.setattr(sys, "executable", str(tmp_path / "absent"))
    output = tmp_path / "bundle"
    result = CliRunner().invoke(
        app, ["freeze", str(path), "--subset", "pilot", "--out", str(output)]
    )
    assert result.exit_code == 10 and field in result.output, result.output
    assert not output.exists()


def test_swapped_build_rejected_before_run(declaration, tmp_path):
    from razorback.spec.matrix_harbor_check import main

    path, data = declaration
    index = matrix.freeze(data, path.parent, "pilot", tmp_path / "bundle")
    doc = json.loads(index.read_text())
    assert main("verify", {"doc": doc}) == doc["executor"]
    doc["executor"]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match=r"executor\.sha256"):
        main("verify", {"doc": doc})


def test_artifact_policy_preserves_explicit_null_and_legacy_absence(declaration, tmp_path):
    path, data = declaration
    data["model_artifact"] = None
    index = matrix.freeze(data, path.parent, "pilot", tmp_path / "bundle")
    doc, children = matrix.verified_children(index)
    plan = matrix.execute(doc, children)
    assert (plan["model_artifact"], plan["model_artifact_source"]) == ("unset", "declared")
    assert matrix.artifact_policy({}) == {"model_artifact": None, "model_artifact_source": "unset"}
