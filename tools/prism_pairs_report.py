"""PRISM's arms on the matched development pairs (S2d2, D-198; evaluator-level, no words printed).

    uv run python tools/prism_pairs_report.py                     # every arm: counts, who was named, gains and regressions
    uv run python tools/prism_pairs_report.py --detail            # also by kind, layout and what came before the line
    uv run python tools/prism_pairs_report.py --out FILE.json     # typed values only
    uv run python tools/prism_pairs_report.py --expect tests/fixtures/prism/candidate_v2_results.json    # exit 1 unless reproduced

These scenes are public and their author has seen them: they compare arms, they do not show that any arm generalises.
F is v1 exactly as judged; C corrects its two evidence defects and nothing else.
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

OLD = {"reach": False, "called": False}
ARMS: dict[str, dict[str, Any] | None] = {
    "F": None, "C": {"partner": "flag", **OLD}, "P-": {"partner": "none", **OLD}, "Pctx": dict(OLD),
    "C+reach": {"partner": "flag", "called": False}, "Pctx+reach": {"called": False}, "v2": {}}
WHAT = {"F": "v1 as judged by R1", "C": "v1 with copies and ties corrected, nothing else", "P-": "C without the partner",
        "Pctx": "C, the partner as context", "C+reach": "C, 'alone' meaning nobody in reach", "Pctx+reach": "both of these",
        "v2": "both, and a called robot is called: prism_rules_v2"}
RATES = ("false_engagement", "false_engagement_upper95", "abstain_clear_positive", "effective_miss", "ambiguous_held_open", "a0_effective_miss")


def reader(arm: str) -> Any:
    from range_service.horizon.prism_v1 import PrismV1
    from range_service.horizon.prism_v2 import PrismV2
    return PrismV1("robot_r") if ARMS[arm] is None else PrismV2("robot_r", dict(ARMS[arm]))


def run(arm: str) -> tuple[str, dict[str, Any]]:
    from range_service.eval import prism_dev, prism_eval, prism_pairs

    out: dict[str, Any] = {}
    pairs = prism_pairs.score(lambda: reader(arm), prism_pairs.built())
    for name, r in (("pairs", pairs), ("prism_dev_v2", prism_dev.score(lambda: reader(arm))),
                    ("frozen dev", prism_eval.score_split("dev", lambda: reader(arm)))):
        out[name] = {"verdict": r["verdict"], **{k: round(r[k], 6) for k in RATES},
                     "lines": {k: r["lines"][k] for k in ("clear_positive", "clear_negative", "ambiguous")}}
    out["prism_dev_v2"]["clear_bids"] = prism_pairs.clear_bids_left_open(lambda: reader(arm), prism_dev.built())
    out["pairs"].update({k: pairs[k] for k in ("table", "named", "strengths", "group", "effective_miss_split")},
                        partner_effect=prism_pairs.partner_effect(pairs["outcomes"]))
    out["_outcomes"] = pairs["outcomes"]
    return arm, out


def main(argv: list[str] | None = None) -> int:
    from range_service.console import safe_console
    from range_service.eval.prism_pairs import paired
    safe_console()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--detail", action="store_true")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--expect", type=Path)
    args = ap.parse_args(argv)
    with ProcessPoolExecutor(4) as pool:
        got = dict(pool.map(run, ARMS))
    outcomes = {a: r.pop("_outcomes") for a, r in got.items()}
    result = {"arms": got, "against C": {a: paired(outcomes["C"], outcomes[a]) for a in ARMS if a != "C"}}
    for a, r in got.items():
        print(f"{a}: {WHAT[a]}")
        for name in ("pairs", "prism_dev_v2", "frozen dev"):
            x = r[name]
            print(f"  {name}: claims others' lines {x['false_engagement']:.1%} (95% bound {x['false_engagement_upper95']:.1%}) · clear bids left "
                  f"open {x['abstain_clear_positive']:.1%} · missed {x['effective_miss']:.1%} (A0 {x['a0_effective_miss']:.1%}) · ambiguous held "
                  f"{x['ambiguous_held_open']:.1%}")
        b = r["prism_dev_v2"]["clear_bids"]
        print(f"    without {b['all'] - b['consistent']} contradicted lines: {b['consistent_open']} of {b['consistent']} clear bids left open")
        print(f"    named on lines for somebody else: {r['pairs']['named']}")
        if a != "C":
            p = result["against C"][a]
            print(f"    against C: {p['better']} better, {p['worse']} worse, {p['same']} the same")
        if args.detail:
            for k, v in r["pairs"]["table"].items():
                print(f"      {k}: {v}")
            print(f"      what history alone changes: {r['pairs']['partner_effect']}")
            print(f"      group lines (not scored): {r['pairs']['group']}")
    result = json.loads(json.dumps(result))
    if args.out:
        args.out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    if args.expect:
        same = json.loads(args.expect.read_text(encoding="utf-8")) == result
        print("reproduced" if same else "NOT reproduced")
        return 0 if same else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
