"""Independent Sprint 2a probes for SOMA_CODEC 3c9a3d8.
Run from the repository root with uv run python S2a_Independent_Probes.py.
Uses only synthetic data. Exit 3 means an unexpected positive verdict.
"""
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from tests.test_stimulus_checks import J
from range_service.eval.stimulus import stimulus_checks
from tools import review_run as review
from tools.ab_runs import d87_verdict

def stop_case(excursion, extra_move=False):
    who = "visitor_x"
    j = J()
    at = 1100 if extra_move else 2000
    j.act(1000, who, "MOVE_TO")
    j.act(at, who, "YIELD")
    if extra_move:
        j.act(1200, who, "MOVE_TO")
    for t in range(0, 4100, 100):
        x = max(0, min(t, at) - 1000) / 1000
        if excursion:
            x += max(0, 500 - abs(t - (at + 1000))) / 1000
        j.pose(t, who, x, 0)
    script = [{"op": "move", "at_s": 1.0, "forward": 1.0}, {"op": "stop", "at_s": at / 1000}]
    return stimulus_checks(j.journal(), script, who)["valid"]

def log_can_escape():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        marker = "SYNTHETIC_TEST_PHRASE"
        item = {"command": [sys.executable, "-c", f"print('SPEECH_EMITTED {marker}')"],
                "accept": [{"exit": 0}]}
        review.run_item(item, {}, d / "evidence")
        return (not review.privacy_problems(d) and
                marker in (d / "evidence" / "log_tail.txt").read_text(encoding="utf-8"))

def met(n):
    row = dict(fallbacks=21, decisions=n, calls=n, npc={"model": True},
               total_ms_p95=3000, timeout_share=0.0)
    return d87_verdict(row, True) in ("MET", "BORDERLINE (MET, repeat)")

if __name__ == "__main__":
    cases = [
        ("normal stop valid", stop_case(False), True),
        ("0.5 m out and back after settling valid", stop_case(True), False),
        ("unplanned move after stop valid", stop_case(False, True), False),
        ("synthetic speech reaches approved log tail", log_can_escape(), False),
        ("D-87 at 21/210 meets target", met(210), True),
        ("D-87 at 21/209 meets target", met(209), False),
    ]
    for label, got, expected in cases:
        print(f"{label}: observed {got}, expected {expected}")
    count = sum(got != expected for _, got, expected in cases)
    print(f"Unexpected verdicts: {count}")
    sys.exit(3 if count else 0)
