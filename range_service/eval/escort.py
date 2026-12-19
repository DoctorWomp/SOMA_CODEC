"""An escort's phases, measured from the journal (the Sprint 2a Windows review; evaluator-level, no verdict).

In the owner's natural escort with F3 + N3, Robot R first moved at 25.6 s, reached the chairs at 36.1 s with the
visitor at 38.9 s, then made 14 more moves over about 14 m. Whether those served a purpose cannot be read from a
single "first move" number, so the escort is split into what can be observed:

- **initiated_ms**: the leader's first move after the follower's request that the leader chose (a model or policy
  decision), not a survey or return-to-post move of the pulse protocol and not a scenario's guided route;
- **leader_arrived_ms**, **follower_arrived_ms**: each one's first packet inside the goal zone;
- **together_ms**: the first sample with both in the zone and within ``together_m`` of each other;
- **recognized_ms**: the leader's first line after arriving together (saying it is there, or anything else: the
  words stay in the journal; this only times it);
- **after arrival**: the leader's moves from ``together_ms`` on, each by its source (CHOSEN: a decision; or the
  runtime's own purpose from the pulse log: SURVEY, RETURN_TO_POST, ESCORT_GO; GUIDED: a scenario route), the
  distance it travelled, when it first left the zone, and its last move. Settling is reported as the time from
  arriving together to the last move, never judged here;
- **escort_events**: the runtime's escort rule (FN-8, D-115) as counts: ESCORT_START, ESCORT_WAIT:<why>,
  ESCORT_RESUME, ESCORT_END:<why>; with **moves_by_source** for the whole run, so a re-led escort shows.

The goal zone is evaluator truth (the scenario's ``evaluator_only.escort_goal_zone``); nothing here reaches an agent.
"""

from __future__ import annotations

import math
from typing import Any

TOGETHER_M = 3.0


def _inside(area: dict[str, float], p: dict[str, Any]) -> bool:
    return area["x_min"] <= p["x"] <= area["x_max"] and area["z_min"] <= p["z"] <= area["z_max"]


def escort_phases(journal: list[dict[str, Any]], pulse_rows: list[dict[str, Any]], leader: str, follower: str,
                  area: dict[str, float], together_m: float = TOGETHER_M) -> dict[str, Any]:
    poses: dict[str, list[tuple[int, dict[str, Any]]]] = {leader: [], follower: []}
    for e in journal:
        if e["kind"] == "OBSERVATION_DELIVERED" and e["actor_id"] in poses:
            poses[e["actor_id"]].append((int(e["payload"]["sim_time_ms"]), e["payload"]["observer_pose"]))
    request_ms = next((int(e["sim_time_ms"]) for e in journal if e["kind"] == "SPEECH_EMITTED"
                       and e["payload"].get("avatar_id") == follower), None)
    # The pulse log names each runtime-made request's purpose in "event" (SURVEY, RETURN_TO_POST, ESCORT_GO, ...);
    # results repeat the request id with event RESULT, so only the first, purposeful record counts.
    by_pulse: dict[str, str] = {}
    escort_events: dict[str, int] = {}
    for r in pulse_rows:
        if r.get("agent_id") != leader:
            continue
        ev = str(r.get("event", ""))
        if r.get("request_id") and ev != "RESULT":
            by_pulse.setdefault(r["request_id"], ev)
        if ev.startswith("ESCORT_") and ev not in ("ESCORT_LOOK_BACK",):
            key = f"{ev}:{r['why']}" if r.get("why") and ev in ("ESCORT_END", "ESCORT_WAIT") else ev
            escort_events[key] = escort_events.get(key, 0) + 1
    moves = []
    for e in journal:
        if e["kind"] != "ACTION_RESOLVED" or e["actor_id"] != leader:
            continue
        req, res = e["payload"]["request"], e["payload"]["result"]
        if req.get("action") != "MOVE_TO" or not res.get("executed"):
            continue
        rid = str(req.get("action_request_id", ""))
        source = by_pulse.get(rid) or ("GUIDED" if rid.startswith("route_") else "CHOSEN" if rid.startswith("act_") else "HOST")
        moves.append((int(e["sim_time_ms"]), source))
    out: dict[str, Any] = {"request_ms": request_ms, "initiated_ms": None, "leader_arrived_ms": None,
                           "follower_arrived_ms": None, "together_ms": None, "recognized_ms": None,
                           "after": None, "escort_events": escort_events,
                           "moves_by_source": {src: sum(1 for _, x in moves if x == src) for src in sorted({x for _, x in moves})}}
    if request_ms is None:
        return out
    out["initiated_ms"] = next((t for t, src in moves if t >= request_ms and src == "CHOSEN"), None)
    for who, key in ((leader, "leader_arrived_ms"), (follower, "follower_arrived_ms")):
        out[key] = next((t for t, p in poses[who] if t >= request_ms and _inside(area, p)), None)
    fpos = dict(poses[follower])
    for t, p in poses[leader]:
        q = fpos.get(t)
        if t >= request_ms and q is not None and _inside(area, p) and _inside(area, q) \
                and math.hypot(p["x"] - q["x"], p["z"] - q["z"]) <= together_m:
            out["together_ms"] = t
            break
    t0 = out["together_ms"]
    if t0 is None:
        return out
    out["recognized_ms"] = next((int(e["sim_time_ms"]) for e in journal if e["kind"] == "SPEECH_EMITTED"
                                 and e["payload"].get("avatar_id") == leader and e["sim_time_ms"] >= t0), None)
    later = [(t, src) for t, src in moves if t >= t0]
    track = [(t, p) for t, p in poses[leader] if t >= t0]
    path = sum(math.hypot(b["x"] - a["x"], b["z"] - a["z"]) for (_, a), (_, b) in zip(track, track[1:]))
    by_source: dict[str, int] = {}
    for _, src in later:
        by_source[src] = by_source.get(src, 0) + 1
    out["after"] = {"moves": len(later), "by_source": by_source, "path_m": round(path, 2),
                    "left_zone_ms": next((t for t, p in track if not _inside(area, p)), None),
                    "last_move_ms": later[-1][0] if later else None,
                    "settled_after_ms": (later[-1][0] - t0) if later else 0}
    return out
