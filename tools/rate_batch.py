"""Rate several runs blind (G4c-2, D-129; HORIZON_BUILD_STRATEGY §10 A4, HS-15).

    uv run python tools/rate_batch.py runs/<arm A run 1> runs/<arm B run 1> runs/<arm A run 2> ...
    uv run python tools/rate_batch.py RUN... --rater owner --seed 7

The runs are shuffled and each opens in the replay's rating mode (tools/view_run.py --rate) under a
neutral label ("run 2 of 4"): the window never shows which folder, and so which arm, it is. Rate
Robot R's lines (Up/Down, 1 👍, 2 👎, 3 unsure, Q-Y a reason after 👎), close the window, and the
next run opens. S2c3 (the review): the key (which run each label was, so which arm) is printed only once every
window has closed, so no rating is made knowing an earlier run's arm; then every run's shares. Then compare the arms
with ``tools/compare_runs.py``. Note: what the replay shows can still give an arm away (a model's way of
speaking, a capability card naming the model); the label only hides the folder.

S2c4 (the review): closing a window is not the end of the batch. The batch is final only when every planned run has
all of Robot R's lines rated or was skipped explicitly (``--skip N``, run N's label). Until then the key, the folder
names and the comparison command are withheld, the exit code is 1, and each label says how many lines still lack a
rating (missing ratings are counted apart from skipped runs). The shuffle is kept in ``.rate_batch_<id>.json`` beside
the runs, so running the same command again reopens only the unfinished runs under the same labels (``--seed`` is
ignored then). A viewer that exits with an error leaves that attempt incomplete. Once the batch is final, ``--skip``
is refused (exit 2, the file unchanged): the runs compared cannot change after the key was shown (S2c5). The file holds the order: do not open
it while rating.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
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


def batch_file(runs: list[Path], rater: str) -> Path:
    """Where a batch keeps its shuffle: beside the runs, named by the set of runs and the rater."""
    names = sorted(str(r.resolve()) for r in runs)
    digest = hashlib.sha256("\n".join([rater] + names).encode("utf-8")).hexdigest()[:12]
    parent = Path(os.path.commonpath([str(r.resolve().parent) for r in runs]))
    return parent / f".rate_batch_{digest}.json"


def item_status(run: Path, rater: str, skipped: bool, viewer_code: int | None) -> dict:
    """One planned run's state: SKIPPED, VIEWER_FAILED (this attempt), INCOMPLETE (lines still unrated) or RATED."""
    r = shares(run, rater)
    missing = max(0, r["lines"] - r["rated"])
    if skipped:
        status = "SKIPPED"
    elif viewer_code not in (None, 0):
        status = "VIEWER_FAILED"
    elif missing:
        status = "INCOMPLETE"
    else:
        status = "RATED"
    return {"status": status, "missing": missing, "shares": r}


def main(argv: list[str] | None = None) -> int:
    from range_service.console import safe_console   # noqa: PLC0415
    safe_console()            # Windows pipes: 👍 and → never fail a tool (owner's PC, 2026-12-02)
    parser = argparse.ArgumentParser(prog="tools/rate_batch.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("runs", nargs="+", help="run folders, or latest / latest-1 (the run before the newest)")
    parser.add_argument("--rater", default="owner")
    parser.add_argument("--seed", type=int, default=None, help="repeat a shuffle (default: a new one each time)")
    parser.add_argument("--skip", type=int, action="append", default=[], metavar="N",
                        help="skip run N of the batch explicitly (its label number); repeatable")
    parser.add_argument("--rate-script", type=Path, default=None, help=argparse.SUPPRESS)   # tests
    args = parser.parse_args(argv)
    try:
        runs = [resolve_run(r) for r in args.runs]
    except RunPathError as exc:
        print(f"FAIL  {exc}")
        return 2
    if len({r.resolve() for r in runs}) != len(runs):
        print("FAIL  a run is named twice: each planned run is rated once")
        return 2
    state_path = batch_file(runs, args.rater)
    state = None
    fresh = not state_path.is_file()
    if not fresh:
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except ValueError:
            print(f"FAIL  {state_path.name} is not readable: remove it to start the batch again")
            return 2
    if state is None:
        if args.skip:
            print("FAIL  --skip needs a batch already started (the labels are given when it starts)")
            return 2
        state = {"order": [str(r.resolve()) for r in order(runs, args.seed)], "skipped": [], "final": False}
    else:
        print(f"Continuing the batch in {state_path.name} (the same order and labels).")
    shuffled = [Path(p) for p in state["order"]]
    n = len(shuffled)
    if args.skip and state["final"]:
        # S2c5: once the key has been shown, the set of runs compared cannot change.
        print("FAIL  this batch is final and its key was shown: its skips cannot change now")
        return 2
    bad = [k for k in args.skip if not 1 <= k <= n]
    if bad:
        print(f"FAIL  --skip {bad[0]}: the batch has runs 1 to {n}")
        return 2
    state["skipped"] = sorted(set(state["skipped"]) | set(args.skip))
    state_path.write_text(json.dumps(state, indent=1), encoding="utf-8")
    tool = Path(__file__).resolve().parent / "view_run.py"
    codes: dict[int, int] = {}
    if not state["final"]:
        for i, run in enumerate(shuffled, start=1):
            label = f"run {i} of {n}"
            if i in state["skipped"] or (not fresh and item_status(run, args.rater, False, None)["status"] == "RATED"):
                continue          # a retry reopens only the unfinished runs; a new batch opens every one
            print(f"Opening {label} for rating (close the window when done)...")
            cmd = [sys.executable, str(tool), str(run), "--rate", "--rater", args.rater, "--blind", label]
            if args.rate_script is not None:
                cmd += ["--rate-script", str(args.rate_script)]
            code = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace").returncode
            codes[i] = code
            print(f"  {label} closed{'' if code == 0 else f' (the viewer exited with {code})'}")
    items = [item_status(run, args.rater, i in state["skipped"], codes.get(i)) for i, run in enumerate(shuffled, 1)]
    missing = sum(it["missing"] for it in items if it["status"] != "SKIPPED")
    skipped = sum(it["status"] == "SKIPPED" for it in items)
    if not all(it["status"] in ("RATED", "SKIPPED") for it in items):
        # Not final: no key, no folder names, no comparison command.
        print("\nINCOMPLETE: the batch is not final, so the key is withheld.")
        for i, it in enumerate(items, start=1):
            print(f"  run {i} of {n}: {it['status']}" + (f", {it['missing']} lines without a rating"
                                                         if it["status"] in ("INCOMPLETE", "VIEWER_FAILED") else ""))
        print(f"  lines without a rating: {missing}; runs skipped: {skipped}")
        print("Run the same command again to continue (only the unfinished runs open), or --skip N to skip run N.")
        return 1
    state["final"] = True
    state_path.write_text(json.dumps(state, indent=1), encoding="utf-8")
    # The batch is final: every planned run is rated or skipped. Only now is the key given.
    print("\nKey (the batch is locked):")
    for i, (run, it) in enumerate(zip(shuffled, items), start=1):
        r = it["shares"]
        tail = "; skipped" if it["status"] == "SKIPPED" else ""
        print(f"  run {i} of {n} was {run.name}: {r['rated']} of {r['lines']} lines rated ({r['up']} 👍, "
              f"{r['down']} 👎, {r['unsure']} unsure){tail}")
    print(f"  lines without a rating: {missing}; runs skipped: {skipped}")
    print("\nCompare the arms: uv run python tools/compare_runs.py " + " ".join(str(r) for r in runs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
