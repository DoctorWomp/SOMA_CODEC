"""After-run human ratings of Robot R's lines (G4c-2, D-129; HORIZON_BUILD_STRATEGY §10 A4, HS-15).

``RUN/ratings.jsonl`` (contract ``rating``) is written by the replay's speech log in rating mode
(``tools/view_run.py RUN --rate``). It sits beside the journal, never in it: no agent module reads it
(tests/test_ratings.py), and rating a run never changes its journal. The newest rating of a line by a
rater counts. ``shares`` gives the 👍 / 👎 / unsure shares with the number of rated lines, for
``tools/compare_runs.py`` and the G5 results.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from range_service import contracts

FILE = "ratings.jsonl"


def read(run_dir: Path) -> tuple[dict[tuple[str, str], dict[str, Any]], list[str]]:
    """{(rater, line_id): the newest rating}, and the problems of lines that do not match the contract."""
    path = run_dir / FILE
    out: dict[tuple[str, str], dict[str, Any]] = {}
    problems: list[str] = []
    if not path.is_file():
        return out, problems
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            problems.append(f"line {number}: not JSON")
            continue
        found = contracts.problems("rating", rec)
        if found:
            problems.append(f"line {number}: {found[0]}")
            continue
        out[(rec["rater"], rec["line_id"])] = rec
    return out, problems


def robot_lines(run_dir: Path, robot: str = "robot_r") -> int:
    path = run_dir / "journal.jsonl"
    if not path.is_file():
        return 0
    n = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if '"SPEECH_EMITTED"' in line:
            e = json.loads(line)
            n += e["kind"] == "SPEECH_EMITTED" and e["payload"]["avatar_id"] == robot
    return n


def shares(run_dir: Path, rater: str | None = None) -> dict[str, Any]:
    """The 👍 / 👎 / unsure shares of the rated lines (all raters, or one), and the 👎 reasons."""
    ratings, problems = read(run_dir)
    rows = [r for (who, _), r in ratings.items() if rater is None or who == rater]
    counts = Counter(r["rating"] for r in rows)
    n = len(rows)
    return {"rated": n, "lines": robot_lines(run_dir), "raters": sorted({r["rater"] for r in rows}),
            "up": counts["UP"], "down": counts["DOWN"], "unsure": counts["UNSURE"],
            "shares": {k: round(counts[k] / n, 3) if n else None for k in ("UP", "DOWN", "UNSURE")},
            "reasons": dict(sorted(Counter(r["reason"] for r in rows if r["reason"]).items())),
            "problems": problems}
