"""An escort's phases recomputed from a run folder (S2c2; evaluator-level, keep it local).

    uv run python tools/escort_report.py RUN [--as visitor_x] [--out FILE.json]

Re-reads the journal, the pulse log, the decision records and the sidecar's sent requests with the current
``range_service.eval.escort`` (the before / crossing / after / unlinked partition against the declared boundary, with
evidence, dispatch and execution times), so runs made before a change can be re-read without running them again.
Prints counts and times only (no speech, no ids beyond request ids).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))


def _jsonl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.is_file() else []


def main(argv: list[str] | None = None) -> int:
    from range_service.configs import load_and_check
    from range_service.eval.escort import escort_phases
    from range_service.eval.run_paths import resolve_run

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("run")
    ap.add_argument("--as", dest="follower", default="visitor_x")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)
    run = resolve_run(args.run)
    manifest = json.loads((run / "run_manifest.json").read_text(encoding="utf-8"))
    cs, _ = load_and_check()
    scenario = cs.items["scenarios"][manifest["scenario_id"]]
    goal = (scenario.get("evaluator_only") or {}).get("escort_goal_zone")
    area = next((z["area"] for z in cs.items["maps"][scenario["map"]]["zones"] if z["zone_id"] == goal), None)
    if area is None:
        print(f"{manifest['scenario_id']} names no escort goal zone")
        return 2
    dispatched: dict[str, int] = {}
    for env in _jsonl(run / "sidecar" / "sidecar_sent.jsonl"):
        if env.get("type") == "agent.action_request":
            dispatched.setdefault(str(env["payload"].get("action_request_id")), int(env["sim_time_ms"]))
    out = escort_phases(_jsonl(run / "journal.jsonl"), _jsonl(run / "pulse.jsonl"), "robot_r", args.follower, area,
                        decisions=_jsonl(run / "sidecar" / "decision_records.jsonl"), dispatched=dispatched)
    c, a = out.get("completion") or {}, out.get("after") or {}
    print(f"together {out['together_ms']} ms; boundary {c.get('boundary')} at {c.get('boundary_ms')} ms; moves before "
          f"{c.get('moves_before')}, crossing {c.get('moves_crossing')}, after {c.get('moves_after')}, unlinked "
          f"{c.get('moves_unlinked')}; path after {a.get('path_m')} m {a.get('path_m_by_source')}; final rest "
          f"{a.get('final_rest_after_ms')} ms after arriving together")
    for m in c.get("timeline") or []:
        print(f"  {m['phase']:<9} evidence {m['evidence_ms']} dispatched {m['dispatched_ms']} executed "
              f"{m['executed_ms']} ({m['source']}, {m['trigger']})")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(out, indent=1, sort_keys=True), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
