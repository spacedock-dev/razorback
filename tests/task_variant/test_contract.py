import json
import subprocess

import pytest
from typer.testing import CliRunner

from razorback.cli import app
from .conftest import get, pin, put, sha


def report(study):
    from razorback.task_variant import validate

    bundle, dirs = study
    return validate(dirs, bundle)


def update(path, **fields):
    put(path, get(path) | fields)


def test_cli_and_harbor_lint(study):
    bundle, dirs = study
    args = ["variant", "validate", "--trusted-inputs", str(bundle), *map(str, dirs)]
    for changed in (False, True):
        if changed:
            for d in dirs:
                raw = (d / "instruction.md").read_bytes().replace(b"Build", b"Alter")
                (d / "instruction.md").write_bytes(raw)
                update(d / "manifest.json", instruction_sha256=sha(raw), brief_sha256=sha(raw[2:13]))
        subprocess.run(["uv", "tool", "run", "--from", "harbor==0.28.0", "harbor", "lint", *dirs], check=True)
        r = CliRunner().invoke(app, args)
        assert r.exit_code == int(changed), r.output
        data = json.loads(r.stdout)
        assert [v["arm_id"] for v in data["variants"]] == ["entry-A", "entry-B"]
        assert data["manifest_matches_pins"] is not changed
        if changed:
            assert "brief" in str(data["variants"][0]["errors"])
    assert CliRunner().invoke(app, ["variant", "validate", str(dirs[0])]).exit_code != 0


@pytest.mark.parametrize(
    "field,value",
    [
        ("brief_range", [2, 12]),
        ("counts", {"kit": 1}),
        ("substitutions", []),
        ("instruction_sha256", "a" * 64),
        ("run_command", ["run", "a", "b"]),
        ("question_graph_sha256", "a" * 64),
        ("inventory_sha256", "b" * 64),
        ("release_manifest_sha256", "a" * 64),
        ("author_platform", "linux/arm64"),
        ("final_image_digest", "sha256:" + "2" * 64),
        ("release_version", "draft"),
        ("schema", "other"),
        ("author_inputs", ["tests/questions.json"]),
    ],
)
def test_manifest_claims(study, field, value):
    for d in study[1]:
        update(d / "manifest.json", **{field: value})
    assert field in str(report(study)["variants"][0]["errors"])


@pytest.mark.parametrize(
    "change,field",
    [
        ("literal", "literal"),
        ("duplicate", "duplicate"),
        ("catalog", "catalog"),
        ("extra", "tests/extra"),
        ("missing", "check.py"),
        ("copy", "Dockerfile"),
        ("escape", "symlink"),
        ("context", "environment"),
        ("shared", "environment_mode"),
        ("artifacts", "artifacts"),
        ("tag", "docker_image"),
        ("image-scheme", "docker_image"),
        ("agent-budget", "agent"),
        ("schema", "schema"),
        ("harbor-invalid", "task.toml"),
        ("pilot", "environment_mode"),
    ],
)
def test_actual_view(study, change, field):
    bundle, dirs = study
    d = dirs[0]
    toml = d / "task.toml"
    text = toml.read_text()
    if change == "duplicate":
        dirs.append(d)
    if change == "catalog":
        (bundle.parent / "catalog").write_text("{}")
    if change == "extra":
        (d / "tests/extra").touch()
    if change == "missing":
        (d / "tests/check.py").unlink()
    if change == "copy":
        (d / "tests/Dockerfile").write_text("COPY . /\n")
    if change == "escape":
        (d / "tests/escaped").symlink_to(bundle)
    if change == "context":
        (d / "environment").mkdir()
        (d / "environment/questions.json").touch()
    if change == "literal":
        p = d / "instruction.md"
        p.write_bytes(p.read_bytes().replace(b"#", b"!"))
        update(d / "manifest.json", instruction_sha256=sha(p.read_bytes()))
    if change == "shared":
        toml.write_text(text.replace("separate", "shared"))
    if change == "artifacts":
        toml.write_text(
            text.replace('artifacts = ["/work"]\n', "").replace("[task]", '[task]\nartifacts = ["/work"]')
        )
    if change == "image-scheme":
        toml.write_text(text.replace("study/kit@", "https://badimage@"))
    if change == "agent-budget":
        toml.write_text(text + "[agent]\ntimeout_sec = 1\n")
    if change == "tag":
        toml.write_text(text.split("@")[0] + ':latest"\n')
    if change == "schema":
        toml.write_text(text.replace("1.4", "9.9"))
    if change == "harbor-invalid":
        toml.write_text(text.replace("study/model-051", "../model-051"))
    if change == "pilot":
        # Pilot shape: root artifacts correct, implicit shared verifier, tag-only author image.
        toml.write_text(text.split("@")[0].replace('environment_mode = "separate"', "") + ':alpha"\n')
    r = report(study)
    assert not r["manifest_matches_pins"]
    assert field in str(r["errors"] + [v["errors"] for v in r["variants"]])


def test_registry_port_and_tag_with_exact_digest(study):
    toml = study[1][0] / "task.toml"
    toml.write_text(toml.read_text().replace("study/kit@", "registry.example:5000/study/kit:alpha@"))
    assert report(study)["manifest_matches_pins"]


def repin(study):
    path, dirs = study
    trust = path.parent
    bundle = get(path)
    bundle["catalog"] = pin(trust / "catalog") | {"revision": "c1"}
    for d in dirs:
        arm = d.parent.name
        update(trust / arm, release=pin(trust / "release"))
        bundle["entries"][arm] = pin(trust / arm)
        update(
            d / "manifest.json",
            release_manifest_sha256=pin(trust / "release")["sha256"],
            catalog_sha256=bundle["catalog"]["sha256"],
        )
    put(path, bundle)


def test_distinct_split_and_bound_stock(study):
    path, dirs = study
    cat = path.parent / "catalog"
    obj = get(cat)
    obj["tasks"]["other"]["model-051"].update(set_id="s1", inventory_sha256="4" * 64)
    put(cat, obj)
    repin(study)
    d = dirs[1]
    update(d / "manifest.json", arm_id="entry-A", split="other", set_id="s1", inventory_sha256="4" * 64)
    (d / "instruction.md").write_bytes((dirs[0] / "instruction.md").read_bytes())
    update(d / "manifest.json", instruction_sha256=get(dirs[0] / "manifest.json")["instruction_sha256"])
    assert report(study)["manifest_matches_pins"]
    m = get(d / "manifest.json")
    del m["set_id"]
    put(d / "manifest.json", m)
    assert "set_id" in str(report(study)["variants"][1]["errors"])


@pytest.mark.parametrize(
    "receipt,qualified,null",
    [
        (None, True, False),
        ("wrong", True, False),
        ("exact", True, False),
        ("exact", False, False),
        (None, True, True),
        (None, False, True),
    ],
)
def test_evidence_not_admission(study, receipt, qualified, null):
    path, dirs = study
    trust = path.parent
    rel = get(trust / "release")
    digest = rel["platforms"]["linux/amd64"]
    rel["qualification"] = "passed" if qualified else "failed"
    if null:
        rel["platforms"]["linux/amd64"] = None
        for d in dirs:
            update(d / "manifest.json", final_image_digest=None)
    put(trust / "release", rel)
    repin(study)
    if receipt:
        put(
            trust / "receipt",
            {
                "author_platform": "linux/amd64",
                "final_image_digest": digest if receipt == "exact" else "sha256:" + "9" * 64,
            },
        )
        update(path, receipts=[pin(trust / "receipt")])
    r = report(study)
    v = r["variants"][0]
    assert r["manifest_matches_pins"] is not null
    assert v["release_qualification"] == rel["qualification"]
    assert v["image_contents_attested"] == ("attested" if receipt == "exact" else "unknown")
    assert not v["dispatch_authorized"]


def test_catalog_question_graph_is_independent(study):
    for d in study[1]:
        graph = d / "tests/questions.json"
        graph.write_text("[]")
        graph_sha = sha(graph.read_bytes())
        m = get(d / "manifest.json")
        m["verifier"]["tests/questions.json"] = graph_sha
        put(d / "manifest.json", m | {"question_graph_sha256": graph_sha})
    r = report(study)
    assert all("question_graph_sha256" in str(v["errors"]) for v in r["variants"])


def test_release_platform_cannot_equivocate(study):
    bundle, dirs = study
    root = bundle.parent
    d = dirs[1]
    rel = get(root / "release")
    other = "sha256:" + "2" * 64
    rel["platforms"]["linux/amd64"] = other
    put(root / "other-release", rel)
    entry = root / "entry-B"
    update(entry, release=pin(root / "other-release"))
    b = get(bundle)
    b["entries"]["entry-B"] = pin(entry)
    put(bundle, b)
    update(
        d / "manifest.json",
        split="other",
        release_manifest_sha256=pin(root / "other-release")["sha256"],
        final_image_digest=other,
    )
    toml = d / "task.toml"
    toml.write_text(toml.read_text().replace("sha256:" + "1" * 64, other))
    assert "release/platform final_image_digest" in str(report(study)["variants"][1]["errors"])


def test_schema_tool_unavailable(study, monkeypatch):
    monkeypatch.setenv("PATH", "")
    r = report(study)
    assert not r["manifest_matches_pins"]
    assert r["variants"][0]["harbor_schema"] == "unknown"


def test_ambiguous_verifier_path_even_if_pinned(study):
    path, dirs = study
    name = r"tests/dir\helper"
    catalog = get(path.parent / "catalog")
    catalog["tasks"]["model"]["model-051"]["verifier"][name] = sha(b"")
    put(path.parent / "catalog", catalog)
    repin(study)
    for d in dirs:
        (d / name).touch()
        update(d / "manifest.json", verifier=catalog["tasks"]["model"]["model-051"]["verifier"])
    assert "ambiguous verifier path" in str(report(study)["variants"][0]["errors"])
