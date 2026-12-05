"""G5a C5 (owner's run sb12_human_visitor_4212_20261205-004611): the live viewer feed DIFFERED from the
one rebuilt from the run's logs.

Reproduced: a presence request queued outside an observation (the escort's walk, queued when the world
accepts its closing line: ``on_result`` → ``_escort_result`` → ``_presence_queue``) is in the pulse log
before it is sent. The sidecar polls the log for the live feed right after the result, so the live
record lacks the ``request_id`` that ``take_presence`` adds at the next observation; ``pulse.jsonl`` at
the end has it. The live feed now takes only settled events: none still waiting to be sent."""

from __future__ import annotations

import asyncio
import json

from range_service.agents.gateway import FakeModel, ModelGateway, scripted_responses
from range_service.viewer import feed

from .test_pulse import P, _in_conversation, robot

DEST = {"x": 26.0, "z": 4.0}
GO = {"action": "MOVE_TO", "args": {"destination": DEST}}
STAY = json.dumps({"actions": [{"action": "WAIT", "args": {"duration_ms": 1000}}]})
INVITE = json.dumps({"actions": [{"action": "SPEAK", "args": {"channel": "LOCAL", "text": "Please follow me, this way.",
                                                                "addressee_id": P}}, GO]})


class _Sidecar:
    """The sidecar's order of work for one runtime, with a live feed polled where the sidecar polls it:
    after each observation is handled and after each result."""

    def __init__(self, rt):
        self.rt = rt
        self.live = feed.LiveFeed.__new__(feed.LiveFeed)          # no files: only the builder and the polling
        self.live.builder = feed.FeedBuilder()
        self.live._pulse_done, self.live._delivery_done, self.live._decision_ticks = {}, {}, {}
        self.records: list[dict] = []
        self.tick = 0

    def poll(self):
        self.live.poll_logs({self.rt.agent_id: self.rt})
        obs, _ = self.live.builder.take()
        self.records += obs

    def packet(self, packet):
        job = self.rt.observe(packet)
        out = self.rt.take_presence()
        if job is not None:
            out += asyncio.run(self.rt.decide(job)) if job.proposals is None else self.rt.decide_now(job)
        self.poll()
        for request in out:                                  # the world accepts each one, one message at a time
            self.tick += 1
            self.rt.on_result({"schema_version": "1.0", "action_request_id": request["action_request_id"],
                               "agent_id": self.rt.agent_id, "accepted": True, "executed": True, "reason_code": "OK",
                               "resulting_event_ids": [], "resolved_at_tick_id": self.rt.ws.tick + 1})
            self.poll()
        return out


def test_the_live_pulse_lane_matches_the_rebuilt_one_after_an_escort_closes():
    fake = FakeModel()
    rt = robot(ModelGateway(fake))
    s = _in_conversation(rt)
    fake.responder = scripted_responses([INVITE, STAY])
    side = _Sidecar(rt)
    side.packet(s.see(P, 15, 8.5).hear(P, "Could you please show me the demo?").packet())
    x = 15.0
    sent = []
    for _ in range(200):                                     # the robot walks away; P stays: wait, then close and go
        if not any(r["action"] == "TURN_TO" for r in sent):
            x += 0.1
        s.pose.update({"x": x, "z": 9.0})
        sent += side.packet(s.see(P, 15.0, 8.5).packet())
    events = [e["event"] for e in rt.pulse_log]
    assert "ESCORT_CLOSE" in events and "ESCORT_GO" in events, events      # the path the owner's run took
    side.poll()
    rebuilt = feed.FeedBuilder()
    for event in rt.pulse_log:
        rebuilt.pulse(rt.agent_id, event)
    replay, _ = rebuilt.take()
    live = [r for r in side.records if r["lane"] == "pulse"]
    go_live = [r["data"] for r in live if r["data"]["event"] == "ESCORT_GO"]
    assert go_live and all("request_id" in d for d in go_live), go_live
    assert feed.compare(live, replay)["match"], feed.compare(live, replay)
