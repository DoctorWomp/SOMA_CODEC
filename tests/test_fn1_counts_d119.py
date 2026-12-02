"""D-119 follow-up (owner's live run …233056, 2026-12-01): what the runtime writes so the report can
tell leaving from losing sight of someone, and an escort that stops short is not "arrived".
The report's side: tests/test_run_report.py::test_fn1_counts_agree_in_the_owners_live_run_d119."""

from __future__ import annotations

import asyncio

from range_service.agents.gateway import FakeModel, ModelGateway, scripted_responses

from .agent_helpers import accept
from .test_escort import DEST, GO, STAY, _answer, _say
from .test_pulse import P, _in_conversation, robot, run


def test_the_runtime_logs_why_a_conversation_ended():
    rt = robot()
    s = _in_conversation(rt)
    assert rt.conversation.partner == P
    for _ in range(3):
        run(rt, s.packet())                    # P no longer in its packets: its track is lost
    ends = [e for e in rt.pulse_log if e["event"] == "CONVERSATION_END"]
    assert ends and ends[0]["partner"] == P and ends[0]["why"] == "PARTNER_LEFT"


def test_an_escort_stopped_short_is_not_arrived():
    """Owner's run: Robot R's own TURN_TO (to answer someone else) ended its walk 7 m short of the
    platform, and the pulse log said ESCORT_END ARRIVED."""
    fake = FakeModel()
    rt = robot(ModelGateway(fake))
    s = _in_conversation(rt)
    fake.responder = scripted_responses([_answer(_say("Please follow me, this way."), GO), STAY])
    job = rt.observe(s.see(P, 15, 8.5).hear(P, "Could you please show me the demo?").packet())
    accept(rt, rt.take_presence() + asyncio.run(rt.decide(job)))
    assert rt.travel_to == DEST
    rt.travel_to = None                        # what the world's acceptance of its own TURN_TO does
    run(rt, s.see(P, 15, 8.5).packet())
    end = [e for e in rt.pulse_log if e["event"] == "ESCORT_END"]
    assert end and end[-1]["why"] == "STOPPED"
