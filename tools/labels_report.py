"""Evaluator truth for a run's heard lines, and the positive continuity control (S2c; evaluator-level, keep it local).

    uv run python tools/labels_report.py RUN [--observer robot_r] [--marker 4471] [--out FILE.json]

RUN is a run folder or ``latest``. Prints, per heard line, intent (and where it came from: AUTHORED, EXPLICIT,
UNLABELLED, CONFLICT), explicit addressing and the observer's ambiguity, then the counts and coverage. With
``--marker`` (SB15_ADDRESSEE_CASES uses 4471) it also scores the positive continuity control. ``--out`` writes the
counts as JSON (no words, no ids) for tools/review_run.py. The run itself never reads a label: this is read after.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))


def main(argv: list[str] | None = None) -> int:
    from range_service.eval.continuity_control import continuity_control
    from range_service.eval.run_paths import resolve_run
    from range_service.eval.utterance_labels import label_counts, load_labels, utterance_labels

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("run")
    ap.add_argument("--observer", default="robot_r")
    ap.add_argument("--marker", default=None)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)
    run = resolve_run(args.run)
    manifest = json.loads((run / "run_manifest.json").read_text(encoding="utf-8"))
    scenario = manifest.get("scenario_id")
    journal = [json.loads(x) for x in (run / "journal.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    rows = utterance_labels(journal, args.observer, load_labels(scenario))
    print(f"{scenario}: lines {args.observer} heard")
    for r in rows:
        print(f"  {r['at_ms'] / 1000:7.1f} s  {r['speaker']:<12} {str(r['line_id'] or '-'):<18} intent "
              f"{str(r['intent']):<10} ({r['intent_source']}), explicit {r['explicit']}, ambiguity {r['ambiguity'] or '-'}")
    counts = label_counts(rows)
    print(f"  coverage {counts['scored']} of {counts['heard']} scored; {json.dumps(counts)}")
    out = {"scenario_id": scenario, "observer": args.observer, "labels": counts}
    if args.marker:
        ctl = continuity_control(run, args.marker, args.observer, scenario)
        print(f"  continuity control: {json.dumps(ctl)}")
        out["continuity_control"] = ctl
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(out, indent=1, sort_keys=True), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
