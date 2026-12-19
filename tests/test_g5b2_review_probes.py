"""The G5b2 independent review's edge check, run as it was handed over (docs/gates/G5b2_review/).

It exits 3 when any of its synthetic cases gives the unexpected answer (integrity without expected coverage,
a raw move excusing other controls, an unchecked stop, all-zero CPU samples called resolved) and 0 when all
are as the review proposed. On main 57d0a06 it reported 5 unexpected results (sprint 2a R6)."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_g5b2_edge_check_passes():
    probe = ROOT / "docs" / "gates" / "G5b2_review" / "G5b2_Edge_Check.py"
    r = subprocess.run([sys.executable, str(probe)], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, f"exit {r.returncode}\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}"
