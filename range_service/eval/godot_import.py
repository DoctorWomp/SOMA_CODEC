"""Import the Godot project before a run when its script class cache is stale (G5b Part 0, D-150).

Godot resolves a script's ``class_name`` through the project's class cache
(``.godot/global_script_class_cache.cfg``), which only an import (or the editor) rewrites. After a pull
that adds a ``class_name`` script, a run that launches Godot without importing fails with "identifier
not declared" before the world exists: the owner's three December 6 timing runs failed that way
(``HonestSenses``, G5a review §4). ``tools/godot_check.py`` always imported; ``run_scenario.py`` and
``ab_runs.py`` did not.

``import_state`` compares the classes the scripts declare (name and path) with the cache. When they
differ, or the cache is missing, ``ensure_imported`` imports the project once and checks again; if the
import fails or the cache is still stale, it raises ``ImportProblem`` with a message that says what to
run. Nothing is imported when the cache already matches.
"""

from __future__ import annotations

import os
import re
import subprocess
import threading
from pathlib import Path

CACHE = Path(".godot") / "global_script_class_cache.cfg"
_CLASS_LINE = re.compile(r"^class_name\s+([A-Za-z_][A-Za-z0-9_]*)", re.MULTILINE)
_CACHE_ENTRY = re.compile(r'"class":\s*&"([^"]+)"[^}]*?"path":\s*"res://([^"]+)"', re.DOTALL)
_LOCK = threading.Lock()


class ImportProblem(RuntimeError):
    pass


def declared_classes(project: Path) -> dict[str, str]:
    """``class_name`` -> script path (relative to the project, '/' separators), from the .gd files."""
    out: dict[str, str] = {}
    for path in sorted(project.rglob("*.gd")):
        rel = path.relative_to(project)
        if rel.parts and rel.parts[0] in (".godot", "addons"):
            continue
        m = _CLASS_LINE.search(path.read_text(encoding="utf-8", errors="replace"))
        if m:
            out[m.group(1)] = rel.as_posix()
    return out


def cached_classes(project: Path) -> dict[str, str] | None:
    """The classes the import cache knows, or None when there is no cache (never imported)."""
    cache = project / CACHE
    if not cache.is_file():
        return None
    return {m.group(1): m.group(2) for m in _CACHE_ENTRY.finditer(cache.read_text(encoding="utf-8", errors="replace"))}


def import_state(project: Path) -> tuple[bool, str]:
    """(fresh, reason): fresh when every declared class is in the cache at its path and nothing else is."""
    cached = cached_classes(project)
    if cached is None:
        return False, "the project was never imported (no class cache)"
    declared = declared_classes(project)
    missing = sorted(c for c in declared if cached.get(c) != declared[c])
    extra = sorted(c for c in cached if c not in declared)
    if missing or extra:
        bits = []
        if missing:
            bits.append(f"not in the class cache: {', '.join(missing[:5])}{' ...' if len(missing) > 5 else ''}")
        if extra:
            bits.append(f"in the cache but gone: {', '.join(extra[:5])}{' ...' if len(extra) > 5 else ''}")
        return False, "; ".join(bits)
    return True, "class cache up to date"


def ensure_imported(godot: str, project: Path, timeout_s: int = 600) -> str:
    """Import ``project`` if its class cache is stale. Returns what was done ("fresh" or "imported: ...").
    Raises ImportProblem with a clear message if the import fails or leaves the cache stale."""
    with _LOCK:                                   # scenario runs in threads (godot_check) share one project
        fresh, reason = import_state(project)
        if fresh:
            return "fresh"
        try:
            proc = subprocess.run([godot, "--headless", "--path", str(project), "--import"], capture_output=True,
                                  text=True, encoding="utf-8", errors="replace", timeout=timeout_s, env=dict(os.environ))
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ImportProblem(f"the Godot project needs an import ({reason}), and it failed: {exc}. "
                                f"Run: uv run python tools/godot_check.py") from exc
        fresh_after, after = import_state(project)
        if proc.returncode != 0 or not fresh_after:
            tail = "\n".join(((proc.stdout or "") + (proc.stderr or "")).strip().splitlines()[-8:])
            raise ImportProblem(f"the Godot project needs an import ({reason}); the import "
                                f"{'exited ' + str(proc.returncode) if proc.returncode else 'left it stale: ' + after}. "
                                f"Run: uv run python tools/godot_check.py\n{tail}")
        return f"imported: {reason}"
