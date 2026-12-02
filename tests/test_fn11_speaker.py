"""FN-11 (G4c-2, D-123): Robot R's prompt names who spoke, and says plainly when it is not the
current partner. Owner's 2026-12-01 runs: Visitor Y asked "Where is the cafe?" while Robot R talked
with Visitor X, the trigger said only "addressed speech", and Robot R answered Visitor X.
No Godot, no real model."""

from __future__ import annotations

import asyncio

from range_service.agents.context import BUDGETS
from range_service.agents.factory import build_runtimes
from range_service.agents.gateway import FakeModel, ModelGateway
from tests.agent_helpers import CONFIGS, Scene, accept

SB04 = CONFIGS.items["scenarios"]["SB04_POLITE_BID"]
PULSE = CONFIGS.items["pulse"]["pulse"]
X, Y = "anon_xxxxxxxxx1", "anon_yyyyyyyyy2"


def _robot_lean():
    gw = ModelGateway(FakeModel())
    gw.answer = "LEAN"
    rts = build_runtimes(SB04, CONFIGS, gateway=gw, npc_gateway=ModelGateway(FakeModel()), pulse=PULSE)
    return rts["robot_r"], gw


def _decide(r, job):
    return accept(r, asyncio.run(r.decide(job)) if job.proposals is None else r.decide_now(job))


def _decision_section(prompt: str) -> str:
    return prompt.split("## DECISION\n", 1)[1]


def test_a_second_person_asking_mid_conversation_is_named_and_the_partner_too():
    r, gw = _robot_lean()
    s = Scene(observer="robot_r", pose={"x": 15.0, "y": 0.0, "z": 10.0, "yaw_rad": 0.0})
    _decide(r, r.observe(s.see(X, 15, 8.5).see(Y, 17, 9).hear(X, "Hi! Can you tell me about the demo?").packet()))
    assert r.conversation.partner == X
    job = r.observe(s.see(X, 15, 8.5).see(Y, 17, 9).hear(Y, "Where is the cafe?", x=17, z=9).packet())
    assert job is not None and "ADDRESSED_SPEECH" in job.triggers
    decision = _decision_section(job.assembled.prompt)
    assert "P2 spoke to you; you are talking with P1" in decision, decision
    assert "addressed speech" not in decision
    assert job.assembled.record["sections"][-1]["tokens"] <= BUDGETS["FOCAL"]["DECISION"]


def test_the_partner_speaking_is_named_without_a_mismatch_note():
    r, gw = _robot_lean()
    s = Scene(observer="robot_r", pose={"x": 15.0, "y": 0.0, "z": 10.0, "yaw_rad": 0.0})
    _decide(r, r.observe(s.see(X, 15, 8.5).hear(X, "Hi!").packet()))
    job = r.observe(s.see(X, 15, 8.5).hear(X, "Does it start soon?").packet())
    decision = _decision_section(job.assembled.prompt)
    assert "because: P1 spoke to you" in decision and "you are talking with" not in decision


def test_a_voice_it_cannot_place_is_said_so():
    r, gw = _robot_lean()
    s = Scene(observer="robot_r", pose={"x": 15.0, "y": 0.0, "z": 10.0, "yaw_rad": 0.0})
    job = r.observe(s.hear(None, "Hello? Anyone there?").packet())
    assert "someone you cannot see spoke to you" in _decision_section(job.assembled.prompt)


def test_speakers_queued_while_a_decision_is_pending_are_kept():
    r, gw = _robot_lean()
    s = Scene(observer="robot_r", pose={"x": 15.0, "y": 0.0, "z": 10.0, "yaw_rad": 0.0})
    first = r.observe(s.see(X, 15, 8.5).see(Y, 17, 9).hear(X, "Hi!").packet())
    r.pending = True                                    # a model call in flight
    assert r.observe(s.see(X, 15, 8.5).see(Y, 17, 9).hear(Y, "Excuse me, where are the chairs?", x=17, z=9).packet()) is None
    r.pending = False
    _decide(r, first)
    job = r.observe(s.see(X, 15, 8.5).see(Y, 17, 9).packet())
    assert job is not None
    assert "P2 spoke to you; you are talking with P1" in _decision_section(job.assembled.prompt)
