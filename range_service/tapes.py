"""Replay tapes (G4c-2, D-128; INTERACTION_MODES §6.3 P5): a Participant run turned into a tape.

``capture`` reads a run folder: the body the person drove, its **accepted** requests made by the
person (``hum_…`` ids, the participant controls), in journal order, with simulated ms from the run's
start, the D-122 facing of its moves, and the person's own track ids replaced by the avatar each one
was (``viewer/truth_tracks.json``, evaluator truth used offline only). Refused requests are left out:
they never happened in the world. The tape holds the person's typed words; committing it to
``configs/tapes/`` is the owner's choice.

``tape_problems`` checks a tape beyond its schema (contracts/replay_tape): every step is a valid
action request for its action (contracts/action_request), a spawn point the maps know, steps in time
order. ``replay_scenario`` is the scenario as a replay plays it: the avatar's controller is
REPLAY_TAPE, the scenario's own events for it are left out, and its start is the tape's.

A tape does not react and it is not an agent: no runtime is made for its avatar, the agent link does
not drive it, and its requests (``tape_…`` ids, host requests through the same action gate) stay out
of agent metrics like the scripted tape's.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from range_service import contracts

ACTIONS = ("MOVE_TO", "LOOK_AT", "TURN_TO", "YIELD", "SPEAK", "GESTURE", "EXPRESS")
REF_KEYS = ("target_id", "addressee_id", "to_id")


def _jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


class CaptureError(ValueError):
    pass


def capture(run_dir: Path, avatar: str, tape_id: str, about: str | None = None) -> dict[str, Any]:
    """The tape of what ``avatar`` did in a Participant run (see the module docstring)."""
    manifest_path = run_dir / "run_manifest.json"
    if not manifest_path.is_file():
        raise CaptureError(f"{run_dir}: no run_manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    part = manifest.get("participant")
    if not part or part.get("avatar_id") != avatar:
        raise CaptureError(f"{run_dir} is not a Participant run as {avatar} (its participant: {part})")
    journal = _jsonl(run_dir / "journal.jsonl")
    started = next((e for e in journal if e["kind"] == "RUN_STARTED"), None)
    if started is None:
        raise CaptureError(f"{run_dir}: the journal has no RUN_STARTED")
    t0 = started["sim_time_ms"]
    truth_path = run_dir / "viewer" / "truth_tracks.json"
    tracks: dict[str, str] = json.loads(truth_path.read_text(encoding="utf-8")).get(avatar, {}) if truth_path.is_file() else {}
    body = next((a["body_id"] for a in manifest["avatars"] if a["avatar_id"] == avatar), None)
    joined = next((e["sim_time_ms"] - t0 for e in journal if e["kind"] == "SCENARIO_EVENT"
                   and e["payload"].get("event_type") == "participant_joins" and e["payload"].get("actor_id") == avatar), 0)
    steps = []
    for e in journal:
        if e["kind"] != "ACTION_RESOLVED":
            continue
        req, res = e["payload"]["request"], e["payload"]["result"]
        if req.get("agent_id") != avatar or not str(req.get("action_request_id", "")).startswith("hum_") \
                or not res.get("accepted") or req.get("action") not in ACTIONS:
            continue
        args = copy.deepcopy(req.get("args") or {})
        for key in REF_KEYS:
            ref = args.get(key)
            if isinstance(ref, str):
                real = tracks.get(ref)
                if real is None:
                    args.pop(key)        # someone it could not name any more: said to anyone nearby, done at no one
                else:
                    args[key] = real
        steps.append({"at_ms": int(e["sim_time_ms"] - t0), "action": req["action"], "args": args})
    if not steps:
        raise CaptureError(f"{run_dir}: {avatar} did nothing the world accepted")
    tape = {"schema_version": "1.0", "tape_id": tape_id,
            "about": about or f"{avatar} in {manifest['scenario_id']} ({part.get('entry', '?').lower()}), captured "
                              f"from run {manifest['run_id']}",
            "source": {"run_id": manifest["run_id"], "scenario_id": manifest["scenario_id"], "avatar_id": avatar,
                       "entry": part.get("entry"), "scripted": bool(part.get("scripted"))},
            "body_id": body, "start": {"spawn_id": part["spawn"], "at_ms": int(joined)}, "steps": steps}
    found = contracts.problems("replay_tape", tape)
    if found:
        raise CaptureError(f"the captured tape does not match its contract: {found[0]}")
    return tape


def request_of(tape_id: str, index: int, avatar: str, step: dict[str, Any], tick: int) -> dict[str, Any]:
    """Step ``index`` as the host request the world plays (``tape_<id>_NNNN``; Godot builds the same)."""
    return {"schema_version": "1.0", "action_request_id": f"tape_{tape_id}_{index + 1:04d}"[:64], "agent_id": avatar,
            "based_on_tick_id": tick, "action": step["action"], "args": step["args"]}


def tape_problems(tape: dict[str, Any], maps: dict[str, Any], bodies: dict[str, Any]) -> list[str]:
    """What the schema cannot say: steps in time order and each a valid request; a known body and spawn."""
    out = []
    if tape["body_id"] not in bodies:
        out.append(f"body_id {tape['body_id']!r} is not in configs/bodies/")
    spawns = {s["spawn_id"] for m in maps.values() for s in m.get("spawn_points", [])}
    if maps and tape["start"]["spawn_id"] not in spawns:          # (no map loaded: that problem is reported already)
        out.append(f"start.spawn_id {tape['start']['spawn_id']!r} is no map's spawn point")
    last = -1
    for i, step in enumerate(tape["steps"]):
        if step["at_ms"] < last:
            out.append(f"steps[{i}]: at_ms {step['at_ms']} is before the step before it")
        last = step["at_ms"]
        for p in contracts.problems("action_request", request_of(tape["tape_id"], i, "tape_avatar", step, 0))[:1]:
            out.append(f"steps[{i}] ({step['action']}): {p}")
    return out


def replay_scenario(scenario: dict[str, Any], tape: dict[str, Any], avatar: str) -> dict[str, Any]:
    """The scenario as a replay plays it (see the module docstring)."""
    out = copy.deepcopy(scenario)
    entry = out["cast"][avatar]
    entry["controller"], entry["policy"] = "REPLAY_TAPE", None
    entry["spawn"] = tape["start"]["spawn_id"]
    out["events"] = [e for e in out["events"] if e.get("actor") != avatar]
    return out


def to_yaml(tape: dict[str, Any]) -> str:
    """The tape as configs/tapes/<id>.yaml: one step per line, so a diff reads step by step."""
    head = {k: v for k, v in tape.items() if k != "steps"}
    lines = ["# A replay tape (G4c-2, D-128): written by tools/tape.py capture. It holds the person's typed words:",
             "# committing it is the owner's choice. Replay: run_scenario.py SCENARIO --tape ID --as AVATAR."]
    for key in ("schema_version", "tape_id", "about", "body_id"):
        lines.append(f"{key}: {json.dumps(head[key], ensure_ascii=False)}")
    if "source" in head:
        lines.append(f"source: {json.dumps(head['source'], ensure_ascii=False, sort_keys=True)}")
    lines.append(f"start: {json.dumps(head['start'], sort_keys=True)}")
    lines.append("steps:")
    lines += [f"  - {json.dumps(s, ensure_ascii=False, sort_keys=True)}" for s in tape["steps"]]
    return "\n".join(lines) + "\n"
