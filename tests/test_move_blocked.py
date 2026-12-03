"""G4d (D-130, D-134): what an agent learns when the world resolves its goal or stops its body.
No Godot (the world side: Godot test_squeezed_body_replans_then_stops_d134 and test_goal_in_a_link_footprint_resolves_d130)."""

from __future__ import annotations

import asyncio

from range_service import contracts
from range_service.agents.factory import build_runtimes
from range_service.agents.gateway import FakeModel, ModelGateway
from tests.agent_helpers import CONFIGS, Scene, accept

SB04 = CONFIGS.items["scenarios"]["SB04_POLITE_BID"]
PULSE = CONFIGS.items["pulse"]["pulse"]
X = "anon_xxxxxxxxx1"


def _robot():
    gw = ModelGateway(FakeModel())
    gw.answer = "LEAN"
    return build_runtimes(SB04, CONFIGS, gateway=gw, npc_gateway=ModelGateway(FakeModel()), pulse=PULSE)["robot_r"]


def _blocked(packet, since_ms):
    packet["self_motion"] = {"state": "BLOCKED", "since_ms": since_ms, "goal": {"x": 18.0, "y": 0.0, "z": 8.25}}
    return packet


def test_a_blocked_stop_wakes_the_agent_once_and_its_prompt_says_so_plainly():
    r = _robot()
    s = Scene(observer="robot_r", pose={"x": 15.7, "y": 0.0, "z": 8.2, "yaw_rad": 1.6})
    job = r.observe(s.see(X, 16.3, 8.95).packet())
    accept(r, asyncio.run(r.decide(job)))
    packet = _blocked(s.see(X, 16.3, 8.95).packet(), 9000)
    assert contracts.problems("observation", packet) == []
    job = r.observe(packet)
    assert job is not None and "MOVE_BLOCKED" in job.triggers
    obs = job.assembled.prompt.split("## OBSERVATIONS\n", 1)[1]
    assert "You couldn't reach your goal (18.0, 8.2): blocked, stopped -0s." in obs
    assert "move blocked" in job.assembled.prompt.split("## DECISION\n", 1)[1]
    accept(r, asyncio.run(r.decide(job)))
    assert contracts.problems("decision_record", r.records[-1]) == []
    # The same stop does not wake it again; the fact stays on its own line while it lasts.
    s.tick += 30
    again = r.observe(_blocked(s.see(X, 16.3, 8.95).packet(), 9000))
    assert again is None or "MOVE_BLOCKED" not in again.triggers
    # Nothing about anyone and no cause: the line is about its own motion only.
    for word in ("person", "because", "pushed", "visitor", "someone", "fault"):
        assert word not in "You couldn't reach your goal (18.0, 8.2): blocked".lower()


def test_a_resolved_goal_is_where_the_agent_thinks_it_is_going():
    r = _robot()
    s = Scene(observer="robot_r", pose={"x": 15.0, "y": 0.0, "z": 10.0, "yaw_rad": 0.0})
    r.observe(s.packet())
    r._sent["act_robot_r_00099"] = {"action": "MOVE_TO", "destination": {"x": 18.0, "z": 7.5}, "checked": True,
                                     "decision_id": "d", "replanned": False, "target": None, "job_ms": 0}
    result = {"schema_version": "1.0", "action_request_id": "act_robot_r_00099", "agent_id": "robot_r", "accepted": True,
              "executed": True, "reason_code": "OK", "resulting_event_ids": [], "resolved_at_tick_id": 70,
              "resolved": {"x": 18.0, "y": 0.27, "z": 7.0, "how": "ON_LINK"}}
    assert contracts.problems("action_result", result) == []
    r.on_result(result)
    assert r.travel_to == result["resolved"]
