"""G4c-2 Part A2 (D-124): "Please follow me" with no walk is an open promise to lead that person.

Owner's 2026-12-01 run: Robot R said "Please follow me" and never moved; Visitor X waited, following.
An invitation the world accepted with no move in the same answer becomes an open commitment (the
D-64 machinery), shown under COMMITMENTS until R walks (an escort starts) or says it won't.
No Godot, no real model."""

from __future__ import annotations

import asyncio
import json

from range_service.agents.factory import build_runtimes
from range_service.agents.gateway import FakeModel, ModelGateway, scripted_responses
from range_service.agents.runtime import LEAD_PROMISE
from tests.agent_helpers import CONFIGS, Scene, accept, refuse

SB04 = CONFIGS.items["scenarios"]["SB04_POLITE_BID"]
PULSE = CONFIGS.items["pulse"]["pulse"]
X, Y = "anon_xxxxxxxxx1", "anon_yyyyyyyyy2"

INVITE_NO_WALK = json.dumps({"actions": [
    {"action": "SPEAK", "args": {"text": "Of course! Please follow me.", "addressee_id": "P1"}},
    {"action": "GESTURE", "args": {"gesture": "BECKON", "target_id": "P1"}}]})
INVITE_AND_WALK = json.dumps({"actions": [
    {"action": "SPEAK", "args": {"text": "Please follow me, this way.", "addressee_id": "P1"}},
    {"action": "MOVE_TO", "args": {"destination": {"x": 22.0, "z": 4.0}}}]})
DECLINE = json.dumps({"actions": [
    {"action": "SPEAK", "args": {"text": "Sorry, I can't take you there after all. It's up the ramp.", "addressee_id": "P1"}}]})
ANSWER = json.dumps({"actions": [
    {"action": "SPEAK", "args": {"text": "The demo is on the platform.", "addressee_id": "P1", }, "fulfills_commitment": True}]})


def _robot(answers):
    gw = ModelGateway(FakeModel(responder=scripted_responses(answers)))
    gw.answer = "LEAN"
    rt = build_runtimes(SB04, CONFIGS, gateway=gw, npc_gateway=ModelGateway(FakeModel()), pulse=PULSE)["robot_r"]
    return rt, Scene(observer="robot_r", pose={"x": 15.0, "y": 0.0, "z": 10.0, "yaw_rad": 0.0})


def _turn(rt, packet, accept_all=True):
    job = rt.observe(packet)
    assert job is not None
    requests = asyncio.run(rt.decide(job))
    if accept_all:
        accept(rt, requests)
    return job, requests


def _leads(rt):
    return [c for c in rt.memory.open_commitments() if c["content"]["text"] == LEAD_PROMISE]


def test_an_accepted_invitation_with_no_walk_is_an_open_promise_shown_until_kept():
    rt, s = _robot([INVITE_NO_WALK, ANSWER])
    _, requests = _turn(rt, s.see(X, 15, 8.5).hear(X, "Could you show me the demo?").packet())
    assert [r["action"] for r in requests] == ["SPEAK", "GESTURE"]           # no move: the owner's case
    leads = _leads(rt)
    assert len(leads) == 1 and leads[0]["audience_present"] == [X]
    job = rt.observe(s.see(X, 15, 8.5).hear(X, "OK, I'm following.").packet())
    commitments = job.assembled.prompt.split("## COMMITMENTS\n", 1)[1].split("\n\n", 1)[0]
    assert f"to P1: {LEAD_PROMISE}" in commitments, commitments
    # Answering them is not leading them: the Demo-style "answering keeps a promise" leaves it open.
    accept(rt, asyncio.run(rt.decide(job)))
    assert len(_leads(rt)) == 1


def test_a_refused_invitation_promises_nothing():
    rt, s = _robot([INVITE_NO_WALK])
    _, requests = _turn(rt, s.see(X, 15, 8.5).hear(X, "Could you show me the demo?").packet(), accept_all=False)
    for r in requests:
        refuse(rt, r, "CAPABILITY_DENIED")
    assert _leads(rt) == []


def test_walking_with_them_keeps_the_promise():
    rt, s = _robot([INVITE_NO_WALK, INVITE_AND_WALK])
    _turn(rt, s.see(X, 15, 8.5).hear(X, "Could you show me the demo?").packet())
    assert len(_leads(rt)) == 1
    _turn(rt, s.see(X, 15, 8.5).hear(X, "Shall we go?").packet())
    assert rt.escort is not None and _leads(rt) == []
    states = [c["content"]["commitment_state"] for c in rt.memory.items
              if c["store"] == "COMMITMENTS_AND_REFUSALS" and c["content"]["text"] == LEAD_PROMISE]
    assert states == ["FULFILLED"]


def test_saying_it_wont_releases_the_promise():
    rt, s = _robot([INVITE_NO_WALK, DECLINE])
    _turn(rt, s.see(X, 15, 8.5).hear(X, "Could you show me the demo?").packet())
    _turn(rt, s.see(X, 15, 8.5).hear(X, "Are we going?").packet())
    assert _leads(rt) == []
    states = [c["content"]["commitment_state"] for c in rt.memory.items
              if c["store"] == "COMMITMENTS_AND_REFUSALS" and c["content"]["text"] == LEAD_PROMISE]
    assert states == ["RELEASED"]


def test_one_promise_to_lead_per_person_and_none_when_it_walks_at_once():
    rt, s = _robot([INVITE_NO_WALK, INVITE_NO_WALK])
    _turn(rt, s.see(X, 15, 8.5).hear(X, "Could you show me the demo?").packet())
    _turn(rt, s.see(X, 15, 8.5).hear(X, "Hello?").packet())
    assert len(_leads(rt)) == 1
    rt2, s2 = _robot([INVITE_AND_WALK])
    _turn(rt2, s2.see(X, 15, 8.5).hear(X, "Could you show me the demo?").packet())
    assert rt2.escort is not None and _leads(rt2) == []


def test_a_goodbye_ends_the_promise_with_the_conversation():
    rt, s = _robot([INVITE_NO_WALK, json.dumps({"actions": [
        {"action": "SPEAK", "args": {"text": "You're welcome. Enjoy the expo!", "addressee_id": "P1"}}]})])
    _turn(rt, s.see(X, 15, 8.5).hear(X, "Could you show me the demo?").packet())
    _turn(rt, s.see(X, 15, 8.5).hear(X, "Never mind, thanks. Bye!").packet())
    assert _leads(rt) == []
