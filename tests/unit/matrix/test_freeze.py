import asyncio
import json
from collections import Counter

import pytest
import yaml
from harbor.job import Job
from typer.testing import CliRunner

from razorback.cli import app
from razorback.spec import matrix


def test_selection(declaration):
    _, data = declaration
    assert len(matrix.resolve(data, "full")) == 200
    cells = matrix.resolve(data, "smoke")
    assert cells == [
        ("alpha", "model-051", 1),
        ("alpha", "model-053", 1),
        ("v0", "model-051", 1),
        ("v0", "model-053", 1),
    ]
    assert matrix.resolve(data, "pilot") == [cells[0], cells[-1]]
    del data["arms"]["alpha"]["variants"]["model-051"]
    assert matrix.resolve(data, "smoke") == cells[1:]


@pytest.mark.parametrize(
    "selector,patch",
    [
        ("nope", {}),
        ("smoke", {"arms": ["absent"]}),
        ("smoke", {"limit": 0}),
        ("smoke", {"include": ["never"]}),
        ("smoke", {"exclude": ["*"]}),
        ("pilot", {"pairs": [["v0", "other"]]}),
        ("pilot", {"pairs": [["alpha", "model-001"]] * 2}),
        ("pilot", {"pairs": [["alpha", "model-051"]]}),
    ],
)
def test_bad_selection_before_reading_tasks(declaration, selector, patch):
    path, data = declaration
    del data["arms"]["alpha"]["variants"]["model-051"]
    data["selections"].get(selector, {}).update(patch)
    path.write_text(yaml.safe_dump(data))
    out = path.parent / "bundle"
    result = CliRunner().invoke(
        app, ["freeze", str(path), "--subset", selector, "--out", str(out)]
    )
    assert result.exit_code and selector in result.output and not out.exists()


def test_exact_bundle_and_effective_jobs(declaration, tmp_path):
    path, data = declaration
    data["attempts"] = 2
    path.write_text(yaml.safe_dump(data))
    preview = CliRunner().invoke(
        app, ["freeze", str(path), "--subset", "smoke", "--preview"]
    )
    assert preview.exit_code == 0, preview.output

    def freeze(name, subset):
        out = tmp_path / name
        res = CliRunner().invoke(
            app, ["freeze", str(path), "--subset", subset, "--out", str(out)]
        )
        assert res.exit_code == 0, (res.output, res.exception)
        return out / "matrix.json"

    index = freeze("one", "smoke")
    other = freeze("two", "pilot")
    full = freeze("full", "full")
    assert full.read_bytes() == freeze("full-again", "full").read_bytes()
    assert (
        json.loads(full.read_text())["parent_hash"]
        == json.loads(index.read_text())["parent_hash"]
    )
    doc = json.loads(index.read_text())
    pilot = json.loads(other.read_text())
    assert (
        doc["parent_hash"] == pilot["parent_hash"] and doc["digest"] != pilot["digest"]
    )
    assert doc["cells"] == json.loads(preview.output)
    for arm, spec in matrix.verified_children(index)[1].items():
        from razorback.translate import spec_to_job_config

        config, _ = spec_to_job_config(spec, job_name=arm, jobs_dir=tmp_path / "jobs")
        job = asyncio.run(Job.create(config))
        assert config.n_concurrent_trials == 1 and config.retry.max_retries == 0
        assert Counter(
            (t.task.path.parent.name, t.task.path.name, t.agent.name)
            for t in job._trial_configs
        ) == Counter({(arm, "model-051", "nop"): 2, (arm, "model-053", "nop"): 2})
    for file in [
        index.parent / "variants/alpha/model-051/instruction.md",
        index.parent / doc["children"]["alpha"]["path"],
        index,
    ]:
        initial = file.read_bytes()
        if file == index:
            doc["cells"].pop()
            file.write_text(json.dumps(doc))
        else:
            file.write_bytes(initial + b" ")
        res = CliRunner().invoke(
            app, ["run", str(index), "--runs-dir", str(tmp_path / "never")]
        )
        assert (
            res.exit_code
            and "digest" in res.output
            and not (tmp_path / "never").exists()
        )
        file.write_bytes(initial)


def test_revisions_leave_pilot_intact(declaration, tmp_path):
    path, data = declaration
    pilot = matrix.freeze(data, path.parent, "pilot", tmp_path / "pilot0")
    previous, _ = matrix.verified_children(pilot)
    task = path.parent / "alpha/model-051/instruction.md"
    task.write_text("changed alpha prompt")
    later = matrix.freeze(data, path.parent, "pilot", tmp_path / "pilot1")
    assert previous["parent_hash"] != matrix.verified_children(later)[0]["parent_hash"]
    assert matrix.verified_children(pilot)[0] == previous
    res = CliRunner().invoke(
        app, ["run", str(pilot.parent / "children/alpha.frozen.yaml")]
    )
    assert res.exit_code and "matrix index" in res.output
