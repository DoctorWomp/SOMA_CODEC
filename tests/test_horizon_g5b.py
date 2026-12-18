"""G5b (D-155 to D-158): L0 ANCHOR, L8 TRAIL, the cut, formed_in and replay, on synthetic packets."""

from __future__ import annotations

import copy
import json

from range_service.configs import load_and_check
from range_service.horizon.anchor import Anchor, zone_at
from range_service.horizon.observer import HorizonObserver
from range_service.horizon.replay import compare, perturb, replay_concurrent, replay_observer
from range_service.horizon.trail import Trail

CS, _ = load_and_check()
WHEELED = CS.items["bodies"]["wheeled_humanoid"]
LEGGED = CS.items["bodies"]["legged_humanoid"]
ZONES = CS.items["maps"]["sandbox_flats"]["zones"]


def packet(t, x=15.0, z=10.0, items=(), head=True, blocked=None, observer="robot_r"):
    pose = {"x": x, "y": 0.0, "z": z, "yaw_rad": 0.0}
    if head:
        pose.update(head_yaw_rad=0.3, head_pitch_rad=0.0)
    p = {"schema_version": "1.0", "observer_id": observer, "based_on_tick_id": t // 100, "sim_time_ms": t,
         "coordinate_frame": "world_meters_xyz", "observer_pose": pose, "observations": list(items)}
    if blocked:
        p["self_motion"] = {"state": "BLOCKED", "goal": {"x": 1, "y": 0, "z": 1}, "since_ms": blocked}
    return p


def presence(n, t, track="anon_a", observed=None):
    return {"observation_id": f"obs_{n:06d}", "kind": "VISUAL_PRESENCE", "track_id": track, "event_id": None,
            "observed_at_ms": t if observed is None else observed, "validity": "OBSERVED"}


def speech(n, t, event="evt_1", kind="AUDIO_SPEECH", observed=None):
    return {"observation_id": f"obs_{n:06d}", "kind": kind, "track_id": "anon_a", "event_id": event,
            "observed_at_ms": t if observed is None else observed, "validity": "OBSERVED"}


# ---------- B1: ANCHOR ----------

def test_anchor_reads_body_pose_head_and_outputs():
    a = Anchor(WHEELED)
    assert a.state(0)["pose"] is None and a.state(0)["pose_reason"] == "NO_PACKET_YET"   # never 0
    a.on_packet(packet(1000))
    s = a.state(1000)
    assert s["body"]["moves"] == "ramp only, no stairs"            # HS-22
    assert s["head"] == {"yaw_rad": 0.3, "pitch_rad": 0.0, "at_ms": 1000}   # at acquisition (D-72)
    a.on_result({"action": "SPEAK", "args": {"text": "Hello there"}}, {"accepted": True}, 1000)
    a.on_result({"action": "GESTURE", "args": {"gesture": "WAVE"}}, {"accepted": True}, 1000)
    a.on_result({"action": "EXPRESS", "args": {"expression_id": "greeting"}}, {"accepted": True}, 1000)
    a.on_result({"action": "GESTURE", "args": {"gesture": "NOD"}}, {"accepted": False}, 1000)   # refused: not output
    out = a.state(1200)["outputs"]
    assert out == {"speaking": True, "gesture": "WAVE", "expression": "greeting"}
    assert a.state(5000)["outputs"]["speaking"] is False
    assert Anchor(LEGGED).body["moves"] == "stairs and ramp"


def test_commanded_vs_actual_motion():
    a = Anchor(WHEELED)
    a.on_packet(packet(0))
    a.on_result({"action": "MOVE_TO", "args": {"destination": {"x": 20.0, "z": 10.0}}}, {"accepted": True}, 0)
    for t in range(100, 1100, 100):                     # it moves
        a.on_packet(packet(t, x=15.0 + t / 1000))
    assert a.state(1000)["motion"]["state"] == "MOVING"
    for t in range(1100, 3600, 100):                    # accepted, and no progress for 2.5 s
        a.on_packet(packet(t, x=16.0))
    m = a.state(3500)["motion"]
    assert m["state"] == "NO_PROGRESS" and m["no_progress_for_ms"] >= 2000 and m["progress_m"] == 1.0
    a.on_packet(packet(3600, x=16.0, blocked=3550))     # the host reports MOVE_BLOCKED (D-134)
    assert a.state(3600)["motion"] == {"state": "BLOCKED", "points_at": "MOVE_BLOCKED", "since_ms": 3550}


def test_zone_is_the_smallest_containing_zone():
    assert zone_at(ZONES, 15, 10) == "main_floor"
    assert zone_at(ZONES, 25, 4) == "platform_top"
    assert zone_at(ZONES, 4, 16) == "chair_corner"
    assert zone_at(ZONES, -5, -5) is None


# ---------- B2: TRAIL and the cut ----------

def test_the_cut_holds_only_what_arrived_by_the_deadline_within_w():
    tr = Trail(window_ms=1000)
    tr.on_packet(packet(1000, items=[presence(1, 1000)]))
    tr.on_packet(packet(1500, items=[presence(2, 1500), speech(3, 1500)]))
    # late arrival (HAZE late_arrival): observed at 1600, arrives with the 2600 packet
    tr.on_packet(packet(2600, items=[speech(4, 2600, event="evt_2", observed=1600)]))
    early = tr.cut(2000)
    assert set(early["lanes"]["echo"]["evidence"]) == {"event:evt_1"}      # evt_2 had not arrived by 2000
    assert early["lanes"]["halo"]["evidence"]["track:anon_a"] == {"first": "obs_000001", "last": "obs_000002",
                                                                     "revisions": [1, 2], "validity": "OBSERVED"}
    late = tr.cut(2600)
    assert set(late["lanes"]["echo"]["evidence"]) == {"event:evt_2"}        # evt_1 (1500) is older than W
    assert late["lanes"]["halo"]["coverage"]["state"] == "NONE_OBSERVED"     # packets, nobody seen
    assert late["lanes"]["echo"]["newest_age_ms"] == 1000


def test_no_packet_in_the_window_is_unknown_not_calm():
    tr = Trail(window_ms=1000)
    tr.on_packet(packet(1000, items=[presence(1, 1000)]))
    cut = tr.cut(5000)
    for lane in ("halo", "echo", "wake", "text"):
        assert cut["lanes"][lane]["coverage"] == {"state": "UNKNOWN", "reason": "NO_PACKET_IN_WINDOW", "packets_in_window": 0}
        assert cut["lanes"][lane]["newest_age_ms"] is None


def test_revisions_are_kept_in_arrival_order():
    tr = Trail(window_ms=5000)
    tr.on_packet(packet(1000, items=[speech(1, 1000)]))
    tr.on_packet(packet(1100, items=[presence(2, 1100)]))
    tr.on_packet(packet(2000, items=[speech(3, 2000, kind="AUDIO_SPEECH_END")]))
    assert tr.cut(2000)["revision_order"] == [["event:evt_1", 1, "NEW"], ["track:anon_a", 1, "NEW"],
                                               ["event:evt_1", 2, "END"]]


# ---------- B4: formed_in and situation boundaries ----------

def test_a_conversation_ending_expires_its_lines_with_cause_context():
    h = HorizonObserver("robot_r", WHEELED, ZONES)
    h.on_packet(packet(1000))
    h.set_conversation("anon_a", "OPEN", 1000)
    h.heard("evt_1", "anon_a", 1100)
    h.on_sent({"action_request_id": "req_1", "action": "SPEAK", "args": {"text": "Hi", "target_id": "anon_a"}})
    h.on_result({"action_request_id": "req_1", "accepted": True}, 1200)
    during = h.cut("d1", 1300, "CONVERSE")
    lines = during["lanes"]["dialogue"]["evidence"]
    assert [v["who"] for v in lines.values()] == ["anon_a", "self"]
    assert all(v["formed_in"]["situation"] == {"partner": "anon_a", "conversation": "OPEN", "zone": "main_floor"}
               for v in lines.values())
    h.set_conversation(None, "NONE", 1400)                                     # the boundary
    after = h.cut("d2", 1500, None)
    assert after["lanes"]["dialogue"]["evidence"] == {}                        # expired, not in any later cut
    assert after["boundaries"][-1]["kind"] == ["conversation", "partner"]
    assert ["line:1", 2, "CONTEXT"] in after["revision_order"] and ["line:2", 2, "CONTEXT"] in after["revision_order"]


def test_a_zone_change_is_a_boundary():
    h = HorizonObserver("robot_r", WHEELED, ZONES)
    h.on_packet(packet(1000, x=21.0, z=7.0))
    h.heard("evt_1", "anon_a", 1000)
    h.on_packet(packet(1100, x=23.0, z=7.0))                                   # onto the platform
    cut = h.cut("d1", 1100, None)
    assert cut["situation"]["zone"] == "platform_top" and cut["lanes"]["dialogue"]["evidence"] == {}
    assert cut["boundaries"][-1]["kind"] == ["zone"]


def test_memory_items_say_where_they_were_formed():
    from range_service.agents.memory import AgentMemory
    h = HorizonObserver("robot_r", WHEELED, ZONES)
    h.on_packet(packet(1000))
    h.set_conversation("anon_a", "OPEN", 1000)
    mem = AgentMemory("robot_r")
    mem.formed_in_fn = h.formed_in
    item = mem.commit("show the chairs", "anon_a", now_ms=1000)
    assert item["formed_in"] == {"subject": "anon_a", "at_ms": 1000,
                                 "situation": {"partner": "anon_a", "conversation": "OPEN", "zone": "main_floor"}}
    from range_service import contracts
    assert contracts.problems("memory_item", item) == []


# ---------- B3 / B5: replay ----------

def _stream(h: HorizonObserver, packets: dict[int, dict]) -> dict:
    return {"inputs": [dict(e, seq=n) for n, e in enumerate(h.inputs)], "packets": packets,
            "results": {"req_1": ({"action_request_id": "req_1", "action": "SPEAK", "args": {"text": "Hi"}},
                                  {"action_request_id": "req_1", "accepted": True})}}


def _live(observer: str, x: float) -> tuple[HorizonObserver, dict[int, dict]]:
    h = HorizonObserver(observer, WHEELED, ZONES)
    packets = {}
    for n, t in enumerate(range(100, 3100, 100)):
        p = packet(t, x=x, observer=observer, items=[presence(n * 2 + 1, t), speech(n * 2 + 2, t, event=f"evt_{t}")])
        packets[t] = copy.deepcopy(p)
        h.on_packet(p)
        if t == 1000:
            h.on_sent({"action_request_id": "req_1", "action": "SPEAK", "args": {"text": "Hi"}})
            h.on_result({"action_request_id": "req_1", "accepted": True}, t)
        if t % 700 == 0:
            h.cut(f"dec_{observer}_{t}", t, None)
    return h, packets


def test_replay_reproduces_every_cut_alone_and_together():
    make = lambda aid: HorizonObserver(aid, WHEELED, ZONES)   # noqa: E731
    live = {aid: _live(aid, x) for aid, x in (("r1", 15.0), ("r2", 16.0), ("r3", 17.0))}
    streams = {aid: _stream(h, p) for aid, (h, p) in live.items()}
    for aid, (h, _) in live.items():
        solo = replay_observer(aid, streams[aid], make)
        assert compare(json.loads(json.dumps(h.cuts)), json.loads(json.dumps(solo.cuts))) == []
    together = replay_concurrent(streams, make)
    for aid, (h, _) in live.items():
        assert compare(json.loads(json.dumps(h.cuts)), json.loads(json.dumps(together[aid].cuts))) == []
    # Perturb one stream: its own cuts change, the others' do not.
    bent = dict(streams, r2=perturb(streams["r2"], 1500, 2200))
    moved = replay_concurrent(bent, make)
    assert compare(together["r2"].cuts, moved["r2"].cuts) != []
    for aid in ("r1", "r3"):
        assert compare(together[aid].cuts, moved[aid].cuts) == []


def test_foreground_makes_one_robot_body_model_driven():
    import pytest

    from range_service.eval.runner import RunError, RunOptions, check_options, condition_tag, foreground_scenario
    scen = CS.items["scenarios"]["SB14_THREE_OBSERVERS"]
    fg = foreground_scenario(scen, "robot_wheeled")
    assert fg["cast"]["robot_wheeled"]["controller"] == "LLM_AGENT" and fg["cast"]["robot_legged"]["controller"] == "SCRIPTED"
    assert scen["cast"]["robot_wheeled"]["controller"] == "SCRIPTED"            # the config is not changed
    assert condition_tag(RunOptions("SB14_THREE_OBSERVERS", "godot", foreground="robot_wheeled")) == "_fg-robot-wheeled"
    with pytest.raises(RunError, match="not a Robot R body"):
        check_options(RunOptions("SB14_THREE_OBSERVERS", "godot", foreground="visitor_p"), CS)
