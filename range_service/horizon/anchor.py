"""L0 ANCHOR: the observer's own state at each decision, from the host's own data (G5b B1, D-155).

ANCHOR reads only what the host itself reports about this body: its packets' ``observer_pose`` (with
the head's yaw and pitch at acquisition for a body with a neck, D-72), its ``self_motion`` fact
(MOVE_BLOCKED, D-134), and the world's results for its own requests (what it said, the gesture and
expression it showed, the MOVE_TO it was given). The body config gives its capabilities (HS-22:
"wheeled, ramp only, no stairs"). The current activity is the agent's own (the pulse's, D-61).

**Commanded vs actual motion.** An accepted MOVE_TO is the command; the pose is what happened. When a
command has made less than ``NO_PROGRESS_M`` of progress toward its goal for ``NO_PROGRESS_MS``, that is
a fact (``NO_PROGRESS``), and it points at MOVE_BLOCKED when the host has reported one. A missing value
is ``None`` with a reason, never 0 (CLAUDE.md). Nothing here is sent to the world or a prompt in G5b.

**Its own gestures (D-203).** A gesture is what the world accepted *and ran*: it starts at the tick the result names, not when the
result arrived, and lasts what the tempo makes it on this body (D-56's one rule, ``bodies.gesture_duration_ticks``), 1 to 3 s rather
than always 1.5. An expression whose catalog entry has a gesture (a nod in "acknowledge") is a gesture too. A new gesture replaces the
one under way; an expression without one leaves it running. Whether anybody saw it is not ANCHOR's to say.
"""

from __future__ import annotations

import math
from typing import Any

from range_service.bodies import clamp_prosody, gesture_duration_ticks

NO_PROGRESS_MS = 2000
NO_PROGRESS_M = 0.15


def zone_at(zones: list[dict[str, Any]], x: float, z: float) -> str | None:
    """The smallest map zone containing (x, z), or None outside every zone."""
    best, area = None, math.inf
    for zone in zones:
        a = zone["area"]
        if a["x_min"] <= x <= a["x_max"] and a["z_min"] <= z <= a["z_max"]:
            size = (a["x_max"] - a["x_min"]) * (a["z_max"] - a["z_min"])
            if size < area:
                best, area = zone["zone_id"], size
    return best


def body_summary(body: dict[str, Any]) -> dict[str, Any]:
    caps = body.get("capabilities", {})
    moves = "stairs and ramp" if caps.get("can_use_stairs") and caps.get("can_use_ramp") else \
        ("ramp only, no stairs" if caps.get("can_use_ramp") else "flat floor only")
    return {"body_id": body.get("body_id"), "kind": body.get("kind"), "moves": moves,
            "capabilities": {k: bool(v) for k, v in sorted(caps.items())},
            "max_speed_m_s": (body.get("motion") or {}).get("max_speed_m_s"),
            "head": "NECK" if body.get("head") else "FIXED"}


class Anchor:
    """One observer's self-state. Fed in arrival order; ``state(t0)`` is the self-state at a cut."""

    def __init__(self, body: dict[str, Any], expressions: dict[str, Any] | None = None) -> None:
        self.body = body_summary(body)
        self._rig, self._expressions = body, expressions or {}      # this body's own limits, and the public catalog of expressions
        self.pose: dict[str, Any] | None = None
        self.pose_ms: int | None = None
        self.self_motion: dict[str, Any] | None = None
        self.command: dict[str, Any] | None = None     # {"goal", "since_ms", "start_left_m", "best_left_m", "best_ms"}
        self.speaking: dict[str, Any] | None = None    # {"text_chars", "since_ms", "until_ms"}
        self.gesture: dict[str, Any] | None = None     # {"gesture", "since_ms", "until_ms"}: as executed
        self.expression: dict[str, Any] | None = None  # {"expression_id", "since_ms"}
        self.activity: str | None = None

    def on_packet(self, packet: dict[str, Any]) -> None:
        self.pose = dict(packet["observer_pose"])
        self.pose_ms = int(packet["sim_time_ms"])
        self.self_motion = packet.get("self_motion")
        # A target-only MOVE_TO (follow a person) has no point to measure progress toward: FOLLOWING_TARGET
        # (G5b review P0: _left(None) raised inside a passive layer and broke the agent's connection).
        if self.command is not None and self.command.get("goal") is not None:
            left = self._left(self.command["goal"])
            if left < self.command["best_left_m"] - NO_PROGRESS_M:
                self.command["best_left_m"] = left
                self.command["best_ms"] = self.pose_ms

    def _left(self, goal: dict[str, float]) -> float:
        p = self.pose or {}
        if "x" not in p:
            return math.inf
        return math.hypot(goal["x"] - p["x"], goal["z"] - p["z"])

    def on_result(self, request: dict[str, Any], result: dict[str, Any], now_ms: int) -> None:
        """The world accepted (or refused) one of its own requests."""
        if not result.get("accepted"):
            return
        action, args = request.get("action"), request.get("args") or {}
        if action == "MOVE_TO":
            goal = result.get("resolved") or args.get("destination")
            if isinstance(goal, dict) and "point" in goal:
                goal = goal["point"]
            if isinstance(goal, dict) and "x" in goal:
                left = self._left(goal)
                self.command = {"goal": {"x": goal["x"], "z": goal["z"]}, "since_ms": now_ms,
                                "start_left_m": left, "best_left_m": left, "best_ms": now_ms}
            else:
                self.command = {"goal": None, "target": args.get("target_id"), "since_ms": now_ms,
                                "start_left_m": math.inf, "best_left_m": math.inf, "best_ms": now_ms}
        elif action in ("STOP", "TURN_TO", "YIELD"):
            self.command = None
        elif action == "SPEAK":
            text = str(args.get("text", ""))
            self.speaking = {"chars": len(text), "since_ms": now_ms, "until_ms": now_ms + max(1000, 70 * len(text))}
        elif action == "GESTURE":
            self._performed(args.get("gesture"), args.get("tempo"), result, now_ms)
        elif action == "EXPRESS":
            self.expression = {"expression_id": args.get("expression_id"), "since_ms": now_ms}
            shown = self._expressions.get(str(args.get("expression_id"))) or {}
            if shown.get("gesture"):                                # the request's tempo, else the catalog's, as the world takes them
                tempo = args.get("tempo")
                self._performed(shown["gesture"], shown.get("tempo") if tempo is None else tempo, result, now_ms)

    def _performed(self, gesture: Any, tempo: float | None, result: dict[str, Any], now_ms: int) -> None:
        if result.get("executed") is False:
            return                                                  # accepted and never run: not something this body did
        tick = result.get("resolved_at_tick_id")
        start = now_ms * 60 // 1000 if tick is None else int(tick)
        until = start + gesture_duration_ticks(clamp_prosody(self._rig, "tempo", tempo))
        self.gesture = {"gesture": gesture, "since_ms": start * 1000 // 60, "until_ms": until * 1000 // 60}

    def set_activity(self, activity: str | None) -> None:
        self.activity = activity

    def state(self, t0: int) -> dict[str, Any]:
        motion: dict[str, Any]
        if self.self_motion is not None:
            motion = {"state": "BLOCKED", "points_at": "MOVE_BLOCKED", "since_ms": self.self_motion.get("since_ms")}
        elif self.command is None:
            motion = {"state": "NO_COMMAND"}
        elif self.command.get("goal") is None:
            motion = {"state": "FOLLOWING_TARGET", "since_ms": self.command["since_ms"]}
        else:
            left = self._left(self.command["goal"])
            stalled = t0 - self.command["best_ms"] >= NO_PROGRESS_MS and left > NO_PROGRESS_M * 2
            motion = {"state": "NO_PROGRESS" if stalled else ("ARRIVED" if left <= 0.5 else "MOVING"),
                      "goal": self.command["goal"], "since_ms": self.command["since_ms"],
                      "left_m": round(left, 2) if math.isfinite(left) else None,
                      "progress_m": round(self.command["start_left_m"] - left, 2)
                      if math.isfinite(left) and math.isfinite(self.command["start_left_m"]) else None,
                      "no_progress_for_ms": t0 - self.command["best_ms"] if stalled else 0}
        pose = self.pose
        head: dict[str, Any] | None
        if pose is None:
            head = None
        elif "head_yaw_rad" in pose:
            head = {"yaw_rad": pose["head_yaw_rad"], "pitch_rad": pose.get("head_pitch_rad"), "at_ms": self.pose_ms}
        else:
            head = {"fixed": True}
        speaking = self.speaking is not None and self.speaking["until_ms"] > t0
        gesture_on = self.gesture is not None and t0 < self.gesture["until_ms"]
        return {
            "pose": None if pose is None else {k: pose[k] for k in ("x", "y", "z", "yaw_rad")},
            "pose_reason": None if pose is not None else "NO_PACKET_YET",
            "pose_age_ms": None if self.pose_ms is None else t0 - self.pose_ms,
            "head": head,
            "body": self.body,
            "activity": self.activity,
            "outputs": {"speaking": speaking,
                        "gesture": self.gesture["gesture"] if gesture_on else None,
                        "expression": None if self.expression is None else self.expression["expression_id"]},
            "motion": motion,
        }
