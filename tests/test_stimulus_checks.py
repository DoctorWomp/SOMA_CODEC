"""G5b Part 0 (D-152): a scripted participant run first confirms its input happened."""

from __future__ import annotations

from pathlib import Path

from range_service.eval import stimulus as st

FIXTURES = Path(__file__).resolve().parent.parent / "godot_app" / "tests" / "fixtures" / "participant"


def _pose(t, who, x, z):
    return {"kind": "OBSERVATION_DELIVERED", "actor_id": who, "sim_time_ms": t,
            "payload": {"sim_time_ms": t, "observer_pose": {"x": x, "z": z, "y": 0.0, "yaw_rad": 0.0}, "observations": []}}


def _journal(*, said=True, waved=True, walked=True, end_ms=20000):
    j = []
    for t in range(0, end_ms + 1, 100):
        x = 15.0 if not walked or t < 6000 else (17.5 if t < 12000 else 15.3)
        z = 8.5 if not walked or t < 6000 else (12.5 if t < 12000 else 8.5)
        j.append(_pose(t, "visitor_x", x, z))
        j.append(_pose(t, "robot_r", 15.0, 10.0))
    if said:
        j.append({"kind": "SPEECH_EMITTED", "actor_id": "visitor_x", "sim_time_ms": 2100,
                  "payload": {"avatar_id": "visitor_x", "text": "Hello", "addressee_id": None}})
    if waved:
        j.append({"kind": "GESTURE_PERFORMED", "actor_id": "visitor_x", "sim_time_ms": 3050,
                  "payload": {"avatar_id": "visitor_x", "gesture": "WAVE"}})
    return sorted(j, key=lambda e: e["sim_time_ms"])


SCRIPT = [{"at_s": 1.0, "op": "look_at_avatar", "avatar": "robot_r"},
          {"at_s": 2.0, "op": "say", "text": "Hello"},
          {"at_s": 3.0, "op": "gesture", "gesture": "WAVE"},
          {"at_s": 5.0, "op": "walk_to", "x": 17.5, "z": 12.5},
          {"at_s": 11.0, "op": "walk_to", "x": 15.3, "z": 8.5}]


def test_input_that_happened_is_valid():
    r = st.stimulus_checks(_journal(), SCRIPT, "visitor_x")
    assert r["valid"] and r["counts"] == {"PASS": 4, "FAIL": 0, "INCONCLUSIVE": 0, "NOT RUN": 0}
    assert st.gate(r, True) == "PASS" and st.gate(r, False) == "FAIL"


def test_a_missing_line_makes_the_run_invalid_and_behaviour_inconclusive():
    r = st.stimulus_checks(_journal(said=False), SCRIPT, "visitor_x")
    assert not r["valid"] and r["reason"].startswith("say at 2.0 s: FAIL")
    assert st.gate(r, False) == "INCONCLUSIVE"          # never a behaviour failure
    assert st.gate(r, True) == "INCONCLUSIVE"


def test_missing_waves_and_a_person_who_never_returned():
    r = st.stimulus_checks(_journal(waved=False, walked=False), SCRIPT, "visitor_x")
    by = {(c["op"], c["at_s"]): c["status"] for c in r["checks"]}
    assert by[("gesture", 3.0)] == "FAIL"
    assert by[("walk_to", 5.0)] == "FAIL"
    assert by[("walk_to", 11.0)] == "PASS"               # it never left, so it is "back" trivially; the walk away failed
    assert not r["valid"]


def test_steps_after_the_run_ended_are_not_run():
    r = st.stimulus_checks(_journal(end_ms=4000), SCRIPT, "visitor_x")
    by = {(c["op"], c["at_s"]): c["status"] for c in r["checks"]}
    assert by[("walk_to", 5.0)] == "NOT RUN" and by[("walk_to", 11.0)] == "NOT RUN"
    assert not r["valid"]
    assert st.gate(None, None) == "INCONCLUSIVE"


def test_the_committed_fixtures_parse():
    for name in ("sb12_follow_over_here.jsonl", "sb12_step_away.jsonl"):
        steps = st.load_script(FIXTURES / name)
        assert steps and all("op" in s for s in steps)
    away = [s for s in st.load_script(FIXTURES / "sb12_step_away.jsonl") if s["op"] == "gesture"]
    assert len(away) == 4                                # four waves: one at the start, one after each of 3 returns
