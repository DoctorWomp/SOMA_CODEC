"""FN-9 (D-116): NPC prompts and answers name people by observer-local handles, as Robot R's do (D-111).

Owner's 2026-11-27 runs: Visitor X twice thanked "Robot R" in a line addressed to Visitor Y. NPC
prompts named people by bare 10-character anonymous ids, and a small model confused two similar
random strings. Now P1, P2, ... in the NPC's own prompt and answer choices; the answer is mapped
back to the anonymous ids before anything leaves the runtime. No Godot, no model.
"""

from __future__ import annotations

import asyncio
import json

from range_service.agents.factory import build_runtimes
from range_service.agents.gateway import FakeModel, ModelGateway, scripted_responses
from range_service.agents.handles import TRACK
from tests.agent_helpers import CONFIGS, Scene, accept

SB04 = CONFIGS.items["scenarios"]["SB04_POLITE_BID"]
ROBOT_TRACK, Y_TRACK = "anon_r0b0tr0b0t", "anon_yyyyyyyyy1"


def _visitor_x(responder=None):
    npc = ModelGateway(FakeModel(responder=responder) if responder else FakeModel())
    rts = build_runtimes(SB04, CONFIGS, gateway=ModelGateway(FakeModel()), npc_gateway=npc)
    return rts["visitor_x"]


def _scene() -> Scene:
    return Scene(observer="visitor_x", pose={"x": 15.0, "y": 0.0, "z": 8.5, "yaw_rad": 0.0})


def test_npc_prompts_name_people_by_handle_never_by_anonymous_id():
    x = _visitor_x()
    s = _scene()
    job = x.observe(s.see(ROBOT_TRACK, 15, 10).see(Y_TRACK, 17, 9).hear(ROBOT_TRACK, "Hello! How can I help?",
                                                                       x=15, z=10).packet())
    assert job is not None and job.tier in ("C1", "C2") and job.policy == "MODEL"
    prompt = job.assembled.prompt
    assert not TRACK.search(prompt), TRACK.findall(prompt)[:3]
    assert "P1" in prompt and "P2" in prompt
    assert "People are named by handles (P1, P2, ...)" in prompt
    assert sorted(job.choices["targets"]) == ["P1", "P2"]
    asyncio.run(x.decide(job))
    assert x.prompts[-1]["handles"] == {"P1": ROBOT_TRACK, "P2": Y_TRACK}     # the map, evaluator view


def test_an_npc_answer_in_handles_reaches_the_world_in_anonymous_ids():
    answer = json.dumps({"actions": [{"action": "SPEAK", "args": {"channel": "LOCAL", "text": "Thanks!", "addressee_id": "P1"}}]})
    x = _visitor_x(scripted_responses([answer]))
    s = _scene()
    job = x.observe(s.see(ROBOT_TRACK, 15, 10).hear(ROBOT_TRACK, "Hello!", x=15, z=10).packet())
    out = asyncio.run(x.decide(job))
    speak = next(r for r in out if r["action"] == "SPEAK")
    assert speak["args"]["addressee_id"] == ROBOT_TRACK


def test_an_unknown_handle_is_invalid_output_and_never_reaches_the_world():
    bad = json.dumps({"actions": [{"action": "SPEAK", "args": {"channel": "LOCAL", "text": "Hi", "addressee_id": "P7"}}]})
    x = _visitor_x(scripted_responses([bad, bad]))
    s = _scene()
    job = x.observe(s.see(ROBOT_TRACK, 15, 10).hear(ROBOT_TRACK, "Hello!", x=15, z=10).packet())
    out = asyncio.run(x.decide(job))
    assert [c["outcome"] for c in x.records[-1]["model_calls"]] == ["INVALID_OUTPUT", "INVALID_OUTPUT"]
    assert all("P7" not in json.dumps(r) for r in out)


def test_handles_are_observer_local():
    """Robot R's P1 and Visitor X's P1 are different people: each agent has its own map."""
    rts = build_runtimes(SB04, CONFIGS, gateway=ModelGateway(FakeModel()), npc_gateway=ModelGateway(FakeModel()))
    x = rts["visitor_x"]
    s = _scene()
    job = x.observe(s.see(Y_TRACK, 17, 9).see(ROBOT_TRACK, 15, 10).hear(ROBOT_TRACK, "Hello!", x=15, z=10).packet())
    asyncio.run(x.decide(job))
    assert x.handles is not None and sorted(x.handles.snapshot().values()) == sorted([ROBOT_TRACK, Y_TRACK])
    y = rts["visitor_y"]
    ys = Scene(observer="visitor_y", pose={"x": 17.0, "y": 0.0, "z": 9.0, "yaw_rad": 0.0})
    yjob = y.observe(ys.see("anon_xxxxxxxxx1", 15, 8.5).hear("anon_xxxxxxxxx1", "Hi!", x=15, z=8.5).packet())
    asyncio.run(y.decide(yjob))
    assert y.handles is not None and y.handles is not x.handles
    assert y.handles.snapshot() == {"P1": "anon_xxxxxxxxx1"}        # its own P1: somebody else


def test_the_fake_model_gives_the_same_requests_with_handles():
    """The fake model answers the Demo hint, which goes through the handles both ways: the actions
    that reach the world are the same as without handles (journals with the fake model unchanged)."""
    x = _visitor_x()
    s = _scene()
    job = x.observe(s.see(ROBOT_TRACK, 15, 10).wave(ROBOT_TRACK, 15, 10).packet())
    assert job is not None
    out = accept(x, asyncio.run(x.decide(job)))
    gestures = [r for r in out if r["action"] == "GESTURE"]
    assert gestures and gestures[0]["args"]["target_id"] == ROBOT_TRACK
