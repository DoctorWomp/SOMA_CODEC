"""Rate several runs blind (G4c-2, D-129; HORIZON_BUILD_STRATEGY §10 A4, HS-15).

    uv run python tools/rate_batch.py runs/<arm A run 1> runs/<arm B run 1> runs/<arm A run 2> ...
    uv run python tools/rate_batch.py RUN... --rater owner --seed 7

The runs are shuffled and each opens in the replay's rating mode (tools/view_run.py --rate) under a
neutral label ("run 2 of 4"): the window never shows which folder, and so which arm, it is. Rate
Robot R's lines (Up/Down, 1 👍, 2 👎, 3 unsure, Q-Y a reason after 👎), close the window, and the
next run opens. S2c3 (the review): the key (which run each label was, so which arm) is printed only once every
window has closed, retries included, so no rating is made knowing an earlier run's arm; then every run's shares. Then compare the arms with
``tools/compare_runs.py``. Note: what the replay shows can still give an arm away (a model's way of
speaking, a capability card naming the model); the label only hides the folder.
"""

from __future__ import annotations

import argparse
import random
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from range_service.eval.ratings import shares  # noqa: E402
from range_service.eval.run_paths import RunPathError, resolve_run  # noqa: E402


def order(runs: list[Path], seed: int | None) -> list[Path]:
    """The runs in a shuffled order (a seed repeats it)."""
    out = list(runs)
    random.Random(seed).shuffle(out)
    return out


def main(argv: list[str] | None = None) -> int:
    from range_service.console import safe_console   # noqa: PLC0415
    safe_console()            # Windows pipes: 👍 and → never fail a tool (owner's PC, 2026-12-02)
    parser = argparse.ArgumentParser(prog="tools/rate_batch.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("runs", nargs="+", help="run folders, or latest / latest-1 (the run before the newest)")
    parser.add_argument("--rater", default="owner")
    parser.add_argument("--seed", type=int, default=None, help="repeat a shuffle (default: a new one each time)")
    parser.add_argument("--rate-script", type=Path, default=None, help=argparse.SUPPRESS)   # tests
    args = parser.parse_args(argv)
    try:
        runs = [resolve_run(r) for r in args.runs]
    except RunPathError as exc:
        print(f"FAIL  {exc}")
        return 2
    shuffled = order(runs, args.seed)
    tool = Path(__file__).resolve().parent / "view_run.py"
    codes: list[int] = []
    for i, run in enumerate(shuffled, start=1):
        label = f"run {i} of {len(shuffled)}"
        print(f"Opening {label} for rating (close the window when done)...")
        cmd = [sys.executable, str(tool), str(run), "--rate", "--rater", args.rater, "--blind", label]
        if args.rate_script is not None:
            cmd += ["--rate-script", str(args.rate_script)]
        code = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace").returncode
        codes.append(code)
        print(f"  {label} closed{'' if code == 0 else f' (the viewer exited with {code})'}")
    # The batch is locked: every window has closed. Only now is the key given.
    print("\nKey (the batch is locked):")
    for i, (run, code) in enumerate(zip(shuffled, codes), start=1):
        r = shares(run, args.rater)
        print(f"  run {i} of {len(shuffled)} was {run.name}: {r['rated']} of {r['lines']} lines rated ({r['up']} 👍, "
              f"{r['down']} 👎, {r['unsure']} unsure){'' if code == 0 else f'; the viewer exited with {code}'}")
    print("\nCompare the arms: uv run python tools/compare_runs.py " + " ".join(str(r) for r in runs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
