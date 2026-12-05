"""Offline regressions for the read-only `rk status watchdog` (landing task rk-watchdog-fail-fast-landing).
Fake docker (_sh), fake clock, fake sleep; no container, no author."""
import json
import pytest
import typer
from typer.testing import CliRunner

from razorback.cli import status as st

RECONNECT_ONLY = "\n".join(json.dumps(r) for r in ({"type": "session_meta", "payload": {}}, {"type": "event_msg", "payload": {"type": "error", "message": "reconnecting"}})) + "\n"
VALID = json.dumps({"type": "response_item", "payload": {"type": "message", "role": "assistant", "content": [{"text": "hi"}]}}) + "\n"


def _trial(root, name, *, result=False):
    d = root / "study" / "digest" / "arm" / name; d.mkdir(parents=True); (d / "config.json").write_text("{}")
    if result: (d / "result.json").write_text("{}")
    return d


def _fake(monkeypatch, *, ids_by_trial, sessions, clock=(0, 100)):
    """ids_by_trial: trial name -> container ids for the anchored filter; sessions: cid -> session text (None = unreadable)."""
    t = {"now": clock[0]}; calls = []
    def fake_sh(cmd):
        calls.append(cmd)
        if cmd[:2] == ["docker", "ps"]:
            name = cmd[-1].removeprefix("name=^").removesuffix(st._AUTHOR_CONTAINER_SUFFIX + "$")
            return "\n".join(ids_by_trial.get(name.upper(), ids_by_trial.get(name, [])))
        if cmd[:2] == ["docker", "exec"]:
            return sessions.get(cmd[2], "") or ""
        if cmd[:2] == ["docker", "rm"]:
            return ""
        raise AssertionError(cmd)
    monkeypatch.setattr(st, "_sh", fake_sh)
    monkeypatch.setattr("time.time", lambda: t["now"])
    monkeypatch.setattr("time.sleep", lambda s: t.__setitem__("now", t["now"] + s))
    return calls, t


def _run(*args):
    return CliRunner().invoke(st.status_app, ["watchdog", *args])


def test_reconnect_only_is_not_provider_evidence(tmp_path, monkeypatch):
    _trial(tmp_path, "model-052__AAAAAAA"); _fake(monkeypatch, ids_by_trial={"model-052__AAAAAAA".upper(): ["cid1"]}, sessions={"cid1": RECONNECT_ONLY})
    r = _run(str(tmp_path), "--seconds", "1", "--trial", "model-052__AAAAAAA")
    assert r.exit_code == 2 and "FAIL" in r.output and "reconnect" in r.output


def test_valid_provider_response_is_ok(tmp_path, monkeypatch):
    _trial(tmp_path, "alt-015__BBBBBBB"); _fake(monkeypatch, ids_by_trial={"alt-015__BBBBBBB".upper(): ["cid1"]}, sessions={"cid1": VALID})
    r = _run(str(tmp_path), "--seconds", "1", "--trial", "alt-015__BBBBBBB")
    assert r.exit_code == 0 and "OK" in r.output


def test_absent_or_unreadable_trial_is_unobservable_not_healthy(tmp_path, monkeypatch):
    _trial(tmp_path, "set-021__CCCCCCC")
    _fake(monkeypatch, ids_by_trial={"set-021__CCCCCCC".upper(): []}, sessions={})
    r = _run(str(tmp_path), "--seconds", "1", "--trial", "set-021__CCCCCCC")
    assert r.exit_code == 3 and "UNOBSERVABLE" in r.output and "0 author containers" in r.output
    _fake(monkeypatch, ids_by_trial={"set-021__CCCCCCC".upper(): ["cid1"]}, sessions={"cid1": None})
    r = _run(str(tmp_path), "--seconds", "1", "--trial", "set-021__CCCCCCC")
    assert r.exit_code == 3 and "unreadable" in r.output


def test_ended_sibling_does_not_hide_a_silent_target(tmp_path, monkeypatch):
    _trial(tmp_path, "model-052__AAAAAAA", result=True)          # ended sibling
    _trial(tmp_path, "model-053__ZZZZZZZ"); _fake(monkeypatch, ids_by_trial={"model-053__ZZZZZZZ".upper(): ["cid9"]}, sessions={"cid9": RECONNECT_ONLY})
    r = _run(str(tmp_path), "--seconds", "1", "--trial", "model-053__ZZZZZZZ")
    assert r.exit_code == 2 and "model-053__ZZZZZZZ" in r.output and "model-052" not in r.output


def test_trial_flag_required_when_several_trials(tmp_path, monkeypatch):
    _trial(tmp_path, "model-052__AAAAAAA"); _trial(tmp_path, "model-053__ZZZZZZZ"); _fake(monkeypatch, ids_by_trial={}, sessions={})
    r = _run(str(tmp_path), "--seconds", "1")
    assert r.exit_code != 0 and "--trial" in r.output


def test_no_removal_even_when_container_is_replaced_between_polls(tmp_path, monkeypatch):
    """Observation-only, exercised through the real observer: a unique anchored name on every poll but a DIFFERENT container id
    each time (replacement under the same name); the session is reconnect-only. Verdict FAIL and the recorded docker calls
    contain only ps/exec reads - never rm/stop/restart/kill."""
    _trial(tmp_path, "model-052__AAAAAAA"); real = st._sh; polls = {"n": 0}; calls = []
    def replacing(cmd):
        calls.append(cmd)
        if cmd[:2] == ["docker", "ps"]:
            polls["n"] += 1; return f"cid{polls['n']}"
        if cmd[:2] == ["docker", "exec"]:
            return RECONNECT_ONLY
        return real(cmd)
    clock = {"t": 0}
    monkeypatch.setattr(st, "_sh", replacing); monkeypatch.setattr("time.time", lambda: clock["t"]); monkeypatch.setattr("time.sleep", lambda s: clock.__setitem__("t", clock["t"] + s))
    r = _run(str(tmp_path), "--seconds", "1", "--trial", "model-052__AAAAAAA")
    assert r.exit_code == 2 and "FAIL" in r.output
    ps_calls = [c for c in calls if c[:2] == ["docker", "ps"]]
    assert len(ps_calls) >= 2 and polls["n"] >= 2, "replacement scenario not exercised"
    assert all(c[:2] in (["docker", "ps"], ["docker", "exec"]) for c in calls), calls
    assert not [c for c in calls if c[1] in ("rm", "stop", "restart", "kill")]


def test_watchdog_cli_has_no_stop_option():
    import inspect
    assert "stop" not in inspect.signature(st.watchdog).parameters
