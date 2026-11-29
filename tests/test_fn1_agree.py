"""The FN-1 counts agree for every agent (D-119; the owner's 2026-11-27 runs: the report said Visitor X
had 4 departures mid-conversation, the pulse log 0 violations and 2 held). No Godot, no model.

Each case runs the runtime on scripted packets, turns what it sent and the world accepted into a
journal (speech, moves, each avatar's positions), and runs the report on that journal: the report's
departures must equal the runtime's FN1_DEPARTURE events, and its departures without a goodbye the
runtime's FN1_VIOLATION events (always 0: the runtime holds those).

Found: (1) a partner standing behind the agent, out of its field of view but 1.5 m away, was "no
longer in the conversation" for the runtime (it required seeing them), so walking away without a
word was allowed, while the report (by distance) counted a departure without a goodbye. A partner
behind you is still there: the runtime now uses its own estimate of where they are while it still
tracks them. (2) After an agent said goodbye and left, the report counted each later MOVE_TO as
another departure; the runtime counts one. A conversation the agent left with a goodbye is over.
"""

from __future__ import annotations

import json

from range_service.agents.gateway import FakeModel, ModelGateway, scripted_responses
from range_service.eval.pulse_metrics import _agent as agent_metrics
from range_service.eval.run_report import run_report

from .agent_helpers import accept
from .test_pulse import P, Q, Scene, robot, run

WAIT = json.dumps({"actions": [{"action": "WAIT", "args": {"duration_ms": 1000}}]})
AWAY = {"action": "MOVE_TO", "args": {"destination": {"x": 22.0, "z": 16.0}}}
FURTHER = {"action": "MOVE_TO", "args": {"destination": {"x": 24.0, "z": 18.0}}}


def _answer(*actions: dict) -> str:
    return json.dumps({"actions": list(actions)})


def _say(text: str, to: str | None = P) -> dict:
    return {"action": "SPEAK", "args": {"channel": "LOCAL", "text": text, "addressee_id": to}}


class World:
    """Plays one agent's packets and records what the world accepted as a journal."""

    def __init__(self, answers: list[str]) -> None:
        self.fake = FakeModel()
        self.rt = robot(ModelGateway(self.fake))
        self.fake.responder = scripted_responses(answers)
        self.s = Scene()
        self.journal: list[dict] = []
        self.partner_at = (15.0, 8.5)

    def step(self, hear: str | None = None, validity: str = "OBSERVED", wave_from_q: bool = False) -> list[dict]:
        s = self.s
        t = s.ms
        s.see(P, *self.partner_at, validity=validity)
        if wave_from_q:
            s.see(Q, 18.0, 12.0).wave(Q, 18.0, 12.0)           # someone else waves: a new decision
        if validity != "OBSERVED":
            s._items[-1]["validity_reason"] = "LEFT_FIELD_OF_VIEW"
        if hear is not None:
            s.hear(P, hear, x=self.partner_at[0], z=self.partner_at[1])
            self.journal.append({"kind": "SPEECH_EMITTED", "sim_time_ms": t, "actor_id": "visitor_x",
                                 "payload": {"avatar_id": "visitor_x", "addressee_id": "robot_r", "text": hear, "channel": "LOCAL"}})
        for who, (x, z) in (("robot_r", (s.pose["x"], s.pose["z"])), ("visitor_x", self.partner_at)):
            self.journal.append({"kind": "OBSERVATION_DELIVERED", "sim_time_ms": t, "actor_id": who,
                                 "payload": {"observer_id": who, "sim_time_ms": t, "observer_pose": {"x": x, "z": z, "yaw_rad": 0.0}}})
        _, out = run(self.rt, s.packet(), world_accepts=False)
        for r in out:
            accept(self.rt, [r])
            args = r["args"]
            if r["action"] == "SPEAK":
                to = "visitor_x" if args.get("addressee_id") == P else args.get("addressee_id")
                self.journal.append({"kind": "SPEECH_EMITTED", "sim_time_ms": t, "actor_id": "robot_r",
                                     "payload": {"avatar_id": "robot_r", "addressee_id": to, "text": args["text"], "channel": "LOCAL"}})
            self.journal.append({"kind": "ACTION_RESOLVED", "sim_time_ms": t, "actor_id": "robot_r",
                                 "payload": {"request": dict(r), "result": {"action_request_id": r["action_request_id"],
                                                                            "agent_id": "robot_r", "accepted": True, "reason_code": "OK"}}})
        return out

    def counts(self, tmp_path) -> tuple[dict, dict]:
        (tmp_path / "sidecar").mkdir(exist_ok=True)
        (tmp_path / "viewer").mkdir(exist_ok=True)
        (tmp_path / "viewer" / "truth_tracks.json").write_text(json.dumps({"robot_r": {P: "visitor_x"}}), encoding="utf-8")
        report = run_report(tmp_path, self.journal, ["robot_r"])["robot_r"]["fn1"]
        pulse = agent_metrics(self.rt.pulse_log, 60_000)
        return report, pulse


def _talking(w: World) -> None:
    w.step()
    w.step(hear="Hi! Where is the demo?")


def _agree(report: dict, pulse: dict) -> None:
    assert report["departures_mid_conversation"] == pulse["fn1_departures"], (report, pulse)
    assert report["without_goodbye"] == pulse["fn1_violations"] == 0, (report, pulse)


def test_a_partner_behind_the_agent_is_still_in_the_conversation(tmp_path):
    """(1) The partner stands 1.5 m away but behind the agent (out of view, still tracked): walking
    away without a word is held, as the report would count it as a departure without a goodbye."""
    w = World([WAIT, _answer(_say("The demo is on the platform.")), _answer(AWAY), _answer(AWAY)])
    _talking(w)
    assert not any(e["event"] == "FN1_HELD" for e in w.rt.pulse_log)
    out = w.step(hear="And is it open today?", validity="MISSING")   # it heard them; they are behind it
    assert "MOVE_TO" not in [r["action"] for r in out]
    assert any(e["event"] == "FN1_HELD" for e in w.rt.pulse_log)
    report, pulse = w.counts(tmp_path)
    _agree(report, pulse)
    assert report["departures_mid_conversation"] == 0


def test_after_a_goodbye_and_leaving_later_moves_are_not_more_departures(tmp_path):
    """(2) The SB-04 beat: "Great, thanks. Bye!" said by the agent, then a move; later answers move on
    while the partner is still near. One departure, with a goodbye, on both sides."""
    w = World([WAIT, _answer(_say("Glad to help.")), _answer(_say("Thanks, bye!"), AWAY), _answer(FURTHER), _answer(FURTHER)])
    _talking(w)
    w.step(hear="Anything else?")
    for _ in range(3):
        w.step()                                         # the closing line was accepted: the move is released
    for _ in range(2):
        w.step(wave_from_q=True)                         # later decisions move on; the partner is still near
        w.step()
    report, pulse = w.counts(tmp_path)
    _agree(report, pulse)
    assert report["departures_mid_conversation"] == 1 and report["with_goodbye_first"] == 1
