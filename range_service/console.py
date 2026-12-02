"""Console output that never fails a tool (owner's PC, 2026-12-02).

Windows writes a tool's output to a pipe or a file with the ANSI code page (cp1252), which has no
👍, → or ≤: ``print`` then raised UnicodeEncodeError and the tool exited 1 after its work was done
(tools/check.py: "ratings: exit 1"). In a console window the same line printed fine. Every tool that
prints such characters calls :func:`safe_console` first: what the output cannot encode is replaced
with "?" instead of failing.
"""

from __future__ import annotations

import sys


def safe_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):      # not a text stream that can be reconfigured (tests, IDEs)
            pass
