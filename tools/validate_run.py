"""Check a run folder against the contracts: its decision records, its journal, and that no agent's prompt holds
evaluator-only text (S2c; FN-25: streamed records had broken their contract unnoticed).

    uv run python tools/validate_run.py RUN        # RUN: a run folder or latest; exit 0 when clean, 1 otherwise

Prints counts and the first problems only (no prompt text).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))


def main(argv: list[str] | None = None) -> int:
    from range_service import contracts
    from range_service.eval.run_paths import resolve_run
    from tools.godot_check import check_agent_records

    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(__doc__)
        return 2
    run = resolve_run(args[0])
    checked, problems = check_agent_records(run)
    journal = run / "journal.jsonl"
    lines = journal.read_text(encoding="utf-8").splitlines() if journal.is_file() else []
    for number, line in enumerate(lines, start=1):
        problems += [f"journal.jsonl line {number}: {p}" for p in contracts.problems("journal_entry", json.loads(line))[:2]]
    print(f"{checked} records and prompts, {len(lines)} journal lines checked: {len(problems)} problem(s)")
    for p in problems[:10]:
        print(f"  {p}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
