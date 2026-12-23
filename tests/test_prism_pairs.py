"""The matched development pairs (S2d2, D-198): fixed, with the rule for choosing an arm, before any arm was run on them."""

import json
from pathlib import Path

from range_service import contracts
from range_service.eval import prism_pairs as pp

FROZEN = json.loads((Path(__file__).resolve().parent / "fixtures" / "prism" / "pairs_v1.json").read_text(encoding="utf-8"))


def test_the_matrix_and_the_selection_rule_are_the_ones_committed_first():
    assert pp.fingerprint() == FROZEN["fingerprint"] and pp.SELECTION == FROZEN["selection"]


def test_within_a_cell_only_what_came_before_differs():
    cells = {}
    for s in pp.built():
        p = next(p for p in s["packets"] if p["sim_time_ms"] == pp.AT + 100)
        assert not contracts.problems("observation", p), s["id"]
        seen = [(o["kind"], o["range_m"], o["bearing_rad"], o["position_estimate"], o["validity"], o["value"].get("text"))
                for o in p["observations"]]
        cells.setdefault(s["rows"][0]["cell"], []).append(json.dumps(seen))
    assert len(cells) == 90 and all(len(set(v)) == 1 for v in cells.values())


def test_a_line_meant_for_either_listener_comes_twice_with_the_same_evidence():
    either = [s for s in pp.built() if s["rows"][0]["family"] == "either"]
    by = {}
    for s in either:
        by.setdefault(s["id"].rsplit(":", 1)[0], []).append(s["rows"][0])
    assert by and all(len(v) == 2 and {r["intent"] for r in v} == {"TO_ME", "TO_OTHER"} and {r["ambiguity"] for r in v} == {"AMBIGUOUS"}
                      for v in by.values())
