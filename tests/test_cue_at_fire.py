"""The guided escort's rear cue judged on the controller's firing tick (S2c5 review).

The review's trace (tests/fixtures/participant/s2c5_cue_trace.json, from a Windows run of SB12_ESCORT_GUIDED, A0 +
partner, fake model): the controller fired at 12.316 s with the participant 2.0092 rad off Robot R's head direction.
Resampled at the six phases of the 100 ms packets, the packet-only check said PASS at 0-50 ms old and FAIL at 66 and
83 ms: one valid cue, two verdicts. CI's repeated load step failed this way on main and on #71."""

import json
import math
from pathlib import Path

from range_service.eval.stimulus import FAIL, INCONCLUSIVE, PASS, _cue_geometry, stimulus_checks

ROOT = Path(__file__).resolve().parents[1]
TRACE = json.loads((ROOT / "tests" / "fixtures" / "participant" / "s2c5_cue_trace.json").read_text(encoding="utf-8"))
STEP = next(json.loads(x) for x in (ROOT / "godot_app" / "tests" / "fixtures" / "participant" / "sb12_escort_guided.jsonl")
            .read_text(encoding="utf-8").splitlines() if '"behind"' in x)
CUE_MS = TRACE["controller"]["ms"]
CUE_TICK = next(r[0] for r in TRACE["frames"] if r[1] == CUE_MS)
EVENT = "evt_000057"


def _packets(phase):
    return [{"kind": "OBSERVATION_DELIVERED", "actor_id": a, "tick_id": k, "sim_time_ms": ms,
             "payload": {"sim_time_ms": ms, "observer_pose": p}} for k, ms, a, p in TRACE["frames"] if k % 6 == phase]


def _record():
    """The firing-tick record the controller now writes, rebuilt from the trace's per-tick poses at the cue. The
    trace ends at 8.02 s and the script clock started after sim time 0, so the arming position is extrapolated
    along the target's path to the controller's own progress (1.303 m)."""
    at = {(k, a): p for k, _, a, p in TRACE["frames"]}
    tr, me = at[(CUE_TICK, "robot_r")], at[(CUE_TICK, "visitor_x")]
    prev, nxt = at[(CUE_TICK - 1, "robot_r")], at[(CUE_TICK + 1, "robot_r")]
    vx, vz = (nxt["x"] - prev["x"]) * 30, (nxt["z"] - prev["z"]) * 30
    a0, a1 = at[(480, "robot_r")], at[(481, "robot_r")]
    step_m = math.hypot(a1["x"] - a0["x"], a1["z"] - a0["z"])
    extra = round((TRACE["controller"]["moved"] - math.hypot(tr["x"] - a1["x"], tr["z"] - a1["z"])) / step_m)
    frm = {"x": a1["x"] + (a1["x"] - a0["x"]) * extra, "z": a1["z"] + (a1["z"] - a0["z"]) * extra}
    return {"tick": CUE_TICK, "armed_tick": 481 + extra, "step_at_s": STEP["at_s"], "speaker_id": "visitor_x",
            "target_id": "robot_r", "participant": {"x": me["x"], "z": me["z"]}, "armed_from": frm,
            "target": {"x": tr["x"], "z": tr["z"], "head_world_yaw_rad": tr["yaw_rad"] + tr["head_yaw_rad"],
                       "vx": vx, "vz": vz}}


def _cue(record=None, ids=(EVENT,)):
    p = {"index": 3, "event_type": "participant_cue", "actor_id": "visitor_x", "reason_code": "OK",
         "resulting_event_ids": list(ids)}
    if record is not None:
        p["cue"] = record
    return {"kind": "SCENARIO_EVENT", "actor_id": "visitor_x", "tick_id": CUE_TICK, "sim_time_ms": CUE_MS, "payload": p}


def _speech(text=STEP["text"], tick=CUE_TICK):
    return {"kind": "SPEECH_EMITTED", "actor_id": "visitor_x", "tick_id": tick, "sim_time_ms": CUE_MS,
            "payload": {"avatar_id": "visitor_x", "event_id": EVENT, "text": text}}


def _judge(journal, cue, step=STEP):
    return _cue_geometry(journal, step, cue, 8000, "visitor_x")


def test_the_record_reproduces_the_controllers_own_numbers():
    rec, c = _record(), TRACE["controller"]
    assert math.isclose(rec["target"]["head_world_yaw_rad"], c["yaw"], abs_tol=1e-9)
    assert math.isclose(math.hypot(rec["target"]["vx"], rec["target"]["vz"]), c["speed"], rel_tol=0.05)
    prog = math.hypot(rec["target"]["x"] - rec["armed_from"]["x"], rec["target"]["z"] - rec["armed_from"]["z"])
    assert abs(prog - c["moved"]) < 0.02


def test_one_cue_has_one_verdict_at_every_sampling_phase():
    """Before: PASS at 0-50 ms of packet age, FAIL at 66 and 83 ms (the review's table)."""
    seen = {}
    for phase in range(6):
        j = _packets(phase) + [_speech()]
        legacy = _judge(j, _cue())
        exact = _judge(j, _cue(_record()))
        seen[legacy["packet_age_ms"]] = (legacy["status"], exact["status"])
        assert exact["source"] == "FIRING_TICK" and exact["behind_rad"] == 2.01, exact
        assert legacy["source"] == "PACKETS_LEGACY"
        before = next(r for r in TRACE["resampled"] if r["age_ms"] == legacy["packet_age_ms"])
        assert legacy["behind_rad"] == before["behind_rad"]          # the packet path measures what it did
    assert seen == {0: (PASS, PASS), 16: (PASS, PASS), 33: (PASS, PASS), 50: (PASS, PASS),
                    66: (INCONCLUSIVE, PASS), 83: (INCONCLUSIVE, PASS)}


def test_the_record_is_judged_exactly_and_never_on_its_word():
    j = _packets(0) + [_speech()]
    rec = _record()
    toward = math.atan2(-(rec["participant"]["x"] - rec["target"]["x"]), -(rec["participant"]["z"] - rec["target"]["z"]))
    cases = {
        "facing the participant": (dict(rec, target=dict(rec["target"], head_world_yaw_rad=toward)), STEP, FAIL),
        "stopped": (dict(rec, target=dict(rec["target"], vx=0.2, vz=0.0)), STEP, FAIL),
        "not enough progress": (rec, dict(STEP, when=dict(STEP["when"], min_progress_m=1.4)), FAIL),
        "too far": (rec, dict(STEP, when=dict(STEP["when"], max_m=1.0)), FAIL),
        "missing value": (dict(rec, target=dict(rec["target"], vx=None)), STEP, INCONCLUSIVE),
        "non-finite": (dict(rec, participant={"x": float("nan"), "z": 1.0}), STEP, INCONCLUSIVE),
        "another target": (dict(rec, target_id="visitor_y"), STEP, FAIL),
        "another speaker": (dict(rec, speaker_id="visitor_y"), STEP, FAIL),
        "another step": (dict(rec, step_at_s=9.0), STEP, FAIL),
        "another tick": (dict(rec, tick=CUE_TICK + 1), STEP, FAIL),
        "forged position": (dict(rec, participant={"x": rec["participant"]["x"] + 1.0,
                                                   "z": rec["participant"]["z"]}), STEP, FAIL),
    }
    for name, (r, step, want) in cases.items():
        assert _judge(j, _cue(r), step)["status"] == want, name
    # The line must be the cue's own utterance at its tick.
    assert _judge(_packets(0), _cue(rec))["status"] == FAIL
    assert _judge(_packets(0) + [_speech(text="something else")], _cue(rec))["status"] == FAIL
    assert _judge(_packets(0) + [_speech(tick=CUE_TICK + 6)], _cue(rec))["status"] == FAIL
    # No packets to corroborate the record: not judged.
    assert _judge([_speech()], _cue(rec))["status"] == INCONCLUSIVE
    # A cue that never fired is still no opportunity.
    none = dict(_cue(), payload=dict(_cue()["payload"], reason_code="NO_OPPORTUNITY"))
    assert _judge(j, none)["status"] == INCONCLUSIVE


def test_the_legacy_path_still_fails_a_clear_miss():
    """Only a miss within what a turning head covers since the packet becomes INCONCLUSIVE; a clear miss fails."""
    j = []
    for e in _packets(0):
        if e["actor_id"] == "robot_r" and abs(e["sim_time_ms"] - CUE_MS) <= 200:
            p = dict(e["payload"]["observer_pose"])
            p["head_yaw_rad"] = p["head_yaw_rad"] + 1.2          # Robot R looking well toward the participant
            e = dict(e, payload=dict(e["payload"], observer_pose=p))
        j.append(e)
    out = _judge(j + [_speech()], _cue())
    assert out["status"] == FAIL and out["source"] == "PACKETS_LEGACY", out


def test_the_cue_line_is_matched_by_its_event_id():
    """The speech check uses the cue's own event id when the cue names one (not any similar line near it)."""
    step = dict(STEP, op="say")
    j = _packets(0) + [dict(_speech(), seq=1)]
    out = stimulus_checks(j + [dict(_cue(_record()), seq=2)], [step], "visitor_x")
    (row,) = [c for c in out["checks"] if c["op"] == "say"]
    assert row["status"] == PASS and out["scenario"]["status"] == PASS
    other = dict(_speech(), seq=1, payload=dict(_speech()["payload"], event_id="evt_000099"))
    out = stimulus_checks(_packets(0) + [other, dict(_cue(_record()), seq=2)], [step], "visitor_x")
    (row,) = [c for c in out["checks"] if c["op"] == "say"]
    assert row["status"] == FAIL


def test_the_firing_tick_is_corroborated_on_both_sides():
    """The S2c6 review: with only arming-era packets left, or the next packet displaced by 5 m, the record still
    passed, because only the nearest packet was compared."""
    rec = _record()
    old = [e for e in _packets(0) if e["sim_time_ms"] < 8100] + [_speech()]
    assert _judge(old, _cue(rec))["status"] == INCONCLUSIVE
    for phase in range(6):
        j = _packets(phase)
        # The first packet at or after the tick (an exact sample brackets the tick by itself).
        after = min((e for e in j if e["actor_id"] == "robot_r" and e["sim_time_ms"] >= CUE_MS),
                    key=lambda e: e["sim_time_ms"])
        pose = after["payload"]["observer_pose"]
        after["payload"]["observer_pose"] = dict(pose, x=pose["x"] + 5)
        assert _judge(j + [_speech()], _cue(rec))["status"] == FAIL, phase
    # A gap at the firing tick (no packet within 150 ms after it) is not judged.
    gap = [e for e in _packets(0) if not CUE_MS < e["sim_time_ms"] <= CUE_MS + 160]
    assert _judge(gap + [_speech()], _cue(rec))["status"] == INCONCLUSIVE
