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


def _count_provider_items(codex_txt: str) -> dict:
    """Structured count over the Codex stream log: item.completed events whose item.type is in the allowlist are
    provider evidence; errors, token counts, thread starts and anything else are telemetry only."""
    provider = raw = errors = 0
    for line in codex_txt.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if not isinstance(ev, dict) or ev.get("type") != "item.completed":
            continue
        raw += 1
        item = ev.get("item") if isinstance(ev.get("item"), dict) else {}
        if item.get("type") in PROVIDER_ITEM_TYPES:
            provider += 1
        elif item.get("type") == "error" or ev.get("type") == "error":
            errors += 1
    return {"provider_items": provider, "raw_item_completed_telemetry_only": raw, "error_items_telemetry_only": errors}


def _live_progress(trial: str) -> dict:
    """Exact author container for this trial; 'running-confirmed' only on provider-produced items."""
    cid = _sh(["docker", "ps", "-q", "--filter", f"name=^{trial.lower()}__env-main-1$"]).splitlines()[:1]
    if not cid:
        return {}
    txt = _sh(["docker", "exec", cid[0], "sh", "-c", "cat /logs/agent/codex.txt 2>/dev/null"])
    work = _sh(["docker", "exec", cid[0], "sh", "-c", "ls /work 2>/dev/null | tr '\\n' ' '"])
    c = _count_provider_items(txt)
    state = "running-confirmed" if c["provider_items"] > 0 else "unverified"
    return {"container": cid[0][:12], "state": state, **c, "work": work[:120]}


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


def _provider_response_seen(trial: str) -> bool:
    """True only on provider-produced items (assistant message, tool call, reasoning) in the live session log."""
    cid = _sh(["docker", "ps", "-q", "--filter", f"name={trial.lower()}"]).splitlines()[:1]
    if not cid:
        return False
    out = _sh(["docker", "exec", cid[0], "sh", "-c",
               "cat $(ls /installed-agent/codex-home/sessions/*/*/*/*.jsonl 2>/dev/null | head -1) 2>/dev/null"])
    for line in out.splitlines():
        try:
            r = json.loads(line)
        except Exception:
            continue
        p = r.get("payload") or {}
        if r.get("type") == "response_item" and p.get("type") in ("function_call", "custom_tool_call", "local_shell_call", "reasoning"):
            return True
        if r.get("type") == "response_item" and p.get("type") == "message" and p.get("role") == "assistant":
            return True
    return False


@status_app.command("watchdog")
def watchdog(run_dir: Path = typer.Argument(..., exists=True, file_okay=False), seconds: int = typer.Option(180, "--seconds", min=1),
             stop: bool = typer.Option(False, help="remove the stalled trial's container when the watchdog fires")) -> None:
    """Fail fast on a trial that shows no provider-produced response within --seconds of ITS OWN start.

    Ownership rules: the timeout runs from the trial directory's creation (not from this watcher's start), so a
    trial that appears later always gets the full window; a run directory that is removed and recreated (a new
    generation) ends this watcher without acting; only a trial without result.json is ever considered; and the
    container is addressed by the trial's exact compose name. CLI launch, thread/turn starts, item.started and
    reconnect errors do not count as a response. Never relaunches.
    """
    import time
    try:
        inode = run_dir.stat().st_ino
    except OSError:
        typer.echo("watchdog: run dir vanished before start"); return
    t0 = time.time(); bound_to = None; deadline = None
    while time.time() - t0 < 24 * 3600:
        try:
            if run_dir.stat().st_ino != inode:
                typer.echo("watchdog: run dir was recreated (new generation); standing down without acting"); return
        except OSError:
            typer.echo("watchdog: run dir removed; standing down"); return
        trials = [p for p in run_dir.rglob("model-*__*") if p.is_dir()]
        if trials and bound_to is None:
            bound_to = trials[0]
            deadline = max(t0, bound_to.stat().st_mtime) + seconds
        if bound_to is not None:
            if not bound_to.exists():
                typer.echo("watchdog: bound trial directory removed; standing down"); return
            if (bound_to / "result.json").is_file():
                typer.echo(f"watchdog: trial {bound_to.name} already ended"); return
            if _provider_response_seen(bound_to.name):
                typer.echo(f"watchdog: OK — provider response seen for {bound_to.name}"); return
            if deadline is not None and time.time() >= deadline:
                typer.echo(f"watchdog: FAIL — no provider response for {bound_to.name} within {seconds}s of its start")
                if stop:
                    cid = _sh(["docker", "ps", "-q", "--filter", f"name={bound_to.name.lower()}"]).splitlines()
                    if cid:
                        _sh(["docker", "rm", "-f", cid[0]]); typer.echo(f"watchdog: stopped container {cid[0][:12]}")
                raise typer.Exit(code=2)
        elif time.time() - t0 >= seconds:
            typer.echo(f"watchdog: no trial directory after {seconds}s"); return
        time.sleep(15)
