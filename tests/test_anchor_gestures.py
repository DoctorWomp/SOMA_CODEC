"""D-203: what ANCHOR says of its own gestures is what the world accepted and ran, for as long as it ran (Codex's R2 review)."""

from __future__ import annotations

import pytest

from range_service.bodies import gesture_duration_ticks
from range_service.horizon.anchor import Anchor
from tests.agent_helpers import CONFIGS

BODIES, EXPRESSIONS = CONFIGS.items["bodies"], CONFIGS.items["expressions"]
OK = {"accepted": True, "executed": True, "reason_code": "OK", "resolved_at_tick_id": 60}


def anchor(body="wheeled_humanoid"):
    return Anchor(BODIES[body], EXPRESSIONS)


def shown(a, t):
    return a.state(t)["outputs"]["gesture"]


def ask(a, gesture="NOD", tempo=None, now=1000, action="GESTURE", expression=None, **result):
    args = {"gesture": gesture} if action == "GESTURE" else {"expression_id": expression}
    if tempo is not None:
        args["tempo"] = tempo
    a.on_result({"action": action, "args": args}, {**OK, **result}, now)


@pytest.mark.parametrize("tempo,ms", [(None, 1500), (0.5, 3000), (1.5, 1000)])
def test_a_slow_nod_lasts_and_a_quick_one_does_not(tempo, ms):
    """At half tempo the 1.5 s rule said it had ended when it was half done; at one and a half it went on for half a second too long."""
    a = anchor()
    ask(a, tempo=tempo)
    assert shown(a, 1000 + ms - 20) == "NOD" and shown(a, 1000 + ms) is None


def test_the_bodys_own_limits_apply():
    limited = {**BODIES["wheeled_humanoid"]}
    limited["rig"] = {**limited["rig"], "gesture_tempo": {"min": 0.8, "max": 1.2}}
    a = Anchor(limited, EXPRESSIONS)
    ask(a, tempo=0.5)
    until = 1000 + gesture_duration_ticks(0.8) * 1000 // 60
    assert shown(a, until - 20) == "NOD" and shown(a, until + 20) is None


def test_a_nod_inside_an_expression_is_a_nod():
    a = anchor()
    ask(a, action="EXPRESS", expression="acknowledge")
    out = a.state(1100)["outputs"]
    assert out["gesture"] == EXPRESSIONS["acknowledge"]["gesture"] == "NOD" and out["expression"] == "acknowledge"
    b = Anchor(BODIES["wheeled_humanoid"], {"slow": {"gesture": "NOD", "tempo": 0.5}})
    ask(b, action="EXPRESS", expression="slow")
    assert shown(b, 3900) == "NOD"                                          # the catalog's tempo
    ask(b, action="EXPRESS", expression="slow", tempo=1.5)
    assert shown(b, 1900) == "NOD" and shown(b, 2100) is None               # the request's comes first


def test_an_expression_with_no_gesture_claims_none_and_stops_none():
    a = anchor()
    ask(a, action="EXPRESS", expression="listening")
    assert "gesture" not in EXPRESSIONS["listening"] and shown(a, 1100) is None
    ask(a, "WAVE")
    ask(a, action="EXPRESS", expression="listening", resolved_at_tick_id=90)
    assert shown(a, 2400) == "WAVE"


def test_refused_or_never_run_is_not_its_own_history():
    a = anchor()
    for action, expression in (("GESTURE", None), ("EXPRESS", "acknowledge")):
        ask(a, action=action, expression=expression, accepted=False, executed=False, reason_code="CAPABILITY_DENIED")
        ask(a, action=action, expression=expression, executed=False)
    assert shown(a, 1100) is None


def test_a_new_gesture_cuts_the_old_one_short_and_a_refused_one_does_not():
    a = anchor()
    ask(a, "WAVE", tempo=0.5)
    ask(a, "NOD", tempo=0.5, accepted=False, executed=False, resolved_at_tick_id=90)
    assert shown(a, 2000) == "WAVE"
    ask(a, "NOD", tempo=1.5, resolved_at_tick_id=120)                       # 2.0 s to 3.0 s
    assert shown(a, 2500) == "NOD" and shown(a, 3100) is None               # the wave does not come back for its last second


def test_it_begins_when_it_ran_and_not_when_the_result_arrived():
    a = anchor()
    ask(a, now=2300)                                                        # ran at tick 60 = 1.0 s, heard of at 2.3 s
    assert a.gesture["since_ms"] == 1000 and shown(a, 2400) == "NOD" and shown(a, 2600) is None


def test_the_run_check_finds_a_wrong_duration_and_a_missed_nod(tmp_path):
    import json   # noqa: PLC0415

    from range_service.horizon.replay import gestures_against_the_world   # noqa: PLC0415
    def entry(seq, kind, payload):
        return {"seq": seq, "tick_id": 60, "sim_time_ms": 1000, "kind": kind, "actor_id": "robot_r", "payload": payload}

    def run(name, duration, gesture="NOD", expression="acknowledge"):
        d = tmp_path / name
        d.mkdir()
        (d / "run_manifest.json").write_text(json.dumps({"scenario_id": "SB04_POLITE_BID"}), encoding="utf-8")
        rows = [entry(0, "GESTURE_PERFORMED", {"event_id": "evt_1", "gesture": gesture, "duration_ms": duration}),
                entry(1, "ACTION_RESOLVED", {"request": {"action": "EXPRESS", "action_request_id": "act_1", "args": {"expression_id": expression}},
                                             "result": {**OK, "resulting_event_ids": ["evt_1"]}})]
        (d / "journal.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        return gestures_against_the_world(d)
    assert run("right", 1500) == (1, [])
    assert run("wrong", 3000)[0] == 1 and "ANCHOR ('NOD', 1000, 1500), the world ('NOD', 1000, 3000)" in run("wrong2", 3000)[1][0]
    assert run("missed", 1500, expression="listening")[1]
