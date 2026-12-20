"""Sprint 2b (measurement only): where Robot R's time went, from its decision records."""

from range_service.eval.live_diag import inference_diagnosis, trigger_class


def _rec(n, trig, outcome, total, stream=None, fallback=None, error=None):
    call = {"outcome": outcome, "timings": {"total_ms": total}, "error": error}
    if stream is not None:
        call["stream"] = stream
    return {"agent_id": "robot_r", "decision_id": f"dec_robot_r_{n:06d}", "triggers": [trig],
            "model_calls": [call], "fallback": fallback}


def test_timeouts_are_told_apart_by_whether_content_came():
    recs = [_rec(1, "ADDRESSED_SPEECH", "VALID", 1800, {"first_token_ms": 700, "tokens": 60}),
            _rec(2, "ADDRESSED_SPEECH", "TIMEOUT", 4000, {"first_token_ms": None, "tokens": 0}, {"reason": "TIMEOUT"}),
            _rec(3, "PULSE_REVIEW", "TIMEOUT", 4000, {"first_token_ms": 2900, "tokens": 31}, {"reason": "TIMEOUT"}),
            _rec(4, "WAKE", "TIMEOUT", 4000, None, {"reason": "TIMEOUT"}),
            _rec(5, "WAKE", "TIMEOUT", 200, None, {"reason": "TIMEOUT"}, error="dropped before reaching the model: x"),
            _rec(6, "PARTNER_LEFT", "VALID", 3500, {"first_token_ms": 1200, "tokens": 40})]
    d = inference_diagnosis(recs)
    # Older 2b records (first_token_ms, tokens) are read as first content and chunks.
    assert d["timeouts_by_kind"] == {"NO_CONTENT_YET": 1, "CONTENT_STARTED": 1, "UNKNOWN": 1}
    assert d["first_content_ms"]["completed_p50"] in (700, 1200) and d["first_content_ms"]["timed_out_p50"] == 2900
    assert d["content_chunks_before_timeout"] == {"n": 1, "p50": 31, "max": 31}
    a = d["by_trigger"]["addressed"]
    assert a["decisions"] == 2 and a["fallbacks"] == 1 and a["completed_by_ms"] == {"2000": 0.5, "3000": 0.5,
                                                                                    "4000": 0.5, "6000": 0.5}
    assert d["by_trigger"]["partner"]["completed_by_ms"]["3000"] == 0.0 and d["by_trigger"]["partner"]["completed_by_ms"]["4000"] == 1.0


def test_completion_counts_the_repair_and_holds_apart():
    """The S2b Windows review: the per-trigger curve counted only first-attempt validity and missed three repaired
    answers. A repaired decision completes at the sum of its calls; FN1_HELD sits outside both curves."""
    rep = _rec(1, "ADDRESSED_SPEECH", "INVALID_OUTPUT", 1500)
    rep["model_calls"].append({"outcome": "VALID", "timings": {"total_ms": 1200}})
    ok = _rec(2, "ADDRESSED_SPEECH", "VALID", 1800, {"first_content_ms": 500, "content_chunks": 54,
                                                      "server_tokens": 60})
    held = _rec(3, "ADDRESSED_SPEECH", "VALID", 900, None, {"reason": "FN1_HELD"})
    d = inference_diagnosis([rep, ok, held])
    a = d["by_trigger"]["addressed"]
    assert a["decisions"] == 2 and a["held"] == 1 and a["fallbacks"] == 0
    assert a["completed_by_ms"] == {"2000": 0.5, "3000": 1.0, "4000": 1.0, "6000": 1.0}
    assert a["first_attempt_by_ms"] == {"2000": 0.5, "3000": 0.5, "4000": 0.5, "6000": 0.5}
    # Chunks are not tokens: the server's own count is reported beside them.
    assert d["server_tokens_minus_chunks"] == {"n": 1, "p50": 6, "min": 6, "max": 6}


def test_trigger_classes():
    assert [trigger_class(t) for t in (["ADDRESSED_SPEECH"], ["SPEECH_ONSET"], ["PARTNER_LEFT"], ["PULSE_REVIEW"],
                                       ["WAKE_TARGET_LOST"], None)] == ["addressed", "speech", "partner",
                                                                       "pulse_review", "wake", "other"]


def test_frames_without_a_scenario_clock_are_unavailable(tmp_path):
    import json
    from range_service.eval.run_report import frames_beside_calls

    path = tmp_path / "frames.json"
    for ticks in ([-1, -1, -1], [-1, 0, 999]):
        path.write_text(json.dumps({"frame_ms": [16, 16, 16], "frame_sim_ms": ticks}), encoding="utf-8")
        assert frames_beside_calls(path, [])["available"] is False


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


def test_frames_are_set_beside_calls_on_the_wall_clock(tmp_path):
    """S2c: with frame_unix_ms and each call's wall start and end, frames and calls share one clock; a timeline
    that goes backwards is refused; overall frame statistics stay elsewhere (frame_summary)."""
    import json
    from range_service.eval.run_report import frames_beside_calls
    t0 = 1_797_000_000_000
    frames, wall, sim = [], [], []
    for k in range(1250):
        t = k * 16
        wall.append(t0 + t)
        sim.append(-1)                                  # the sim clock unset: the wall clock still aligns
        frames.append(40.0 if 5000 <= t <= 8000 else 16.0)
    (tmp_path / "frames.json").write_text(json.dumps({"frame_ms": frames, "frame_sim_ms": sim, "frame_unix_ms": wall}),
                                          encoding="utf-8")
    recs = [{"agent_id": "robot_r", "based_on_tick_id": 9999, "model_calls": [
        {"timings": {"total_ms": 3000}, "wall": {"started_unix_ms": t0 + 5000, "ended_unix_ms": t0 + 8000}}]}]
    out = frames_beside_calls(tmp_path / "frames.json", recs)
    assert out["clock"] == "WALL" and out["robot_r"]["calls"] == 1
    assert out["robot_r"]["in_calls"]["p95_ms"] == 40.0 and out["robot_r"]["between"]["p95_ms"] == 16.0
    # Without wall times on the calls it falls back to the sim estimate, and the unset sim clock is refused.
    del recs[0]["model_calls"][0]["wall"]
    assert frames_beside_calls(tmp_path / "frames.json", recs) == {"available": False,
                                                                   "reason": "no usable frame times (all unset)"}
    back = list(wall)
    back[600] = back[10]
    (tmp_path / "back.json").write_text(json.dumps({"frame_ms": frames, "frame_unix_ms": back}), encoding="utf-8")
    recs[0]["model_calls"][0]["wall"] = {"started_unix_ms": t0 + 5000, "ended_unix_ms": t0 + 8000}
    assert frames_beside_calls(tmp_path / "back.json", recs)["reason"] == "the frame times go backwards"


def test_a_call_outside_the_frames_is_inconclusive_not_a_comparison(tmp_path):
    """The Sprint 2c Windows review: a call wholly outside the sampled frames read as available, WALL, with zero
    in-call frames. A side needs an overlapping call and enough frames in both bins; comparable also needs focus."""
    import json
    from range_service.eval.run_report import MIN_BIN_FRAMES, frames_beside_calls
    base = 1_800_000_000_000
    f = tmp_path / "frames.json"

    def write(unfocused):
        f.write_text(json.dumps({"frame_ms": [20] * 501, "frame_unix_ms": [base + 20 * i for i in range(501)],
                                 "unfocused_frames": unfocused}), encoding="utf-8")

    def trial(offset, length=3000):
        call = {"wall": {"started_unix_ms": base + offset, "ended_unix_ms": base + offset + length}}
        return frames_beside_calls(f, [{"agent_id": "robot_r", "model_calls": [call]}])
    write(0)
    ok = trial(3000)
    assert ok["robot_r"]["status"] == "OK" and ok["comparable"] is True and ok["focus"] == "FOCUSED"
    assert ok["robot_r"]["in_calls"]["frames"] >= MIN_BIN_FRAMES
    outside = trial(12000)
    assert outside["available"] is True and outside["comparable"] is False
    assert outside["robot_r"]["status"] == "INCONCLUSIVE" and outside["robot_r"]["reason"] == "no call overlaps the sampled frames"
    thin = trial(3000, length=200)
    assert thin["robot_r"]["reason"].startswith("fewer than")
    write(60)                                                      # 12% of frames without focus
    assert trial(3000)["focus"] == "UNFOCUSED" and trial(3000)["comparable"] is False


def test_frames_are_split_by_which_server_had_a_call_open(tmp_path):
    import json
    from range_service.eval.run_report import frames_beside_calls
    base = 1_800_000_000_000
    frames = [40.0 if 6000 <= 20 * i <= 8000 else 17.0 for i in range(600)]
    (tmp_path / "frames.json").write_text(json.dumps({"frame_ms": frames, "frame_unix_ms": [base + 20 * i for i in range(600)],
                                                      "unfocused_frames": 0}), encoding="utf-8")
    recs = [{"agent_id": "robot_r", "model_calls": [{"wall": {"started_unix_ms": base + 3000, "ended_unix_ms": base + 7000}}]},
            {"agent_id": "npc_a", "model_calls": [{"wall": {"started_unix_ms": base + 6000, "ended_unix_ms": base + 9000}}]}]
    b = frames_beside_calls(tmp_path / "frames.json", recs)["by_server"]
    assert b["both"]["p95_ms"] == 40.0 and b["robot_r_only"]["p95_ms"] == 17.0 and b["neither"]["frames"] > 0
    from range_service.eval.run_report import warm_up_frames
    assert sum(v["frames"] for v in b.values()) == len(frames) - warm_up_frames(frames)   # the warm-up second is cut
