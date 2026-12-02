"""Finding a run folder from the command line (owner's checklists, 2026-11-25).

``latest`` means the newest run folder under ``runs/`` (the one with the newest run_manifest.json),
so the owner's checklists can say ``view_run.py latest`` instead of a placeholder to fill in.
Anything else is a path, made absolute.
"""

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RUNS = REPO / "runs"


class RunPathError(ValueError):
    pass


def resolve_run(arg: str | Path, runs_root: Path | None = None) -> Path:
    """The run folder ``arg`` names: ``latest`` or a path."""
    if str(arg).strip().lower() == "latest":
        root = runs_root or RUNS
        manifests = sorted(root.glob("*/run_manifest.json"), key=lambda p: p.stat().st_mtime) if root.is_dir() else []
        if not manifests:
            raise RunPathError(f"no run folder with a run_manifest.json under {root}")
        return manifests[-1].parent.resolve()
    path = Path(arg).resolve()
    if not path.is_dir():
        raise RunPathError(f"{path} is not a folder: give a run folder (as printed after 'Run folder:') or 'latest'")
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
