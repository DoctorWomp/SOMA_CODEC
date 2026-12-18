"""G5c (D-160 to D-163): L1 HALO, L2 ECHO, L3 WAKE, L4 FOCUS in shadow and L5 CONTOUR v0, on scripted groups."""

from __future__ import annotations

import json
import math

from range_service.configs import load_and_check
from range_service.horizon.lanes import shadow_report
from range_service.horizon.observer import HorizonObserver

CS, _ = load_and_check()
WHEELED = CS.items["bodies"]["wheeled_humanoid"]
ZONES = CS.items["maps"]["sandbox_flats"]["zones"]
ROBOT = (15.0, 10.0)            # facing -z (yaw 0)


class World:
    """Synthetic packets for one observer at ROBOT, facing -z, with a fixed-head body."""

    def __init__(self) -> None:
        self.h = HorizonObserver("robot_r", WHEELED, ZONES)
        self.n = 0

    def item(self, kind, t, track=None, at=None, event=None, value=None, validity="OBSERVED", reason=None):
        self.n += 1
        it = {"observation_id": f"obs_{self.n:06d}", "kind": kind, "track_id": track, "event_id": event,
              "observed_at_ms": t, "validity": validity, "value": value or {}}
        if reason:
            it["validity_reason"] = reason
        if at is not None:
            dx, dz = at[0] - ROBOT[0], at[1] - ROBOT[1]
            it["position_estimate"] = {"x": at[0], "y": 0.0, "z": at[1]}
            it["range_m"] = round(math.hypot(dx, dz), 3)
            it["bearing_rad"] = round(math.atan2(-dx, -dz), 4)      # from facing -z, positive left (D-29)
        return it

    def packet(self, t, items, pose=ROBOT):
        self.h.on_packet({"schema_version": "1.0", "observer_id": "robot_r", "based_on_tick_id": t // 100,
                          "sim_time_ms": t, "coordinate_frame": "world_meters_xyz",
                          "observer_pose": {"x": pose[0], "y": 0.0, "z": pose[1], "yaw_rad": 0.0}, "observations": items})


def _people(w, t, where, extra=()):
    return [w.item("VISUAL_PRESENCE", t, track=k, at=p) for k, p in where.items()] + list(extra)


def test_halo_sectors_and_coverage():
    w = World()
    w.packet(1000, _people(w, 1000, {"a": (15.0, 8.0)}))          # straight ahead, 2 m
    halo = w.h.cut("d1", 1000, None)["layers"]["L1_halo"]
    assert halo["sectors"][0] == {"sector": 0, "state": "OCCUPIED", "reason": None, "tracks": ["a"]}
    behind = halo["sectors"][4]
    assert behind["state"] == "UNKNOWN" and behind["reason"] == "NOT_COVERED"   # not seen is not clear
    assert halo["nearest_m"] == 2.0
    w.packet(1100, [])
    empty = w.h.cut("d2", 3000, None)["layers"]["L1_halo"]
    assert empty["nearest_m"] is None and empty["nearest_reason"] == "NOBODY_IN_VIEW"


def test_echo_places_lists_candidates_and_never_says_whom():
    w = World()
    people = {"a": (14.0, 7.0), "b": (16.5, 7.5)}
    speech_ao = w.item("AUDIO_SPEECH", 1000, track="a", at=people["a"], event="e1",
                       value={"text": "hi", "addressed_to_observer": True, "channel": "LOCAL"})
    w.packet(1000, _people(w, 1000, people, [speech_ao]))
    # A0: unplaced, a bearing toward b, a voice and an onset
    d = w.item("AUDIO_SPEECH", 1100, at=people["b"], event="e2", validity="UNKNOWN_SOURCE", reason="NOT_ASSOCIATED",
               value={"text": "there?", "onset_ms": 1050, "voice": {"level_db": 58.0, "onset_sharpness": 0.4,
                                                                   "pitch_movement": 0.2, "rate_sps": 4.0}})
    d.pop("position_estimate")
    d.pop("range_m")
    w.packet(1100, _people(w, 1100, people, [d]))
    w.packet(2600, _people(w, 2600, people, [w.item("AUDIO_SPEECH_END", 2600, event="e2", value={})]))
    ev = {e["event"]: e for e in w.h.cut("d1", 2600, None)["layers"]["L2_echo"]["events"]}
    assert ev["event:e1"]["sources"] == ["a"] and ev["event:e1"]["placed"]
    assert ev["event:e1"]["voice"] is None and ev["event:e1"]["voice_reason"] == "NOT_IN_PACKET"     # AO: no voice
    assert ev["event:e1"]["end_ms"] is None and ev["event:e1"]["end_reason"] == "NOT_ENDED_YET"
    e2 = ev["event:e2"]
    assert e2["sources"] == ["b"] and not e2["placed"] and e2["source_reason"] == "NOT_ASSOCIATED"
    assert e2["start_ms"] == 1050 and e2["end_ms"] == 2600 and e2["level_db"] == 58.0
    assert "addressed" not in json.dumps(w.h.cuts[-1]) and "hi" not in json.dumps(ev)          # no addressee, no words


def test_wake_trend_orientation_and_gestures():
    w = World()
    for k, t in enumerate(range(1000, 2100, 100)):
        w.packet(t, _people(w, t, {"walker": (15.0, 6.0 + 0.1 * k), "stander": (13.0, 9.0)}))   # walker comes closer
    w.packet(2100, _people(w, 2100, {"walker": (15.0, 7.1), "stander": (13.0, 9.0)},
                           [w.item("VISUAL_GESTURE", 2100, track="stander", at=(13.0, 9.0),
                                   value={"gesture": "WAVE", "direction": "TOWARD_OBSERVER"})]))
    tracks = w.h.cut("d1", 2100, None)["layers"]["L3_wake"]["tracks"]
    assert tracks["walker"]["trend"] == "APPROACHING" and tracks["walker"]["orientation_yaw"] is not None
    assert tracks["stander"]["trend"] == "STEADY" and tracks["stander"]["orientation_yaw"] is None
    assert tracks["stander"]["orientation_reason"] == "NO_FACING_IN_PACKETS"
    assert tracks["stander"]["gestures"] == [{"t_ms": 2100, "gesture": "WAVE", "direction": "TOWARD_OBSERVER"}]


def test_focus_proposes_in_shadow_with_cooldowns_and_is_compared():
    w = World()
    w.packet(1000, _people(w, 1000, {"a": (15.0, 8.0)}))
    w.packet(1100, _people(w, 1100, {"a": (15.0, 8.0)}, [w.item("AUDIO_SPEECH", 1100, track="a", at=(15.0, 8.0), event="e1")]))
    w.packet(1200, _people(w, 1200, {"a": (15.0, 8.0)}, [w.item("AUDIO_SPEECH", 1200, track="a", at=(15.0, 8.0), event="e2")]))
    cut = w.h.cut("d1", 1200, None, ["ADDRESSED_SPEECH"])
    f = cut["layers"]["L4_focus_shadow"]
    assert [(p["reason"], p["source"]) for p in f["proposed"]] == [("NEW_TRACK_NEAR", "a"), ("SPEECH_ONSET", "a")]   # cooldown
    assert f["live_triggers"] == ["ADDRESSED_SPEECH"]
    later = w.h.cut("d2", 9000, None, ["PULSE_REVIEW"])
    assert later["layers"]["L4_focus_shadow"]["proposed"] == []          # consumed by the previous cut
    rep = shadow_report(w.h.cuts)["robot_r"]
    assert rep["decisions"] == 2 and rep["event_decisions"] == 1 and rep["agreed"] == 1 and rep["missed"] == 0


def _talk(w, t, speaker, pos, event):
    return w.item("AUDIO_SPEECH", t, track=speaker, at=pos, event=event)


def test_contour_two_people_talking_robot_is_bystander_then_participant():
    w = World()
    group = {"y": (14.4, 8.0), "z": (15.9, 8.2)}           # 1.5 m apart, about 2 m in front of the robot
    turns = {1000: "y", 4000: "z", 7000: "y", 10000: "z"}
    for t in range(500, 10100, 100):
        extra = [_talk(w, t, turns[t], group[turns[t]], f"e{t}")] if t in turns else []
        w.packet(t, _people(w, t, group, extra))
    cl = w.h.cut("d1", 10000, None)["layers"]["L5_contour"]["clusters"]
    assert len(cl) == 1 and cl[0]["members"] == ["y", "z"] and not cl[0]["with_self"]
    assert cl[0]["read"] == "COMMIT" and cl[0]["turns"] >= 2 and "turn_taking" in cl[0]["evidence"]
    assert cl[0]["observer"] == "BYSTANDER"                      # within earshot, not in it
    assert cl[0]["facing"] == "UNKNOWN" and cl[0]["facing_reason"] == "NO_FACING_IN_PACKETS"
    # The robot's own conversation with y: it is a participant of a group with y.
    w2 = World()
    w2.h.set_conversation("y", "OPEN", 0)
    for t in range(500, 2100, 100):
        w2.packet(t, _people(w2, t, {"y": (15.0, 8.8)}))
    cl2 = w2.h.cut("d1", 2000, None)["layers"]["L5_contour"]["clusters"]
    assert cl2[0]["with_self"] and cl2[0]["observer"] == "PARTICIPANT" and cl2[0]["members"] == ["y"]


def test_contour_proximity_only_is_lean_and_a_line_is_found():
    w = World()
    pair = {"p": (12.0, 6.0), "q": (13.2, 6.0)}
    line = {"l1": (17.0, 5.0), "l2": (18.0, 5.0), "l3": (19.0, 5.1)}
    for t in range(500, 2100, 100):
        w.packet(t, _people(w, t, dict(pair, **line)))
    con = w.h.cut("d1", 2000, None)["layers"]["L5_contour"]
    near = [c for c in con["clusters"] if c["members"] == ["p", "q"]]
    assert near and near[0]["read"] == "LEAN" and near[0]["evidence"] == ["proximity", "stillness"]
    assert [ln["members"] for ln in con["lines"]] == [["l1", "l2", "l3"]] and con["lines"][0]["read"] == "LEAN"
    assert all(set(c["members"]) != set(line) for c in con["clusters"])     # a line is not a conversation


def test_contour_route_preferences_are_soft_and_not_applied():
    w = World()
    group = {"y": (15.0, 6.0), "z": (16.2, 6.0)}
    w.packet(500, _people(w, 500, group))
    w.h.on_sent({"action_request_id": "r1", "action": "MOVE_TO", "args": {"destination": {"x": 15.5, "z": 2.0}}})
    w.h.on_result({"action_request_id": "r1", "accepted": True}, 500)
    for t in range(600, 2100, 100):
        w.packet(t, _people(w, t, group), pose=(15.0, 10.0 - (t - 500) / 1000))
    con = w.h.cut("d1", 2000, None)["layers"]["L5_contour"]
    assert con["applied"] is False
    assert con["route_preferences"] and con["route_preferences"][0]["why"] == "CONVERSATION_CLUSTER"
    assert con["route_preferences"][0]["soft"] is True


def test_full_history_is_capped_at_eight_tracks():
    w = World()
    people = {f"t{k}": (5.0 + k, 4.0) for k in range(11)}
    for t in range(500, 1600, 100):
        w.packet(t, _people(w, t, people))
    cov = w.h.cut("d1", 1500, None)["layers"]["coverage_tracks"]
    assert cov == {"seen": 11, "full_history": 8, "coverage_only": 3}
