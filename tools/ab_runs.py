"""Robot R on time with two model-driven NPCs: the default against each condition, N runs each (G4d, B3).

    uv run python tools/ab_runs.py                       # the owner's PC: SB-04 rendered, F3 + N3, 3 runs per arm
    uv run python tools/ab_runs.py --runs 5
    uv run python tools/ab_runs.py --arms default guard tail   # the arms (default: default and tail, G5a C4)
    uv run python tools/ab_runs.py --model fake-gpu --headless --runs 2   # the cloud: the simulated GPU (D-83, a model)

Each arm is a set of run conditions (``ARMS``); no default changes here: a default changes only if the
owner approves it on measured runs. The runs are interleaved (default, guard, default, guard, ...) so a
slow drift of the PC (other programs, heat) falls on both arms. Each run is an ordinary scenario run in
``runs/`` (its folder name carries its arm's conditions, e.g. ``_guard-decisions-cap0``). At the end it
prints, per arm, from the runs' own records:

- Robot R's calls, timeouts (and their share against D-87's 10%) and total p95;
- its generated tokens, the answers cut at the output cap, how many salvage kept, and what each lost
  (the field salvage dropped, or the whole answer), and its fallbacks (G5a C4, D-147);
- the NPCs' calls by tier: timeouts and p95 against their deadlines (C2 6000 ms, C1 3000 ms);
- the VRAM hygiene: GPU memory other programs held before the servers started, free after, and how
  many runs warned (below the reserve).

The table is counts and timings only, safe to paste; it is also written to ``results/ab/``.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from range_service.agents.runmodels import Conditions  # noqa: E402
from range_service.eval import bakeoff as bk  # noqa: E402
from range_service.eval.runner import RunError, RunOptions, run_scenario  # noqa: E402
from tools.godot_check import find_godot  # noqa: E402

# The arms (G4d, B2). "guard": the focal-first GPU guard (D-78), holding the NPC server only while Robot R
# makes a real decision (D-89), no NPC call let through meanwhile. "tail" (G5a C4, D-147): Robot R's answers
# capped at 120 tokens instead of 200, salvage on (D-86), the guard off: the owner's G4d runs generated
# p50 65-111 tokens, up to 175, so the cap cuts only the long tail; the table counts what it cut. The
# default arms run default and tail (the guard was slower in the owner's A/B; --arms default guard tail
# runs all three).
ARMS: dict[str, Conditions] = {
    "default": Conditions(),
    "guard": Conditions(gpu_guard=True, npc_cap=0, guard_hold="DECISIONS"),
    "tail": Conditions(focal_cap=120, salvage=True, gpu_guard=False),
}
DEFAULT_ARMS = ["default", "tail"]


def plan(arms: list[str], runs: int) -> list[str]:
    """The run order: the arms interleaved, ``runs`` times."""
    return [arm for _ in range(runs) for arm in arms]


def arm_rows(folders: dict[str, list[Path]]) -> list[dict]:
    rows = []
    for arm, dirs in folders.items():
        found = []
        for d in dirs:
            man = json.loads((d / "run_manifest.json").read_text(encoding="utf-8"))
            summ = json.loads((d / "summary.json").read_text(encoding="utf-8"))
            found.append({"_folder": str(d), "scenario_id": man["scenario_id"], "arm": arm,
                          "rendered": not man["resolved_settings"].get("headless", True),
                          "vram_warning": bool((summ.get("vram_hygiene") or {}).get("warning")), "_summary": summ})
        if not found:
            continue
        row = bk.scenario_summary(found)[0]
        hyg = [r["_summary"].get("vram_hygiene") or {} for r in found]
        others = [h.get("other_programs_mib") for h in hyg if h.get("other_programs_mib") is not None]
        free = [h.get("free_after_servers_mib") for h in hyg if h.get("free_after_servers_mib") is not None]
        row["vram"] = {"other_programs_mib_max": max(others) if others else None,
                       "free_after_start_mib_min": min(free) if free else None}
        rows.append(row)
    return rows


def lines(rows: list[dict]) -> list[str]:
    def f(v):
        return "–" if v is None else str(v)

    def pct(v):
        return "–" if v is None else f"{round(100 * v)}%"
    out = ["| Arm | Runs | Robot R calls | Robot R timeouts (share; target <= 10%) | Robot R total p95 ms | "
           "Gen tokens p50 / max | Cut at the cap (salvaged) | What the cut answers lost | Fallbacks | "
           "NPC: timeouts (share), p95 ms vs deadline | Other programs MiB (max) | Free after start MiB (min) | "
           "Runs with a VRAM warning |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        npc = "; ".join(f"{t}: {v['timeouts']} of {v['calls']} ({pct(v['timeout_share'])}), p95 {f(v['total_ms_p95'])} vs "
                        f"{f(v['deadline_ms'])}" for t, v in r["npc"].items()) or "–"
        lost = ", ".join(f"{k} {v}" for k, v in (r.get("cut_lost") or {}).items()) or "–"
        out.append(f"| {r['arm']} | {r['runs']} | {r['calls']} | {r['timeouts']} ({pct(r['timeout_share'])}) | "
                   f"{f(r['total_ms_p95'])} | {f(r['generated_tokens_p50'])} / {f(r['generated_tokens_max'])} | "
                   f"{f(r.get('cut_at_cap'))} ({f(r.get('cut_salvaged'))}) | {lost} | {f(r.get('fallbacks'))} | "
                   f"{npc} | {f(r['vram']['other_programs_mib_max'])} | "
                   f"{f(r['vram']['free_after_start_mib_min'])} | {r['vram_warnings']} |")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tools/ab_runs.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scenario", default="SB04_POLITE_BID")
    parser.add_argument("--model", default="llama", help="llama (F3 + N3, Option C) on the PC; fake-gpu in the cloud")
    parser.add_argument("--runs", type=int, default=3, help="runs per arm")
    parser.add_argument("--arms", nargs="+", default=DEFAULT_ARMS, choices=list(ARMS))
    parser.add_argument("--headless", action="store_true", help="no window (default: rendered, as the owner's runs)")
    parser.add_argument("--resolution", default="1920x1080")
    parser.add_argument("--render-preset", default="v0")
    parser.add_argument("--dry-run", action="store_true", help="print the run order and stop")
    args = parser.parse_args(argv)
    order = plan(args.arms, args.runs)
    print(f"{args.scenario}, {args.model}, {'headless' if args.headless else 'rendered ' + args.resolution}, LIVE: "
          f"{len(order)} runs ({args.runs} per arm: {', '.join(args.arms)}), about {len(order) * 1.7:.0f} minutes")
    if args.dry_run:
        print("order: " + " ".join(order))
        return 0
    godot = find_godot()
    if godot is None:
        print("Godot not found. Run: uv run python tools/install_godot.py")
        return 2
    folders: dict[str, list[Path]] = {a: [] for a in args.arms}
    for n, arm in enumerate(order, start=1):
        print(f"[{n}/{len(order)}] {arm} ...", flush=True)
        opts = RunOptions(args.scenario, godot, mode="LIVE", model=args.model, headless=args.headless,
                          resolution=None if args.headless else args.resolution, render_preset=args.render_preset,
                          conditions=ARMS[arm], timeout_s=900)
        try:
            result = asyncio.run(run_scenario(opts))
        except RunError as exc:
            print(f"  FAIL  {exc}")
            continue
        folders[arm].append(result.run_dir)
        rc = result.summary.get("robot_calls") or {}
        o = rc.get("outcomes") or {}
        print(f"  {result.run_dir.name}: Robot R {rc.get('calls')} calls, "
              f"{(o.get('TIMEOUT_AT_MODEL') or 0) + (o.get('TIMEOUT_IN_QUEUE') or 0)} timeouts, p95 {rc.get('total_ms_p95')} ms")
    rows = arm_rows(folders)
    text = [f"# A/B: {args.scenario}, {args.model}, {'headless' if args.headless else 'rendered'}, "
            f"{args.runs} run(s) per arm ({time.strftime('%Y-%m-%d %H:%M')})", ""] + lines(rows)
    out = REPO / "results" / "ab" / f"ab_{time.strftime('%Y%m%d-%H%M%S')}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(text) + "\n", encoding="utf-8")
    print("\n" + "\n".join(text))
    print(f"\nWritten: {out} (paste it back). Every run folder: {', '.join(d.name for ds in folders.values() for d in ds)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
