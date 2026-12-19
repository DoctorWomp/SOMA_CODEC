"""G5b Part D (D-164): conversational continuity with an established partner, opt-in on A0.

``--continuity partner`` keeps the partner's words briefly; ``off`` (the default) is the control, G5a's
one-decision A0 (D-140). Counting an exchange (D-139) and keeping the words are tested separately. The
review's cases: a two-turn follow-up, a partner talking to someone else, a rear broadcast, a lookalike
return and an interaction boundary.
"""

from __future__ import annotations

import json
import math

import pytest

from range_service.agents.gateway import FakeModel, ModelGateway
from range_service.agents.runtime import AgentRuntime
from range_service.eval.runner import RunError, RunOptions, check_options

from .agent_helpers import CONFIGS, Scene
from .test_pulse import AREA, CFG, P, Q, run

FIRST = "Is the demo on the platform?"
SECOND = "And how long does it take?"


def robot(continuity: str, senses: str = "A0") -> tuple[FakeModel, AgentRuntime]:
    from range_service import expressions as expression_rules
    from range_service.agents.factory import public_persona

    fake = FakeModel()
    body = CONFIGS.items["bodies"]["wheeled_humanoid"]
    rt = AgentRuntime("robot_r", persona=public_persona(CONFIGS.items["personas"]["robot_r"]), body=body,
                      directive="Help visitors.", expressions=expression_rules.available(body, CONFIGS.items["expressions"]),
                      setting=[], task="Help visitors.", focal=True, controller="LLM_AGENT", gateway=ModelGateway(fake),
                      pulse=CFG, seed=7, post={"x": 15.0, "z": 10.0}, post_duty=True, survey_area=AREA,
                      places={"platform_top": {"x": 26.0, "z": 4.0}}, senses=senses, continuity=continuity)
    return fake, rt


def _talking(continuity: str):
    """Robot R answers P (so P is its partner), then P asks FIRST while it faces them."""
    fake, rt = robot(continuity)
    s = Scene()
    run(rt, s.see(P, 15, 8.5).packet())
    run(rt, s.see(P, 15, 8.5).hear_honest(P, "Hi! Can you help me?").packet())
    assert rt.conversation.partner == P
    run(rt, s.see(P, 15, 8.5).hear_honest(P, FIRST).packet())
    return fake, rt, s


def _decision(prompt: str) -> str:
    return prompt.split("## DECISION", 1)[1]


@pytest.mark.parametrize("arm", ["OFF", "PARTNER"])
def test_two_turn_follow_up(arm):
    fake, rt, s = _talking(arm)
    turns = rt.conversation.turns
    for _ in range(10):
        run(rt, s.see(P, 15, 8.5).packet())
    run(rt, s.see(P, 15, 8.5).hear_honest(P, SECOND).packet())
    decision = _decision(fake.calls[-1].prompt)
    assert SECOND in decision                                           # the new line: both arms (D-140)
    assert rt.conversation.turns == turns + 1                           # counting an exchange: the same in both arms
    if arm == "OFF":
        assert FIRST not in fake.calls[-1].prompt                       # the control: one decision only
    else:
        kept = decision.split("Kept briefly from your conversation partner", 1)[1]
        assert FIRST in kept and "you were facing them, no one else speaking" in kept and "kept until" in kept
        assert "whether they faced you is not known" in kept
        assert "never repeat them to anyone else" in decision
    assert not any(FIRST in json.dumps(m) for m in rt.memory.items)    # never memory, either arm
    assert all(FIRST not in t.text for t in rt.ws.turns)


def test_a_partner_talking_to_someone_else_is_not_kept():
    fake, rt, s = _talking("PARTNER")
    run(rt, s.see(P, 15, 8.5).see(Q, 16, 8.6).hear_honest(Q, "Excuse me, is this the queue?", x=16, z=8.6).packet())
    run(rt, s.see(P, 15, 8.5).see(Q, 16, 8.6).hear_honest(P, "Yes, it is.").packet())
    last = rt.continuity.log[-1]
    assert last == {"event": "NOT_KEPT", "at_ms": last["at_ms"], "track": P, "reason": "COMPETING_SPEAKER"}
    s.pose["yaw_rad"] = math.pi                                          # it turns away; P talks on
    for _ in range(40):
        run(rt, s.see(P, 15, 8.5).packet())
    run(rt, s.see(P, 15, 8.5).hear_honest(P, "Hey, over there!", bearing=math.pi).packet())
    assert rt.continuity.log[-1]["reason"] == "NOT_FACING"              # facing is required (and no lines kept on it alone)
    assert [k.text for k in rt.continuity.kept] == [FIRST]


def test_a_rear_broadcast_still_reaches_exactly_one_decision():
    for arm in ("OFF", "PARTNER"):
        fake, rt, s = _talking(arm)
        before = len(fake.calls)
        run(rt, s.see(P, 15, 8.5).hear_honest(None, "Attention please, the hall closes soon", bearing=3.0, quality=0.6).packet())
        holding = [c for c in fake.calls[before:] if "the hall closes soon" in c.prompt]
        for _ in range(30):
            run(rt, s.see(P, 15, 8.5).packet())
        run(rt, s.see(P, 15, 8.5).wave(P, 15, 8.5).packet())
        holding = [c for c in fake.calls[before:] if "the hall closes soon" in c.prompt]
        assert len(holding) == 1, arm                                    # the next decision only, in both arms
        if arm == "PARTNER":
            assert rt.continuity.log[-1]["reason"] in ("NOT_THE_PARTNER",) or \
                any(e.get("reason") == "NOT_THE_PARTNER" for e in rt.continuity.log)


def test_a_lookalike_return_clears_and_is_not_kept():
    fake, rt, s = _talking("PARTNER")
    assert rt.continuity.kept
    for _ in range(3):                                                   # P leaves view: identity no longer certain
        run(rt, s.packet())
    assert not rt.continuity.kept and rt.continuity.log[-1] == {
        "event": "CLEARED", "at_ms": rt.continuity.log[-1]["at_ms"], "reason": "IDENTITY_UNCERTAIN", "lines": 1}
    lookalike = "anon_llllllllll"                                       # someone like them, a new track
    run(rt, s.see(lookalike, 15, 8.5).hear_honest(lookalike, "It's me again, the demo?").packet())
    assert not rt.continuity.kept
    # The old track back (re-associated by where and when): held as possibly someone else, not kept.
    run(rt, s.see(P, 15, 8.5).packet())
    rt.ws.tracks[P].identity_held = True
    rt.conversation.partner = P
    run(rt, s.see(P, 15, 8.5).hear_honest(P, "Me again.").packet())
    assert not rt.continuity.kept


def test_an_interaction_boundary_clears_the_kept_words():
    fake, rt, s = _talking("PARTNER")
    assert rt.continuity.kept
    rt._end_conversation("FAREWELL")
    assert rt.continuity.log[-1]["reason"] == "INTERACTION_END" and not rt.continuity.kept
    run(rt, s.see(P, 15, 8.5).wave(P, 15, 8.5).packet())
    assert all(FIRST not in c.prompt for c in fake.calls[-1:])


def test_a_kept_turn_times_out():
    fake, rt, s = _talking("PARTNER")
    for _ in range(int(rt.continuity.cfg["ttl_ms"] / 100) + 5):          # 20 s with P in view, silent
        run(rt, s.see(P, 15, 8.5).packet())
    assert not rt.continuity.kept
    assert any(e["event"] == "CLEARED" and e["reason"] in ("TIMEOUT", "INTERACTION_END") for e in rt.continuity.log)


def test_off_and_ao_keep_nothing_and_the_option_needs_a0():
    _, rt = robot("PARTNER", senses="AO")
    assert not rt.continuity.enabled                                     # AO: the oracle already keeps lines to it
    with pytest.raises(RunError, match="--senses a0"):
        check_options(RunOptions("SB12_HUMAN_VISITOR", "godot", continuity="PARTNER"), CONFIGS)
    with pytest.raises(ValueError):
        robot("SOMETIMES")


# ---------- the Windows review (D-168): simultaneous voices, either order ----------

MARK = "Synthetic marker 5279"


def _tie(order: str, competitor: str | None):
    """P (the partner) and a competitor speak in one packet, the same onset; ``order`` puts either first."""
    fake, rt, s = _talking("PARTNER")
    s.see(P, 15, 8.5).see(Q, 16, 8.6)
    if order == "partner-first":
        s.hear_honest(P, MARK)
    if competitor == "placed":
        s.hear_honest(Q, "Another voice", x=16, z=8.6)
    elif competitor == "unplaced":
        s.hear_honest(None, "Another voice", bearing=2.5, quality=0.6)
    if order == "other-first":
        s.hear_honest(P, MARK)
    packet = s.packet()
    run(rt, packet)
    return rt


@pytest.mark.parametrize("order", ["partner-first", "other-first"])
@pytest.mark.parametrize("competitor", ["placed", "unplaced"])
def test_a_simultaneous_competitor_blocks_keeping_in_either_order(order, competitor):
    rt = _tie(order, competitor)
    assert MARK not in [k.text for k in rt.continuity.kept]
    assert any(e.get("reason") == "COMPETING_SPEAKER" for e in rt.continuity.log)


def test_alone_the_partner_is_kept_the_positive_control():
    rt = _tie("partner-first", None)
    assert MARK in [k.text for k in rt.continuity.kept]


@pytest.mark.parametrize("gap_packets,kept", [(29, False), (31, True)])      # 2.9 s and 3.1 s after Q spoke
def test_the_three_second_competing_boundary(gap_packets, kept):
    fake, rt, s = _talking("PARTNER")
    run(rt, s.see(P, 15, 8.5).see(Q, 16, 8.6).hear_honest(Q, "Another voice", x=16, z=8.6).packet())
    for _ in range(gap_packets - 1):
        run(rt, s.see(P, 15, 8.5).see(Q, 16, 8.6).packet())
    run(rt, s.see(P, 15, 8.5).see(Q, 16, 8.6).hear_honest(P, MARK).packet())
    assert (MARK in [k.text for k in rt.continuity.kept]) is kept


def test_a_partner_switch_never_carries_their_words_to_someone_else():
    fake, rt, s = _talking("PARTNER")
    assert [k.text for k in rt.continuity.kept] == [FIRST]
    rt._end_conversation("FAREWELL")
    rt._start_conversation(Q, None)                                      # now talking with Q
    for _ in range(5):
        run(rt, s.see(P, 15, 8.5).see(Q, 16, 8.6).packet())
    run(rt, s.see(Q, 16, 8.6).hear_honest(Q, "Can you help me?", x=16, z=8.6).packet())
    assert all(FIRST not in c.prompt for c in fake.calls[-1:])
    assert not rt.continuity.kept
