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


# ---------------------------------------------------------------- watchdog (read-only observation of ONE identified trial)
# Landing task rk-watchdog-fail-fast-landing (docs/dev rdgnh71e428f1k4bqmxew3m1). Design constraints (manager cd8db19b):
#  - the target is an explicitly identified trial directory (exact name match); siblings are never consulted, so an ended or
#    responsive sibling can never produce an early healthy verdict;
#  - "healthy" requires a provider-produced response_item read from that trial's OWN live session; an absent or unreadable
#    trial is UNOBSERVABLE and never reported healthy;
#  - the author container is addressed only by its exact, anchored name (^<trial>__env-main-1$); an ambiguous match (0 or >1 ids)
#    makes the trial UNOBSERVABLE. The command is observation-only: it never stops, removes or restarts anything.
#  - trial discovery for the monitor uses declared identity (any task prefix: model-, set-, alt-), each trial must be unique by name.

_AUTHOR_CONTAINER_SUFFIX = "__env-main-1"
_PROVIDER_ITEM_TYPES = ("function_call", "custom_tool_call", "local_shell_call", "reasoning")


def _exact_author_container_ids(trial: str) -> list[str]:
    """Container ids whose name is exactly the trial's author container (anchored, case-insensitive)."""
    return _sh(["docker", "ps", "-q", "--filter", f"name=^{trial.lower()}{_AUTHOR_CONTAINER_SUFFIX}$"]).split()


def _live_session_provider_items(cid: str) -> int | None:
    """Count provider-produced response_items in the trial's live session. None when the session cannot be read."""
    out = _sh(["docker", "exec", cid, "sh", "-c",
               "cat $(ls /installed-agent/codex-home/sessions/*/*/*/*.jsonl 2>/dev/null | head -1) 2>/dev/null"])
    if not out.strip():
        return None
    n = 0
    for line in out.splitlines():
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("type") != "response_item":
            continue
        p = r.get("payload") or {}
        if p.get("type") in _PROVIDER_ITEM_TYPES or (p.get("type") == "message" and p.get("role") == "assistant"):
            n += 1
    return n


def _resolve_trial(run_dir: Path, trial: str | None) -> Path:
    """Exactly one trial directory (config.json present) by exact name; refuse absent or ambiguous targets."""
    found = sorted(p for p in run_dir.rglob("*__*") if p.is_dir() and (p / "config.json").is_file())
    if trial is None:
        if len(found) != 1:
            raise typer.BadParameter(f"need --trial: {len(found)} trial directories under {run_dir} " + ", ".join(p.name for p in found[:6]))
        return found[0]
    hits = [p for p in found if p.name == trial]
    if len(hits) != 1:
        raise typer.BadParameter(f"trial {trial!r} not uniquely found under {run_dir} ({len(hits)} matches)")
    return hits[0]


def _observe_trial(trial_dir: Path) -> tuple[str, str]:
    """('ended' | 'responsive' | 'silent' | 'unobservable', detail) for exactly this trial."""
    if (trial_dir / "result.json").is_file():
        return "ended", "result.json present"
    ids = _exact_author_container_ids(trial_dir.name)
    if len(ids) != 1:
        return "unobservable", f"{len(ids)} author containers match ^{trial_dir.name}{_AUTHOR_CONTAINER_SUFFIX}$ (need exactly 1)"
    n = _live_session_provider_items(ids[0])
    if n is None:
        return "unobservable", f"session of container {ids[0][:12]} unreadable or absent"
    return ("responsive", f"{n} provider response_item(s)") if n > 0 else ("silent", "0 provider response_items")


@status_app.command("watchdog")
def watchdog(run_dir: Path = typer.Argument(..., exists=True, file_okay=False), seconds: int = typer.Option(180, "--seconds", min=1),
             trial: str = typer.Option(None, "--trial", help="exact trial directory name; required unless exactly one trial exists")) -> None:
    """Read-only observation of ONE identified trial: FAIL when no provider-produced response appears within --seconds of its start.

    Reconnects, CLI/session/turn starts and item.started are not provider evidence. Absent/unreadable trials are UNOBSERVABLE
    (exit 3), never healthy. Sibling trials are never consulted. This command never modifies or removes anything: lifecycle
    belongs to Harbor; a destructive stop, if ever wanted, is a separate gated change (manager f138c0e9).
    """
    import time
    target = _resolve_trial(run_dir, trial)
    t0 = time.time()
    while True:
        state, detail = _observe_trial(target)
        elapsed = int(time.time() - t0)
        if state == "responsive":
            typer.echo(f"watchdog: OK — {target.name}: {detail} at {elapsed}s"); return
        if state == "ended":
            typer.echo(f"watchdog: ENDED — {target.name}: {detail}"); return
        if state == "unobservable":
            typer.echo(f"watchdog: UNOBSERVABLE — {target.name}: {detail}"); raise typer.Exit(code=3)
        if elapsed >= seconds:
            break
        time.sleep(15)
    typer.echo(f"watchdog: FAIL — no provider response for {target.name} within {seconds}s (reconnect/setup only)")
    raise typer.Exit(code=2)
