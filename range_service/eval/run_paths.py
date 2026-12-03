"""Finding a run folder from the command line (owner's checklists, 2026-11-25).

``latest`` means the newest run folder under ``runs/`` (the one with the newest run_manifest.json),
so the owner's checklists can say ``view_run.py latest`` instead of a placeholder to fill in.
``latest-1`` is the run before it, ``latest-2`` the one before that (owner's G4c-2 checklist,
2026-12-02: ``rate_batch.py runs\\<run A> runs\\<run B>`` was typed literally; two runs now read
``latest-1 latest``). Anything else is a path, made absolute.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RUNS = REPO / "runs"


class RunPathError(ValueError):
    pass


_LATEST = re.compile(r"latest(?:\s*-\s*(\d+))?")


def resolve_run(arg: str | Path, runs_root: Path | None = None) -> Path:
    """The run folder ``arg`` names: ``latest``, ``latest-N`` (N runs before the newest) or a path."""
    m = _LATEST.fullmatch(str(arg).strip().lower())
    if m:
        back = int(m.group(1) or 0)
        root = runs_root or RUNS
        manifests = sorted(root.glob("*/run_manifest.json"), key=lambda p: p.stat().st_mtime) if root.is_dir() else []
        if not manifests:
            raise RunPathError(f"no run folder with a run_manifest.json under {root}")
        if back >= len(manifests):
            raise RunPathError(f"{arg}: there are only {len(manifests)} run folders under {root} "
                               f"(latest-{len(manifests) - 1} is the oldest)")
        return manifests[-1 - back].parent.resolve()
    path = Path(arg).resolve()
    if not path.is_dir():
        raise RunPathError(f"{path} is not a folder: give a run folder (as printed after 'Run folder:'), "
                           "'latest' or 'latest-1' (the run before the newest)")
    return path


def latest_participant_run(avatar_id: str, runs_root: Path | None = None) -> Path:
    """The newest run folder whose manifest says a person drove ``avatar_id`` (G4c-2, D-128:
    ``tools/tape.py capture latest``). Owner's checklist, 2026-12-02: the run to capture is often not
    the newest one (a Director run came after it)."""
    import json   # noqa: PLC0415

    root = runs_root or RUNS
    manifests = sorted(root.glob("*/run_manifest.json"), key=lambda p: p.stat().st_mtime) if root.is_dir() else []
    for m in reversed(manifests):
        try:
            part = json.loads(m.read_text(encoding="utf-8")).get("participant") or {}
        except (OSError, ValueError):
            continue
        if part.get("avatar_id") == avatar_id:
            return m.parent.resolve()
    raise RunPathError(f"no run under {root} in which a person drove {avatar_id} (--seat participant --as {avatar_id})")
