"""Sprint 2b (measurement only): where Robot R's time went, from its decision records."""

from range_service.eval.live_diag import inference_diagnosis, trigger_class


def _rec(n, trig, outcome, total, stream=None, fallback=None, error=None):
    call = {"outcome": outcome, "timings": {"total_ms": total}, "error": error}
    if stream is not None:
        call["stream"] = stream
    return {"agent_id": "robot_r", "decision_id": f"dec_robot_r_{n:06d}", "triggers": [trig],
            "model_calls": [call], "fallback": fallback}


def test_timeouts_are_told_apart_by_whether_a_token_came():
    recs = [_rec(1, "ADDRESSED_SPEECH", "VALID", 1800, {"first_token_ms": 700, "tokens": 60}),
            _rec(2, "ADDRESSED_SPEECH", "TIMEOUT", 4000, {"first_token_ms": None, "tokens": 0}, {"reason": "TIMEOUT"}),
            _rec(3, "PULSE_REVIEW", "TIMEOUT", 4000, {"first_token_ms": 2900, "tokens": 31}, {"reason": "TIMEOUT"}),
            _rec(4, "WAKE", "TIMEOUT", 4000, None, {"reason": "TIMEOUT"}),
            _rec(5, "WAKE", "TIMEOUT", 200, None, {"reason": "TIMEOUT"}, error="dropped before reaching the model: x"),
            _rec(6, "PARTNER_LEFT", "VALID", 3500, {"first_token_ms": 1200, "tokens": 40})]
    d = inference_diagnosis(recs)
    assert d["timeouts_by_kind"] == {"PREFILL_BOUND": 1, "GENERATION_BOUND": 1, "UNKNOWN": 1}
    assert d["first_token_ms"]["completed_p50"] in (700, 1200) and d["first_token_ms"]["timed_out_p50"] == 2900
    assert d["tokens_before_timeout"] == {"n": 1, "p50": 31, "max": 31}
    a = d["by_trigger"]["addressed"]
    assert a["decisions"] == 2 and a["fallbacks"] == 1 and a["completed_by_ms"] == {"2000": 0.5, "3000": 0.5,
                                                                                    "4000": 0.5, "6000": 0.5}
    assert d["by_trigger"]["partner"]["completed_by_ms"]["3000"] == 0.0 and d["by_trigger"]["partner"]["completed_by_ms"]["4000"] == 1.0


def test_trigger_classes():
    assert [trigger_class(t) for t in (["ADDRESSED_SPEECH"], ["SPEECH_ONSET"], ["PARTNER_LEFT"], ["PULSE_REVIEW"],
                                       ["WAKE_TARGET_LOST"], None)] == ["addressed", "speech", "partner",
                                                                       "pulse_review", "wake", "other"]


def test_frames_are_set_beside_the_model_calls(tmp_path):
    import json
    from range_service.eval.run_report import frames_beside_calls
    # 20 s of frames at 16 ms, 40 ms while Robot R's call (from 5 s, 3 s long) is in flight.
    frames, at = [], []
    for k in range(1250):
        t = k * 16
        at.append(t)
        frames.append(40.0 if 5000 <= t <= 8000 else 16.0)
    (tmp_path / "frames.json").write_text(json.dumps({"frame_ms": frames, "frame_sim_ms": at}), encoding="utf-8")
    recs = [{"agent_id": "robot_r", "based_on_tick_id": 300, "model_calls": [{"timings": {"total_ms": 3000}}]}]
    out = frames_beside_calls(tmp_path / "frames.json", recs)
    assert out["robot_r"]["in_calls"]["p95_ms"] == 40.0 and out["robot_r"]["between"]["p95_ms"] == 16.0
    assert out["npc"]["in_calls"]["frames"] == 0
    (tmp_path / "old.json").write_text(json.dumps({"frame_ms": frames}), encoding="utf-8")
    assert frames_beside_calls(tmp_path / "old.json", recs)["available"] is False


def test_gpu_memory_and_utilisation_are_read_from_one_query():
    from range_service.eval.run_report import VramSampler, parse_mem_util
    assert parse_mem_util("12345, 97\n") == (12345, 97)
    assert parse_mem_util("[N/A], [N/A]") == (None, None)
    v = VramSampler()
    v.samples, v.util = [12000, 13000, 12500], [40, 99, 100]
    u = v.summary()["util_pct"]
    assert u["max"] == 100 and u["at_95_or_more"] == round(2 / 3, 3)


def test_the_deadline_probe_lifts_only_robot_r_s_deadline():
    from range_service.agents.gateway import FakeModel, ModelGateway
    from range_service.agents.runmodels import Conditions, RunModels
    from range_service.agents.inference import load_inference
    inf = load_inference()
    gw = ModelGateway(FakeModel(), deadlines_ms={"FOCAL": 4000, "C2": 6000, "C1": 3000})
    rm = RunModels(focal=gw, conditions=Conditions(focal_deadline_ms=12000, model_stream=True).resolve(inf))
    rm._apply_conditions()
    assert gw.deadlines_ms == {"FOCAL": 12000, "C2": 6000, "C1": 3000}
    assert {"event": "DEADLINE_PROBE", "focal_deadline_ms": 12000} in rm.events
    default = Conditions().resolve(inf)
    assert default["focal_deadline_ms"] is None and default["model_stream"] is False
    import pytest
    with pytest.raises(ValueError):
        Conditions(focal_deadline_ms=50000).resolve(inf)
