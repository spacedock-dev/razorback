from typer.testing import CliRunner
from razorback.cli import app


def test_status_reports_admission_trial_and_disk(tmp_path, monkeypatch):
    run = tmp_path / "runs" / "study" / "idx" / "arm"; run.mkdir(parents=True)
    (run / "admissions.jsonl").write_text('{"arm":"a","task":"model-053","attempt":1,"decision":"admit","reason":null}\n')
    t = run / "model-053__abc"; t.mkdir()
    monkeypatch.setattr("razorback.cli.status._free_gib", lambda: 6.5)
    r = CliRunner().invoke(app, ["status", "status", str(run), "--json"])
    assert r.exit_code == 0, r.output
    import json; d = json.loads(r.output)
    assert d["admissions"][0]["decision"] == "admit" and d["trials"][0]["trial"] == "model-053__abc" and d["disk_ok"] is True


def _seq(monkeypatch, items):
    import razorback.cli.status as st
    seq = iter(items)
    monkeypatch.setattr(st, "_sh", lambda *a, **k: next(seq))


def test_live_progress_confirms_running_only_on_structured_provider_items(monkeypatch):
    """Only item.completed with an allowlisted provider item type confirms RUNNING; errors/locals/empty do not."""
    import razorback.cli.status as st
    _seq(monkeypatch, ["c0ffee", "3", "9", "MyModel.lean"])          # provider items 3, raw 9
    live = st._live_progress("model-053__abc")
    assert live["state"] == "running-confirmed" and live["provider_items"] == 3 and live["raw_item_completed_telemetry_only"] == 9
    _seq(monkeypatch, ["c0ffee", "0", "4", ""])                       # only error/local items
    live = st._live_progress("model-053__abc")
    assert live["state"] == "unverified" and live["provider_items"] == 0
    _seq(monkeypatch, ["c0ffee", "", "", ""])                        # no log yet
    live = st._live_progress("model-053__abc")
    assert live["state"] == "unverified" and live["provider_items"] is None
    _seq(monkeypatch, [""])                                          # no container
    assert st._live_progress("model-053__abc") == {}


def test_status_row_state_is_unverified_not_running_without_provider_evidence(tmp_path, monkeypatch):
    run = tmp_path / "runs" / "study" / "idx" / "arm"; run.mkdir(parents=True)
    t = run / "model-053__abc"; t.mkdir()
    monkeypatch.setattr("razorback.cli.status._free_gib", lambda: 6.5)
    monkeypatch.setattr("razorback.cli.status._live_progress", lambda name: {"state": "unverified", "provider_items": 0})
    r = CliRunner().invoke(app, ["status", "status", str(run), "--json"])
    import json; d = json.loads(r.output)
    assert d["trials"][0]["state"] == "unverified"
