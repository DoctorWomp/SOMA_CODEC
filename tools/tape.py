"""Turn a Participant run into a replay tape, to play the person's session again in any run (G4c-2,
D-128; INTERACTION_MODES §6.3 P5).

    uv run python tools/tape.py capture latest --as visitor_x --id my_visit     # writes configs/tapes/my_visit.yaml
    uv run python tools/tape.py capture runs/<run> --as visitor_x --id my_visit --out FILE
    uv run python tools/tape.py show my_visit                                     # its steps, one per line
    uv run python tools/run_scenario.py SB04_POLITE_BID --tape my_visit --as visitor_x   # replay it (stepped)

The tape holds that body's accepted actions and lines in order, with simulated ms from the run's
start, MOVE_TO with its D-122 facing, and the avatars it spoke to or gestured at by their real ids.
It does not react and it is not an agent: in a replay its requests are host requests through the
same action gate (``tape_`` ids), journaled with modality REPLAY_TAPE for its lines.

**A tape holds the person's typed words.** Committing it to the repository is your choice: read it
first (``show``). Run tools/validate_configs.py and tools/export_godot_data.py after capturing.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from range_service.configs import CONFIGS_DIR, load_and_check  # noqa: E402
from range_service.eval.run_paths import RunPathError, latest_participant_run, resolve_run  # noqa: E402
from range_service.tapes import CaptureError, capture, to_yaml  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    from range_service.console import safe_console   # noqa: PLC0415
    safe_console()            # Windows pipes: 👍 and → never fail a tool (owner's PC, 2026-12-02)
    parser = argparse.ArgumentParser(prog="tools/tape.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    cap = sub.add_parser("capture", help="a Participant run's body as a replay tape")
    cap.add_argument("run", help="a run folder, or 'latest': the newest run in which a person drove that avatar")
    cap.add_argument("--as", dest="avatar", required=True, help="the avatar the person drove (e.g. visitor_x)")
    cap.add_argument("--id", required=True, help="the tape's id: configs/tapes/ID.yaml")
    cap.add_argument("--about", default=None, help="one line saying what the tape shows")
    cap.add_argument("--out", type=Path, default=None, help="write here instead of configs/tapes/ID.yaml")
    cap.add_argument("--force", action="store_true", help="overwrite an existing tape of that id")
    show = sub.add_parser("show", help="a tape's steps, one per line")
    show.add_argument("tape_id")
    args = parser.parse_args(argv)
    if args.command == "show":
        cs, _ = load_and_check()
        tape = cs.items["tapes"].get(args.tape_id)
        if tape is None:
            print(f"FAIL  no tape {args.tape_id!r} in configs/tapes/ (or it has problems: tools/validate_configs.py)")
            return 1
        print(f"{tape['tape_id']}: {tape['about']} (body {tape['body_id']}, enters at {tape['start']['spawn_id']} "
              f"{tape['start']['at_ms'] / 1000:.1f} s)")
        for step in tape["steps"]:
            a = step["args"]
            what = a.get("text") or a.get("gesture") or a.get("destination") or a.get("point") or a.get("target_id") or ""
            who = a.get("addressee_id") or a.get("target_id")
            print(f"  {step['at_ms'] / 1000:7.1f} s  {step['action']:<8} {what}" + (f" → {who}" if who and who != what else ""))
        return 0
    try:
        # "latest" here: the newest run in which a person drove that avatar (owner's checklist, 2026-12-02)
        run = latest_participant_run(args.avatar) if str(args.run).strip().lower() == "latest" else resolve_run(args.run)
        tape = capture(run, args.avatar, args.id, args.about)
    except (RunPathError, CaptureError) as exc:
        print(f"FAIL  {exc}")
        return 1
    out = args.out or (CONFIGS_DIR / "tapes" / f"{args.id}.yaml")
    if out.exists() and not args.force:
        print(f"FAIL  {out} exists; use --force to overwrite it")
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(to_yaml(tape), encoding="utf-8")
    lines = sum(1 for s in tape["steps"] if s["action"] == "SPEAK")
    print(f"Wrote {out}: {len(tape['steps'])} steps ({lines} lines said) from {run.name}")
    print("NOTE  the tape holds the person's typed words: read it (tools/tape.py show) before you commit it.")
    print("Next: uv run python tools/validate_configs.py; uv run python tools/export_godot_data.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
