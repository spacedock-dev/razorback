"""Offline task-variant checks; not a launch or freeze command."""

import json
from pathlib import Path
from typing import Annotated

import typer

from razorback.task_variant import validate

variant_app = typer.Typer(no_args_is_help=True)


@variant_app.command("validate")
def validate_command(
    variant_dirs: list[Path], trusted_inputs: Annotated[Path, typer.Option("--trusted-inputs")]
):
    """Compare generated Harbor task views to a caller-supplied independent bundle."""
    report = validate(variant_dirs, trusted_inputs)
    typer.echo(json.dumps(report, indent=2))
    raise typer.Exit(0 if report["manifest_matches_pins"] else 1)
