"""Matrix worker launched with rk’s interpreter and its pinned Harbor."""

import asyncio
import hashlib
import json
import sys
import tomllib
from contextlib import redirect_stdout
from importlib.metadata import distribution
from pathlib import Path


def identity():
    dist = distribution("harbor")
    if dist.version != "0.28.0":
        raise ValueError(f"executor.version: expected 0.28.0, found {dist.version}")
    # Hash the actual package payload, not RECORD (which cannot detect local edits).
    launcher = (Path(sys.executable).parent / "harbor").read_bytes()
    # Installers use a shell trampoline instead of a shebang for long venv paths.
    first, _, body = launcher.partition(b"\n")
    if first == b"#!/bin/sh" and body.startswith(b"'''exec' "):
        command, _, rest = body.partition(b"\n")
        if command.endswith(b' "$0" "$@"') and rest.startswith(b"' '''\n"):
            body = rest.partition(b"\n")[2]
    digest = hashlib.sha256(body if first.startswith(b"#!") else launcher)
    root = Path(dist.locate_file("harbor"))
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if "__pycache__" in relative.parts or not path.is_file():
            continue
        digest.update(relative.as_posix().encode() + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return dict(version=dist.version, sha256=digest.hexdigest())


def task_config(path):
    from harbor.models.task.config import TaskConfig

    return TaskConfig.model_validate(
        tomllib.loads((path / "task.toml").read_text()), extra="forbid"
    )


def main(action, payload):
    observed = identity()
    if action == "check":
        from harbor.lint.runner import lint_task

        selected = set(payload["lint"])
        for name in payload["paths"]:
            path = Path(name)
            try:
                task_config(path)
            except ValueError as exc:
                raise ValueError(f"{path}: {exc}") from exc
            if name in selected:
                findings = lint_task(
                    path,
                    selected_rules={
                        "invalid-task-config",
                        "invalid-task-files",
                        "unknown-config-field",
                        "unpinned-image",
                    },
                )
                if findings:
                    raise ValueError(
                        "; ".join(f"{name}: {f.rule}: {f.message}" for f in findings)
                    )
        return observed
    for field, value in observed.items():
        if payload["doc"]["executor"].get(field) != value:
            raise ValueError(
                f"executor.{field}: frozen identity differs from installed Harbor"
            )
    if action == "verify":
        return observed
    sys.path.append(str(Path(__file__).resolve().parents[2]))
    from razorback.spec.matrix_run import run_matrix

    return asyncio.run(
        run_matrix(
            payload["doc"],
            payload["jobs"],
            Path(payload["root"]),
            Path(payload["host"]) if payload["host"] else None,
            explain=action == "explain",
        )
    )


if __name__ == "__main__":
    try:
        with redirect_stdout(sys.stderr):
            result = main(sys.argv[1], json.load(sys.stdin))
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
    print(json.dumps(result))
