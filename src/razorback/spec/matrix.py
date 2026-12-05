"""Registered comparison -> exact selection -> content-addressed child specs."""

from __future__ import annotations

import fnmatch
import hashlib
import json
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import Field

from razorback.spec.matrix_admission import Policy, Strict
from razorback.spec.schema import (
    ClaudeCliAgentBlock,
    CodexAgentBlock,
    NopAgentBlock,
    Spec,
)


Id = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")]
Sha = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
FORMAT = "rk.matrix/v1"
EXECUTOR = "0.28.0"
LINTER = "0.28.0"


class Registration(Strict):
    path: str
    sha256: Sha


class Variant(Strict):
    path: str
    set_id: str


class Arm(Strict):
    release: Id
    release_sha: Annotated[str, Field(pattern=r"^[0-9a-f]{40}$")]
    image: Annotated[str, Field(pattern=r"^\S+@sha256:[0-9a-f]{64}$")]
    agent: NopAgentBlock | ClaudeCliAgentBlock | CodexAgentBlock
    author_model: str = Field(min_length=1)
    route: str = Field(min_length=1)
    effort: Id
    variants: dict[Id, Variant]


class Selection(Strict):
    arms: list[Id] | None = None
    include: list[str] | None = None
    exclude: list[str] = Field(default_factory=list)
    limit: int | None = Field(default=None, ge=0)
    pairs: list[tuple[Id, Id]] | None = None
    purpose: Literal["contributing", "qualification"]


class Comparison(Strict):
    executor: Literal["0.28.0"] = EXECUTOR
    version: Literal[1]
    study: Id
    setting: Id
    registration: Registration
    catalog: list[Id] = Field(min_length=1)
    attempts: int = Field(gt=0)
    arms: dict[Id, Arm]
    # Relative to the trial artifacts directory, e.g. work/model.mpd.
    model_artifact: str | None = "work/model.mpd"
    contrasts: list[tuple[Id, Id]]
    selections: dict[Id, Selection]
    policy: Policy


def stable(value) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def unique(items, label):
    if len(items) != len(set(items)):
        raise ValueError(f"duplicate {label}")


def resolve(data, selector):
    try:
        comp = Comparison.model_validate(data)
        if comp.model_artifact is not None:
            artifact = Path(comp.model_artifact)
            if artifact.is_absolute() or ".." in artifact.parts or not artifact.name:
                raise ValueError("model_artifact must be a relative file path")
        unique(comp.catalog, "catalog identity")
        if "full" in comp.selections or any(
            a.lower() == "published" for a in comp.arms
        ):
            raise ValueError("full and Published are reserved")
        releases = {}
        for a, arm in comp.arms.items():
            if (
                releases.setdefault((arm.release, arm.release_sha), arm.image)
                != arm.image
            ):
                raise ValueError(f"{a}: conflicting image pins for one release")
            if arm.agent.kind == "claude-cli" and arm.agent.prompt_file:
                raise ValueError(
                    "use pinned task instructions, not an external agent prompt"
                )
            if arm.agent.kind == "nop" and (
                arm.author_model,
                arm.route,
                arm.effort,
            ) != ("nop", "local", "none"):
                raise ValueError(f"{a}: nop requires nop/local/none")
            if set(arm.variants) - set(comp.catalog):
                raise ValueError(f"{a}: unknown variant identity")
            if (
                getattr(arm.agent, "model", arm.author_model) != arm.author_model
                or getattr(arm.agent, "reasoning_effort", arm.effort) != arm.effort
            ):
                raise ValueError(f"{a}: requested model/effort differs from arm pin")
        for left, right in comp.contrasts:
            if left == right or {left, right} - comp.arms.keys():
                raise ValueError(f"invalid contrast {left}/{right}")
        if selector != "full" and selector not in comp.selections:
            raise ValueError("unknown selection")
        s = comp.selections.get(selector) or Selection(purpose="contributing")
        arms = sorted(comp.arms) if s.arms is None else s.arms
        unique(arms, "arm")
        if set(arms) - comp.arms.keys():
            raise ValueError("unknown arm")
        if s.pairs is not None:
            if s.model_fields_set & {"arms", "include", "exclude", "limit"}:
                raise ValueError("exact pairs cannot be combined with a matched filter")
            pairs = s.pairs
            unique(pairs, "pair")
            for a, t in pairs:
                if a not in arms or t not in comp.arms[a].variants:
                    raise ValueError(f"ineligible or unknown {a}/{t}")
        else:
            patterns = ["*"] if s.include is None else s.include
            for pat in patterns:
                if not fnmatch.filter(comp.catalog, pat):
                    raise ValueError(f"unmatched include {pat}")
            tasks = [
                t
                for t in comp.catalog
                if any(fnmatch.fnmatchcase(t, p) for p in patterns)
                and not any(fnmatch.fnmatchcase(t, p) for p in s.exclude)
            ][: s.limit]
            pairs = [(a, t) for a in arms for t in tasks if t in comp.arms[a].variants]
        if not pairs:
            raise ValueError("empty selection")
        return [(a, t, n) for a, t in pairs for n in range(1, comp.attempts + 1)]
    except ValueError as exc:
        raise ValueError(f"{selector}: {exc}") from exc


def tree_hash(root):
    entries = []
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f"not a task directory: {root}")
    for p in sorted(root.rglob("*")):
        mode = p.lstat().st_mode
        if stat.S_ISDIR(mode):
            entries.append([p.relative_to(root).as_posix() + "/"])
            continue
        if not stat.S_ISREG(mode):
            raise ValueError(f"unsupported task file: {p}")
        entries.append(
            [p.relative_to(root).as_posix(), mode & 0o111, sha(p.read_bytes())]
        )
    return sha(stable(entries))


def variant_pin(root, image):
    digest = tree_hash(root)

    config = tomllib.loads((root / "task.toml").read_text())
    if config.get("schema_version") not in {"1.2", "1.4"}:
        raise ValueError(f"{root}: unknown schema {config.get('schema_version')!r}")
    env = config.get("environment")
    if not isinstance(env, dict) or env.get("docker_image") != image:
        raise ValueError(f"{root}: environment.docker_image differs from registered arm")
    if any((root / "environment").glob("*compose*.y*ml")) or config.get("steps"):
        raise ValueError(f"{root}: matrix v1 requires single-step, single-image tasks")
    return {"digest": digest, "prompt": sha((root / "instruction.md").read_bytes())}


def executor_call(action, payload):
    worker = Path(__file__).with_name("matrix_harbor_check.py")
    try:
        result = subprocess.run(
            [sys.executable, "-I", str(worker), action],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ValueError(
            f"executor {EXECUTOR} ({action}): {getattr(exc, 'stderr', None) or exc}"
        ) from exc
    return json.loads(result.stdout)


def execute(doc, children, runs_dir=None, host_policy=None):
    from razorback.translate import _build_agent_config, _environment_config

    root = (runs_dir or Path.cwd()).resolve() / doc["parent"]["study"] / doc["digest"]
    jobs = {}
    for arm, spec in children.items():
        agent, _ = _build_agent_config(spec, project_root=Path.cwd(), home=None)
        jobs[arm] = dict(
            job_name=arm,
            jobs_dir=str(root),
            n_samples=spec.trials,
            n_concurrent_trials=1,
            retry={"max_retries": 0},
            agents=[agent.model_dump(mode="json", exclude_unset=True)],
            environment=_environment_config(agent, root / arm).model_dump(
                mode="json", exclude_unset=True
            ),
            tasks=[
                {"path": str(spec.benchmark.tasks_root / t)}
                for t in spec.benchmark.tasks
            ],
        )
    return executor_call(
        "run" if runs_dir is not None else "explain",
        dict(
            doc=doc,
            jobs=jobs,
            root=str(root),
            host=str(host_policy) if host_policy else None,
        ),
    )


def artifact_policy(parent):
    """Read a frozen policy; absent in old bundles means unset, not today’s default."""
    return {
        "model_artifact": parent.get("model_artifact"),
        "model_artifact_source": parent.get(
            "model_artifact_source", "declared" if "model_artifact" in parent else "unset"
        ),
    }


def freeze(data, base, selector, output):
    cells = resolve(data, selector)
    for named in data.get("selections", {}):
        resolve(data, named)
    comp = Comparison.model_validate(data)
    parent = comp.model_dump(mode="json", exclude_unset=True)
    parent["model_artifact"] = comp.model_artifact
    parent["model_artifact_source"] = "declared" if "model_artifact" in data else "default"
    reg = parent["registration"]
    registration = (base / reg["path"]).read_bytes()
    if sha(registration) != reg["sha256"]:
        raise ValueError("registration digest mismatch")
    sources = {}
    for a, arm in parent["arms"].items():
        for t, v in arm["variants"].items():
            src = base / v.pop("path")
            sources[a, t] = src
            v.update(variant_pin(src, arm["image"]))
    if any(output.resolve().is_relative_to(src.resolve()) for src in sources.values()):
        raise ValueError("output bundle cannot be inside an input variant")
    if output.exists():
        raise ValueError(f"refusing to overwrite {output}")
    selected = list(dict.fromkeys((a, t) for a, t, _ in cells))
    parent["executor"] = executor_call(
        "check",
        {
            "paths": list(map(str, sources.values())),
            "lint": [str(sources[k]) for k in selected],
        },
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as staging:
        root = Path(staging) / "bundle"
        root.mkdir()
        children = {}
        for a, t in selected:
            dest = root / "variants" / a / t
            shutil.copytree(sources[a, t], dest, symlinks=True)
            if tree_hash(dest) != parent["arms"][a]["variants"][t]["digest"]:
                raise ValueError("variant digest changed during freeze")
        for a in dict.fromkeys(a for a, _, _ in cells):
            child = child_bytes(parent, cells, a)
            path = f"children/{a}.frozen.yaml"
            (root / "children").mkdir(exist_ok=True)
            (root / path).write_bytes(child)
            children[a] = {"path": path, "digest": sha(child)}
        (root / "registration").write_bytes(registration)
        index = dict(
            format=FORMAT,
            executor=parent["executor"],
            linter=LINTER,
            parent=parent,
            parent_hash=sha(stable(parent)),
            selector=selector,
            purpose="full"
            if selector == "full"
            else parent["selections"][selector]["purpose"],
            cells=cells,
            children=children,
        )
        index["digest"] = sha(stable(index))
        (root / "matrix.json").write_bytes(stable(index) + b"\n")
        root.rename(output)
    return output / "matrix.json"


def child_bytes(parent, cells, a):
    tasks = list(dict.fromkeys(t for arm, t, _ in cells if arm == a))
    spec = Spec(
        version=1,
        experiment=a,
        agent=parent["arms"][a]["agent"],
        benchmark=dict(kind="harbor-local", tasks_root=f"variants/{a}", tasks=tasks),
        trials=parent["attempts"],
        provenance={
            "harbor_version": parent["executor"]["version"],
            "image_digest": parent["arms"][a]["image"],
            "matrix_parent": sha(stable(parent)),
        },
    )
    return yaml.safe_dump(
        spec.model_dump(mode="json", exclude_defaults=True)
        | {"version": 1, "agent": parent["arms"][a]["agent"]},
        sort_keys=True,
    ).encode()


def verified_children(path):
    root = path.parent.resolve()
    index = json.loads(path.read_bytes())
    payload = dict(index)
    digest = payload.pop("digest", None)
    parent = index["parent"]
    if sha(stable(payload)) != digest or sha(stable(parent)) != index["parent_hash"]:
        raise ValueError("matrix or parent digest mismatch")
    if (index["format"], index["linter"]) != (FORMAT, LINTER):
        raise ValueError("unknown matrix format or Harbor linter version")
    executor = index["executor"]
    if not isinstance(executor, dict) or executor.get("version") != EXECUTOR:
        raise ValueError(f"executor.version: require Harbor {EXECUTOR}")
    if parent["executor"] != executor:
        raise ValueError("executor identity differs from registered parent")
    if sha((root / "registration").read_bytes()) != parent["registration"]["sha256"]:
        raise ValueError("registration digest mismatch")
    # Re-derive the selected cells and child contents rather than trusting a list
    # merely because the caller recalculated its checksum.
    declaration = json.loads(stable(parent))
    declaration["executor"] = executor["version"]
    declaration.pop("model_artifact_source", None)  # provenance, not declaration input
    for arm in declaration["arms"].values():
        for t, v in arm["variants"].items():
            v.pop("digest")
            v.pop("prompt")
            v["path"] = t
    cells = resolve(declaration, index["selector"])
    arms = {a for a, _, _ in cells}
    purpose = (
        "full"
        if index["selector"] == "full"
        else parent["selections"][index["selector"]]["purpose"]
    )
    if (
        list(map(list, cells)) != index["cells"]
        or arms != index["children"].keys()
        or purpose != index["purpose"]
    ):
        raise ValueError("index selection differs from registered comparison")
    children = {}
    for a in dict.fromkeys(a for a, _, _ in cells):
        c = index["children"][a]
        p = root / f"children/{a}.frozen.yaml"
        expected = child_bytes(parent, cells, a)
        if (
            c != {"path": str(p.relative_to(root)), "digest": sha(expected)}
            or p.read_bytes() != expected
        ):
            raise ValueError(f"{a}: child digest mismatch")
        child = Spec.model_validate(yaml.safe_load(expected))
        child.benchmark.tasks_root = root / "variants" / a
        for t in child.benchmark.tasks:
            arm = parent["arms"][a]
            v = arm["variants"][t]
            task = child.benchmark.tasks_root / t
            if task.resolve() != task or variant_pin(task, arm["image"]) != {
                "digest": v["digest"],
                "prompt": v["prompt"],
            }:
                raise ValueError(f"{a}/{t}: variant digest mismatch")
        children[a] = child
    return index, children


def load_declaration(path):
    class UniqueMappingLoader(yaml.SafeLoader):
        def construct_mapping(self, node, deep=False):
            mapping = super().construct_mapping(node, deep)
            if len(mapping) != len(node.value):
                raise ValueError("duplicate matrix mapping identity")
            return mapping

    return yaml.load(path.read_text(), Loader=UniqueMappingLoader)
