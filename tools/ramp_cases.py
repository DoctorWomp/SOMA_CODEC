"""Robot R's approach to the ramp near standing people, measured case by case (G5b Part A, FN-14, D-153).

    uv run python tools/ramp_cases.py                 # every case, the host's repair on (the default)
    uv run python tools/ramp_cases.py --no-repair     # the same cases as main behaved (for comparison)
    uv run python tools/ramp_cases.py --only X_left   # cases whose name contains this

Runs godot_app/tests/ramp_cases_main.gd headless at 60 ticks a second (no model, no window), after
importing the project if its class cache is stale (D-150), and prints one row per case (A4): the
outcome, the time to the top and to stopping (from the first move), contact ticks, D-134 re-plans, A3 detours and avoidance-bypass ticks, the
highest point reached (actual ascent), the smallest and final clearance to each other body (centre
distance less both radii, m) and links_used. The review's probe cases run DIRECT and VIA (its diagnostic
control, never the fix). Counts and geometry only: safe to paste.

Exit code 0: every case CLEAN or OBSERVE (the occupied entrance waits or blocks, never pushes; a follower
standing on the goal); 3: a case needs investigating; 2: setup problem.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from range_service.eval.godot_import import ImportProblem, ensure_imported  # noqa: E402
from tools.godot_check import find_godot  # noqa: E402

SCRIPT = "res://tests/ramp_cases_main.gd"


def parse(output: str) -> tuple[list[dict], str | None]:
    rows = [json.loads(line[len("RAMP_CASE "):]) for line in output.splitlines() if line.startswith("RAMP_CASE ")]
    done = next((line for line in output.splitlines() if line.startswith("RAMP_CASES_DONE")), None)
    return rows, done


def table(rows: list[dict]) -> list[str]:
    def gaps(d: dict) -> str:
        return ", ".join(f"{k} {v}" for k, v in sorted(d.items())) or "–"
    out = ["| Case | Approach | Outcome | Top at s | Stopped at s | Contact ticks | Re-plans | Detours | Bypass ticks | Max y m | "
           "Min clearance m | Final clearance m | links_used |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for m in rows:
        top = "–" if m.get("top_s", -1) < 0 else m["top_s"]
        done = "–" if m.get("done_s", -1) < 0 else m["done_s"]
        out.append(f"| {m['case']} | {m['approach']} | {m['status']} | {top} | {done} | {m.get('contact_ticks')} | "
                   f"{m.get('replans')} | {m.get('detours')} | {m.get('bypass_ticks')} | {m.get('max_y')} | "
                   f"{gaps(m.get('min_gap_m') or {})} | {gaps(m.get('final_gap_m') or {})} | "
                   f"{', '.join(m.get('links') or []) or '[]'} |")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tools/ramp_cases.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--no-repair", action="store_true", help="the A3 repair off: main's behaviour, for comparison")
    parser.add_argument("--only", default=None, help="only cases whose name contains this")
    args = parser.parse_args(argv)
    godot = find_godot()
    if godot is None:
        print("Godot not found. Run: uv run python tools/install_godot.py")
        return 2
    try:
        ensure_imported(godot, REPO / "godot_app")
    except ImportProblem as exc:
        print(f"FAIL  {exc}")
        return 2
    cmd = [godot, "--headless", "--path", str(REPO / "godot_app"), "--fixed-fps", "60", "--script", SCRIPT, "--"]
    if args.no_repair:
        cmd.append("--no-repair")
    if args.only:
        cmd += ["--only", args.only]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
    rows, done = parse((proc.stdout or "") + (proc.stderr or ""))
    print("\n".join(table(rows)))
    if done is None:
        print(f"\nINVALID: no RAMP_CASES_DONE line (exit {proc.returncode}); the run did not complete")
        return 2
    print("\n" + done)
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
