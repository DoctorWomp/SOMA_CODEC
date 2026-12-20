"""The Sprint 2a Windows review's probes, run as handed over (docs/gates/S2a_review/).

It exits 3 when any of its synthetic verdicts is unexpected (a stop that moved 0.5 m out and back, a move after the
stop, scripted speech in an approved log, D-87 met at 21/209) and 0 when all are as the review expects. On main
3c9a3d8 it reported 4 unexpected verdicts."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_sprint_2a_review_probes_pass():
    probe = ROOT / "docs" / "gates" / "S2a_review" / "S2a_Independent_Probes.py"
    r = subprocess.run([sys.executable, str(probe)], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, f"exit {r.returncode}\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}"


def test_the_sprint_2b_review_probes_pass():
    """docs/gates/S2b_review/S2b_Independent_Probes.py as handed over: an unlisted single word reaching the
    archive, p95 at 6/119, and a default-change flag true for incomplete or loaded batches. On 6976f02 it
    reported 4 unexpected verdicts."""
    probe = ROOT / "docs" / "gates" / "S2b_review" / "S2b_Independent_Probes.py"
    r = subprocess.run([sys.executable, str(probe)], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, f"exit {r.returncode}\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}"


def test_the_sprint_2c_tokenizer_probe_accepts_every_real_name_shape():
    """docs/gates/S2c_review/S2c_Tokenizer_Contract.py as handed over. On 847ff4b every real shape (focal, NPC, with
    the fallback suffix, the longest) was refused. Its ':' separator control is refused on purpose now: a colon is not
    part of a model id, and the revision keeps its '@'."""
    import json
    probe = ROOT / "docs" / "gates" / "S2c_review" / "S2c_Tokenizer_Contract.py"
    r = subprocess.run([sys.executable, str(probe)], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    cases = json.loads(r.stdout)
    for name in ("shipped", "focal", "focal_approx", "npc", "npc_approx", "no_revision", "no_revision_approx",
                 "long", "long_approx"):
        assert cases[name]["accepted"], name
