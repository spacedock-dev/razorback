import hashlib

import pytest
import yaml


@pytest.fixture
def declaration(tmp_path):
    ids = [f"model-{i:03}" for i in range(1, 101)]
    reg = tmp_path / "assignment.md"
    reg.write_text("BrickBench synthetic comparison registration\n")

    def digest(b):
        return hashlib.sha256(b).hexdigest()

    arms = {}
    for label in ("alpha", "v0"):
        image = "example.invalid/brickbench@sha256:" + digest(label.encode())
        arms[label] = dict(
            release=label,
            release_sha=digest(label.encode())[:40],
            image=image,
            agent={"kind": "nop"},
            author_model="nop",
            route="local",
            effort="none",
            variants={},
        )
        for task in ids:
            root = tmp_path / label / task
            root.mkdir(parents=True)
            (root / "tests").mkdir()
            (root / "tests/test.sh").write_text("echo 1 > /logs/verifier/reward.txt\n")
            (root / "environment").mkdir()
            (root / "environment/Dockerfile").write_text(f"FROM {image}\n")
            (root / "task.toml").write_text(f'''schema_version = "1.4"
[task]
name = "{label}/{task}"
[environment]
docker_image = "{image}"
[agent]
user = "1000"

''')
            (root / "instruction.md").write_text(f"{label} task: {task}\n")
            arms[label]["variants"][task] = {"path": f"{label}/{task}", "set_id": task}
    data = dict(
        version=1,
        study="brickbench",
        setting="test",
        catalog=ids,
        attempts=1,
        registration={"path": reg.name, "sha256": digest(reg.read_bytes())},
        arms=arms,
        contrasts=[["alpha", "v0"]],
        policy={"max_trials": 200, "max_usd": 200, "reserve_usd": 1, "slots": 1},
        selections={
            "smoke": dict(
                include=["model-05[1-4]"],
                exclude=["model-052"],
                limit=2,
                purpose="contributing",
            ),
            "pilot": dict(
                pairs=[["alpha", "model-051"], ["v0", "model-053"]],
                purpose="qualification",
            ),
        },
    )
    path = tmp_path / "study.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False))
    return path, data


@pytest.fixture(autouse=True)
def _ample_host_disk(monkeypatch):
    """Tests must not read the real host disk: the 5 GiB floor would hold every admission on a small VM."""
    from types import SimpleNamespace
    import razorback.spec.matrix_host as mh
    monkeypatch.setattr(mh.shutil, "disk_usage", lambda p: SimpleNamespace(free=20 * 2**30, total=40 * 2**30, used=20 * 2**30))
