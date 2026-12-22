"""PRISM Q-A's evaluation report (S2-4, D-196; evaluator-level).

    uv run python tools/prism_report.py                         # dev and held-out, against the frozen gates
    uv run python tools/prism_report.py --run RUN [RUN ...]     # real runs: each heard line, A0's rule and PRISM's read
    uv run python tools/prism_report.py --cost                  # one PRISM update's CPU time
    uv run python tools/prism_report.py --expect tests/fixtures/prism/v0_first.json    # exit 1 unless it reproduces exactly
    uv run python tools/prism_report.py --out FILE.json         # typed values only: no words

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


def cost(split: str = "dev") -> dict:
    """CPU time per update over a split's packets, those that open or revise a question apart from the rest."""
    from range_service.eval import prism_corpus as pc
    from range_service.horizon.prism import Prism

    busy, idle = [], []
    for sid in pc.scene_ids(split):
        s = pc.build_scene(sid, 0)
        p = Prism(pc.OBSERVER)
        for pkt in s["packets"]:
            t0 = time.perf_counter_ns()
            p.on_packet(pkt, s["situation"])
            (busy if p.open else idle).append((time.perf_counter_ns() - t0) / 1000)

    def p95(x: list[float]) -> float:
        return round(sorted(x)[int(0.95 * (len(x) - 1))], 1)
    return {"updates": len(busy) + len(idle), "p95_us_question_open": p95(busy), "p95_us_idle": p95(idle), "limit_us": 1000,
            "model_calls": 0}


def print_run(arg: str) -> None:
    from range_service.eval import prism_eval as pe
    from range_service.eval.run_paths import resolve_run
    from range_service.eval.utterance_labels import OPEN, freeze_read

    run = resolve_run(arg)
    r = pe.run_rows(run)
    manifest = json.loads((run / "run_manifest.json").read_text(encoding="utf-8"))
    print(f"{manifest['scenario_id']} ({run.name}): lines robot_r heard; A0 = its interim rule took the line as its own")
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
    ap.add_argument("--cost", action="store_true")
    ap.add_argument("--allow-sealed", action="store_true")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--expect", type=Path)
    args = ap.parse_args(argv)
    if args.run:
        for x in args.run:
            print_run(x)
        return 0
    if args.cost:
        print(json.dumps(cost()))
        return 0
    result = {}
    for split in ("dev", "heldout") + (("sealed",) if args.allow_sealed else ()):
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
