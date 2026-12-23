"""Did each staged turn hold while the line was said? (D-204, FN-35; evaluator-level, keep it local)

    uv run python tools/held_turn_report.py RUN [--out FILE.json]

RUN is a run folder or ``latest``: any scenario whose tape turns somebody (SB17_HELD_TURN, SB15_ADDRESSEE_CASES). Exit 0 when every
staged line was held, 1 when one was not, 2 when one could not be judged. It reads the bodies' own true poses, which no observer has.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))


def main(argv: list[str] | None = None) -> int:
    from range_service.configs import load_and_check
    from range_service.console import safe_console
    from range_service.eval.held_turn import held_turns
    from range_service.eval.run_paths import resolve_run
    from range_service.eval.runner import read_journal

    safe_console()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("run")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    run = resolve_run(args.run)
    scenario = json.loads((run / "run_manifest.json").read_text(encoding="utf-8"))["scenario_id"]
    rows = held_turns(load_and_check()[0].items["scenarios"][scenario], read_journal(run / "journal.jsonl"))
    for r in rows:
        when = "not said" if r["start_ms"] is None else f"{r['start_ms'] / 1000:.1f} to {r['end_ms'] / 1000:.1f} s"
        print(f"  {r['status']:<12} {r['speaker']} to {r['to']}, staged toward {r['staged']}, {when}: "
              + (f"at worst {r['worst_deg']} degrees off (at {r['worst_at_ms'] / 1000:.1f} s), {r['samples']} samples" if r["worst_deg"] is not None else str(r["reason"])))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps({"scenario_id": scenario, "lines": rows}, indent=1), encoding="utf-8")
    states = {r["status"] for r in rows}
    return 2 if "INCONCLUSIVE" in states or not rows else 1 if "NOT_HELD" in states else 0


if __name__ == "__main__":
    sys.exit(main())
