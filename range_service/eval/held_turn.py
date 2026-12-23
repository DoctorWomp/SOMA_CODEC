"""Did a scripted speaker really face whom the scene turned them to, for as long as they spoke? (D-204; FN-35)

EVALUATOR-LEVEL. The staged direction comes from the scene (the last ``turn_to`` before the line); what happened comes from the
bodies: each packet a body was delivered carries its own true pose (``observer_pose``), ten times a second. Those poses are read
here to check the stage, never as something Robot R could see. A line's words end ``duration_ms`` after they begin.

Per line: ``HELD`` (within ``FACING_DEG`` of the staged person at every sample of the line), ``NOT_HELD`` (outside it at any), or
``INCONCLUSIVE`` (a gap in the poses, so nobody can say). A turn that was right before and after the line proves nothing.
"""

from __future__ import annotations

import math
from typing import Any

FACING_DEG = 15.0
GAP_MS = 150               # poses come every 100 ms


def _poses(journal: list[dict[str, Any]]) -> dict[str, list[tuple[int, dict[str, Any]]]]:
    out: dict[str, list[tuple[int, dict[str, Any]]]] = {}
    for e in journal:
        if e["kind"] == "OBSERVATION_DELIVERED" and e["payload"].get("observer_pose"):
            out.setdefault(e["actor_id"], []).append((int(e["payload"]["sim_time_ms"]), e["payload"]["observer_pose"]))
    return out


def off_deg(a: dict[str, Any], b: dict[str, Any]) -> float:
    """How far the first body's own heading is from the second body, in degrees. A turned neck is not the body's heading."""
    return math.degrees(abs(math.remainder(math.atan2(-(b["x"] - a["x"]), -(b["z"] - a["z"])) - a["yaw_rad"], math.tau)))


def held_turns(scenario: dict[str, Any], journal: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One row per scripted line said after a ``turn_to`` by the same person. Typed values, no words."""
    poses = _poses(journal)
    said = {e["payload"]["event_id"]: e for e in journal if e["kind"] == "SPEECH_EMITTED"}
    played = {e["payload"]["index"]: e["payload"] for e in journal if e["kind"] == "SCENARIO_EVENT"}
    staged: dict[str, dict[str, Any]] = {}
    rows = []
    for i, ev in enumerate(scenario.get("events") or []):
        who, args = ev.get("actor"), ev.get("args") or {}
        if ev["event_type"] == "turn_to":
            staged[who] = {"target": args.get("target"), "hold_s": args.get("hold_s")}
        if ev["event_type"] != "say" or who not in staged:
            continue
        target = staged[who]["target"]
        row: dict[str, Any] = {"index": i, "speaker": who, "to": args.get("to"), "staged": target, "hold_s": staged[who]["hold_s"], "status": "INCONCLUSIVE",
                               "reason": None, "start_ms": None, "end_ms": None, "samples": 0, "worst_deg": None, "worst_at_ms": None, "others_deg": {}}
        rows.append(row)
        line = next((said[x] for x in (played.get(i) or {}).get("resulting_event_ids") or [] if x in said), None)
        if line is None:
            row["reason"] = "NOT_SAID"
            continue
        a, b = int(line["sim_time_ms"]), int(line["sim_time_ms"]) + int(line["payload"]["duration_ms"])
        row.update(start_ms=a, end_ms=b)
        mine = [p for p in poses.get(who, []) if a - GAP_MS <= p[0] <= b + GAP_MS]
        times = [t for t, _ in mine]
        if not times or times[0] > a or times[-1] < b or any(y - x > GAP_MS for x, y in zip(times, times[1:])):
            row["reason"] = "POSES_MISSING"
            continue
        # The sample at or before the first word and the one at or after the last are part of the line: the ends count.
        first, last = max(t for t in times if t <= a), min(t for t in times if t >= b)
        offs: dict[str, list[tuple[float, int]]] = {}
        for t, pose in mine:
            if not first <= t <= last:
                continue
            for other, theirs in poses.items():
                near = min(theirs, key=lambda p, at=t: abs(p[0] - at))
                if other != who and abs(near[0] - t) <= GAP_MS:
                    offs.setdefault(other, []).append((off_deg(pose, near[1]), t))
        got = offs.get(target or "", [])
        row["samples"] = len(got)
        if len(got) < sum(first <= t <= last for t in times):
            row["reason"] = "POSES_MISSING"
            continue
        worst = max(got)
        row.update(status="HELD" if worst[0] <= FACING_DEG else "NOT_HELD", worst_deg=round(worst[0], 1), worst_at_ms=worst[1],
                   others_deg={k: round(min(v)[0], 1) for k, v in sorted(offs.items()) if k != target})
    return rows


def received_with(journal: list[dict[str, Any]], observer: str) -> list[Any]:
    """What reached the observer with each line it heard, first delivery only, without ids and times: people in view, where, how clearly,
    and the words. Two lines equal here cannot be told apart by that packet, whatever the speaker's body did."""
    out, seen, names = [], set(), {}
    for e in journal:
        if e["kind"] != "OBSERVATION_DELIVERED" or e["actor_id"] != observer:
            continue
        obs = e["payload"]["observations"]
        for o in obs:
            if o.get("track_id"):
                names.setdefault(o["track_id"], len(names))
        for o in obs:
            if o["kind"] == "AUDIO_SPEECH" and o["event_id"] not in seen:
                seen.add(o["event_id"])
                out.append(sorted((x["kind"], names.get(x.get("track_id"), -1), x.get("validity"), None if x.get("range_m") is None else round(x["range_m"], 1),
                                   None if x.get("bearing_rad") is None else round(x["bearing_rad"], 1), str(x.get("visible_parts")),
                                   str((x.get("value") or {}).get("text"))) for x in obs))
    return out
