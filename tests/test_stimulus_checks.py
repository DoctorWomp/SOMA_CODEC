"""Scripted input is checked before behaviour is scored (D-152), and input validity is kept apart from the
scenario's own moment (the Windows review, D-167)."""

from __future__ import annotations

import math
from pathlib import Path

from range_service.eval import stimulus as st
from range_service.eval.stimulus import stimulus_checks

FIXTURES = Path(__file__).resolve().parent.parent / "godot_app" / "tests" / "fixtures" / "participant"


class J:
    """A synthetic journal, entries numbered as Godot numbers them."""

    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, kind, t, actor, payload):
        self.rows.append({"kind": kind, "sim_time_ms": t, "actor_id": actor, "payload": payload, "seq": len(self.rows)})

    def pose(self, t, who, x, z, yaw=0.0):
        self.add("OBSERVATION_DELIVERED", t, who, {"sim_time_ms": t, "observations": [],
                                                    "observer_pose": {"x": x, "z": z, "y": 0.0, "yaw_rad": yaw}})

    def act(self, t, who, action, tick=None):
        self.add("ACTION_RESOLVED", t, who, {"request": {"action": action, "based_on_tick_id": tick if tick is not None else t * 60 // 1000},
                                              "result": {"accepted": True}})

    def said(self, t, who, text):
        self.act(t, who, "SPEAK")
        self.add("SPEECH_EMITTED", t, who, {"avatar_id": who, "text": text, "addressee_id": None})

    def waved(self, t, who):
        self.act(t, who, "GESTURE")
        self.add("GESTURE_PERFORMED", t, who, {"avatar_id": who, "gesture": "WAVE"})

    def journal(self):
        return sorted(self.rows, key=lambda e: (e["sim_time_ms"], e["seq"]))


def _walks(j: J, end_ms=20000, walked=True, cancel=False):
    for t in range(0, end_ms + 1, 100):
        x = 15.0 if not walked or t < 6000 else (17.5 if t < 12000 else 15.3)
        z = 8.5 if not walked or t < 6000 else (12.5 if t < 12000 else 8.5)
        j.pose(t, "visitor_x", x, z)
        j.pose(t, "robot_r", 15.0, 10.0)
    for t in (5000, 11000):
        j.act(t, "visitor_x", "MOVE_TO")
        if cancel:
            j.act(t, "visitor_x", "YIELD")


SCRIPT = [{"at_s": 1.0, "op": "look_at_avatar", "avatar": "robot_r"},
          {"at_s": 2.0, "op": "say", "text": "Hello"},
          {"at_s": 3.0, "op": "gesture", "gesture": "WAVE"},
          {"at_s": 5.0, "op": "walk_to", "x": 17.5, "z": 12.5},
          {"at_s": 11.0, "op": "walk_to", "x": 15.3, "z": 8.5}]


def _base(**kw) -> J:
    j = J()
    _walks(j, **kw)
    j.said(2100, "visitor_x", "Hello")
    j.waved(3050, "visitor_x")
    return j


def test_input_that_happened_is_valid():
    r = st.stimulus_checks(_base().journal(), SCRIPT, "visitor_x")
    assert r["valid"] and r["counts"] == {"PASS": 4, "FAIL": 0, "INCONCLUSIVE": 0, "NOT RUN": 0}
    assert r["unplanned"] == [] and r["scenario"]["status"] == "NOT RUN"
    assert st.gate(r, True) == "PASS" and st.gate(r, False) == "FAIL"


def test_a_missing_line_makes_the_run_invalid_and_behaviour_inconclusive():
    j = J()
    _walks(j)
    j.waved(3050, "visitor_x")
    r = st.stimulus_checks(j.journal(), SCRIPT, "visitor_x")
    assert not r["valid"] and r["reason"].startswith("say at 2.0 s: FAIL")
    assert st.gate(r, False) == "INCONCLUSIVE" and st.gate(r, True) == "INCONCLUSIVE"


def test_a_walk_cancelled_the_same_tick_fails():
    """The owner's windowed trials: an idle key poll sent YIELD on the tick of every scripted walk."""
    r = st.stimulus_checks(_base(walked=False, cancel=True).journal(), SCRIPT, "visitor_x")
    by = {(c["op"], c["at_s"]): c for c in r["checks"]}
    assert by[("walk_to", 5.0)]["status"] == "FAIL" and "cancelled" in by[("walk_to", 5.0)]["detail"]
    assert not r["valid"]


def test_one_wave_never_counts_for_two_steps():
    j = _base()
    two = SCRIPT + [{"at_s": 3.5, "op": "gesture", "gesture": "WAVE"}]
    r = st.stimulus_checks(j.journal(), sorted(two, key=lambda s: s["at_s"]), "visitor_x")
    assert [c["status"] for c in r["checks"] if c["op"] == "gesture"] == ["PASS", "FAIL"]


def test_an_unplanned_control_or_a_takeover_makes_the_input_invalid():
    j = _base()
    j.act(15000, "visitor_x", "SPEAK")                     # someone typed a line the script never asked for
    r = st.stimulus_checks(j.journal(), SCRIPT, "visitor_x")
    assert not r["valid"] and r["unplanned"] == [{"at_ms": 15000, "action": "SPEAK"}]
    j = _base()
    j.add("SCENARIO_EVENT", 9000, "visitor_x", {"event_type": "participant_script_takeover", "actor_id": "visitor_x",
                                                "reason_code": "MANUAL_INPUT", "index": 3})
    r = st.stimulus_checks(j.journal(), SCRIPT, "visitor_x")
    assert not r["valid"] and "took over" in r["reason"] and r["takeover_ms"] == 9000


def _toward(start_gap: float, end_gap: float, target_moves: float = 0.0):
    """visitor_x at x=0 walks toward robot_r (start_gap ahead, moving target_moves away) over 1.5 s."""
    j = J()
    for t in range(0, 4001, 100):
        u = min(1.0, max(0.0, (t - 1000) / 1500))
        j.pose(t, "robot_r", start_gap + target_moves * u, 0.0)
        my_end = start_gap + target_moves - end_gap
        j.pose(t, "visitor_x", my_end * u, 0.0)
    j.act(1000, "visitor_x", "MOVE_TO")
    return st.stimulus_checks(j.journal(), [{"at_s": 1.0, "op": "walk_toward", "avatar": "robot_r", "stop_m": 1.4}],
                              "visitor_x")["checks"][0]


def test_walk_toward_needs_directed_progress_and_a_hold_is_named():
    assert _toward(3.0, 1.6)["kind"] == "PROGRESS"
    led = _toward(3.0, 3.4, target_moves=2.0)                       # following a leader that pulls away
    assert led["status"] == "PASS" and led["kind"] == "PROGRESS"
    away = _toward(3.0, 4.0)                                        # the review's case: 3 m -> 4 m from a still target
    assert away["status"] == "FAIL"
    hold = _toward(1.5, 1.5)                                        # the review's case: 1.50 m at the cue
    assert hold["status"] == "PASS" and hold["kind"] == "HOLD" and "not a follow" in hold["detail"]


CUE = {"at_s": 6.0, "op": "say", "text": "Sorry, wait, I'm over here", "to_front": False,
       "when": {"behind": "robot_r", "min_progress_m": 1.0, "max_m": 6.0, "timeout_s": 30}}


def _escort(cue_reason: str | None, behind: bool = True):
    """Robot R leads east from x=15 at 1 m/s from 6 s; X follows 2 m behind (or stands in front of it)."""
    j = J()
    for t in range(0, 20001, 100):
        rx = 15.0 + max(0.0, (t - 6000) / 1000)
        j.pose(t, "robot_r", rx, 10.0, yaw=-math.pi / 2)            # facing +x
        j.pose(t, "visitor_x", rx - 2.0 if behind else rx + 1.5, 10.0)
    if cue_reason is not None:
        j.add("SCENARIO_EVENT", 9000, "visitor_x", {"event_type": "participant_cue", "actor_id": "visitor_x",
                                                    "reason_code": cue_reason, "index": 1})
        if cue_reason == "OK":
            j.said(9000, "visitor_x", CUE["text"])
    return st.stimulus_checks(j.journal(), [CUE], "visitor_x")


def test_a_cue_said_on_evidence_passes_both_verdicts():
    r = _escort("OK")
    assert r["valid"] and r["scenario"]["status"] == "PASS"
    g = r["scenario"]["checks"][0]
    assert g["progress_m"] >= 1.0 and g["going"] and g["behind_rad"] >= 2.0
    assert st.gate(r, True, need_scenario=True) == "PASS"


def test_no_opportunity_is_inconclusive_never_a_failure():
    r = _escort("NO_OPPORTUNITY")
    assert r["scenario"]["status"] == "INCONCLUSIVE" and r["checks"][0]["status"] == "INCONCLUSIVE"
    assert st.gate(r, False, need_scenario=True) == "INCONCLUSIVE"


def test_a_cue_said_in_front_fails_its_geometry():
    r = _escort("OK", behind=False)
    assert r["scenario"]["status"] == "FAIL"


def test_the_committed_fixtures_parse():
    for name in ("sb12_follow_over_here.jsonl", "sb12_over_here_fixed_time.jsonl", "sb12_step_away.jsonl"):
        steps = st.load_script(FIXTURES / name)
        assert steps and all("op" in s for s in steps)
    assert any(s.get("when") for s in st.load_script(FIXTURES / "sb12_follow_over_here.jsonl"))
    assert not any(s.get("when") for s in st.load_script(FIXTURES / "sb12_over_here_fixed_time.jsonl"))
    away = [s for s in st.load_script(FIXTURES / "sb12_step_away.jsonl") if s["op"] == "gesture"]
    assert len(away) == 4


# ---------- Sprint 2a R2: raw move and stop (the G5b2 review's edge cases) ----------

RAW = [{"op": "move", "at_s": 1.0, "forward": 1.0}, {"op": "stop", "at_s": 2.0}]


def test_a_raw_move_no_longer_excuses_every_other_control():
    j = J()
    j.act(1000, "visitor_x", "MOVE_TO")
    j.act(2000, "visitor_x", "YIELD")
    for t in range(0, 5100, 100):                      # poses through the stop's check (sprint 2a: at every sample)
        j.pose(t, "visitor_x", 0, min(max(t - 1000, 0), 1000) / 1000)
    ok = stimulus_checks(j.journal(), RAW, "visitor_x")
    assert ok["valid"] and [c["op"] for c in ok["checks"]] == ["move", "stop"]
    j.said(3000, "visitor_x", "synthetic extra")
    bad = stimulus_checks(j.journal(), RAW, "visitor_x")
    assert not bad["valid"] and [u["action"] for u in bad["unplanned"]] == ["SPEAK"]


def test_a_raw_move_claims_only_its_own_window():
    j = J()
    j.act(1000, "visitor_x", "MOVE_TO")
    j.act(1500, "visitor_x", "MOVE_TO")      # a renewal inside the window: the move's own
    j.act(2000, "visitor_x", "YIELD")
    j.act(4000, "visitor_x", "MOVE_TO")      # after the stop: nobody asked for it
    r = stimulus_checks(j.journal(), RAW, "visitor_x")
    assert not r["valid"] and [(u["action"], u["at_ms"]) for u in r["unplanned"]] == [("MOVE_TO", 4000)]


def test_a_stop_needs_a_yield_or_a_body_already_still():
    j = J()
    j.act(1000, "visitor_x", "MOVE_TO")
    for t in range(1000, 5100, 100):
        j.pose(t, "visitor_x", 0, -t / 1000)          # still walking after the stop
    r = stimulus_checks(j.journal(), RAW, "visitor_x")
    stop = r["checks"][1]
    assert not r["valid"] and stop["status"] == "FAIL" and "no stop" in stop["detail"]


def test_a_stop_that_did_not_stop_the_body_fails():
    j = J()
    j.act(1000, "visitor_x", "MOVE_TO")
    j.act(2000, "visitor_x", "YIELD")
    for t in range(1000, 5100, 100):
        j.pose(t, "visitor_x", 0, -t / 1000)
    r = stimulus_checks(j.journal(), RAW, "visitor_x")
    assert not r["valid"] and "from where it settled" in r["checks"][1]["detail"]


def test_a_stop_of_a_body_already_still_passes():
    j = J()
    j.act(1000, "visitor_x", "MOVE_TO")
    for t in range(1000, 1600, 100):
        j.pose(t, "visitor_x", 0, -(t - 1000) / 1000)
    for t in range(1600, 5100, 100):
        j.pose(t, "visitor_x", 0, -0.5)               # arrived before the stop step
    r = stimulus_checks(j.journal(), RAW, "visitor_x")
    assert r["valid"] and "already still" in r["checks"][1]["detail"]


def test_a_raw_move_with_no_move_to_fails():
    j = J()
    j.pose(5000, "visitor_x", 0, 0)
    r = stimulus_checks(j.journal(), RAW[:1], "visitor_x")
    assert not r["valid"] and r["checks"][0]["status"] == "FAIL"


def test_a_follow_close_to_its_stop_distance_needs_only_the_room_left():
    """Sprint 2a R4: in the guided escort X was 1.67 m from Robot R with a 1.4 m stop: 0.26 m toward it is all
    the step could do, while Robot R pulled away (1.67 m -> 2.79 m). That is a follow, not a failure."""
    step = [{"op": "walk_toward", "at_s": 1.0, "avatar": "robot_r", "stop_m": 1.4}]
    j = J()
    j.act(1000, "visitor_x", "MOVE_TO")
    j.pose(1000, "visitor_x", 0, 0)
    j.pose(1000, "robot_r", 0, 1.67)
    j.pose(2500, "visitor_x", 0, 0.26)
    j.pose(2500, "robot_r", 0, 3.05)
    r = stimulus_checks(j.journal(), step, "visitor_x")
    assert r["valid"] and r["checks"][0]["kind"] == "PROGRESS"
    # ... but moving away from a target it could still approach fails.
    j = J()
    j.act(1000, "visitor_x", "MOVE_TO")
    j.pose(1000, "visitor_x", 0, 0)
    j.pose(1000, "robot_r", 0, 3.0)
    j.pose(2500, "visitor_x", 0, -1.0)
    j.pose(2500, "robot_r", 0, 3.0)
    assert not stimulus_checks(j.journal(), step, "visitor_x")["valid"]


def test_a_repeated_step_expands_as_the_controller_expands_it():
    from range_service.eval.stimulus import expand_step
    steps = expand_step({"at_s": 8.5, "op": "walk_toward", "avatar": "robot_r", "stop_m": 1.4, "every_s": 1.5, "until_s": 40.0})
    assert len(steps) == 22 and steps[0]["at_s"] == 8.5 and steps[-1]["at_s"] == 40.0
    assert all("every_s" not in s and "until_s" not in s for s in steps)
    assert expand_step({"at_s": 2.0, "op": "say", "text": "x"}) == [{"at_s": 2.0, "op": "say", "text": "x"}]


def test_cue_progress_allows_one_packet_of_sampling():
    """Sprint 2a: the controller said the cue at 1.0 m of progress (frame-exact); the packets 100 ms apart showed
    0.94 m. A packet's worth is sampling, not a missing moment; 0.8 m is too short."""
    def said_at(ms):
        j = J()
        for t in range(0, 20001, 100):
            rx = 15.0 + max(0.0, (t - 6000) / 1000)
            j.pose(t, "robot_r", rx, 10.0, yaw=-math.pi / 2)
            j.pose(t, "visitor_x", rx - 2.0, 10.0)
        j.add("SCENARIO_EVENT", ms, "visitor_x", {"event_type": "participant_cue", "actor_id": "visitor_x",
                                                  "reason_code": "OK", "index": 1})
        j.said(ms, "visitor_x", CUE["text"])
        return st.stimulus_checks(j.journal(), [CUE], "visitor_x")["scenario"]["checks"][0]
    near = said_at(6950)            # 0.9 m by the packets (the last one at 6.9 s)
    assert near["status"] == "PASS" and near["progress_m"] == 0.9
    short = said_at(6850)           # 0.8 m: the moment had not come
    assert short["status"] == "FAIL"


def test_going_means_moving_at_the_cue_not_over_half_a_second():
    """Sprint 2a: the controller fires on the target's instantaneous speed (> 0.2 m/s). The full check's guided A0
    escort said its cue as Robot R slowed into a corner of its route: still moving, but under 0.1 m in the 500 ms
    before. 'Going' is now the speed over the 200 ms around the cue (at least 0.1 m/s); a target that has stopped
    still fails."""
    def said(speed_before, speed_after):
        j = J()
        x = 15.0
        for t in range(0, 20001, 100):
            if 6000 < t <= 9000:
                x += 0.1                                     # 1 m/s from 6 s to 9 s: progress 3 m
            elif 9000 < t <= 9800:
                x += speed_before * 0.1 if t > 9600 else 0.0  # a pause, then slow again just before the cue
            elif t > 9800:
                x += speed_after * 0.1
            j.pose(t, "robot_r", x, 10.0, yaw=-math.pi / 2)
            j.pose(t, "visitor_x", x - 2.0, 10.0)
        j.add("SCENARIO_EVENT", 9800, "visitor_x", {"event_type": "participant_cue", "actor_id": "visitor_x",
                                                  "reason_code": "OK", "index": 1})
        j.said(9800, "visitor_x", CUE["text"])
        return st.stimulus_checks(j.journal(), [CUE], "visitor_x")["scenario"]["checks"][0]
    slow = said(0.3, 0.3)          # 0.3 m/s at the cue after a pause: under 0.1 m in the 500 ms before
    assert slow["going"] and slow["status"] == "PASS"
    stopped = said(0.0, 0.0)
    assert not stopped["going"] and stopped["status"] == "FAIL"


# ---------- The Sprint 2a Windows review's probes (S2a_Independent_Probes.py) ----------

def _stop_case(excursion=False, extra_move=False):
    who = "visitor_x"
    j = J()
    at = 1100 if extra_move else 2000
    j.act(1000, who, "MOVE_TO")
    j.act(at, who, "YIELD")
    if extra_move:
        j.act(1200, who, "MOVE_TO")
    for t in range(0, 4100, 100):
        x = max(0, min(t, at) - 1000) / 1000
        if excursion:
            x += max(0, 500 - abs(t - (at + 1000))) / 1000
        j.pose(t, who, x, 0)
    script = [{"op": "move", "at_s": 1.0, "forward": 1.0}, {"op": "stop", "at_s": at / 1000}]
    return stimulus_checks(j.journal(), script, who)


def test_a_stop_is_judged_on_every_sample_after_it_settled():
    assert _stop_case()["valid"]
    out_and_back = _stop_case(excursion=True)
    assert not out_and_back["valid"] and "settled" in out_and_back["checks"][1]["detail"]


def test_a_move_after_the_stop_belongs_to_no_step():
    r = _stop_case(extra_move=True)
    assert not r["valid"] and [(u["action"], u["at_ms"]) for u in r["unplanned"]] == [("MOVE_TO", 1200)]


def test_a_stop_with_too_few_poses_after_it_leaves_staying_inconclusive():
    j = J()
    j.act(1000, "visitor_x", "MOVE_TO")
    j.act(2000, "visitor_x", "YIELD")
    for t in (1000, 1500, 2000, 2600):
        j.pose(t, "visitor_x", 0, 0)
    j.pose(9000, "visitor_x", 0, 0)
    r = stimulus_checks(j.journal(), RAW, "visitor_x")
    # The input happened (the YIELD is journaled): the step passes; whether the body stayed is INCONCLUSIVE
    # (the G5b2 edge check's sparse journal and the Sprint 2a review's coverage rule, reconciled).
    assert r["valid"] and r["checks"][1]["status"] == "PASS" and r["checks"][1]["stayed"] == "INCONCLUSIVE"


def test_the_cue_report_says_when_it_was_armed_and_when_it_fired():
    g = _escort("OK")["scenario"]["checks"][0]
    assert g["armed_at_s"] == 6.0 and g["fired_at_s"] == 9.0
    assert _escort("NO_OPPORTUNITY")["scenario"]["checks"][0]["fired_at_s"] is None
