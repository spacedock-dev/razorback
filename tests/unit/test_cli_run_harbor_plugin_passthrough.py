"""`rk run --plugin` forwards Harbor job-plugin import paths to `harbor run` verbatim (generic post-trial hook pass-through)."""
from pathlib import Path
from unittest.mock import patch

from typer.testing import CliRunner

from razorback.cli import app
from razorback.cli.run import _invoke_harbor


def test_invoke_harbor_forwards_plugins_and_kwargs(tmp_path, monkeypatch):
    seen = {}
    class R: returncode = 0
    def fake(cmd, env, capture_output): seen["cmd"] = cmd; return R()
    monkeypatch.setattr("razorback.cli.run.subprocess.run", fake)
    rc = _invoke_harbor(tmp_path / "_job_config.yaml", {"HOME": "/h"}, ["pkg.hooks:CloseHook"], ["CloseHook.lane=/x"])
    assert rc == 0
    assert seen["cmd"] == ["uv", "run", "harbor", "run", "-c", str(tmp_path / "_job_config.yaml"), "--plugin", "pkg.hooks:CloseHook", "--plugin-kwarg", "CloseHook.lane=/x"]


def test_invoke_harbor_without_plugins_is_unchanged(tmp_path, monkeypatch):
    seen = {}
    class R: returncode = 0
    def fake(cmd, env, capture_output): seen["cmd"] = cmd; return R()
    monkeypatch.setattr("razorback.cli.run.subprocess.run", fake)
    _invoke_harbor(tmp_path / "_job_config.yaml", {"HOME": "/h"})
    assert seen["cmd"] == ["uv", "run", "harbor", "run", "-c", str(tmp_path / "_job_config.yaml")]


def test_run_cli_accepts_repeatable_plugin_option():
    src = Path(__file__).resolve().parents[2] / "src" / "razorback" / "cli" / "run.py"
    text = src.read_text()
    assert '"--plugin",' in text and '"--plugin-kwarg",' in text
    r = CliRunner().invoke(app, ["run", "--help"])
    assert r.exit_code == 0 and "--plugin" in r.output and "--plugin-kwarg" in r.output
