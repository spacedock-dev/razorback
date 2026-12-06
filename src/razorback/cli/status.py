"""`rk status RUN_DIR` — live and end status of a matrix run (admissions, trial state, progress, results, disk).

Reads only what rk/Harbor write under the run dir plus `docker ps/exec` for a still-running trial; never relaunches.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import typer

status_app = typer.Typer(help="Status of a matrix run directory.", no_args_is_help=True)
FLOOR_GIB = 5.0


def _sh(cmd: list[str]) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:
        return ""


def _free_gib() -> float:
    out = _sh(["df", "-B1", "--output=avail", "/"])
    try:
        return int(out.splitlines()[-1]) / 2**30
    except Exception:
        return float("nan")


def _trial_state(t: Path) -> dict:
    r = t / "result.json"
    if r.is_file():
        d = json.loads(r.read_text())
        ex = (d.get("exception_info") or {}).get("exception_type")
        a = d.get("agent_result") or {}
        mpd = t / "artifacts/work/model.mpd"
        rw = t / "verifier/reward.txt"
        return {"state": "ended", "exception": ex, "reward": rw.read_text().strip() if rw.is_file() else None,
                "mpd_saved": mpd.is_file(), "tokens_in": a.get("n_input_tokens"), "tokens_out": a.get("n_output_tokens")}
    return {"state": "running" if not (t / "exception.txt").is_file() else "failed"}


def _live_progress(trial: str) -> dict:
    cid = _sh(["docker", "ps", "-q", "--filter", f"name={trial.lower()}"]).splitlines()[:1]
    if not cid:
        return {}
    # Raw count of completed Codex items that are not error items; an item.completed(error) is not provider progress.
    log = _sh(["docker", "exec", cid[0], "sh", "-c",
               "grep '\"type\":\"item.completed\"' /logs/agent/codex.txt 2>/dev/null | grep -vce '\"type\":\"error\"'"])
    work = _sh(["docker", "exec", cid[0], "sh", "-c", "ls /work 2>/dev/null | tr '\\n' ' '"])
    n = int(log) if log.isdigit() else None
    # RUNNING is claimed only on provider-produced (non-error) items; a live container alone is unverified.
    state = "RUNNING (provider output seen)" if n and n > 0 else "container live, provider output NOT verified"
    return {"container": cid[0][:12], "agent_items_completed_nonerror": n, "state": state, "work": work[:120]}


@status_app.command("status")
def status(run_dir: Path = typer.Argument(..., exists=True, file_okay=False), json_out: bool = typer.Option(False, "--json")) -> None:
    adm = sorted(run_dir.rglob("admissions.jsonl"))
    decisions = []
    for p in adm:
        for line in p.read_text().splitlines():
            if line.strip():
                d = json.loads(line); decisions.append({k: d.get(k) for k in ("arm", "task", "attempt", "decision", "reason")})
    trials = []
    for t in sorted(p for p in run_dir.rglob("model-*__*") if p.is_dir()):
        row = {"trial": t.name, **_trial_state(t)}
        if row["state"] == "running":
            row["live"] = _live_progress(t.name)
        trials.append(row)
    log = run_dir / "run.log"
    out = {"run_dir": str(run_dir), "admissions": decisions, "trials": trials,
           "rk_log_tail": log.read_text().splitlines()[-3:] if log.is_file() else [],
           "disk_free_gib": round(_free_gib(), 2), "floor_gib": FLOOR_GIB,
           "disk_ok": _free_gib() >= FLOOR_GIB}
    if json_out:
        typer.echo(json.dumps(out, indent=2)); return
    typer.echo(f"run: {out['run_dir']}")
    for d in decisions:
        typer.echo(f"  admission: {d['arm']}/{d['task']} attempt={d['attempt']} -> {d['decision']}" + (f" ({d['reason']})" if d.get('reason') else ""))
    for t in trials:
        if t["state"] == "running":
            live = t.get("live") or {}
            typer.echo(f"  trial {t['trial']}: {live.get('state')} container={live.get('container', '-')} agent_items_nonerror={live.get('agent_items_completed_nonerror')} work=[{live.get('work', '')}]")
        else:
            typer.echo(f"  trial {t['trial']}: {t['state']} exception={t.get('exception')} reward={t.get('reward')} mpd_saved={t.get('mpd_saved')} tokens_in/out={t.get('tokens_in')}/{t.get('tokens_out')}")
    typer.echo(f"  disk: {out['disk_free_gib']} GiB free (floor {FLOOR_GIB}) -> {'ok' if out['disk_ok'] else 'BELOW FLOOR'}")
    for line in out["rk_log_tail"]:
        typer.echo(f"  rk: {line[:160]}")
