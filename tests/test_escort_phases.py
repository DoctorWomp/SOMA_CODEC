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
    assert p["first_line_after_ms"] == 39000 and "recognized_ms" not in p
    a = p["after"]
    assert a["moves"] == 2 and a["by_source"] == {"CHOSEN": 1, "SURVEY": 1}
    assert a["left_zone_ms"] is not None and a["last_move_ms"] == 45000 and a["path_m"] >= 3.9
    assert p["escort_events"] == {"ESCORT_START": 1, "ESCORT_END:CONVERSATION_ENDED": 1}
    assert p["moves_by_source"] == {"CHOSEN": 3, "SURVEY": 1}
    # S2c: its last command was at 45 s, but the body walked until 49 s: rest comes from the poses, not the
    # command; the distance after arrival is split by the move in effect, and both walkers' distances are reported.
    assert a["settled_after_ms"] == 45000 - p["together_ms"]
    assert abs(a["final_rest_after_ms"] - (49000 - p["together_ms"])) <= 200     # within REST_M: one or two samples
    assert set(a["path_m_by_source"]) <= {"CHOSEN", "SURVEY"} and a["path_m_by_source"]["SURVEY"] >= 3.9
    assert a["follower_path_m"] >= 3.9 and 0 < a["stationary_share"] < 1


def test_rest_is_measured_from_the_body_and_rule_events_after_arrival_are_counted():
    """The S2b Windows review: R moved 9.18 m after arriving together, across four model decisions, with no escort
    rule events. Rest comes from poses held still for 3 s, and rule events are timed against the arrival."""
    rows, pose, move, said = _j()
    said(1000, "visitor_x")
    move(2000, "act_robot_r_00002")
    for t in range(0, 30001, 100):
        x = 15 - min(max(t - 2000, 0) / 1000, 9)            # arrives at x 6 at 11 s
        if 15000 <= t <= 17000:
            x = 6 - (t - 15000) / 1000                       # a 2 m shuffle from 15 to 17 s
        elif t > 17000:
            x = 4
        pose(t, "robot_r", x, 16.0)
        pose(t, "visitor_x", min(x + 1.0, 15.0), 16.0)
    move(15000, "act_robot_r_00007")
    rows.sort(key=lambda r: r["sim_time_ms"])
    pulse = [{"agent_id": "robot_r", "event": "ESCORT_START", "at_ms": 2000},
             {"agent_id": "robot_r", "event": "ESCORT_START", "at_ms": 15000}]
    p = escort_phases(rows, pulse, "robot_r", "visitor_x", ZONE)
    a = p["after"]
    assert p["together_ms"] is not None and a["moves"] == 1
    # It first rested on arrival (about 11 s), moved 2 m at 15 s, and came to its final rest at 17 s.
    assert a["first_rest_after_ms"] is not None and a["first_rest_after_ms"] < 15000 - p["together_ms"]
    assert abs(a["final_rest_after_ms"] - (17000 - p["together_ms"])) <= 200
    assert a["events_after"] == {"ESCORT_START": 1} and p["escort_events"] == {"ESCORT_START": 2}
    assert a["path_m_by_source"]["CHOSEN"] >= 2.0


def test_no_ask_or_no_arrival_reports_nulls():
    rows, pose, move, said = _j()
    pose(100, "robot_r", 15, 10)
    pose(100, "visitor_x", 15, 8)
    assert escort_phases(rows, [], "robot_r", "visitor_x", ZONE)["request_ms"] is None
    said(2000, "visitor_x")
    p = escort_phases(rows, [], "robot_r", "visitor_x", ZONE)
    assert p["initiated_ms"] is None and p["together_ms"] is None and p["after"] is None


def test_moves_after_arrival_are_tied_to_decisions_that_crossed_completion():
    """The Sprint 2c Windows review (natural SB-12, F3 + N3): together at 38.9 s, the rule's ARRIVED at 40.3 s; the
    first later move was decided on evidence from 39.7 s and executed at 41.5 s, so a completion note in later prompts
    could never have reached it. Such moves are counted apart from decisions made after completion."""
    rows, pose, move, said = _j()
    said(2000, "visitor_x")
    move(25566, "act_robot_r_00009")
    for t in range(0, 70001, 100):
        x = 15 - min(max(t - 25566, 0) / 1000, 9)
        if t > 41516:
            x = 6 - min((t - 41516) / 1000, 2)
        pose(t, "robot_r", x, 16.0)
        pose(t, "visitor_x", min(x + 1.0, 15.0), 16.0)
    move(41516, "act_robot_r_00012")
    move(45033, "act_robot_r_00013")
    rows.sort(key=lambda r: r["sim_time_ms"])
    pulse = [{"agent_id": "robot_r", "event": "ESCORT_START", "at_ms": 25566},
             {"agent_id": "robot_r", "event": "ESCORT_END", "why": "ARRIVED", "at_ms": 40300}]
    decisions = [{"agent_id": "robot_r", "action_request_ids": ["act_robot_r_00012"], "based_on_tick_id": 2382,
                  "triggers": ["PULSE_REVIEW"], "model_calls": [{}]},
                 {"agent_id": "robot_r", "action_request_ids": ["act_robot_r_00013"], "based_on_tick_id": 2586,
                  "triggers": ["WAKE_CONDITION"], "model_calls": [{}]}]
    p = escort_phases(rows, pulse, "robot_r", "visitor_x", ZONE, decisions=decisions)
    c = p["completion"]
    assert c["rule_arrived_ms"] == 40300 and c["boundary"] == "RULE_ARRIVED" and c["rule_started"]
    assert (c["moves_before"], c["moves_crossing"], c["moves_after"], c["moves_unlinked"]) == (0, 1, 1, 0)
    first = c["timeline"][0]
    assert first["evidence_ms"] == 39700 and first["trigger"] == "PULSE_REVIEW" and first["crossed_completion"]
    # Without the rule (the #62 run: no escort events), arriving together is the boundary.
    q = escort_phases(rows, [], "robot_r", "visitor_x", ZONE, decisions=decisions)["completion"]
    assert q["boundary"] == "TOGETHER" and not q["rule_started"]



def test_moves_are_partitioned_against_the_declared_boundary_with_three_times():
    """The S2c2 recheck: together at 4 s, the rule's ARRIVED at 6 s, moves executed at 5, 7 and 9 s; one executed
    before completion, one crossed it, one was decided after it. The report had counted two 'after'."""
    rows, pose, move, said = _j()
    said(1000, "visitor_x")
    move(2000, "act_first")
    for t in range(0, 15001, 100):
        for who in ("robot_r", "visitor_x"):
            pose(t, who, 5 if t >= 4000 else 12, 16)
    for t, rid in ((5000, "act_pre"), (7000, "act_cross"), (9000, "act_post"), (11000, "act_orphan")):
        move(t, rid)
    rows.sort(key=lambda r: r["sim_time_ms"])
    pulse = [{"agent_id": "robot_r", "event": "ESCORT_START", "at_ms": 2000},
             {"agent_id": "robot_r", "event": "ESCORT_END", "why": "ARRIVED", "at_ms": 6000}]
    decisions = [{"agent_id": "robot_r", "action_request_ids": [rid], "based_on_tick_id": tick,
                  "triggers": ["PERSON_NEAR"], "model_calls": [{}]}
                 for rid, tick in (("act_pre", 270), ("act_cross", 330), ("act_post", 480))]
    sent = {"act_pre": 4900, "act_cross": 6900, "act_post": 8900}
    c = escort_phases(rows, pulse, "robot_r", "visitor_x", ZONE, decisions=decisions, dispatched=sent)["completion"]
    assert c["boundary_ms"] == 6000
    assert (c["moves_before"], c["moves_crossing"], c["moves_after"], c["moves_unlinked"]) == (1, 1, 1, 1)
    cross = next(m for m in c["timeline"] if m["request_id"] == "act_cross")
    assert (cross["evidence_ms"], cross["dispatched_ms"], cross["executed_ms"]) == (5500, 6900, 7000)
