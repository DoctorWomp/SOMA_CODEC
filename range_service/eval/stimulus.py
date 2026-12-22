"""Scripted input is checked before behaviour is scored (G5b Part 0, D-152; the Windows review, D-167).

Two verdicts, kept apart:

**Input:** did each scripted input happen, as asked, and nothing else? From the journal (evaluator-level):
- ``say``: the participant emitted that exact line within 3 s of its time (one line per step: one-to-one);
- ``gesture``: it performed that gesture within 2 s (one-to-one: one wave never counts for two steps);
- ``walk_to``: it reached the point (within 0.75 m, from its own packets' pose) before its next walk
  started, or within 12 s, and its MOVE_TO was not cancelled the same tick (the owner's windowed trials:
  an idle key poll sent YIELD on the tick of every walk);
- ``walk_toward``: it walked at least 0.3 m toward where the avatar was (a leader may still pull away), or
  as far as its stop distance allowed when it started closer (sprint 2a R4), or was already within its stop distance and
  stayed there (a *hold*, reported as such: a hold is not a follow); moving away never passes on
  displacement alone; a cancelled MOVE_TO fails;
- ``move`` (raw, sprint 2a R2): at least one MOVE_TO from its time, based on a tick before the next movement
  step; those (its renewals) are its own, nothing else is;
- ``stop`` (sprint 2a R2): its YIELD is in the journal, or the body was already still, and the body stays
  within 0.2 m of where it settled (0.5 s on) over the next second, at every sample; with too few samples the
  step passes on its YIELD and its ``stayed`` sub-check is INCONCLUSIVE (the input happened; staying is unjudged);
- **unplanned controls**: any MOVE_TO, YIELD, SPEAK or GESTURE of the participant that no step asked for
  fails the input (someone typed or pressed keys), with or without a raw move in the script;
  a ``participant_script_takeover`` makes it invalid.

**Scenario:** did the moment the script is about happen? A cue step with ``when`` (D-167) is said only
when its evidence holds (the participant controller decides from the world): ``participant_cue`` OK, then
the checker verifies the geometry from the packets at that moment (the target moved at least
``min_progress_m`` since the cue was armed, the participant behind it relative to its head, within
``max_m``); NO_OPPORTUNITY is INCONCLUSIVE, never a FAIL. A script without a cue has no scenario check.

Each check is PASS, FAIL, INCONCLUSIVE or NOT RUN (the run ended first). Gaze steps are not checked. A run
whose input did not happen, or whose scenario moment never came, is not a test: ``gate`` gives
INCONCLUSIVE, never FAIL.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

PASS, FAIL, INCONCLUSIVE, NOT_RUN = "PASS", "FAIL", "INCONCLUSIVE", "NOT RUN"
SAY_WINDOW_MS = 3000
GESTURE_WINDOW_MS = 2000
WALK_REACH_M = 0.75
WALK_WINDOW_MS = 12000
TOWARD_CHECK_MS = 1500
TOWARD_PROGRESS_M = 0.3
ARRIVE_SLACK_M = 0.3            # a walker stops about 0.2 m short of its point (its arrival radius), plus a packet's motion
CLAIM_MS = 300                  # a step's own request is resolved within this of its time
CUE_BEHIND_RAD = 2.0            # as the participant controller (participant_controller.gd)
CUE_TOLERANCE_RAD = 0.25        # packets are 100 ms apart: the head may have turned a little since
GOING_WINDOW_MS = 200           # "still moving" at the cue: the speed over two packets ...
GOING_MIN_SPEED = 0.1           # ... at least half the controller's 0.2 m/s
CUE_PROGRESS_TOL_M = 0.15       # ... and the target may have moved up to a packet's worth (1.5 m/s x 100 ms) unseen
CUE_MIN_SPEED = 0.2             # S2c5: the controller's "still going" (participant_controller.gd), judged exactly on its record
CUE_RECORD_SPEED_MPS = 2.0      # S2c5: a firing-tick record must lie within this speed x the packet's age of its packet ...
CUE_RECORD_SLACK_M = 0.05       # ... plus this, or it disagrees with the world it claims to describe
CUE_BRACKET_MS = 150            # S2c6: the firing tick needs a packet at or before it and at or after it, each this close
LEGACY_HEAD_RATE_RAD_S = 6.0    # S2c5: a head can turn ~5 rad/s (the review's trace); packets this old cannot judge the angle
STOP_SETTLE_MS = 500            # sprint 2a R2: a stopped body has come to rest this long after the stop ...
STOP_STILL_M = 0.2              # ... and moves less than this over the next second
ALREADY_STILL_M = 0.05          # a stop of a body that was not moving needs no YIELD
STOP_MIN_SAMPLES = 3            # poses needed after it settled to judge that it stayed


MOVEMENT_OPS = ("move", "stop", "walk_to", "walk_toward")


def expand_step(step: dict[str, Any]) -> list[dict[str, Any]]:
    """Sprint 2a R4: a step with ``every_s`` and ``until_s`` repeats from ``at_s`` to ``until_s`` inclusive, as the
    participant controller expands it (participant_controller.gd ``expand_step``)."""
    if "every_s" not in step:
        return [step]
    every, t0 = float(step["every_s"]), float(step["at_s"])
    n = math.floor((float(step.get("until_s", t0)) - t0) / every + 1e-6)
    base = {k: v for k, v in step.items() if k not in ("every_s", "until_s")}
    return [dict(base, at_s=round(t0 + k * every, 3)) for k in range(n + 1)]


def load_script(path: Path) -> list[dict[str, Any]]:
    steps = [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines()
             if x.strip() and not x.lstrip().startswith("#")]
    return [one for s in steps for one in expand_step(s)]


def _poses(journal: list[dict[str, Any]], avatar: str) -> list[tuple[int, dict[str, Any]]]:
    return [(e["payload"]["sim_time_ms"], e["payload"]["observer_pose"])
            for e in journal if e["kind"] == "OBSERVATION_DELIVERED" and e["actor_id"] == avatar]


def _pose_at(poses: list[tuple[int, dict[str, Any]]], t_ms: int) -> dict[str, Any] | None:
    best = None
    for t, p in poses:
        if t <= t_ms:
            best = p
        else:
            break
    return best


def _based_on_ms(e: dict[str, Any]) -> float:
    """When the world was in the state a request answered: its based_on tick (60 Hz) in ms."""
    return float(e["payload"]["request"].get("based_on_tick_id", 0)) * 1000.0 / 60.0


def _xz(p: dict[str, Any]) -> tuple[float, float]:
    return p["x"], p["z"]


def stimulus_checks(journal: list[dict[str, Any]], script: list[dict[str, Any]], avatar: str) -> dict[str, Any]:
    """The per-step input checks, unplanned controls, and the scenario's cue check."""
    end_ms = max((e["sim_time_ms"] for e in journal), default=0)
    mine = _poses(journal, avatar)
    speech = [e for e in journal if e["kind"] == "SPEECH_EMITTED" and e["payload"]["avatar_id"] == avatar]
    gestures = [e for e in journal if e["kind"] == "GESTURE_PERFORMED" and e["payload"]["avatar_id"] == avatar]
    actions = [e for e in journal if e["kind"] == "ACTION_RESOLVED" and e["actor_id"] == avatar
               and e["payload"]["request"]["action"] in ("MOVE_TO", "YIELD", "SPEAK", "GESTURE")
               and e["payload"]["result"].get("accepted")]
    cues = [e for e in journal if e["kind"] == "SCENARIO_EVENT" and e["payload"]["event_type"] == "participant_cue"
            and e["payload"].get("actor_id") == avatar]
    takeover = next((e for e in journal if e["kind"] == "SCENARIO_EVENT"
                     and e["payload"]["event_type"] == "participant_script_takeover"), None)
    claimed: set[int] = set()       # action entries (by journal seq) a step accounts for
    used: set[int] = set()          # speech / gesture entries already matched to a step
    walks = [s for s in script if s.get("op") in ("walk_to", "walk_toward")]
    cue_steps = [s for s in script if s.get("when")]
    checks: list[dict[str, Any]] = []
    scenario: list[dict[str, Any]] = []

    def claim(action: str, at: int) -> dict[str, Any] | None:
        for e in actions:
            if e["seq"] not in claimed and e["payload"]["request"]["action"] == action and at <= e["sim_time_ms"] <= at + CLAIM_MS:
                claimed.add(e["seq"])
                return e
        return None

    def cancelled(move: dict[str, Any] | None) -> bool:
        if move is None:
            return False
        tick = move["payload"]["request"]["based_on_tick_id"]
        for e in actions:
            if e["payload"]["request"]["action"] == "YIELD" and e["payload"]["request"]["based_on_tick_id"] == tick:
                claimed.add(e["seq"])
                return True
        return False

    for step in script:
        op = step.get("op")
        if op not in ("say", "gesture", "walk_to", "walk_toward", "stop", "move"):
            continue
        at = int(round(float(step["at_s"]) * 1000))
        row: dict[str, Any] = {"at_s": step["at_s"], "op": op}
        if at > end_ms:
            row.update(status=NOT_RUN, detail=f"the run ended at {end_ms / 1000:.1f} s")
            checks.append(row)
            continue
        if op == "say" and step.get("when"):
            row["what"] = f"a line of {len(step['text'])} characters"  # the words stay in the journal (Sprint 2a review)
            cue = cues[cue_steps.index(step)] if cue_steps.index(step) < len(cues) else None
            if cue is None:
                row.update(status=INCONCLUSIVE, detail="the cue was never decided (the run ended first?)")
            elif cue["payload"]["reason_code"] == "NO_OPPORTUNITY":
                row.update(status=INCONCLUSIVE, detail="its moment never came: not said (NO_OPPORTUNITY)")
            else:
                ids = set(cue["payload"].get("resulting_event_ids") or [])
                if ids:
                    # S2c5: the cue names its utterance; the line is that event, not any similar line nearby.
                    hit = [e for e in speech if e["seq"] not in used and e["payload"].get("event_id") in ids
                           and e["payload"]["text"] == step["text"]]
                else:
                    hit = [e for e in speech if e["seq"] not in used and e["payload"]["text"] == step["text"]
                           and cue["sim_time_ms"] - 200 <= e["sim_time_ms"] <= cue["sim_time_ms"] + 200]
                if hit:
                    used.add(hit[0]["seq"])
                    claim("SPEAK", hit[0]["sim_time_ms"] - CLAIM_MS)
                row.update(status=PASS if hit else FAIL, detail=f"said at {cue['sim_time_ms'] / 1000:.1f} s on evidence"
                           if hit else "the cue fired but no line reached the world")
            scenario.append(_cue_geometry(journal, step, cue, at, avatar))
        elif op == "say":
            row["what"] = f"a line of {len(step['text'])} characters"  # the words stay in the journal (Sprint 2a review)
            hit = [e for e in speech if e["seq"] not in used and e["payload"]["text"] == step["text"]
                   and at <= e["sim_time_ms"] <= at + SAY_WINDOW_MS]
            if hit:
                used.add(hit[0]["seq"])
                claim("SPEAK", at)
            row.update(status=PASS if hit else FAIL, detail="line emitted" if hit else "the line never reached the world")
        elif op == "gesture":
            g = step.get("gesture", "WAVE")
            row["what"] = g
            hit = [e for e in gestures if e["seq"] not in used and e["payload"]["gesture"] == g
                   and at <= e["sim_time_ms"] <= at + GESTURE_WINDOW_MS]
            if hit:
                used.add(hit[0]["seq"])
                claim("GESTURE", at)
            row.update(status=PASS if hit else FAIL, detail="gesture performed" if hit else "no gesture in the journal")
        elif op == "move":
            # Sprint 2a R2: a raw move owns the MOVE_TOs from its time until the next movement step (its renewals),
            # and nothing else: the old blanket exemption hid every unplanned control in a script with a move.
            row["what"] = f"forward {step.get('forward', 1.0)}, right {step.get('right', 0.0)}"
            nxt = [int(round(float(s["at_s"]) * 1000)) for s in script
                   if s.get("op") in MOVEMENT_OPS and float(s["at_s"]) > float(step["at_s"])]
            until = min(nxt) if nxt else end_ms + 1
            # Ownership ends at the next movement step, by the tick the request was based on (a request made before
            # the next step but resolved a tick later is still this move's; one made after it is not). The Sprint 2a
            # Windows review: a 300 ms minimum window let a move at 1.2 s pass under a stop at 1.1 s.
            own = [e for e in actions if e["seq"] not in claimed and e["payload"]["request"]["action"] == "MOVE_TO"
                   and e["sim_time_ms"] >= at and _based_on_ms(e) < until]
            claimed.update(e["seq"] for e in own)
            if not own:
                row.update(status=FAIL, detail="no MOVE_TO in the journal")
            elif cancelled(own[0]):
                row.update(status=FAIL, detail="its MOVE_TO was cancelled the same tick (YIELD)")
            else:
                row.update(status=PASS, detail=f"{len(own)} MOVE_TO")
        elif op == "stop":
            # Sprint 2a R2: a stop is checked, not assumed: its YIELD is in the journal (or the body was already
            # still), and the body has come to rest STOP_SETTLE_MS later.
            row["what"] = "stop"
            yielded = claim("YIELD", at)
            before, now = _pose_at(mine, at - STOP_SETTLE_MS), _pose_at(mine, at)
            still = before is not None and now is not None and math.dist(_xz(before), _xz(now)) < ALREADY_STILL_M
            nxt = [int(round(float(s["at_s"]) * 1000)) for s in script
                   if s.get("op") in MOVEMENT_OPS and float(s["at_s"]) > float(step["at_s"])]
            t1 = min([at + STOP_SETTLE_MS + 1000] + nxt)
            later = [(t, p) for t, p in mine if at + STOP_SETTLE_MS <= t <= t1]
            # The largest excursion from the settled pose over every sample (the Sprint 2a Windows review: first
            # against last let 0.5 m out and back pass).
            drift = max(math.dist(_xz(later[0][1]), _xz(p)) for _, p in later) if len(later) >= STOP_MIN_SAMPLES else None
            if yielded is None and not still:
                row.update(status=FAIL, detail="no stop (YIELD) in the journal and the body was moving")
            elif drift is not None and drift > STOP_STILL_M:
                row.update(status=FAIL, detail=f"moved {drift:.2f} m from where it settled after the stop")
            elif drift is None and t1 <= end_ms:
                # The input happened (its YIELD is journaled, or the body was already still); whether the body then
                # stayed put cannot be judged from so few poses: that sub-check is INCONCLUSIVE, the step is not.
                row.update(status=PASS, stayed=INCONCLUSIVE,
                           detail=f"stopped; whether it stayed: only {len(later)} pose(s) after it, too few to judge")
            else:
                row.update(status=PASS, stayed=PASS if drift is not None else None,
                           detail="stopped" if yielded is not None else "already still: nothing to stop")
        elif op == "walk_to":
            row["what"] = f"({step['x']}, {step['z']})"
            move = claim("MOVE_TO", at)
            nxt = [int(round(float(s["at_s"]) * 1000)) for s in walks if float(s["at_s"]) > float(step["at_s"])]
            until = min([at + WALK_WINDOW_MS] + nxt)
            near = [t for t, p in mine if at <= t <= until and math.hypot(p["x"] - step["x"], p["z"] - step["z"]) <= WALK_REACH_M]
            if cancelled(move):
                row.update(status=FAIL, detail="its MOVE_TO was cancelled the same tick (YIELD)")
            elif near:
                row.update(status=PASS, detail=f"reached after {(near[0] - at) / 1000:.1f} s")
            elif until > end_ms:
                row.update(status=INCONCLUSIVE, detail="the run ended before the walk could finish")
            else:
                row.update(status=FAIL, detail=f"not within {WALK_REACH_M} m by {until / 1000:.1f} s")
        else:
            target = step["avatar"]
            row["what"] = target
            move = claim("MOVE_TO", at)
            tp = _poses(journal, target)
            a0, a1 = _pose_at(mine, at), _pose_at(mine, at + TOWARD_CHECK_MS)
            b0, b1 = _pose_at(tp, at), _pose_at(tp, at + TOWARD_CHECK_MS)
            if None in (a0, a1, b0, b1):
                row.update(status=INCONCLUSIVE, detail="no pose for one of them (the target is no observer?)")
            else:
                d0, d1 = math.dist(_xz(a0), _xz(b0)), math.dist(_xz(a1), _xz(b1))
                stop = float(step.get("stop_m", 1.0)) + 0.3
                # Directed progress: how far it walked toward where the target was (a leader may pull away).
                ux, uz = b0["x"] - a0["x"], b0["z"] - a0["z"]
                norm = math.hypot(ux, uz) or 1.0
                toward = ((a1["x"] - a0["x"]) * ux + (a1["z"] - a0["z"]) * uz) / norm
                # Sprint 2a R4: a walk that starts close to its stop distance can only close the gap that is left
                # (the guided escort: 1.67 m from a leader, stop at 1.4 m, 0.27 m to walk). Progress is asked up to
                # that room; starting at the stop distance is a hold.
                room = d0 - float(step.get("stop_m", 1.0))
                need = min(TOWARD_PROGRESS_M, room - ARRIVE_SLACK_M)
                if cancelled(move):
                    row.update(status=FAIL, detail="its MOVE_TO was cancelled the same tick (YIELD)")
                elif need <= 0 and toward >= 0.1:
                    row.update(status=PASS, detail=f"walked {toward:.2f} m toward it, to its stop distance "
                               f"({d0:.2f} m -> {d1:.2f} m)", kind="PROGRESS")
                elif need <= 0 and toward > -0.05:
                    row.update(status=PASS, detail=f"already at its stop distance ({d0:.2f} m -> {d1:.2f} m): "
                               "a hold, not a follow", kind="HOLD")
                elif need > 0 and toward >= need:
                    row.update(status=PASS, detail=f"walked {toward:.2f} m toward it ({d0:.2f} m -> {d1:.2f} m)", kind="PROGRESS")
                elif d0 <= stop and d1 <= stop:
                    row.update(status=PASS, detail=f"held within the stop distance ({d0:.2f} m -> {d1:.2f} m): "
                               "a hold, not a follow", kind="HOLD")
                else:
                    row.update(status=FAIL, detail=f"walked {toward:.2f} m toward it ({d0:.2f} m -> {d1:.2f} m)")
        checks.append(row)
    unplanned = [{"at_ms": e["sim_time_ms"], "action": e["payload"]["request"]["action"]} for e in actions
                 if e["seq"] not in claimed]
    counts = {s: sum(1 for c in checks if c["status"] == s) for s in (PASS, FAIL, INCONCLUSIVE, NOT_RUN)}
    bad = [c for c in checks if c["status"] != PASS]
    reason = None
    if takeover is not None:
        reason = f"a person took over from the script at {takeover['sim_time_ms'] / 1000:.1f} s"
    elif unplanned:
        reason = f"{len(unplanned)} unplanned control(s), first {unplanned[0]['action']} at {unplanned[0]['at_ms'] / 1000:.1f} s"
    elif not checks:
        reason = "no checkable step"
    elif bad:
        reason = f"{bad[0]['op']} at {bad[0]['at_s']} s: {bad[0]['status']} ({bad[0]['detail']})"
    scen_ok = all(x["status"] == PASS for x in scenario)
    return {"avatar": avatar, "checks": checks, "counts": counts, "valid": reason is None,
            "reason": reason, "unplanned": unplanned[:10], "takeover_ms": None if takeover is None else takeover["sim_time_ms"],
            "holds": sum(1 for c in checks if c.get("kind") == "HOLD"),
            "scenario": {"checks": scenario, "valid": scen_ok if scenario else None,
                         "status": (PASS if scen_ok else (INCONCLUSIVE if all(x["status"] != FAIL for x in scenario) else FAIL))
                         if scenario else NOT_RUN}}


def _pose_age(poses: list[tuple[int, dict[str, Any]]], t_ms: int) -> tuple[int, dict[str, Any]] | None:
    best = None
    for t, p in poses:
        if t <= t_ms:
            best = (t, p)
        else:
            break
    return best


def _finite(*vals: Any) -> bool:
    return all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in vals)


def _cue_geometry(journal: list[dict[str, Any]], step: dict[str, Any], cue: dict[str, Any] | None, armed_ms: int,
                  avatar: str) -> dict[str, Any]:
    """Evaluator truth at the cue: the target had made progress and was still going, the participant
    behind it relative to its head direction, within max_m (D-167).

    S2c5: when the cue's scenario event carries the controller's firing-tick record (``cue``), the predicates are
    recomputed from it exactly (``source`` FIRING_TICK). Packets 100 ms apart judged one valid cue PASS or FAIL by
    their sampling phase. Without a record, the packets are used (``source`` PACKETS_LEGACY), and a miss within what
    a turning head could cover since the packet is INCONCLUSIVE, never FAIL."""
    when = step["when"]
    target = when.get("behind")
    # The Sprint 2a Windows review: arming and firing are two times (the guided report said 8.0 s, the cue fired
    # at 11.383 s).
    out: dict[str, Any] = {"armed_at_s": step["at_s"], "fired_at_s": None, "target": target}
    if cue is None or cue["payload"]["reason_code"] != "OK":
        out.update(status=INCONCLUSIVE, detail="no opportunity: the moment the script waits for never came")
        return out
    t = cue["sim_time_ms"]
    out["fired_at_s"] = round(t / 1000, 3)
    if cue["payload"].get("cue") is not None:
        return _cue_from_record(journal, step, cue, avatar, out)
    out["source"] = "PACKETS_LEGACY"
    tp, mp = _poses(journal, target), _poses(journal, avatar)
    start, now, before, me = _pose_at(tp, armed_ms), _pose_at(tp, t), _pose_at(tp, t - GOING_WINDOW_MS), _pose_at(mp, t)
    after = _pose_at(tp, t + GOING_WINDOW_MS)
    if None in (start, now, before, me):
        out.update(status=INCONCLUSIVE, detail="no pose for the target or the participant at the cue")
        return out
    progress = math.dist(_xz(start), _xz(now))
    # Sprint 2a: the controller fires on the target's instantaneous speed (> 0.2 m/s); packets give the speed over
    # the 200 ms before or after the cue, judged at half that (sampling). A target that has stopped still fails.
    span = GOING_WINDOW_MS / 1000
    speeds = [math.dist(_xz(before), _xz(now)) / span] + ([math.dist(_xz(now), _xz(after)) / span] if after else [])
    going = max(speeds) >= GOING_MIN_SPEED
    dx, dz = me["x"] - now["x"], me["z"] - now["z"]
    head = now["yaw_rad"] + now.get("head_yaw_rad", 0.0)
    off = abs((math.atan2(-dx, -dz) - head + math.pi) % (2 * math.pi) - math.pi)
    dist = math.hypot(dx, dz)
    # The controller decides on frame-exact positions; packets are 100 ms apart at both ends (sprint 2a: the guided
    # AO escort's cue came at 1.0 m by the controller, 0.94 m by the packets).
    rest = progress >= float(when.get("min_progress_m", 1.0)) - CUE_PROGRESS_TOL_M and going \
        and dist <= float(when.get("max_m", 6.0)) + 0.3
    ok = rest and off >= CUE_BEHIND_RAD - CUE_TOLERANCE_RAD
    age_ms = t - _pose_age(tp, t)[0]
    unjudgeable = rest and not ok and off >= CUE_BEHIND_RAD - max(CUE_TOLERANCE_RAD,
                                                                  age_ms / 1000 * LEGACY_HEAD_RATE_RAD_S)
    out.update(status=PASS if ok else INCONCLUSIVE if unjudgeable else FAIL, progress_m=round(progress, 2),
               going=going, behind_rad=round(off, 2), range_m=round(dist, 2), packet_age_ms=age_ms,
               detail="the target was leading with the participant behind it" if ok
               else f"near the boundary: a packet {age_ms} ms old cannot judge the angle (no firing-tick record)"
               if unjudgeable else "the cue was said without its geometry")
    return out


def _cue_from_record(journal: list[dict[str, Any]], step: dict[str, Any], cue: dict[str, Any], avatar: str,
                     out: dict[str, Any]) -> dict[str, Any]:
    """S2c5: the cue judged on the controller's firing-tick record, recomputed independently: identity (speaker,
    target, script step, tick), the utterance it said, agreement with the packets either side, then the four
    predicates exactly (progress, speed, angle from the head direction, range)."""
    when, rec, t = step["when"], cue["payload"]["cue"], cue["sim_time_ms"]
    out["source"] = "FIRING_TICK"
    tgt, me, frm = rec.get("target") or {}, rec.get("participant") or {}, rec.get("armed_from") or {}

    def done(status: str, detail: str, **kw: Any) -> dict[str, Any]:
        out.update(status=status, detail=detail, **kw)
        return out
    if not _finite(tgt.get("x"), tgt.get("z"), tgt.get("head_world_yaw_rad"), tgt.get("vx"), tgt.get("vz"),
                   me.get("x"), me.get("z"), frm.get("x"), frm.get("z")):
        return done(INCONCLUSIVE, "the firing-tick record has a missing or non-finite value")
    if (rec.get("speaker_id") != avatar or rec.get("target_id") != when.get("behind")
            or rec.get("tick") != cue["tick_id"] or not isinstance(rec.get("armed_tick"), int)
            or rec["armed_tick"] > rec["tick"] or not _finite(rec.get("step_at_s"))
            or abs(float(rec["step_at_s"]) - float(step["at_s"])) > 1e-6):
        return done(FAIL, "the firing-tick record names another speaker, target, step or tick")
    if step.get("op") == "say":
        ids = set(cue["payload"].get("resulting_event_ids") or [])
        said = [e for e in journal if e["kind"] == "SPEECH_EMITTED" and e["payload"].get("event_id") in ids
                and e["payload"]["avatar_id"] == avatar and e["payload"].get("text") == step.get("text")
                and e["tick_id"] == rec["tick"]]
        if not said:
            return done(FAIL, "the cue's own line is not in the journal at its tick")
    # The record must describe the world the packets show (a body moves at most CUE_RECORD_SPEED_MPS). S2c6: the
    # firing positions are bracketed, a packet at or before the tick and one at or after it, each within
    # CUE_BRACKET_MS, and both must agree (an exact sample brackets itself). Only arming-era packets, or a gap at the
    # tick, is INCONCLUSIVE. The arming position keeps the nearest packet, which may be further away.
    def agrees(pos: dict[str, Any], pt: int, p: dict[str, Any], at_ms: int) -> bool:
        return math.dist((pos["x"], pos["z"]), _xz(p)) <= CUE_RECORD_SPEED_MPS * abs(pt - at_ms) / 1000 \
            + CUE_RECORD_SLACK_M
    for who, pos in ((when.get("behind"), tgt), (avatar, me)):
        poses = _poses(journal, who)
        before = _pose_age(poses, t)
        after = next(((pt, p) for pt, p in poses if pt >= t), None)
        if before is None or after is None or t - before[0] > CUE_BRACKET_MS or after[0] - t > CUE_BRACKET_MS:
            return done(INCONCLUSIVE, "no packets either side of the firing tick to corroborate the record")
        if not (agrees(pos, *before, t) and agrees(pos, *after, t)):
            return done(FAIL, "the firing-tick record disagrees with the packets")
    armed_ms = int(rec["armed_tick"] * 1000 // 60)
    poses = _poses(journal, when.get("behind"))
    if not poses:
        return done(INCONCLUSIVE, "no packet to corroborate the arming position")
    pt, p = min(poses, key=lambda e: abs(e[0] - armed_ms))
    if not agrees(frm, pt, p, armed_ms):
        return done(FAIL, "the firing-tick record disagrees with the packets")
    progress = math.hypot(tgt["x"] - frm["x"], tgt["z"] - frm["z"])
    speed = math.hypot(tgt["vx"], tgt["vz"])
    dx, dz = me["x"] - tgt["x"], me["z"] - tgt["z"]
    off = abs(math.remainder(math.atan2(-dx, -dz) - tgt["head_world_yaw_rad"], math.tau))
    dist = math.hypot(dx, dz)
    ok = progress >= float(when.get("min_progress_m", 1.0)) and speed > CUE_MIN_SPEED and off >= CUE_BEHIND_RAD \
        and dist <= float(when.get("max_m", 6.0))
    return done(PASS if ok else FAIL, "the target was leading with the participant behind it" if ok
                else "the cue was said without its geometry", progress_m=round(progress, 2), going=speed > CUE_MIN_SPEED,
                speed_mps=round(speed, 2), behind_rad=round(off, 2), range_m=round(dist, 2))


def gate(stimuli: dict[str, Any] | None, behaviour_ok: bool | None, need_scenario: bool = False) -> str:
    """A behaviour verdict on a scripted run: INCONCLUSIVE when its input did not happen, when the scenario's
    moment never came (``need_scenario``), or when nothing was measured; else PASS or FAIL. A missing
    stimulus is never a behaviour failure."""
    if stimuli is not None and not stimuli.get("valid"):
        return INCONCLUSIVE
    if need_scenario and (stimuli is None or stimuli.get("scenario", {}).get("valid") is not True):
        return INCONCLUSIVE
    if behaviour_ok is None:
        return INCONCLUSIVE
    return PASS if behaviour_ok else FAIL
