"""Independent synthetic catalog/release authority and two hand-authored task views."""

import hashlib
import json

import pytest


def sha(data):
    return hashlib.sha256(data).hexdigest()


def put(path, obj):
    path.write_text(json.dumps(obj, indent=2))


def get(path):
    return json.loads(path.read_bytes())


def pin(path):
    return {"path": path.name, "sha256": sha(path.read_bytes())}


@pytest.fixture
def study(tmp_path):
    trust = tmp_path / "trust"
    trust.mkdir()
    brief = "Build.\r\nΔ."
    files = {
        "tests/questions.json": b'["valid?"]',
        "tests/test.sh": b"#!/bin/sh\nset -eu\necho 1 > /logs/verifier/reward.txt\n",
        "tests/check.py": b"# approved helper\n",
        "tests/Dockerfile": b"FROM alpine:3.20\nCOPY test.sh check.py questions.json /tests/\n",
    }
    verifier = {name: sha(data) for name, data in files.items()}
    task = dict(
        template_revision="tmpl1",
        brief=brief,
        template=[
            {"literal": "# "},
            {"brief": True},
            {"literal": "\n"},
            {"slot": "kit"},
            {"literal": ":"},
            {"slot": "kit"},
            {"literal": ":"},
            {"slot": "deliverable"},
            {"literal": "\n"},
        ],
        set_id=None,
        inventory_sha256=None,
        verifier=verifier,
        question_graph_sha256=verifier["tests/questions.json"],
    )
    put(
        trust / "catalog",
        {"revision": "c1", "tasks": {"model": {"model-051": task}, "other": {"model-051": task}}},
    )
    digest = "sha256:" + "1" * 64
    put(
        trust / "release",
        dict(
            release_version="alpha.3",
            qualification="passed",
            platforms={"linux/amd64": digest},
            pins={k: sha(k.encode()) for k in ["kit", "guide", "checker", "hull", "renderer", "base"]},
        ),
    )
    bundle = dict(
        schema="trusted-variants/1", catalog={**pin(trust / "catalog"), "revision": "c1"}, entries={}
    )
    dirs = []
    for arm, kit in [("entry-A", "A"), ("entry-B", "B")]:
        d = tmp_path / arm / "model-051"
        (d / "tests").mkdir(parents=True)
        dirs.append(d)
        for name, data in files.items():
            (d / name).write_bytes(data)
        put(
            trust / arm,
            dict(
                arm_id=arm,
                display_name="same",
                release=pin(trust / "release"),
                author_platform="linux/amd64",
                substitutions={"kit": kit, "deliverable": "out"},
                run_command=["run", "a b"],
            ),
        )
        bundle["entries"][arm] = pin(trust / arm)
        raw = f"# {brief}\n{kit}:{kit}:out\n".encode()
        (d / "instruction.md").write_bytes(raw)
        (d / "task.toml").write_text(f"""schema_version = "1.4"
artifacts = ["/work"]
[task]
name = "study/model-051"
[verifier]
environment_mode = "separate"
[environment]
docker_image = "study/kit@{digest}"
""")
        put(
            d / "manifest.json",
            dict(
                schema="task-variant/1",
                arm_id=arm,
                split="model",
                canonical_task_id=d.name,
                catalog_revision="c1",
                catalog_sha256=bundle["catalog"]["sha256"],
                template_revision="tmpl1",
                release_version="alpha.3",
                release_manifest_sha256=pin(trust / "release")["sha256"],
                author_platform="linux/amd64",
                final_image_digest=digest,
                run_command=["run", "a b"],
                set_id=None,
                inventory_sha256=None,
                brief_sha256=sha(brief.encode()),
                instruction_sha256=sha(raw),
                brief_range=[2, 13],
                substitutions=[["kit", 14, 15], ["kit", 16, 17], ["deliverable", 18, 21]],
                counts={"kit": 2, "deliverable": 1},
                verifier=verifier,
                question_graph_sha256=verifier["tests/questions.json"],
                author_inputs=["instruction.md"],
            ),
        )
    put(trust / "bundle.json", bundle)
    return trust / "bundle.json", dirs
