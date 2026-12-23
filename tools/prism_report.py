"""PRISM Q-A's evaluation report (S2-4, D-196; evaluator-level).

    uv run python tools/prism_report.py                         # dev and held-out, against the frozen gates
    uv run python tools/prism_report.py --run RUN [RUN ...]     # real runs: each heard line, A0's rule and PRISM's read
    uv run python tools/prism_report.py --cost                  # one PRISM update's CPU time
    uv run python tools/prism_report.py --expect tests/fixtures/prism/v0_first.json    # exit 1 unless it reproduces exactly
    uv run python tools/prism_report.py --out FILE.json         # typed values only: no words
    uv run python tools/prism_report.py --candidate             # v0 and the frozen v1 side by side (S2d, D-197)
    uv run python tools/prism_report.py --run RUN --rules prism_rules_v1       # a real run's evidence, re-read by v1

The verdict is the scorer's; a FAIL is a result, so the exit code says only whether the report was made (or, with
``--expect``, reproduced). The sealed split is not scored here without ``--allow-sealed``: use it once, for a verification
the owner asked for, and record that it was used. ``--run`` lists what was heard without its words; keep it local.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

KEEP = ("policy", "scorer", "verdict", "reasons", "gates", "lines", "scenes", "unique_opportunities", "read_status", "coverage",
        "false_engagement", "false_engagement_upper95", "effective_miss", "effective_miss_split", "abstain_clear_positive",
        "ambiguous_held_open", "a0_effective_miss")


def summary(split: str, allow_sealed: bool = False) -> dict:
    from range_service.eval import prism_eval as pe
    from range_service.horizon.prism import DEFAULTS, Prism

    out = pe.score_split(split, lambda: Prism(pe.OBSERVER), allow_sealed)
    row = {k: out[k] for k in KEEP}
    for k, v in row.items():
        row[k] = round(v, 6) if isinstance(v, float) else v
    row["rules_version"] = DEFAULTS["rules_version"]
    row["failures"] = [dict(zip(("scene", "kind", "intent", "candidate", "strength"), key), lines=n) for key, n in sorted(
        Counter((f["scene"], f["kind"], f["intent"], f["candidate"], f["strength"]) for f in out["failures"]).items())]
    return row


def candidate() -> dict:
    """v0 and v1 on the same cases. None of it is held out: the rules' author has seen every scene here, so it shows
    what changed, not that v1 generalises. The sealed split is not read."""
    from range_service.eval import prism_dev as dev
    from range_service.eval import prism_eval as pe
    from range_service.horizon.prism import Prism
    from range_service.horizon.prism_v1 import PrismV1

    readers = {"v0": lambda: Prism(pe.OBSERVER), "v1": lambda: PrismV1(pe.OBSERVER),
               "v1 with a 2 m cut-off": lambda: PrismV1(pe.OBSERVER, {"geometry": "hard"}),
               "v1 with nearer-than-me only": lambda: PrismV1(pe.OBSERVER, {"geometry": "relative"})}
    out: dict = {}
    for name, make in readers.items():
        out[name] = {}
        for where in ("development v2", "dev (v1 corpus)", "held-out (v1 corpus, now seen)"):
            r = dev.score(make) if where == "development v2" else pe.score_split("dev" if where.startswith("dev ") else "heldout", make)
            row = {k: round(r[k], 6) for k in ("false_engagement", "false_engagement_upper95", "abstain_clear_positive",
                                               "effective_miss", "ambiguous_held_open", "a0_effective_miss")}
            row["lines"] = {k: r["lines"][k] for k in ("clear_positive", "clear_negative", "ambiguous")}
            layouts = {}
            for f in r["failures"]:
                key = f"{f['scene'].split(':')[1]} {f['kind']}"
                layouts[key] = layouts.get(key, 0) + 1
            row["failures_by_layout"] = dict(sorted(layouts.items()))
            if "named" in r:
                row["named"], row["families"] = dict(sorted(r["named"].items())), r["families"]
            out[name][where] = row
    return out


def print_candidate(out: dict) -> None:
    for name, sets in out.items():
        print(name)
        for where, r in sets.items():
            print(f"  {where}: claims others' lines {r['false_engagement']:.1%} (95% bound {r['false_engagement_upper95']:.1%}) · clear bids "
                  f"left open {r['abstain_clear_positive']:.0%} · missed {r['effective_miss']:.0%} (A0 {r['a0_effective_miss']:.0%}) · "
                  f"ambiguous held open {r['ambiguous_held_open']:.0%}")
            if r.get("named"):
                print(f"    who, when read as somebody else's: {r['named']}")


def cost(split: str = "dev", rules: str = "prism_rules_v0") -> dict:
    """CPU time per update over a split's packets, those that open or revise a question apart from the rest."""
    from range_service.eval import prism_corpus as pc
    from range_service.horizon.prism import DEFAULTS
    from range_service.horizon.prism_v2 import make_prism

    busy, idle = [], []
    for sid in pc.scene_ids(split):
        s = pc.build_scene(sid, 0)
        p = make_prism(pc.OBSERVER, DEFAULTS if rules == DEFAULTS["rules_version"] else {"rules_version": rules, "mode": "SHADOW"})
        for pkt in s["packets"]:
            t0 = time.perf_counter_ns()
            p.on_packet(pkt, s["situation"])
            (busy if p.open else idle).append((time.perf_counter_ns() - t0) / 1000)

    def p95(x: list[float]) -> float:
        return round(sorted(x)[int(0.95 * (len(x) - 1))], 1)
    return {"updates": len(busy) + len(idle), "p95_us_question_open": p95(busy), "p95_us_idle": p95(idle), "limit_us": 1000,
            "model_calls": 0}


def print_run(arg: str, rules: str | None = None) -> None:
    from range_service.eval import prism_eval as pe
    from range_service.eval.run_paths import resolve_run
    from range_service.eval.utterance_labels import OPEN, freeze_read

    run = resolve_run(arg)
    r = pe.run_rows(run)
    if rules is not None:                                     # the same recorded evidence, read again; the run is untouched
        from range_service.horizon.replay import load_streams, maker_for_run, replay_observer
        h = replay_observer(pe.OBSERVER, load_streams(run)[pe.OBSERVER], maker_for_run(run, rules))
        r["reads"] = {(run.name, pe.OBSERVER, e): [{k: x[k] for k in ("candidate", "strength", "at_ms", "revision")} for x in revs]
                      for e, revs in h.prism.reads().items()}
    manifest = json.loads((run / "run_manifest.json").read_text(encoding="utf-8"))
    print(f"{manifest['scenario_id']} ({run.name}): lines robot_r heard; A0 = its interim rule took the line as its own"
          + (f"; read again by {rules}" if rules else ""))
    tally: Counter = Counter()
    for row in r["rows"]:
        key = (row["run"], row["observer"], row["event_id"])
        f = freeze_read(row, r["reads"].get(key))
        engaged = f["status"] == "READ" and f["strength"] not in OPEN and f["candidate"] == "TO_ME"
        a0 = bool(r["a0"].get(key))
        tally[(row["intent"], a0, "TO_ME" if engaged else ("OPEN" if f["strength"] in OPEN else str(f["candidate"])))] += 1
        print(f"  {row['at_ms'] / 1000:6.1f} s  meant {str(row['intent']):<10} ({row['intent_source']}, {row['ambiguity'] or 'unrated'})"
              f"  A0 {'mine' if a0 else '-':<4}  PRISM {f['candidate']} {f['strength']} [{f['status']}]")
    for (intent, a0, read), n in sorted(tally.items(), key=str):
        print(f"    {n} x meant {intent}: A0 {'mine' if a0 else 'not'}, PRISM {read}")


def main(argv: list[str] | None = None) -> int:
    from range_service.console import safe_console
    safe_console()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run", nargs="+")
    ap.add_argument("--rules", choices=["prism_rules_v0", "prism_rules_v1", "prism_rules_v2"], help="with --run or --cost")
    ap.add_argument("--candidate", action="store_true")
    ap.add_argument("--cost", action="store_true")
    ap.add_argument("--allow-sealed", action="store_true")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--expect", type=Path)
    args = ap.parse_args(argv)
    if args.run:
        for x in args.run:
            print_run(x, args.rules)
        return 0
    if args.cost:
        print(json.dumps(cost(rules=args.rules or "prism_rules_v0")))
        return 0
    result = candidate() if args.candidate else {}
    if args.candidate:
        print_candidate(result)
    for split in (() if args.candidate else ("dev", "heldout") + (("sealed",) if args.allow_sealed else ())):
        s = result[split] = summary(split, split == "sealed")
        print(f"{split}: {s['verdict']}  coverage {s['coverage']:.0%} · false engagement {s['false_engagement']:.1%} (95% bound "
              f"{s['false_engagement_upper95']:.1%}) · clear bids left open {s['abstain_clear_positive']:.0%} · ambiguous held open "
              f"{s['ambiguous_held_open']:.0%} · missed {s['effective_miss']:.0%} (A0 {s['a0_effective_miss']:.0%})")
        print(f"  gates {s['gates']}{'  ' + ', '.join(s['reasons']) if s['reasons'] else ''}")
        for f in s["failures"]:
            print(f"  {f['lines']} x {f['kind']} in {f['scene']}: meant {f['intent']}, read {f['candidate']} {f['strength']}")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    if args.expect:
        want = json.loads(args.expect.read_text(encoding="utf-8"))
        same = {k: want.get(k) == v for k, v in json.loads(json.dumps(result)).items()}
        print("reproduced" if all(same.values()) else f"NOT reproduced: {same}")
        return 0 if all(same.values()) else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
