"""Subprocess entry point; use only under the pinned matrix schema environment."""

import json
import sys
import tomllib
from importlib.metadata import version
from pathlib import Path

from harbor.lint.runner import lint_task
from harbor.models.task.config import TaskConfig

if __name__ == "__main__":
    if version("harbor") != "0.28.0":
        sys.exit("unknown Harbor schema checker version")
    for name in json.load(sys.stdin):
        path = Path(name)
        raw = tomllib.loads((path / "task.toml").read_text())
        if "schema_version" not in raw:
            sys.exit(f"{name}: unknown schema (missing schema_version)")
        config = TaskConfig.model_validate(raw)
        if config.schema_version not in {"1.2", "1.4"}:
            sys.exit(f"{name}: unknown schema {config.schema_version}")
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
            sys.exit("; ".join(f"{name}: {f.rule}: {f.message}" for f in findings))
