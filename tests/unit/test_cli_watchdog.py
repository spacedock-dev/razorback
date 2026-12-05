"""Startup watchdog: counts only provider-produced responses; never fires after proven success."""
import json, time
import pytest
from typer.testing import CliRunner
from razorback.cli import app
import razorback.cli.status as st


def _trial(tmp_path):
    t = tmp_path / "r" / "study" / "idx" / "arm" / "model-053__abc"; t.mkdir(parents=True); return t


def test_watchdog_ok_on_provider_response(tmp_path, monkeypatch):
    _trial(tmp_path); monkeypatch.setattr(st, "_provider_response_seen", lambda trial: True)
    r = CliRunner().invoke(app, ["status", "watchdog", str(tmp_path / "r"), "--seconds", "5"])
    assert r.exit_code == 0 and "OK" in r.output


def test_watchdog_fails_on_no_provider_response(tmp_path, monkeypatch):
    _trial(tmp_path); monkeypatch.setattr(st, "_provider_response_seen", lambda trial: False)
    r = CliRunner().invoke(app, ["status", "watchdog", str(tmp_path / "r"), "--seconds", "1"])
    assert r.exit_code == 2 and "FAIL" in r.output


def test_provider_response_detection_ignores_reconnects_and_turn_starts(monkeypatch):
    log = "\n".join(json.dumps({"type": "event_msg", "payload": {"type": "task_started"}}) ) + "\n" + json.dumps({"type": "response_item", "payload": {"type": "message", "role": "user", "content": []}})
    monkeypatch.setattr(st, "_sh", lambda cmd: "cid" if "ps" in cmd else log)
    assert st._provider_response_seen("model-053__abc") is False
    log2 = log + "\n" + json.dumps({"type": "response_item", "payload": {"type": "function_call", "name": "shell"}})
    monkeypatch.setattr(st, "_sh", lambda cmd: "cid" if "ps" in cmd else log2)
    assert st._provider_response_seen("model-053__abc") is True
