"""An escort's phases, measured from the journal (the Sprint 2a Windows review; evaluator-level, no verdict).

In the owner's natural escort with F3 + N3, Robot R first moved at 25.6 s, reached the chairs at 36.1 s with the
visitor at 38.9 s, then made 14 more moves over about 14 m. Whether those served a purpose cannot be read from a
single "first move" number, so the escort is split into what can be observed:

- **initiated_ms**: the leader's first move after the follower's request that the leader chose (a model or policy
  decision), not a survey or return-to-post move of the pulse protocol and not a scenario's guided route;
- **leader_arrived_ms**, **follower_arrived_ms**: each one's first packet inside the goal zone;
- **together_ms**: the first sample with both in the zone and within ``together_m`` of each other;
- **first_line_after_ms**: the leader's first line after arriving together (S2c: renamed from recognized_ms; the
  S2b Windows review: a line after arrival does not establish that the leader recognized completion. The words
  stay in the journal; this only times it);
- **after arrival**: the leader's moves from ``together_ms`` on, each by its source (CHOSEN: a decision; or the
  runtime's own purpose from the pulse log: SURVEY, RETURN_TO_POST, ESCORT_GO; GUIDED: a scenario route), the
  distance it travelled, when it first left the zone, and its last move. S2c (the S2b Windows review: a last
  movement command does not measure physical rest): **first_rest_after_ms**, the time from arriving together until
  the leader's body first stayed within ``REST_M`` of one place for ``REST_HOLD_MS``, and **final_rest_after_ms**,
  until the still period that lasted to the end of the run began (null when the run ended with it moving); **stationary_share**, the share of later samples in which it was not moving; **path_m_by_source**, the
  distance attributed to the move in effect (the latest executed MOVE_TO) by its source; **events_after**, the
  escort rule's events after arriving together (a renewed lead shows as ESCORT_START here); and the follower's
  own distance after arrival (**follower_path_m**), so a renewed lead that the visitor followed is visible.
  Settled-after (arrival to last command) is kept beside them, labelled as a command time;
- **escort_events**: the runtime's escort rule (FN-8, D-115) as counts: ESCORT_START, ESCORT_WAIT:<why>,
  ESCORT_RESUME, ESCORT_END:<why>; with **moves_by_source** for the whole run, so a re-led escort shows.

The goal zone is evaluator truth (the scenario's ``evaluator_only.escort_goal_zone``); nothing here reaches an agent.
"""

from __future__ import annotations

import math
from typing import Any

TOGETHER_M = 3.0
REST_M = 0.15             # S2c: physical rest: the body stays within this of one place ...
REST_HOLD_MS = 3000       # ... for this long
STILL_M_PER_S = 0.1       # a sample-to-sample speed below this counts as not moving


def _inside(area: dict[str, float], p: dict[str, Any]) -> bool:
    return area["x_min"] <= p["x"] <= area["x_max"] and area["z_min"] <= p["z"] <= area["z_max"]


def escort_phases(journal: list[dict[str, Any]], pulse_rows: list[dict[str, Any]], leader: str, follower: str,
                  area: dict[str, float], together_m: float = TOGETHER_M,
                  decisions: list[dict[str, Any]] | None = None,
                  dispatched: dict[str, int] | None = None) -> dict[str, Any]:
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
    timed_events: list[tuple[int, str]] = []
    for r in pulse_rows:
        if r.get("agent_id") != leader:
            continue
        ev = str(r.get("event", ""))
        if r.get("request_id") and ev != "RESULT":
            by_pulse.setdefault(r["request_id"], ev)
        if ev.startswith("ESCORT_") and ev not in ("ESCORT_LOOK_BACK",):
            key = f"{ev}:{r['why']}" if r.get("why") and ev in ("ESCORT_END", "ESCORT_WAIT") else ev
            escort_events[key] = escort_events.get(key, 0) + 1
            if isinstance(r.get("at_ms"), (int, float)):
                timed_events.append((int(r["at_ms"]), key))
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
                           "follower_arrived_ms": None, "together_ms": None, "first_line_after_ms": None,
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
    out["first_line_after_ms"] = next((int(e["sim_time_ms"]) for e in journal if e["kind"] == "SPEECH_EMITTED"
                                 and e["payload"].get("avatar_id") == leader and e["sim_time_ms"] >= t0), None)
    later = [(t, src) for t, src in moves if t >= t0]
    track = [(t, p) for t, p in poses[leader] if t >= t0]
    path = sum(math.hypot(b["x"] - a["x"], b["z"] - a["z"]) for (_, a), (_, b) in zip(track, track[1:]))
    by_source: dict[str, int] = {}
    for _, src in later:
        by_source[src] = by_source.get(src, 0) + 1
    # Distance by the source of the move in effect (the latest executed MOVE_TO at or before the segment's start).
    in_effect = [(t, src) for t, src in moves]
    path_by: dict[str, float] = {}
    for (ta, a), (_, b) in zip(track, track[1:]):
        src = next((x for t, x in reversed(in_effect) if t <= ta), "NONE")
        path_by[src] = path_by.get(src, 0.0) + math.hypot(b["x"] - a["x"], b["z"] - a["z"])
    # Physical rest: the first moment from which the body stayed within REST_M for REST_HOLD_MS; and the final rest,
    # the start of the still period that lasted to the end of the run (null if the run ended with it moving or
    # the last still stretch is shorter than REST_HOLD_MS). Moving again after a first rest is what the review saw.
    first_rest = None
    for i, (ti, pi) in enumerate(track):
        span = [(t, p) for t, p in track[i:] if t - ti <= REST_HOLD_MS]
        if span[-1][0] - ti < REST_HOLD_MS:
            break                                          # too close to the end of the run to judge
        if all(math.hypot(p["x"] - pi["x"], p["z"] - pi["z"]) <= REST_M for _, p in span):
            first_rest = ti - t0
            break
    final_rest = None
    if track:
        end_t, end_p = track[-1]
        start = end_t
        for t, p in reversed(track):
            if math.hypot(p["x"] - end_p["x"], p["z"] - end_p["z"]) > REST_M:
                break
            start = t
        if end_t - start >= REST_HOLD_MS:
            final_rest = start - t0
    still = [math.hypot(b["x"] - a["x"], b["z"] - a["z"]) / max((tb - ta) / 1000, 1e-6) < STILL_M_PER_S
             for (ta, a), (tb, b) in zip(track, track[1:])]
    ftrack = [p for t, p in poses[follower] if t >= t0]
    fpath = sum(math.hypot(b["x"] - a["x"], b["z"] - a["z"]) for a, b in zip(ftrack, ftrack[1:]))
    events_after: dict[str, int] = {}
    for t, key in timed_events:
        if t >= t0:
            events_after[key] = events_after.get(key, 0) + 1
    # S2c (the Sprint 2c Windows review), S2c2 (the recheck): each executed move after arriving together, joined to
    # the decision that chose it by its request id, with three times: the decision's evidence, the request's dispatch
    # (the sidecar's send, when given) and the world's execution. Each is placed against the declared boundary (the
    # rule's ARRIVED end, else arriving together): BEFORE (executed before it), CROSSING (evidence before, executed
    # at or after: a completion note in later prompts can never reach it, only a recheck at dispatch can), AFTER
    # (evidence at or after it) or UNLINKED (no decision found).
    rule_end = next((t for t, k in timed_events if k == "ESCORT_END:ARRIVED" and t >= (request_ms or 0)), None)
    boundary = rule_end if rule_end is not None else t0
    by_request = {rid: d for d in (decisions or []) if d.get("agent_id") == leader
                  for rid in d.get("action_request_ids") or []}
    timeline = []
    for e in journal:
        if e["kind"] != "ACTION_RESOLVED" or e["actor_id"] != leader or int(e["sim_time_ms"]) < t0:
            continue
        req, res = e["payload"]["request"], e["payload"]["result"]
        if req.get("action") != "MOVE_TO" or not res.get("executed"):
            continue
        rid = str(req.get("action_request_id", ""))
        t = int(e["sim_time_ms"])
        d = by_request.get(rid)
        evidence = round(d["based_on_tick_id"] * 1000 / 60) if d else None
        if evidence is None:
            phase = "UNLINKED"
        elif t < boundary:
            phase = "BEFORE"
        elif evidence < boundary:
            phase = "CROSSING"
        else:
            phase = "AFTER"
        source = by_pulse.get(rid) or ("GUIDED" if rid.startswith("route_") else "CHOSEN" if rid.startswith("act_") else "HOST")
        timeline.append({"request_id": rid, "source": source, "evidence_ms": evidence,
                         "dispatched_ms": (dispatched or {}).get(rid), "executed_ms": t,
                         "trigger": ((d or {}).get("triggers") or [None])[0],
                         "model_call": bool(d and d.get("model_calls")), "phase": phase,
                         "crossed_completion": phase == "CROSSING"})
    counts = {ph: sum(1 for m in timeline if m["phase"] == ph) for ph in ("BEFORE", "CROSSING", "AFTER", "UNLINKED")}
    out["completion"] = {"rule_arrived_ms": rule_end, "rule_started": any(k == "ESCORT_START" for _, k in timed_events),
                         "boundary": "RULE_ARRIVED" if rule_end is not None else "TOGETHER", "boundary_ms": boundary,
                         "moves_before": counts["BEFORE"], "moves_crossing": counts["CROSSING"],
                         "moves_after": counts["AFTER"], "moves_unlinked": counts["UNLINKED"], "timeline": timeline}
    out["after"] = {"moves": len(later), "by_source": by_source, "path_m": round(path, 2),
                    "path_m_by_source": {k: round(v, 2) for k, v in sorted(path_by.items())},
                    "left_zone_ms": next((t for t, p in track if not _inside(area, p)), None),
                    "last_move_ms": later[-1][0] if later else None,
                    "settled_after_ms": (later[-1][0] - t0) if later else 0,      # the last command, not rest
                    "first_rest_after_ms": first_rest,
                    "final_rest_after_ms": final_rest,
                    "stationary_share": round(sum(still) / len(still), 3) if still else None,
                    "events_after": events_after,
                    "follower_path_m": round(fpath, 2)}
    return out
