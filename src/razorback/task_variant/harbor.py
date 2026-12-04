"""Use Harbor's own TaskConfig in isolation from the legacy RK runner."""

import re
import subprocess
import tomllib

HARBOR = "0.28.0"
_SCHEMA_PROBE = """
import sys
from importlib.metadata import version
assert version('harbor') == sys.argv[1]
from harbor.models.task.config import TaskConfig
from pydantic import ValidationError
try:
    TaskConfig.model_validate_toml(sys.stdin.buffer.read().decode('utf-8'))
except ValidationError as exc:
    print(exc)
    sys.exit(65)
"""


def probe(raw):
    try:
        cmd = ["uv", "--no-config", "tool", "run", "--offline", "--from", f"harbor=={HARBOR}"]
        result = subprocess.run(
            [*cmd, "python", "-I", "-c", _SCHEMA_PROBE, HARBOR],
            input=raw,
            capture_output=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return "unknown", str(exc)
    if result.returncode == 0:
        return "passed", ""
    return ("failed" if result.returncode == 65 else "unknown"), (result.stdout + result.stderr).decode(
        errors="replace"
    )


# Distribution reference grammar, restricted to DNS/IPv4 registry hosts in v1.
_LABEL = r"[a-zA-Z0-9](?:[a-zA-Z0-9-]*[a-zA-Z0-9])?"
_REGISTRY = rf"{_LABEL}(?:\.{_LABEL})*(?::[0-9]+)?"
_COMPONENT = r"[a-z0-9]+(?:(?:[._]|__|-+)[a-z0-9]+)*"
_IMAGE_NAME = re.compile(
    rf"(?P<name>(?:{_REGISTRY}/)?{_COMPONENT}(?:/{_COMPONENT})*)(?::[\w][\w.-]{{0,127}})?", re.ASCII
)


def check(raw, task_id, digest, evidence):
    cfg = tomllib.loads(raw.decode("utf-8"))
    if cfg.get("artifacts") != ["/work"] or (
        isinstance(cfg.get("task"), dict) and "artifacts" in cfg["task"]
    ):
        raise ValueError('artifacts: expected root ["/work"], never task.artifacts')
    if cfg.get("schema_version") != "1.4":
        raise ValueError("task.toml schema_version unknown (expected 1.4)")
    evidence["harbor_schema"], detail = probe(raw)
    if evidence["harbor_schema"] != "passed":
        raise ValueError(f"task.toml Harbor {HARBOR} schema {evidence['harbor_schema']}: {detail}")
    # A single-step, image-only author environment; do not silently accept new
    # Harbor inputs (mounts, environment overrides, extra steps, MCP, etc.).
    sections = {
        "task": {"name", "version", "description"},
        "verifier": {"environment_mode"},
        "environment": {"docker_image"},
    }
    for section, obj in cfg.items():
        if section in ("schema_version", "artifacts"):
            continue
        if section not in sections or not isinstance(obj, dict) or not obj.keys() <= sections[section]:
            raise ValueError(f"task.toml unsupported {section} fields")
    if cfg.get("task", {}).get("name", "").split("/")[-1] != task_id:
        raise ValueError("task.name canonical_task_id discrepancy")
    if cfg.get("verifier", {}).get("environment_mode") != "separate":
        raise ValueError("verifier.environment_mode must be separate")
    image = cfg.get("environment", {}).get("docker_image")
    name, _, actual_digest = image.partition("@") if isinstance(image, str) else ("", "", "")
    match = _IMAGE_NAME.fullmatch(name)
    if not match or len(match["name"]) > 255 or actual_digest != digest:
        raise ValueError("environment.docker_image must bind the final platform digest")
