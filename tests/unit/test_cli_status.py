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
