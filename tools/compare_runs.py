"""Compare runs side by side from their summary.json files (G3d, D-69).

    uv run python tools/compare_runs.py runs/<pulse on> runs/<pulse off>
    uv run python tools/compare_runs.py runs/<headless> runs/<rendered> --agent robot_r
    uv run python tools/compare_runs.py latest-1 latest        (the two newest runs)

For the pulse on/off and headless/rendered comparisons: keep the scene, seed, models and render
preset the same and change one thing. Prints a Markdown table of what each run measured: offered
vs accepted actions, response latency, timeouts and fallbacks, model calls, glances, FN-1
continuity, Robot R's model-call latency, NPC throughput, frame pacing and peak VRAM, and (G4c-2,
D-129) the after-run ratings of Robot R's lines: 👍 / 👎 / unsure shares with the number of rated
lines (``RUN/ratings.jsonl``, from ``tools/view_run.py RUN --rate`` or ``tools/rate_batch.py``).
Reads only summary.json, the decision records' timings and the ratings (no prompt, memory or
spoken text is printed), so the table is safe to paste.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def _pct(values: list[float], q: float):
    if not values:
        return None
    vals = sorted(values)
    return vals[min(len(vals) - 1, int(q * (len(vals) - 1) + 0.5))]


def model_latency(run_dir: Path, agent: str) -> dict:
    """The agent's model-call totals (ms) and other agents' calls per minute (NPC throughput)."""
    path = run_dir / "sidecar" / "decision_records.jsonl"
    mine, others = [], 0
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            rec = json.loads(line)
            for call in rec["model_calls"]:
                if rec["agent_id"] == agent:
                    mine.append(call["timings"]["total_ms"])
                else:
                    others += 1
    return {"p50": _pct(mine, 0.5), "p95": _pct(mine, 0.95), "n": len(mine), "npc_calls": others}


def column(run_dir: Path, agent: str) -> dict[str, str]:
    s = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    manifest = json.loads((run_dir / "run_manifest.json").read_text(encoding="utf-8"))
    r = (s.get("report") or {}).get(agent, {})
    render = s.get("render") or {}
    frames = render.get("frames") or {}
    vram = render.get("vram") or {}
    lat = r.get("response_latency_ms", {})
    m = model_latency(run_dir, agent)
    minutes = (s.get("ticks_run") or 0) / 60 / 60
    pulse = (s.get("pulse") or {}).get(agent, {})
    ad = (s.get("addressing") or {}).get(agent, {})
    return {
        "scenario / seed / mode": f"{manifest['scenario_id']} / {manifest['seed']} / {manifest['simulation']['mode']}",
        "models": f"{manifest['resolved_settings'].get('model')}",
        "pulse": "on" if render.get("pulse") else "off",
        "render": "headless" if render.get("headless", True) else f"{render.get('resolution')} {render.get('preset')}",
        "actions accepted / offered": f"{r.get('actions', {}).get('accepted')} / {r.get('actions', {}).get('offered')}",
        "dropped before sending": str(r.get("actions", {}).get("dropped_before_send")),
        "response latency p50 / p95 ms (n, unanswered)": f"{lat.get('p50')} / {lat.get('p95')} ({lat.get('n')}, {lat.get('unanswered')})",
        "model calls / timeouts / fallbacks": f"{r.get('model_calls')} / {r.get('timeouts')} / {sum((r.get('fallbacks') or {}).values())}",
        f"{agent} model call p50 / p95 ms (n)": f"{m['p50']} / {m['p95']} ({m['n']})",
        "NPC model calls per minute": f"{m['npc_calls'] / minutes:.1f}" if minutes else "-",
        "glances accepted": str(r.get("glances_accepted")),
        "zombie events (accepted)": str(pulse.get("zombie", {}).get("events")) if pulse else "pulse off",
        "FN-1 departures mid-conversation (without goodbye)":
            f"{r.get('fn1', {}).get('departures_mid_conversation')} ({r.get('fn1', {}).get('without_goodbye')})",
        "walked off after losing track of the partner (D-119)": str(r.get("fn1", {}).get("after_lost_track", "-")),
        "frame p50 / p95 / p99 ms": f"{frames.get('p50_ms')} / {frames.get('p95_ms')} / {frames.get('p99_ms')}"
        if frames.get("available") else "not recorded",
        "frame spikes > 33.3 ms (target p95 <= 20 ms, D-109)": f"{frames.get('spikes')} ({ {True: 'met', False: 'not met', None: 'n/a headless'}[frames.get('meets_target')] })"
        if frames.get("available") else "-",
        "peak VRAM MiB": str(vram.get("peak_mib")) if vram else "not sampled",
        "Godot video memory peak MiB": str(frames.get("godot_video_mem_peak_mib")) if frames.get("available") else "-",
        "layer viewer (G4a): mode / open s / redraws":
            f"{frames.get('viewer_mode')} / {frames.get('viewer_open_s')} / {frames.get('viewer_draws')}"
            if frames.get("available") and frames.get("viewer_mode") else "-",
        "event loop lag p95 ms": str((s.get("event_loop_lag_ms") or {}).get("p95")),
        "senses (focal / NPCs / tracks / haze, G5a)": _senses(s),
        f"{agent} prompt characters p50 / p95 (n)": _prompt_chars(run_dir, agent),
        "bids to it / missed within 8 s (D-149)": f"{ad.get('bids')} / {ad.get('missed_bids')}" if ad else "-",
        "wrong-recipient replies within 4 s": str(ad.get("wrong_recipient")) if ad else "-",
        "\"Me?\" checks (it was for it / it was not)":
            f"{ad['me_checks']['when_it_was_for_it']} / {ad['me_checks']['when_it_was_not']}" if ad else "-",
        "re-greetings (FN-12)": f"{ad.get('regreetings')} of {ad.get('greetings')} greetings" if ad else "-",
        "ids per person / re-associated / held open (D-143)": _identities(s, agent),
        "ratings 👍 / 👎 / unsure (rated of Robot R's lines)": _ratings(run_dir),
        "👎 reasons": _reasons(run_dir),
    }


def _prompt_chars(run_dir: Path, agent: str) -> str:
    """Prompt size in characters (counts only; tokens need the model's tokenizer: the robot_calls rows)."""
    path = run_dir / "sidecar" / "prompts.jsonl"
    if not path.is_file():
        return "-"
    sizes = [len(json.loads(x)["prompt"]) for x in path.read_text(encoding="utf-8").splitlines()
             if x.strip() and json.loads(x)["decision_id"].startswith(f"dec_{agent}_")]
    return f"{_pct(sizes, 0.5)} / {_pct(sizes, 0.95)} ({len(sizes)})" if sizes else "-"


def _senses(s: dict) -> str:
    v = s.get("senses")
    if not v:
        return "AO / AO / drop / none (before G5a)"
    return f"{v['focal']} / {v['npc']} / {v['tracks'].lower()} / {','.join(v['haze']) or 'none'}"


def _identities(s: dict, agent: str) -> str:
    v = (s.get("identities") or {}).get(agent)
    if not v:
        return "-"
    ids = ", ".join(f"{a} {n}" for a, n in v["ids_per_person"].items()) or "none"
    return f"{ids} / {v['reassociated']} ({v['reassociated_wrongly']} wrongly) / {v['held_open']}"


def _ratings(run_dir: Path) -> str:
    from range_service.eval.ratings import shares   # noqa: PLC0415

    r = shares(run_dir)
    if not r["rated"]:
        return "not rated"
    pct = {k: f"{round(100 * v)}%" for k, v in r["shares"].items()}
    return f"{pct['UP']} / {pct['DOWN']} / {pct['UNSURE']} ({r['rated']} of {r['lines']})"


def _reasons(run_dir: Path) -> str:
    from range_service.eval.ratings import shares   # noqa: PLC0415

    reasons = shares(run_dir)["reasons"]
    return ", ".join(f"{k.lower().replace('_', ' ')} {v}" for k, v in reasons.items()) or "-"


def main(argv: list[str] | None = None) -> int:
    from range_service.console import safe_console   # noqa: PLC0415
    safe_console()            # Windows pipes: 👍 and → never fail a tool (owner's PC, 2026-12-02)
    parser = argparse.ArgumentParser(prog="tools/compare_runs.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("runs", nargs="+", help="run folders, or latest / latest-1 (the run before the newest)")
    parser.add_argument("--agent", default="robot_r")
    args = parser.parse_args(argv)
    from range_service.eval.run_paths import RunPathError, resolve_run   # noqa: PLC0415
    try:
        runs = [resolve_run(r) for r in args.runs]
        for r in runs:
            if not (r / "summary.json").is_file():
                raise RunPathError(f"{r} has no summary.json: give a finished run folder")
    except RunPathError as exc:
        print(f"FAIL  {exc}")     # owner's G4c-2 checklist: a placeholder path gave a traceback
        return 2
    cols = [column(r, args.agent) for r in runs]
    names = [r.name[-28:] for r in runs]
    print("| measure | " + " | ".join(names) + " |")
    print("|---|" + "---|" * len(names))
    for key in cols[0]:
        print(f"| {key} | " + " | ".join(c[key] for c in cols) + " |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
