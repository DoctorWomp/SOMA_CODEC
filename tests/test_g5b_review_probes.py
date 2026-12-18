"""The G5b independent review's regression probes, run as they were handed over (docs/gates/G5b_review/).

Each exits 3 on the reproduced defect and 0 when its checks pass. The participant probe is a Godot script:
godot_check.py runs it headless; the windowed run is on the owner's checklist (it needs a display)."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "docs" / "gates" / "G5b_review"


@pytest.mark.parametrize("probe", ["G5b_Anchor_Probe.py", "G5b_Continuity_Order_Probe.py"])
def test_review_probe_passes(probe):
    r = subprocess.run([sys.executable, str(REVIEW / probe)], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, f"{probe} exit {r.returncode}\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}"
