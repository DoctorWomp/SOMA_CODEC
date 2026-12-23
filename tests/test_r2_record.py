"""The independent R2 run is recorded once, as given: the results document says what Codex's summary says, and nothing is pooled."""

import json
import re
from pathlib import Path

from range_service.eval.utterance_labels import upper_bound_95

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "docs" / "gates" / "S2d2_R2_review"
R2 = json.loads((REVIEW / "R2_summary.json").read_text(encoding="utf-8"))
DOC = (ROOT / "docs" / "gates" / "S2d2_PRISM_V2.md").read_text(encoding="utf-8")


def test_the_table_is_codexs_summary():
    for arm in ("v0", "v1", "C", "v2"):
        c, x = R2[arm]["counts"], R2[arm]
        row = next(line for line in DOC.splitlines() if re.match(rf"\| {arm} \| \d+ \(", line))
        assert row == (f"| {arm} | {c['false']} ({x['false_engagement']:.2%}) | {x['false_engagement_upper95']:.2%} | {c['missed']} | {c['held']} | "
                       f"{x['verdict']} |")
        assert abs(upper_bound_95(c["false"], c["neg"]) - x["false_engagement_upper95"]) < 1e-9
    assert R2["v2"]["reasons"] == ["FALSE_ENGAGEMENT_UNDERPOWERED"] and "`FALSE_ENGAGEMENT_UNDERPOWERED`" in DOC


def test_it_was_the_frozen_candidate_and_r1_stands():
    assert R2["pin"] in DOC and "INCONCLUSIVE" in DOC
    r1 = json.loads((ROOT / "docs" / "gates" / "S2d2_review" / "R1_totals.json").read_text(encoding="utf-8"))
    assert "FAIL" in json.dumps(r1) and "R1 stands" in DOC


def test_no_private_case_is_in_the_repository():
    """Only totals, layouts and public probes were handed over."""
    names = {p.name for p in REVIEW.iterdir() if p.is_file()}
    assert names == {"HANDOFF.md", "R2_by_layout.csv", "R2_summary.json", "Windows_78.json", "Windows_80.json", "p4_observed.json", "p4_probe.py",
                     "repair_observed.json", "repair_probes.py", "timing.py", "timing_observed.json"}
