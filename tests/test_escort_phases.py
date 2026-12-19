"""The escort's phases (the Sprint 2a Windows review): initiate, arrive together, recognize, and what came after."""

from range_service.eval.escort import escort_phases

ZONE = {"x_min": 2, "z_min": 14, "x_max": 9, "z_max": 19}


def _j():
    rows = []

    def pose(t, who, x, z):
        rows.append({"kind": "OBSERVATION_DELIVERED", "actor_id": who, "sim_time_ms": t,
                     "payload": {"sim_time_ms": t, "observer_pose": {"x": x, "z": z, "y": 0, "yaw_rad": 0}}})

    def move(t, rid):
        rows.append({"kind": "ACTION_RESOLVED", "actor_id": "robot_r", "sim_time_ms": t,
                     "payload": {"request": {"action": "MOVE_TO", "action_request_id": rid},
                                 "result": {"executed": True}}})

    def said(t, who):
        rows.append({"kind": "SPEECH_EMITTED", "actor_id": who, "sim_time_ms": t, "payload": {"avatar_id": who}})
    return rows, pose, move, said


def test_phases_and_what_came_after():
    rows, pose, move, said = _j()
    said(2000, "visitor_x")
    move(1000, "act_robot_r_00001")                       # before the ask: not the escort
    move(25566, "act_robot_r_00009")                      # the lead
    for t in range(0, 60001, 100):
        rx = 15 - min(max(t - 25566, 0) / 1000, 9)        # walks west 9 m into the zone (x 6 at about 34.6 s)
        rz = 16.0 if t > 25566 else 10.0
        if t > 45000:
            rx = 6 + min((t - 45000) / 1000, 4)           # then walks 4 m east, out of the zone (x > 9 after 48 s)
        pose(t, "robot_r", rx, rz)
        pose(t, "visitor_x", rx + 1.5 if t > 25566 else 15.0, rz)
    said(39000, "robot_r")
    move(41000, "act_robot_r_00015")                      # chosen by the model
    move(45000, "act_robot_r_00016")                      # a survey move (in the pulse log)
    rows.sort(key=lambda r: r["sim_time_ms"])
    pulse = [{"agent_id": "robot_r", "event": "SURVEY", "request_id": "act_robot_r_00016"},
             {"agent_id": "robot_r", "event": "RESULT", "request_id": "act_robot_r_00016", "action": "SURVEY"},
             {"agent_id": "robot_r", "event": "ESCORT_START"},
             {"agent_id": "robot_r", "event": "ESCORT_END", "why": "CONVERSATION_ENDED"}]
    p = escort_phases(rows, pulse, "robot_r", "visitor_x", ZONE)
    assert p["request_ms"] == 2000 and p["initiated_ms"] == 25566
    assert p["leader_arrived_ms"] is not None and p["together_ms"] is not None
    assert p["recognized_ms"] == 39000
    a = p["after"]
    assert a["moves"] == 2 and a["by_source"] == {"CHOSEN": 1, "SURVEY": 1}
    assert a["left_zone_ms"] is not None and a["last_move_ms"] == 45000 and a["path_m"] >= 3.9
    assert p["escort_events"] == {"ESCORT_START": 1, "ESCORT_END:CONVERSATION_ENDED": 1}
    assert p["moves_by_source"] == {"CHOSEN": 3, "SURVEY": 1}


def test_no_ask_or_no_arrival_reports_nulls():
    rows, pose, move, said = _j()
    pose(100, "robot_r", 15, 10)
    pose(100, "visitor_x", 15, 8)
    assert escort_phases(rows, [], "robot_r", "visitor_x", ZONE)["request_ms"] is None
    said(2000, "visitor_x")
    p = escort_phases(rows, [], "robot_r", "visitor_x", ZONE)
    assert p["initiated_ms"] is None and p["together_ms"] is None and p["after"] is None
