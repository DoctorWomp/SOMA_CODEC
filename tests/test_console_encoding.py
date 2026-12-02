"""Owner's PC, 2026-12-02: tools/check.py failed at "ratings: exit 1" although the ratings were
right. view_run.py printed its summary with 👍 after Godot had finished; run by the check, its output
went to a pipe, which Windows writes with the ANSI code page (cp1252): no 👍, no →, so print raised
UnicodeEncodeError and the tool exited 1 after its work was done. In a console window it printed
fine. Tools now replace what the output cannot encode, and the check reads its tools as UTF-8."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
# Tools that print characters cp1252 lacks (👍 👎 → ≤ ✓ …) and that run in a pipe (the check, scripts).
TOOLS = ("view_run", "rate_batch", "compare_runs", "godot_check", "check", "transcript", "tape", "run_scenario",
         "bakeoff", "recipe")


def _cp1252(code: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONPATH=str(REPO))
    return subprocess.run([sys.executable, "-c", code], capture_output=True, env=env, cwd=REPO)


def test_without_it_a_pipe_on_windows_breaks_print():
    assert _cp1252("print('Ratings: 1 \\U0001f44d')").returncode == 1        # the owner's failure


def test_safe_console_replaces_what_the_code_page_cannot_encode():
    r = _cp1252("from range_service.console import safe_console; safe_console(); print('1 \\U0001f44d \\u2192 \\u201cok\\u201d')")
    assert r.returncode == 0
    assert r.stdout.decode("cp1252").strip() == "1 ? ? “ok”"       # cp1252 keeps its own quotes


def test_every_tool_that_prints_unicode_makes_the_console_safe_first():
    for name in TOOLS:
        text = (REPO / "tools" / f"{name}.py").read_text(encoding="utf-8")
        body = text[text.index("def main("):]
        assert "safe_console()" in body.split("\n\n\n")[0], f"tools/{name}.py main() does not call safe_console()"
