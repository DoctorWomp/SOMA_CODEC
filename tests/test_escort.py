"""FN-8 (D-115): guiding is not leaving. No Godot, no model.

Owner's 2026-11-27 run: Visitor X asked to be shown the demo; Robot R answered "Please follow me"
with a beckon and a walk, and FN-1 held that answer six times. Each hold dropped the whole answer,
speech included, so R said nothing to X for about 27 s.

- An invitation to the partner before the move (a SPEAK they could hear with "follow me", "come with
  me", "this way" or "let me show you", or a BECKON at them) opens an escort: the move goes out.
- While the partner follows (within the conversation range, or closing the gap) the escort goes on.
  If they stop following, the agent stops and waits, facing them; if they come, it resumes; after
  a while it says a closing line to them and goes, the move released once the line is accepted (D-66).
- A held FN-1 answer keeps its SPEAK, GESTURE and EXPRESS and drops only the move (like D-110).
"""

from __future__ import annotations

import asyncio
import json

from range_service.agents.gateway import FakeModel, ModelGateway, scripted_responses
from range_service.agents.pulse import is_closing, is_invitation
from range_service.eval.pulse_metrics import _agent as agent_metrics

from .agent_helpers import accept
from .test_pulse import P, Q, _in_conversation, robot, run

DEST = {"x": 26.0, "z": 4.0}
GO = {"action": "MOVE_TO", "args": {"destination": DEST}}
STAY = json.dumps({"actions": [{"action": "WAIT", "args": {"duration_ms": 1000}}]})


def _say(text: str, to: str | None = P) -> dict:
    return {"action": "SPEAK", "args": {"channel": "LOCAL", "text": text, "addressee_id": to}}


def _answer(*actions: dict) -> str:
    return json.dumps({"actions": list(actions)})


def _escorting(first: str):
    fake = FakeModel()
    rt = robot(ModelGateway(fake))
    s = _in_conversation(rt)
    fake.responder = scripted_responses([first, STAY])          # later reviews: no new move
    _, out = run(rt, s.see(P, 15, 8.5).hear(P, "Could you please show me the demo?").packet())
    return rt, s, out


def test_invitation_words():
    for text in ("Please follow me.", "Come with me, it's this way.", "This way, please!", "Let me show you."):
        assert is_invitation(text), text
    for text in ("The demo is on the platform.", "Bye!", "I'll wait here.", "Show me your badge."):
        assert not is_invitation(text), text
    assert not is_closing("Please follow me, this way.")             # an invitation is not a goodbye


def test_offers_to_lead_are_invitations_too():
    """Owner's 2026-12-01 run: "I will lead you to the start of the ramp now." with a walk was held
    (not in the list); the 2026-11-25 run had "I can lead you there now" and "I will lead you to
    the ramp". Whole words only: "take your time" is not "take you"."""
    for text in ("I will lead you to the start of the ramp now.", "I can lead you there now.",
                 "I'll take you to the platform.", "Let me guide you there.", "I'll walk you over.",
                 "Walk with me, it's close.", "Come along, it's this side.", "I'll show you the way."):
        assert is_invitation(text), text
    for text in ("Of course, take your time. I'll be here.", "Thank you for following up.",
                 "The guide is at the desk.", "I can show you on the map."):
        assert not is_invitation(text), text


def test_the_escort_does_not_end_before_the_world_accepted_its_walk():
    """Owner's 2026-12-01 run: an escort started at 31.2 s and ended "arrived" at 31.3 s, 3 m from
    its destination. The next packet came before the world's answer to the walk, so nothing was
    walking yet. Arriving needs the walk to have been accepted first."""
    fake = FakeModel()
    rt = robot(ModelGateway(fake))
    s = _in_conversation(rt)
    fake.responder = scripted_responses([_answer(_say("Please follow me, this way."), GO), STAY])
    job = rt.observe(s.see(P, 15, 8.5).hear(P, "Could you please show me the demo?").packet())
    out = rt.take_presence() + asyncio.run(rt.decide(job))
    assert rt.escort is not None
    run(rt, s.see(P, 15, 8.6).packet(), world_accepts=False)       # the next sample, before the answers
    assert rt.escort is not None and not any(e["event"] == "ESCORT_END" for e in rt.pulse_log)
    accept(rt, out)
    assert rt.travel_to == DEST and rt.escort is not None


def test_an_invitation_before_the_move_opens_an_escort_and_the_move_goes_out():
    rt, _, out = _escorting(_answer(_say("Please follow me, this way."),
                                    {"action": "GESTURE", "args": {"gesture": "BECKON", "target_id": P}}, GO))
    rec = rt.records[-1]
    assert [c["outcome"] for c in rec["model_calls"]] == ["VALID"]        # no FN-1 repair
    assert [r["action"] for r in out if r["action_request_id"] in rec["action_request_ids"]] == ["SPEAK", "GESTURE", "MOVE_TO"]
    assert not any(e["event"] in ("FN1_HELD", "FN1_VIOLATION") for e in rt.pulse_log)
    assert [e["event"] for e in rt.pulse_log if e["event"].startswith("ESCORT")] == ["ESCORT_START"]
    assert rt.escort is not None and rt.escort["partner"] == P


def test_a_beckon_at_the_partner_alone_is_an_invitation():
    rt, _, out = _escorting(_answer({"action": "GESTURE", "args": {"gesture": "BECKON", "target_id": P}}, GO))
    assert "MOVE_TO" in [r["action"] for r in out] and rt.escort is not None


def test_the_invitation_must_reach_the_partner():
    for first in (_answer(_say("Please follow me.", Q), GO),                     # to someone else
                  _answer({"action": "GESTURE", "args": {"gesture": "BECKON", "target_id": Q}}, GO)):
        rt, _, out = _escorting(first)
        assert rt.escort is None, first
        assert "MOVE_TO" not in [r["action"] for r in out]


def test_an_invitation_after_the_move_in_the_same_answer_still_guides():
    """Owner's 2026-11-25 run, read after G4c-1: two of Robot R's six held answers put the walk first
    ("MOVE_TO; SPEAK 'I am heading toward the platform now. Please follow me.'; BECKON"). The actions
    of one answer go out together, so the order is no reason to hold it: the invitation is delivered
    first and the escort opens, with no repair. Before this fix the repair note asked for a goodbye."""
    rt, _, out = _escorting(_answer(GO, _say("I am heading toward the platform now. Please follow me."),
                                    {"action": "GESTURE", "args": {"gesture": "BECKON", "target_id": P}}))
    rec = rt.records[-1]
    assert [c["outcome"] for c in rec["model_calls"]] == ["VALID"]
    assert [r["action"] for r in out if r["action_request_id"] in rec["action_request_ids"]] == ["SPEAK", "MOVE_TO", "GESTURE"]
    assert rt.escort is not None and rt.escort["destination"] == DEST
    assert not any(e["event"] in ("FN1_HELD", "FN1_VIOLATION") for e in rt.pulse_log)


def test_an_invitation_with_a_travel_activity_and_no_move_is_not_held():
    """The same run's other held answers: "Please follow me" and a beckon with a TRAVEL_TO activity
    and no move yet. Nothing walks away, so nothing is held (no repair, no FN1_HELD)."""
    answer = json.dumps({"actions": [_say("I can lead you there now. Please follow me."),
                                     {"action": "GESTURE", "args": {"gesture": "BECKON", "target_id": P}}],
                         "activity": {"kind": "TRAVEL_TO"}})
    rt, _, out = _escorting(answer)
    rec = rt.records[-1]
    assert [c["outcome"] for c in rec["model_calls"]] == ["VALID"] and rec["fallback"] is None
    assert [r["action"] for r in out if r["action_request_id"] in rec["action_request_ids"]] == ["SPEAK", "GESTURE"]


def test_a_move_without_any_invitation_is_still_held_and_the_repair_offers_guiding():
    rt, _, out = _escorting(_answer(GO, _say("The demo is on the platform.")))
    assert rt.escort is None and "MOVE_TO" not in [r["action"] for r in out]
    note = rt.records[-1]["model_calls"][0]["error"]
    assert "invite them to come along" in note and "Excuse me" in note    # a guide is not told to say goodbye only


def _walk(rt, s, partner_at, n=1, robot_at=None):
    outs = []
    for _ in range(n):
        if robot_at is not None:
            s.pose.update({"x": robot_at[0], "z": robot_at[1]})
        _, out = run(rt, s.see(P, *partner_at).packet())
        outs += out
    return outs


def test_a_partner_who_follows_keeps_the_escort_going():
    rt, s, _ = _escorting(_answer(_say("Please follow me, this way."), GO))
    x = 15.0
    for _ in range(60):                                                 # 6 s, both walking east
        x += 0.1
        out = _walk(rt, s, (x - 1.0, 9.5), robot_at=(x, 9.0))
        assert not any(r["action"] in ("TURN_TO", "SPEAK") for r in out)
    assert rt.escort is not None and rt.escort["state"] == "FOLLOWING"
    assert not any(e["event"] == "ESCORT_WAIT" for e in rt.pulse_log)


def test_a_partner_who_stays_put_gets_a_wait_then_a_closing_line_and_the_move_waits_for_it():
    rt, s, _ = _escorting(_answer(_say("Please follow me, this way."), GO))
    x, sent = 15.0, []
    for _ in range(80):                                                 # robot walks away, P stays at (15, 8.5)
        if not any(r["action"] == "TURN_TO" for r in sent):
            x += 0.1
        sent += _walk(rt, s, (15.0, 8.5), robot_at=(x, 9.0))
    events = [e["event"] for e in rt.pulse_log if e["event"].startswith("ESCORT")]
    assert events[:2] == ["ESCORT_START", "ESCORT_WAIT"]
    assert [r["action"] for r in sent].count("TURN_TO") == 1             # it stops by turning to face them
    wait_at = next(e["at_ms"] for e in rt.pulse_log if e["event"] == "ESCORT_WAIT")
    start_at = next(e["at_ms"] for e in rt.pulse_log if e["event"] == "ESCORT_START")
    assert 6000 <= wait_at - start_at <= 7500        # out of range at about 3.5 s, then 3 s not following
    # Then after 10 s of waiting: a closing line to the partner, and the move only once it is accepted.
    for _ in range(110):
        sent += _walk(rt, s, (15.0, 8.5), robot_at=(x, 9.0))
    closing = [r for r in sent if r["action"] == "SPEAK"]
    assert len(closing) == 1 and closing[0]["args"]["addressee_id"] == P and is_closing(closing[0]["args"]["text"])
    assert "ESCORT_CLOSE" in [e["event"] for e in rt.pulse_log]
    moves_after = [r for r in sent[sent.index(closing[0]):] if r["action"] == "MOVE_TO"]
    assert moves_after and moves_after[0]["args"]["destination"] == DEST
    assert rt.escort is None and rt.conversation.partner is None       # said goodbye: the conversation is over
    assert not any(e["event"] in ("FN1_HELD", "FN1_VIOLATION") for e in rt.pulse_log)


def test_a_partner_who_comes_again_resumes_the_escort():
    rt, s, _ = _escorting(_answer(_say("Please follow me, this way."), GO))
    x, sent = 15.0, []
    for _ in range(90):
        if not any(r["action"] == "TURN_TO" for r in sent):
            x += 0.1
        sent += _walk(rt, s, (15.0, 8.5), robot_at=(x, 9.0))
    assert "ESCORT_WAIT" in [e["event"] for e in rt.pulse_log]
    px = 15.0
    for _ in range(20):                                                 # P walks toward the robot
        px += 0.15
        sent += _walk(rt, s, (px, 8.8), robot_at=(x, 9.0))
    assert "ESCORT_RESUME" in [e["event"] for e in rt.pulse_log]
    resumed = [r for r in sent if r["action"] == "MOVE_TO"]
    assert resumed and resumed[-1]["args"]["destination"] == DEST


def test_a_held_answer_keeps_its_words_and_drops_only_the_move():
    """FN-8: before, a held answer became LOOK_AT + WAIT and the robot went silent."""
    fake = FakeModel()
    rt = robot(ModelGateway(fake))
    s = _in_conversation(rt)
    away = {"action": "MOVE_TO", "args": {"destination": {"x": 2.0, "z": 2.0}}}
    lead = _answer(_say("The demo is up on the platform."),
                   {"action": "GESTURE", "args": {"gesture": "POINT", "target_id": P}}, away)
    fake.responder = scripted_responses([lead, lead])
    _, out = run(rt, s.see(P, 15, 8.5).hear(P, "Where is the demo?").packet())
    rec = rt.records[-1]
    sent = [r["action"] for r in out if r["action_request_id"] in rec["action_request_ids"]]
    assert rec["fallback"] == {"action": "WAIT", "reason": "FN1_HELD"}
    assert "SPEAK" in sent and "GESTURE" in sent and "MOVE_TO" not in sent
    speak = next(r for r in out if r["action"] == "SPEAK")
    assert speak["args"]["text"] == "The demo is up on the platform."
    held = next(e for e in rt.pulse_log if e["event"] == "FN1_HELD")
    assert held["how"] == "move dropped after one repair; kept SPEAK, GESTURE"


def test_escorts_are_counted_apart_never_as_violations():
    rt, s, _ = _escorting(_answer(_say("Please follow me, this way."), GO))
    for _ in range(50):
        _walk(rt, s, (15.0, 8.5), robot_at=(20.0, 9.0))             # 5 m away, not coming
    m = agent_metrics(rt.pulse_log, 60_000)
    assert m["fn1_violations"] == 0 and m["fn1_held"] == 0
    assert m["escorts"] == {"started": 1, "waited": 1, "resumed": 0, "closed": 0}


def test_the_demo_policy_guides_when_asked_to_be_shown():
    from range_service.agents.policy_demo import RobotDemoPolicy

    rt = robot()
    rt.places = {"platform_top": {"x": 26.0, "z": 4.0}}
    s = _in_conversation(rt)
    rt.observe(s.see(P, 15, 8.5).hear(P, "Could you please show me the demo?").packet())
    props = RobotDemoPolicy().decide(rt, ["ADDRESSED_SPEECH"])
    assert [p.action for p in props] == ["SPEAK", "GESTURE", "MOVE_TO"]
    assert is_invitation(props[0].args["text"]) and props[1].args == {"gesture": "BECKON", "target_id": P}
    assert props[2].args == {"destination": {"x": 26.0, "z": 4.0}}
    # Not asked to be shown: the usual answer, no move.
    rt2 = robot()
    rt2.places = {"platform_top": {"x": 26.0, "z": 4.0}}
    s2 = _in_conversation(rt2)
    rt2.observe(s2.see(P, 15, 8.5).hear(P, "Where is the demo?").packet())
    assert "MOVE_TO" not in [p.action for p in RobotDemoPolicy().decide(rt2, ["ADDRESSED_SPEECH"])]
    accept  # noqa: B018 (imported for the helpers' side effects in other tests)
