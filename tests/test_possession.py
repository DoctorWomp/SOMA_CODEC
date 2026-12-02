"""G4c-2 Part B3, P4 Possession (D-127; INTERACTION_MODES §5, §6.3). No Godot, no real model:
the rules, the paused agent, its memory of meanwhile, and the measures that leave the person's
actions out. The world side is tested in Godot (test_possession_d127) and tools/godot_check.py."""

from __future__ import annotations

import asyncio
import json

from range_service import contracts, director
from range_service.agents.factory import build_runtimes
from range_service.agents.gateway import FakeModel, ModelGateway
from range_service.eval.participant import POSSESSION_WORDS, WORDS, accusation_words, possession_report
from range_service.eval.run_report import possessed_spans, run_report
from tests.agent_helpers import CONFIGS, Scene, accept

SB04 = CONFIGS.items["scenarios"]["SB04_POLITE_BID"]
PULSE = CONFIGS.items["pulse"]["pulse"]
R, X = "anon_rrrrrrrrr1", "anon_xxxxxxxxx1"


def test_possession_is_a_director_intervention_that_a_recipe_cannot_schedule():
    assert director.OPERATIONS["POSSESS"] == ("POSSESS", "RELEASE")
    assert director.CAPABILITY["POSSESS"] == "POSSESS"
    assert director.request_problems("POSSESS", "POSSESS", "visitor_x", {}, ["visitor_x"]) == []
    assert director.request_problems("POSSESS", "POSSESS", "nobody", {}, ["visitor_x"])[0][0] == "UNKNOWN_TARGET"
    assert director.request_problems("POSSESS", "NPC_SAY", "visitor_x", {}, ["visitor_x"])[0][0] == "TYPE_MISMATCH"
    recipe = {"recipe_id": "nope", "scenario": "SB04_POLITE_BID",
              "interventions": [{"at_tick": 10, "intervention_type": "POSSESS", "operation": "POSSESS",
                                 "target_id": "visitor_x", "args": {}}]}
    found = director.recipe_problems(recipe, CONFIGS.items["scenarios"], CONFIGS.items["personas"])
    assert any("a person must drive the body" in p for p in found)
    assert contracts.problems("recipe", dict(recipe, schema_version="1.0"))      # the contract refuses it too


def _npc():
    gw = ModelGateway(FakeModel())
    rts = build_runtimes(SB04, CONFIGS, gateway=gw, npc_gateway=ModelGateway(FakeModel()), pulse=PULSE)
    return rts["visitor_x"], Scene(observer="visitor_x", pose={"x": 15.0, "y": 0.0, "z": 8.5, "yaw_rad": 3.14})


def test_a_possessed_agent_sends_nothing_and_remembers_what_its_body_did_as_its_own():
    npc, s = _npc()
    job = npc.observe(s.see(R, 15, 10).hear(R, "Hello! How can I help?", x=15, z=10).packet())
    requests = asyncio.run(npc.decide(job)) if job.proposals is None else npc.decide_now(job)
    npc.possess(s.ms)
    assert npc.recheck(requests, live=True) == [] or not requests          # an answer in flight is dropped
    if requests:
        assert {d["reason"] for d in npc.delivery_log if d["event"] == "DISCARDED"} == {"POSSESSED"}
        assert not npc._replan_due
    span = {"controller": "HUMAN_INPUT", "omitted": 0, "accepted": [
        {"t_ms": s.ms + 500, "action": "SPEAK", "args": {"text": "Where is the cafe, by the way?", "addressee_id": R}},
        {"t_ms": s.ms + 900, "action": "GESTURE", "args": {"gesture": "WAVE", "target_id": R}},
        {"t_ms": s.ms + 1500, "action": "MOVE_TO", "args": {"destination": {"x": 13.5, "z": 9.0}}}]}
    npc.release_possession(json.dumps(span), s.ms + 2000)
    assert not npc.possessed and npc.possessions[-1]["remembered"] == 3
    mine = [t for t in npc.ws.turns if t.speaker == "me"]
    assert mine[-1].text == "Where is the cafe, by the way?" and mine[-1].to == R
    s.tick += 120
    job = npc.observe(s.see(R, 15, 10).hear(R, "I don't know of a cafe here.", x=15, z=10).packet())
    prompt = job.assembled.prompt
    assert "Where is the cafe, by the way?" in prompt                    # its own line, in its conversation
    lowered = prompt.lower()
    for word in WORDS + POSSESSION_WORDS + ("switch", "took over", "taken over"):
        assert f" {word} " not in f" {lowered} ", word                    # no mention of a switch


def _speech(t, who, text, to=None):
    return {"kind": "SPEECH_EMITTED", "sim_time_ms": t, "actor_id": who,
            "payload": {"avatar_id": who, "event_id": f"evt_{t}", "channel": "LOCAL", "text": text,
                        "addressee_id": to, "level_db": 60, "duration_ms": 1000}}


def _resolved(t, who, rid, action, args, accepted=True):
    return {"kind": "ACTION_RESOLVED", "sim_time_ms": t, "actor_id": who,
            "payload": {"request": {"action_request_id": rid, "agent_id": who, "action": action, "args": args},
                        "result": {"action_request_id": rid, "agent_id": who, "accepted": accepted,
                                   "reason_code": "OK" if accepted else "CAPABILITY_DENIED"}}}


def _intervention(t, op, target):
    return {"kind": "INTERVENTION", "sim_time_ms": t, "actor_id": None,
            "payload": {"status": "APPLIED", "reason": None,
                        "request": {"request_id": f"dir_{t}", "operator": "director", "intervention_type": "POSSESS",
                                    "operation": op, "target_id": target, "args": {}, "pre_scheduled": False},
                        "intervention": None}}


def _journal():
    return [
        _speech(1000, "visitor_x", "Hi! What's on the platform?", "robot_r"),
        _resolved(1000, "visitor_x", "act_visitor_x_00001", "SPEAK", {"text": "Hi!"}),
        _speech(2000, "robot_r", "The demo area is on the platform.", "visitor_x"),
        _intervention(5000, "POSSESS", "visitor_x"),
        _speech(6000, "visitor_x", "Where is the cafe?", "robot_r"),
        _resolved(6000, "visitor_x", "hum_visitor_x_00001", "SPEAK", {"text": "Where is the cafe?"}),
        _resolved(6500, "visitor_x", "act_visitor_x_00002", "MOVE_TO", {"destination": {"x": 1, "z": 1}}, accepted=False),
        _speech(7000, "robot_r", "Are you pretending to be someone else?", "visitor_x"),
        _resolved(7500, "visitor_x", "hum_visitor_x_00002", "MOVE_TO", {"destination": {"x": 20, "z": 20}}),
        _intervention(9000, "RELEASE", "visitor_x"),
        _speech(10_000, "robot_r", "Anything else?", "visitor_x"),
        _speech(11_000, "visitor_x", "No, thanks. Bye!", "robot_r"),
        _resolved(11_000, "visitor_x", "act_visitor_x_00003", "SPEAK", {"text": "Bye!"}),
    ]


def test_what_a_person_did_with_the_body_is_left_out_of_the_agents_measures(tmp_path):
    journal = _journal()
    assert possessed_spans(journal) == {"visitor_x": [(5000, 9000)]}
    rep = run_report(tmp_path, journal, ["visitor_x"])["visitor_x"]
    assert rep["actions"]["offered"] == 2 and rep["actions"]["accepted"] == 2      # 1000 and 11000 only
    assert rep["possessed_spans"]["spans_ms"] == [[5000, 9000]]
    assert rep["response_latency_ms"]["n"] + rep["response_latency_ms"]["unanswered"] == 2   # 7000 left out


def test_robot_r_lines_to_the_body_before_during_after_and_the_accusation_flag():
    pr = possession_report(_journal())
    assert pr == {"visitor_x": {"spans_ms": [[5000, 9000]], "robot_lines": {"before": 1, "during": 1, "after": 1},
                                "read_like_accusation": 1}}
    assert accusation_words("Are you pretending to be someone else?") == ["pretending", "someone else"]
    assert accusation_words("I'm not sure about that. Is there anything else?") == []
