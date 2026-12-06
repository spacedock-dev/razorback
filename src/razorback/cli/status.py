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
    return {"state": "unverified" if not (t / "exception.txt").is_file() else "failed"}


# Provider-produced Codex items (structured allowlist, as seen in verified sessions). Anything else - errors, local
# bookkeeping, token counts, thread starts, reconnects - is not provider evidence.
PROVIDER_ITEM_TYPES = ("agent_message", "reasoning", "command_execution", "file_change", "web_search", "mcp_tool_call")


def _live_progress(trial: str) -> dict:
    """Exact author container for this trial; state is 'running-confirmed' only on provider-produced items."""
    cid = _sh(["docker", "ps", "-q", "--filter", f"name=^{trial.lower()}__env-main-1$"]).splitlines()[:1]
    if not cid:
        return {}
    pattern = "|".join(PROVIDER_ITEM_TYPES)
    log = _sh(["docker", "exec", cid[0], "sh", "-c",
               f"grep '\"type\":\"item.completed\"' /logs/agent/codex.txt 2>/dev/null | grep -cE '\"item\":{{\"type\":\"({pattern})\"'"])
    raw = _sh(["docker", "exec", cid[0], "sh", "-c", "grep -c '\"type\":\"item.completed\"' /logs/agent/codex.txt 2>/dev/null"])
    work = _sh(["docker", "exec", cid[0], "sh", "-c", "ls /work 2>/dev/null | tr '\\n' ' '"])
    n = int(log) if log.isdigit() else None
    state = "running-confirmed" if n and n > 0 else "unverified"
    return {"container": cid[0][:12], "state": state, "provider_items": n,
            "raw_item_completed_telemetry_only": int(raw) if raw.isdigit() else None, "work": work[:120]}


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
        if row["state"] == "unverified":
            live = _live_progress(t.name)
            if live:
                row["state"] = live["state"]
                row["live"] = live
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
        if t["state"] in ("running-confirmed", "unverified"):
            live = t.get("live") or {}
            typer.echo(f"  trial {t['trial']}: {t['state']} container={live.get('container', '-')} provider_items={live.get('provider_items')} raw_item_completed={live.get('raw_item_completed_telemetry_only')} (telemetry only)")
        else:
            typer.echo(f"  trial {t['trial']}: {t['state']} exception={t.get('exception')} reward={t.get('reward')} mpd_saved={t.get('mpd_saved')} tokens_in/out={t.get('tokens_in')}/{t.get('tokens_out')}")
    typer.echo(f"  disk: {out['disk_free_gib']} GiB free (floor {FLOOR_GIB}) -> {'ok' if out['disk_ok'] else 'BELOW FLOOR'}")
    for line in out["rk_log_tail"]:
        typer.echo(f"  rk: {line[:160]}")
