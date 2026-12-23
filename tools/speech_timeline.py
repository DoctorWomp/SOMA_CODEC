"""CT-0A: one observer's conversation from a recording that already exists, on one time axis (read only; D-205).

    uv run python tools/speech_timeline.py latest [--observer robot_r]
    uv run python tools/speech_timeline.py RUN --words --html timeline.html     # with the words, as a page that plays
    uv run python tools/speech_timeline.py RUN --json                           # the typed rows

Without ``--words`` it shows how many words a line had and never which. With them, keep the output on your own PC.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from range_service.eval import score_page   # noqa: E402
from range_service.eval.run_paths import RunPathError, resolve_run   # noqa: E402
from range_service.eval.speech_timeline import NoRecording, as_page, as_text, timeline   # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--observer", default="robot_r")
    ap.add_argument("--words", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--html", type=Path)
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        tl = timeline(resolve_run(a.run), a.observer, a.words)
    except (RunPathError, NoRecording) as exc:
        print(exc, file=sys.stderr)
        return 2
    print(json.dumps(tl, indent=1, ensure_ascii=False) if a.json else as_text(tl))
    if a.html:
        print(f"wrote {score_page.write(as_page(tl, f'What {a.observer} heard and did'), a.html)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
