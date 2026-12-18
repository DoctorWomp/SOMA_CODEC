"""Replay a run's HORIZON cuts and check them (G5b B3 and B5, D-158, D-159).

    uv run python tools/horizon_replay.py latest                      # every cut rebuilt from the journal: identical?
    uv run python tools/horizon_replay.py latest --concurrent         # the observers together in one process
    uv run python tools/horizon_replay.py latest --parity --perturb robot_quadruped
        # D-62 steps 1-2: alone vs together (cuts and a snapshot after every packet), then one stream perturbed
    uv run python tools/horizon_replay.py latest --fixture tests/fixtures/horizon/sb14_three_observers.yaml

Reads the run folder's horizon/inputs.jsonl and horizon/cuts.jsonl (written by every run since G5b) and
its journal. Prints counts and PASS/FAIL only: safe to paste. Exit 0 when everything matches, 1 otherwise.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from range_service.configs import load_and_check  # noqa: E402
from range_service.eval.run_paths import RunPathError, resolve_run  # noqa: E402
from range_service.horizon.experiment import fixture_checks, parity  # noqa: E402
from range_service.horizon.replay import replay_run  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tools/horizon_replay.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run", help="a run folder, latest or latest-N")
    parser.add_argument("--concurrent", action="store_true", help="replay the observers together")
    parser.add_argument("--parity", action="store_true", help="D-62 steps 1-2: alone vs together")
    parser.add_argument("--perturb", default=None, metavar="AGENT", help="with --parity: perturb this observer's stream")
    parser.add_argument("--fixture", type=Path, default=None, help="check the packets against an evaluator fixture")
    args = parser.parse_args(argv)
    try:
        run = resolve_run(args.run)
    except RunPathError as exc:
        print(f"FAIL  {exc}")
        return 2
    if not (run / "horizon" / "inputs.jsonl").is_file():
        print(f"FAIL  {run.name} has no horizon/inputs.jsonl (a run from before G5b?)")
        return 2
    ok = True
    r = replay_run(run, "concurrent" if args.concurrent else "solo")
    print(f"{'PASS' if r['match'] else 'FAIL'}  replay ({'together' if args.concurrent else 'alone'}): "
          f"{r['cuts']} cuts of {r['observers']} observers rebuilt from the journal"
          + ("" if r["match"] else f"; {len(r['problems'])} differ: {r['problems'][:3]}"))
    ok &= r["match"]
    if args.parity or args.perturb:
        p = parity(run, args.perturb)
        bent = p.get("perturbed")
        print(f"{'PASS' if p['match'] else 'FAIL'}  parity: {sum(p['cuts'].values())} cuts and "
              f"{sum(p['snapshots'].values())} snapshots identical alone and together"
              + (f"; {bent['agent']}'s stream perturbed {bent['span_ms']} ms: {bent['own_snapshots_changed']} of its own "
                 f"snapshots changed, nobody else's" if bent and p["match"] else "")
              + ("" if p["match"] else f"; {p['problems'][:3]}"))
        ok &= p["match"]
    if args.fixture:
        cs, _ = load_and_check()
        problems, seen = fixture_checks(run, args.fixture, cs.items["bodies"])
        print(f"{'PASS' if not problems else 'FAIL'}  fixture {args.fixture.name}: "
              + "; ".join(f"{o}: first saw the speaker at {v['first_seen_ms']} ms, "
                          + ", ".join(f"{n} {'placed' if l['placed'] else 'unplaced (' + str(l['reason']) + ')'}"
                                      for n, l in v["lines"].items()) for o, v in seen.items())
              + ("" if not problems else f"; problems: {problems[:3]}"))
        ok &= not problems
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
