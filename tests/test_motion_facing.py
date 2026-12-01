"""D-122: walking while keeping a facing (owner, 2026-12-01: as a participant, W A S D all walked
forward wherever pressed; a first-person game's W forward, S back, A and D sidestep was wanted).

- The body contract may declare backward and sideways speeds; the human walker does (people step
  back and sidestep, slower than they walk); robot bodies don't yet, so nothing they do changes.
- MOVE_TO may carry face_yaw_rad beside its destination or target.
- No agent's answer format offers it yet: prompts, grammars and journals stay as they were.
The world's side (the gate and the body's walk) is tested in Godot: test_participant_fps_walking_d122.
"""

from __future__ import annotations

import json

from range_service import contracts
from range_service.agents.output_schema import answer_schema
from range_service.configs import load_and_check


def _move(args):
    return {"schema_version": "1.0", "action_request_id": "hum_visitor_x_00001", "agent_id": "visitor_x",
            "based_on_tick_id": 60, "action": "MOVE_TO", "args": args}


def test_move_to_may_hold_a_facing_beside_one_destination():
    assert contracts.problems("action_request", _move({"destination": {"x": 5.0, "z": 5.0}, "face_yaw_rad": 1.2})) == []
    assert contracts.problems("action_request", _move({"face_yaw_rad": 1.2}))                      # no destination
    assert contracts.problems("action_request", _move({"destination": {"x": 5.0, "z": 5.0}, "face_yaw_rad": 4.0}))


def test_the_human_walker_steps_back_and_sideways_robots_do_not_yet():
    configs, problems = load_and_check()
    assert problems == []
    bodies = configs.items["bodies"]
    m = bodies["human_walker"]["motion"]
    assert 0 < m["max_backward_speed_m_s"] < m["max_speed_m_s"] and 0 < m["max_sideways_speed_m_s"] < m["max_speed_m_s"]
    for robot in ("legged_humanoid", "wheeled_humanoid", "quadruped", "quadruped_arm"):
        assert "max_backward_speed_m_s" not in bodies[robot]["motion"], robot
        assert "max_sideways_speed_m_s" not in bodies[robot]["motion"], robot


def test_no_agent_answer_offers_the_facing():
    for tier in ("FOCAL", "FOCAL_LEAN", "C1", "C2"):
        schema = json.dumps(answer_schema(("MOVE_TO", "SPEAK", "WAIT"), None, ("LOCAL",), tier))
        assert "face_yaw_rad" not in schema, tier
        assert "destination" in schema
