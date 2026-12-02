"""Open a finished run in the layer viewer (G4a, D-93): the 2D per-observer view of its logged data.

    uv run python tools/view_run.py runs/<run>                          # Spectator seat, Robot R
    uv run python tools/view_run.py runs/<run> --seat evaluator         # with EVALUATOR TRUTH (F4)
    uv run python tools/view_run.py runs/<run> --observer visitor_y     # another observer ([ ] cycles)
    uv run python tools/view_run.py runs/<run> --self-test              # headless: scrub every decision
    uv run python tools/view_run.py runs/<run> --screenshot shot.png --decision 3
    uv run python tools/view_run.py latest --rate                       # G4c-2: rate Robot R's lines (D-129)

The run's viewer feed (``viewer/observer_feed.jsonl`` and ``viewer/evaluator_truth.jsonl``) is
written at the end of every run since G4a; for an older run folder, or with ``--rebuild``, it is
rebuilt from the run's logs first (the same builder as a live run). In the viewer: , and . step 1 s
(Shift 10 s), N / P next / previous decision, click a pin or drag on the lanes to scrub, - and =
zoom, [ ] change observer, F3 hide or show, F4 the EVALUATOR TRUTH panel (Evaluator seat only).

Rating (G4c-2, D-129; ``--rate``): the speech log (F7) shows every line; Robot R's lines carry
👍 / 👎 / unsure. Up / Down move between them (the timeline seeks there), 1 👍, 2 👎, 3 unsure, and
after 👎 one optional reason key: Q too early, W too late, E wrong person, R wrong words, T too much,
Y too little. Each rating is saved at once to RUN/ratings.jsonl (beside the journal, never in it;
the newest rating of a line counts). ``tools/compare_runs.py`` reports the shares.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from range_service.viewer import feed  # noqa: E402
from tools.godot_check import PROJECT_DIR, find_godot  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    from range_service.console import safe_console   # noqa: PLC0415
    safe_console()            # Windows pipes: 👍 and → never fail a tool (owner's PC, 2026-12-02)
    parser = argparse.ArgumentParser(prog="tools/view_run.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run", help="a run folder (as printed after 'Run folder:'), or 'latest' for the newest one")
    parser.add_argument("--seat", default="spectator", choices=["spectator", "director", "evaluator"])
    parser.add_argument("--observer", default="", help="the avatar to open on (default: the first observer)")
    parser.add_argument("--rebuild", action="store_true", help="rebuild the feed from the run's logs first")
    parser.add_argument("--resolution", default="1920x1080")
    parser.add_argument("--renderer", default="gl_compatibility", help="Godot rendering method for the 2D viewer")
    parser.add_argument("--self-test", action="store_true", help="headless: scrub to every decision and check it")
    parser.add_argument("--screenshot", type=Path, default=None, help="save the window to a PNG and quit")
    parser.add_argument("--decision", type=int, default=-1, help="with --screenshot: select this decision first")
    parser.add_argument("--rate", action="store_true", help="G4c-2 (D-129): rate Robot R's lines in the speech log")
    parser.add_argument("--rater", default="owner", help="with --rate: your name in ratings.jsonl (letters, digits, _ . -)")
    parser.add_argument("--blind", default="", help=argparse.SUPPRESS)          # tools/rate_batch.py: a neutral label
    parser.add_argument("--rate-script", type=Path, default=None, help=argparse.SUPPRESS)   # tests: rating keys from a file
    parser.add_argument("--panels-dump", type=Path, default=None,
                        help="tests: write the speech log's and inner cues panel's rendered text (JSON) and quit")
    args = parser.parse_args(argv)

    from range_service.eval.run_paths import RunPathError, resolve_run   # noqa: PLC0415
    try:
        run = resolve_run(args.run)
    except RunPathError as exc:
        print(f"FAIL  {exc}")
        return 2
    if not args.blind:
        print(f"Run folder: {run}")
    viewer_dir = run / "viewer"
    if args.rebuild or not (viewer_dir / feed.OBSERVER_FILE).is_file():
        try:
            obs, ev = feed.build_run(run)
        except (OSError, KeyError, ValueError) as exc:
            print(f"FAIL  cannot build the viewer feed of {run}: {exc}")
            return 1
        print(f"built the viewer feed: {len(obs)} observer records, {len(ev)} evaluator records")
    if args.rate or args.rate_script is not None:
        # D-129: ratings name a line by its journal event id; panel lines written before G4c-2 have none,
        # so the lines are rebuilt from the run's logs (the same builder as at the end of a run).
        from range_service.viewer import lines   # noqa: PLC0415

        if not all("line_id" in r for r in lines.read_jsonl(viewer_dir / lines.GLOBAL_FILE) if r.get("who") == "robot_r") \
                or not (viewer_dir / lines.GLOBAL_FILE).is_file():
            obs, _ = feed.build_run(run)
            lines.build_run(run, obs)
    godot = find_godot()
    if godot is None:
        print("Godot not found. Set GODOT_BIN, or run: uv run python tools/install_godot.py")
        return 2
    cmd = [godot, "--path", str(PROJECT_DIR), "--audio-driver", "Dummy"]
    if args.self_test or args.panels_dump is not None or args.rate_script is not None:
        cmd.append("--headless")
    else:
        cmd += ["--resolution", args.resolution, "--rendering-method", args.renderer]
    cmd += ["res://scenes/main.tscn", "--", f"--replay={viewer_dir.as_posix()}", f"--seat={args.seat}",
            f"--operator-log={(run / 'operator_replay.jsonl').as_posix()}"]
    if args.observer:
        cmd.append(f"--observer={args.observer}")
    if args.self_test:
        cmd.append("--viewer-self-test")
    if args.screenshot is not None:
        cmd += [f"--screenshot={args.screenshot.resolve().as_posix()}", f"--decision={args.decision}"]
    if args.panels_dump is not None:
        cmd.append(f"--panels-dump={args.panels_dump.resolve().as_posix()}")
    if args.rate or args.rate_script is not None:
        import re   # noqa: PLC0415

        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,40}", args.rater):
            print("FAIL  --rater: letters, digits, _ . - (at most 40)")
            return 2
        cmd += ["--rate", f"--rater={args.rater}"]
        if args.blind:
            cmd.append(f"--blind={args.blind}")
        if args.rate_script is not None:
            cmd.append(f"--rate-script={args.rate_script.resolve().as_posix()}")
    proc = subprocess.run(cmd, capture_output=args.self_test, text=True)
    if args.self_test:
        lines = [x for x in proc.stdout.splitlines() if x.startswith(("VIEWER", "SCRIPT ERROR", "ERROR"))]
        print("\n".join(lines))
        print("OK" if proc.returncode == 0 else "FAIL")
    if args.rate and not args.blind:
        from range_service.eval.ratings import shares   # noqa: PLC0415

        r = shares(run, args.rater)
        print(f"Ratings by {args.rater}: {r['rated']} of Robot R's {r['lines']} lines rated: {r['up']} 👍, {r['down']} 👎, "
              f"{r['unsure']} unsure; saved in {run / 'ratings.jsonl'}")
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
