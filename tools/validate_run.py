"""Check run folders against the contracts: decision records, journal, and that no agent's prompt holds
evaluator-only text (S2c; FN-25, FN-27: real-model records broke their contract unnoticed).

    uv run python tools/validate_run.py RUN [RUN ...]       # a run folder, latest, or a glob
    uv run python tools/validate_run.py --batch NAME        # every run of an ab_runs.py batch (runs/NAME_NN_ARM)
    ... [--expect N] [--require-records]

``--expect N``: exactly N run folders must be found (a glob alone cannot say how many were meant). ``--require-records``
(model runs): each run must hold decision records and prompts, not only a journal (the S2c2 recheck: a folder with one
valid journal line and nothing else passed). Exit 0 when every run is clean, 1 otherwise, 2 when no run was found. Prints counts per run and the first
problems with their field path and reason (no prompt text, no whole records).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))


def validate(run: Path, require_records: bool = False) -> tuple[int, int, list[str]]:
    from range_service import contracts
    from tools.godot_check import check_agent_records

    checked, problems = check_agent_records(run)
    if require_records:
        for name in ("decision_records.jsonl", "prompts.jsonl"):
            f = run / "sidecar" / name
            if not f.is_file() or not f.read_text(encoding="utf-8").strip():
                problems.append(f"sidecar/{name}: missing or empty (--require-records)")
    journal = run / "journal.jsonl"
    lines = journal.read_text(encoding="utf-8").splitlines() if journal.is_file() else []
    if not lines:
        problems.append("journal.jsonl: missing or empty")
    for number, line in enumerate(lines, start=1):
        problems += [f"journal.jsonl line {number}: {p}" for p in contracts.problems("journal_entry", json.loads(line))[:2]]
    return checked, len(lines), problems


def runs_from(args: list[str]) -> list[Path]:
    from range_service.eval.run_paths import resolve_run

    if args[:1] == ["--batch"] and len(args) == 2:
        return sorted(p for p in (REPO / "runs").glob(f"{args[1]}_*") if p.is_dir())
    out: list[Path] = []
    seen: set[Path] = set()
    for a in args:
        hits = sorted(p for p in Path().glob(a) if p.is_dir()) if any(c in a for c in "*?[") else [resolve_run(a)]
        for h in hits:
            # S2c3 (the review): two patterns naming the same folder counted it twice; each canonical folder once.
            key = h.resolve()
            if key not in seen:
                seen.add(key)
                out.append(h)
    return out


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    require = "--require-records" in args
    if require:
        args.remove("--require-records")
    expect = None
    if "--expect" in args:
        i = args.index("--expect")
        expect = int(args[i + 1])
        del args[i:i + 2]
    runs = runs_from(args)
    if not runs:
        print("no run folders found")
        return 2
    if expect is not None and len(runs) != expect:
        print(f"expected {expect} run folder(s), found {len(runs)}: {', '.join(r.name for r in runs[:5])}")
        return 1
    bad = 0
    for run in runs:
        checked, lines, problems = validate(run, require)
        bad += bool(problems)
        print(f"{run.name}: {checked} records and prompts, {lines} journal lines: {len(problems)} problem(s)")
        for p in problems[:5]:
            print(f"  {p}")
    print(f"{len(runs)} run(s), {bad} with problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
