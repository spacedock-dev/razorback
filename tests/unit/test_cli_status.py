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


def test_count_provider_items_parses_json_objects_not_key_order():
    """Reduced Codex stream fixture: shuffled key order and whitespace; valid provider items, an error item,
    token counts and thread starts. No model text or credentials."""
    import razorback.cli.status as st
    ev = st.PROVIDER_ITEM_TYPES[0]
    lines = [
        '{"type":"item.completed","item":{"type":"error","id":"x"}}',
        '{ "item" : { "id" : "x", "type" : "%s" } ,  "type" : "item.completed" }' % ev,
        '{"type":"item.completed","item":{"id":"x","type":"reasoning"}}',
        '{"type":"event_msg","payload":{"type":"token_count","info":{}}}',
        '{"type":"thread.started","thread_id":"x"}',
        '{"type":"item.completed","item":{"id":"x","type":"command_execution","command":"x","status":"in_progress"}}',
        'not json',
        '{"type":"error","message":"x"}',
        '{"type":"item.completed","item":{"id":"x","type":"local_shell_call"}}',
    ]
    c = st._count_provider_items("\n".join(lines))
    assert c == {"provider_items": 3, "raw_item_completed_telemetry_only": 5, "error_items_telemetry_only": 1}


def test_live_progress_confirms_running_only_on_structured_provider_items(monkeypatch):
    import razorback.cli.status as st
    txt = '{"type":"item.completed","item":{"id":"x","type":"agent_message"}}\n{"type":"item.completed","item":{"type":"error"}}'
    _seq(monkeypatch, ["c0ffee", txt, "MyModel.lean"])
    live = st._live_progress("model-053__abc")
    assert live["state"] == "running-confirmed" and live["provider_items"] == 1 and live["error_items_telemetry_only"] == 1
    _seq(monkeypatch, ["c0ffee", '{"type":"item.completed","item":{"type":"error"}}', ""])
    live = st._live_progress("model-053__abc")
    assert live["state"] == "unverified" and live["provider_items"] == 0
    _seq(monkeypatch, ["c0ffee", "", ""])                        # no log yet
    live = st._live_progress("model-053__abc")
    assert live["state"] == "unverified" and live["provider_items"] == 0
    _seq(monkeypatch, [""])                                      # no container
    assert st._live_progress("model-053__abc") == {}
def test_status_row_state_is_unverified_not_running_without_provider_evidence(tmp_path, monkeypatch):
    run = tmp_path / "runs" / "study" / "idx" / "arm"; run.mkdir(parents=True)
    t = run / "model-053__abc"; t.mkdir()
    monkeypatch.setattr("razorback.cli.status._free_gib", lambda: 6.5)
    monkeypatch.setattr("razorback.cli.status._live_progress", lambda name: {"state": "unverified", "provider_items": 0})
    r = CliRunner().invoke(app, ["status", "status", str(run), "--json"])
    import json; d = json.loads(r.output)
    assert d["trials"][0]["state"] == "unverified"
