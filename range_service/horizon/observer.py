"""One HORIZON instance per observer (D-62), passive in G5b and G5c (D-155 to D-158).

``HorizonObserver`` is fed what its own agent receives, in arrival order: its packets, the world's
results for its own requests, the conversation state its agent keeps, and the lines its agent counts as
its interaction. At each decision the agent asks for a **cut**: L0 ANCHOR's self-state and L8 TRAIL's
evidence, coverage and ages at that moment (and, from G5c, the lanes and FOCUS's shadow wake). Nothing it
computes goes back to the agent, a prompt or the world: behaviour and journals are unchanged.

Every input is also logged by reference (``inputs``): a packet by its time, a result by its request id, a
situation change or a dialogue line by value, a cut by decision id and the agent's activity. With the run's
journal that is enough to rebuild every cut exactly (``replay.py``, B3), and to run the observers alone or
together (D-62's first experiment, B5).
"""

from __future__ import annotations

import time
from typing import Any

from range_service.horizon.anchor import Anchor, zone_at
from range_service.horizon.lanes import DEFAULTS as LANE_DEFAULTS
from range_service.horizon.lanes import Lanes
from range_service.horizon.prism import DEFAULTS as PRISM_DEFAULTS
from range_service.horizon.prism_v2 import make_prism
from range_service.horizon.trail import Trail

DEFAULTS = {"trail": {"window_ms": 5000, "keep_revisions": 8}, "lanes": LANE_DEFAULTS, "prism": PRISM_DEFAULTS}


class HorizonObserver:
    def __init__(self, agent_id: str, body: dict[str, Any], zones: list[dict[str, Any]] | None = None,
                 config: dict[str, Any] | None = None, expressions: dict[str, Any] | None = None) -> None:
        cfg = config or DEFAULTS
        self.agent_id = agent_id
        self.config = cfg
        self.zones = list(zones or [])
        self.anchor = Anchor(body, expressions)
        self.trail = Trail(cfg["trail"]["window_ms"], cfg["trail"]["keep_revisions"])
        self.inputs: list[dict[str, Any]] = []
        self.cuts: list[dict[str, Any]] = []
        self.probes: list[dict[str, Any]] = []   # replay only: a snapshot after every packet (B5)
        self.cost_us: list[int] = []             # live only: CPU time of each packet's update, microseconds
        self.wall_us: list[int] = []             # ... and its elapsed time on the high-resolution clock (D-170)
        self.sent: dict[str, dict[str, Any]] = {}
        self.lanes = Lanes(body, cfg.get("lanes") or LANE_DEFAULTS)   # G5c (D-160 to D-163): L1-L5, in shadow
        prism_cfg = cfg.get("prism") or PRISM_DEFAULTS
        self.prism = make_prism(agent_id, prism_cfg) if prism_cfg["mode"] == "SHADOW" else None   # S2-4 (D-196): L6 Q-A, in shadow
        self.now_ms = 0

    # ---------- inputs ----------

    def on_packet(self, packet: dict[str, Any]) -> None:
        self.now_ms = int(packet["sim_time_ms"])
        self.inputs.append({"k": "P", "t": self.now_ms})
        started = time.thread_time_ns()
        wall = time.perf_counter_ns()
        self._packet(packet)
        self.wall_us.append((time.perf_counter_ns() - wall) // 1000)       # D-170: elapsed, high resolution
        self.cost_us.append((time.thread_time_ns() - started) // 1000)   # §6.3: this thread's CPU time per update (never in a cut)

    def _packet(self, packet: dict[str, Any]) -> None:
        self.now_ms = int(packet["sim_time_ms"])
        self.anchor.on_packet(packet)
        self.trail.on_packet(packet)
        pose = packet["observer_pose"]
        zone = zone_at(self.zones, pose["x"], pose["z"])
        if zone != self.trail.situation["zone"]:
            self.trail.set_situation(self.now_ms, zone=zone)
        if self.lanes is not None:
            self.lanes.on_packet(packet, self)
        if self.prism is not None:
            self.prism.on_packet(packet, {"partner": self.trail.situation["partner"]})

    def on_sent(self, request: dict[str, Any]) -> None:
        self.sent[request["action_request_id"]] = request

    def on_result(self, result: dict[str, Any], now_ms: int) -> None:
        rid = result["action_request_id"]
        self.inputs.append({"k": "R", "id": rid, "t": now_ms})
        self._result(self.sent.pop(rid, None), result, now_ms)

    def _result(self, request: dict[str, Any] | None, result: dict[str, Any], now_ms: int) -> None:
        if request is None:
            return
        self.anchor.on_result(request, result, now_ms)
        if result.get("accepted") and request.get("action") == "SPEAK":
            self.trail.add_dialogue(request["action_request_id"], "self", now_ms,
                                    self.formed_in((request.get("args") or {}).get("target_id"), now_ms))

    def set_conversation(self, partner: str | None, state: str, now_ms: int) -> None:
        self.inputs.append({"k": "S", "partner": partner, "state": state, "t": now_ms})
        self.trail.set_situation(now_ms, partner=partner, conversation=state)

    def heard(self, event_id: str | None, who: str | None, now_ms: int) -> None:
        """A line its agent counted as part of its interaction (AO: to it; A0: its partner's, facing)."""
        self.inputs.append({"k": "H", "event": event_id, "who": who, "t": now_ms})
        self.trail.add_dialogue(event_id or "line", who or "unplaced", now_ms, self.formed_in(who, now_ms))

    # ---------- HS-30 ----------

    def formed_in(self, subject: str | None, now_ms: int) -> dict[str, Any]:
        """Where something was formed: its subject, the situation then (partner, conversation, zone), when."""
        return {"subject": subject, "situation": dict(self.trail.situation), "at_ms": now_ms}

    # ---------- the cut ----------

    def cut(self, decision_id: str, t0: int, activity: str | None, triggers: list[str] | None = None) -> dict[str, Any]:
        """The cut at a decision; ``triggers``: what woke the live decision (logged beside FOCUS's shadow wakes)."""
        self.inputs.append({"k": "C", "decision_id": decision_id, "t": t0, "activity": activity,
                            "triggers": list(triggers or [])})
        return self._cut(decision_id, t0, activity, triggers)

    def _cut(self, decision_id: str, t0: int, activity: str | None, triggers: list[str] | None = None) -> dict[str, Any]:
        self.anchor.set_activity(activity)
        rec = {"schema_version": "1.0", "agent_id": self.agent_id, "decision_id": decision_id,
               "anchor": self.anchor.state(t0)}
        rec.update(self.trail.cut(t0))
        if self.lanes is not None:
            rec.update(self.lanes.cut(t0, self, rec, consume=True, triggers=list(triggers or [])))
        self._add_prism(rec)
        self.cuts.append(rec)
        return rec

    def snapshot(self, t0: int) -> dict[str, Any]:
        """The observer's outputs at t0 without recording a cut (replay probes after every packet, B5)."""
        rec = {"agent_id": self.agent_id, "t": t0, "anchor": self.anchor.state(t0)}
        rec.update(self.trail.cut(t0))
        if self.lanes is not None:
            rec.update(self.lanes.cut(t0, self, rec, consume=False))
        self._add_prism(rec)
        return rec

    def _add_prism(self, rec: dict[str, Any]) -> None:
        if self.prism is not None:
            rec.setdefault("layers", {})["L6_prism"] = self.prism.layer()

    # ---------- replay ----------

    def replay_input(self, entry: dict[str, Any], packet: dict[str, Any] | None,
                     request: dict[str, Any] | None, result: dict[str, Any] | None) -> None:
        """Apply one logged input again (replay.py supplies the packet or the request and result)."""
        k = entry["k"]
        if k == "P":
            if packet is None:
                raise ValueError(f"{self.agent_id}: no packet at {entry['t']} ms in the journal")
            self._packet(packet)
        elif k == "R":
            if result is not None:
                self._result(request, result, entry["t"])
        elif k == "S":
            self.trail.set_situation(entry["t"], partner=entry["partner"], conversation=entry["state"])
        elif k == "H":
            self.trail.add_dialogue(entry["event"] or "line", entry["who"] or "unplaced", entry["t"],
                                    self.formed_in(entry["who"], entry["t"]))
        elif k == "C":
            self._cut(entry["decision_id"], entry["t"], entry["activity"], entry.get("triggers"))
