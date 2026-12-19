"""G5b Part 0 (D-151): an A/B comparison is complete or it fails.

The G5a review found ``ab_runs.py`` caught a failed run, carried on, left an empty arm out of the table
and exited 0: the owner's three December 6 runs all failed and the report had only headings.
"""

from __future__ import annotations

import json
from pathlib import Path

from range_service.eval.runner import RunError
from tools import ab_runs


def _fake_run(root: Path, fail: set[str]):
    def run_one(arm: str, rid: str) -> Path:
        if rid in fail:
            raise RunError("Godot wrote no journal (exit code 1); see godot.log")
        d = root / rid
        (d / "sidecar").mkdir(parents=True)
        (d / "run_manifest.json").write_text(json.dumps({"scenario_id": "SB04_POLITE_BID",
                                                          "resolved_settings": {"headless": True}}), encoding="utf-8")
        (d / "summary.json").write_text(json.dumps({"vram_hygiene": {}}), encoding="utf-8")
        rec = {"agent_id": "robot_r", "decision_id": f"dec_robot_r_{rid}", "outcome": "VALID_FIRST_TRY",
               "total_ms": 3000, "fallback": False}
        (d / "sidecar" / "decision_records.jsonl").write_text(json.dumps(rec) + "\n", encoding="utf-8")
        return d
    return run_one


def _planned(batch="b"):
    return [(arm, f"{batch}_{n:02d}_{arm}") for n, arm in enumerate(ab_runs.plan(["default", "tail"], 3), start=1)]


def test_a_complete_batch_exits_zero_and_names_its_runs(tmp_path):
    planned = _planned()
    done, failed = ab_runs.run_batch(planned, _fake_run(tmp_path, set()))
    text, code = ab_runs.report("b", "# A/B", planned, done, failed)
    joined = "\n".join(text)
    assert code == 0 and not failed
    assert "| default | 3: b_01_default, b_03_default, b_05_default | 3:" in joined
    assert "INCOMPLETE" not in joined
    assert "bakeoff.py diagnose " + str(tmp_path / "b_01_default") in joined   # exactly its own runs


def test_an_arm_with_zero_of_three_fails_and_is_listed(tmp_path):
    planned = _planned()
    fail = {rid for arm, rid in planned if arm == "tail"}
    done, failed = ab_runs.run_batch(planned, _fake_run(tmp_path, fail))
    text, code = ab_runs.report("b", "# A/B", planned, done, failed)
    joined = "\n".join(text)
    assert code == 1
    assert "| tail | 3: b_02_tail, b_04_tail, b_06_tail | 0: – | 3: b_02_tail (Godot wrote no journal" in joined
    assert "| tail | – | – | – | – | INCOMPLETE (no run completed) |" in joined
    assert "| default | 3 |" in joined                     # the partial diagnostics are kept
    assert "INCOMPLETE: arm(s) tail lost runs" in joined


def test_an_arm_with_two_of_three_fails(tmp_path):
    planned = _planned()
    done, failed = ab_runs.run_batch(planned, _fake_run(tmp_path, {"b_04_tail"}))
    text, code = ab_runs.report("b", "# A/B", planned, done, failed)
    joined = "\n".join(text)
    assert code == 1
    assert "| tail | 3: b_02_tail, b_04_tail, b_06_tail | 2: b_02_tail, b_06_tail | 1: b_04_tail" in joined
    assert "| tail | 2 |" in joined
    assert any(x.startswith("| tail |") and x.endswith("| INCOMPLETE |") for x in text)   # the D-87 row
    assert "b_04_tail" not in joined.split("Diagnose exactly these runs:")[1]


NPC = {"C2": {"calls": 10}}      # an NPC model ran: D-87's 10% limit


def test_d87_verdicts():
    assert ab_runs.d87_verdict({"total_ms_p95": 3000, "calls": 20, "fallbacks": 1, "npc": NPC}, True) == "MET"
    assert ab_runs.d87_verdict({"total_ms_p95": 4100, "calls": 20, "fallbacks": 1, "npc": NPC}, True) == "BORDERLINE (NOT MET, repeat)"
    assert ab_runs.d87_verdict({"total_ms_p95": 3000, "calls": 20, "fallbacks": 4, "npc": NPC}, True) == "NOT MET"
    assert ab_runs.d87_verdict({"total_ms_p95": 3000, "calls": 20, "fallbacks": 1, "npc": NPC}, False) == "INCOMPLETE"


def test_d87_uses_the_approved_limits_alone_and_with_an_npc_model():
    """D-87 as approved (owner): at most 5% for Robot R alone, at most 10% with an NPC model."""
    row = {"total_ms_p95": 3000, "calls": 100, "decisions": 100, "fallbacks": 8}
    assert ab_runs.d87_verdict(dict(row, npc=NPC), True) == "MET"
    assert ab_runs.d87_verdict(dict(row, npc={}), True) == "NOT MET"


def test_a_p95_censored_by_timeouts_is_not_a_latency_s2_5():
    row = {"total_ms_p95": 4001, "calls": 48, "decisions": 47, "fallbacks": 17, "timeouts": 17,
           "timeout_share": round(17 / 48, 3), "npc": NPC}
    assert ab_runs.p95_censored(row) and ab_runs.d87_verdict(row, True).startswith("NOT MET (more than 5% timed out")


def test_intervals_resample_whole_runs_s2_5():
    # Three runs cannot give an interval; five can, and runs that differ widen it (design effect above 1).
    assert ab_runs.cluster_interval([(16, 6)] * 3) is None
    even = ab_runs.cluster_interval([(30, 3)] * 5)
    assert even["low"] == even["high"] == 0.1 and even["runs"] == 5 and even["decisions"] == 150
    uneven = ab_runs.cluster_interval([(30, 0), (30, 9), (30, 1), (30, 8), (30, 2)])
    assert uneven["low"] < 0.13 < uneven["high"] and uneven["design_effect"] > 1.5
    # A difference needs both arms resampled, at least 150 decisions each and an interval away from zero.
    small = ab_runs.difference_interval([(16, 6)] * 5, [(16, 1)] * 5)
    assert small["excludes_zero"] and not small["supports_a_change"]          # 80 decisions per arm: too few
    big = ab_runs.difference_interval([(40, 14)] * 5, [(40, 3)] * 5)
    assert big["supports_a_change"] and big["high"] < 0


def test_main_prints_planned_ids_on_a_dry_run(capsys):
    assert ab_runs.main(["--dry-run", "--batch", "x", "--runs", "1"]) == 0
    assert "planned run ids: x_01_default x_02_tail" in capsys.readouterr().out


# ---------- The Sprint 2a Windows review: D-87 at full precision, censored everywhere, separate fields ----------

def test_d87_compares_counts_at_full_precision():
    row = {"total_ms_p95": 3000, "timeout_share": 0.0, "npc": NPC, "fallbacks": 21}
    assert ab_runs.d87_verdict(dict(row, decisions=210, calls=210), True) in ("MET", "BORDERLINE (MET, repeat)")
    assert ab_runs.d87_verdict(dict(row, decisions=209, calls=209), True).startswith(("NOT MET", "BORDERLINE (NOT MET"))
    assert ab_runs.fallback_share({"fallbacks": 21, "decisions": 209}) > 0.10


def test_the_headline_table_censors_p95_too():
    row = {"arm": "default", "runs": 5, "calls": 81, "timeouts": 13, "timeout_share": 13 / 81, "total_ms_p95": 3998,
           "generated_tokens_p50": 60, "generated_tokens_max": 120, "npc": {}, "vram": {"other_programs_mib_max": None,
           "free_after_start_mib_min": None}, "vram_warnings": 0, "fallbacks": 13, "decisions": 79}
    text = "\n".join(ab_runs.lines([row]))
    assert "3998" not in text and "censored" in text


def test_the_verdict_record_keeps_execution_performance_load_and_sample_apart():
    row = {"arm": "default", "runs": 5, "calls": 81, "timeouts": 13, "timeout_share": 13 / 81, "total_ms_p95": 3998,
           "npc": NPC, "fallbacks": 13, "decisions": 79, "vram": {"other_programs_mib_max": 3247, "free_after_start_mib_min": 2237},
           "per_run": [(20, 3), (10, 1), (17, 5), (19, 3), (13, 1)]}
    rec = ab_runs.verdict_record(row, complete=True, planned=5)
    assert rec["execution"] == {"complete": True, "runs_planned": 5, "runs_completed": 5}
    p = rec["performance"]
    assert p["verdict"].startswith("NOT MET") and p["fallback_decisions"] == 13 and p["eligible_decisions"] == 79
    assert p["verdict_code"] == "NOT_MET_CENSORED"
    assert [ab_runs.verdict_code(v) for v in ("MET", "NOT MET", "BORDERLINE (MET, repeat)", "BORDERLINE (NOT MET, repeat)",
                                              "INCOMPLETE", "INCONCLUSIVE")] == [
        "MET", "NOT_MET", "BORDERLINE_MET", "BORDERLINE_NOT_MET", "INCOMPLETE", "INCONCLUSIVE"]
    assert p["limit"] == 0.10 and p["p95_ms"] is None and p["p95_censored"] is True
    assert rec["load"] == {"other_programs_mib_max": 3247, "free_after_start_mib_min": 2237,
                           "baseline_mib_limit": ab_runs.BASELINE_MIB, "under_load": True}
    assert rec["sample"]["sufficient_for_a_default_change"] is False and rec["sample"]["interval"]["runs"] == 5


def test_render_summary_sets_frames_beside_the_calls():
    runs = [{"render": {"resolution": "1920x1080", "preset": "v0", "frames": {"p95_ms": p, "unfocused_share": u,
                                                                               "vsync_mode": 1, "max_fps": 60},
                        "frames_beside_calls": {"robot_r": {"in_calls": {"p95_ms": p + 4}, "between": {"p95_ms": p - 2}}}},
             "integrity": {"agents": {"robot_r": {"packet_age_ms": {"p95": a}}}}}
            for p, u, a in ((32.0, 0.0, 3.8), (31.9, 0.0, 4.2), (32.1, 0.25, 3.6))]
    r = ab_runs.render_summary(runs)
    assert r["frame_p95_ms_median"] == 32.0 and r["frame_p95_ms_max"] == 32.1 and r["packet_age_p95_ms_max"] == 4.2
    assert r["unfocused_share_max"] == 0.25 and r["frame_p95_in_robot_calls_median"] == 36.0
    assert r["frame_p95_between_robot_calls_median"] == 30.0 and len(r["render_settings"]) == 1


def test_p95_is_censored_on_the_raw_counts_not_a_rounded_share():
    """The S2b Windows review: 6/119 is 5.04%; rounded to three places it read as 5.0% and was not censored."""
    assert ab_runs.p95_censored({"calls": 119, "timeouts": 6, "timeout_share": round(6 / 119, 3)})
    assert not ab_runs.p95_censored({"calls": 120, "timeouts": 6, "timeout_share": 0.05})
    assert ab_runs.p95_censored({"timeout_share": 0.051})          # no counts: the share decides
    assert not ab_runs.p95_censored({"calls": 0, "timeouts": 0, "timeout_share": None})


def _clean(**over):
    row = dict(arm="x", per_run=[(30, 0)] * 5, runs=5, calls=150, timeouts=0, decisions=150, fallbacks=0,
               timeout_share=0.0, total_ms_p95=2700, npc={}, vram={"other_programs_mib_max": 512})
    row.update(over)
    return row


def test_a_default_change_needs_completeness_no_load_a_sample_and_a_comparison():
    """The S2b Windows review: the sample flag was true for incomplete or loaded batches. size_met is the sample
    alone; default_change names every missing condition, and the old key now means all of them held."""
    good = {"supports_a_change": True, "low": 0.05, "high": 0.2, "excludes_zero": True, "decisions": [150, 150]}
    rec = ab_runs.verdict_record(_clean(), True, 5, good)
    assert rec["sample"]["size_met"] and rec["default_change"]["eligible"] and rec["default_change"]["missing"] == []
    assert rec["sample"]["sufficient_for_a_default_change"] is True
    cases = [(dict(complete=False), "INCOMPLETE"), (dict(row=_clean(vram={"other_programs_mib_max": 3100})), "UNDER_LOAD"),
             (dict(row=_clean(vram={})), "LOAD_UNKNOWN"), (dict(comparison=None), "NO_COMPARISON"),
             (dict(comparison=dict(good, supports_a_change=False)), "COMPARISON_INCONCLUSIVE"),
             (dict(row=_clean(per_run=[(20, 0)] * 5, decisions=100)), "SAMPLE_TOO_SMALL")]
    for over, reason in cases:
        rec = ab_runs.verdict_record(over.get("row", _clean()), over.get("complete", True), 5,
                                     over.get("comparison", good) if "comparison" in over else good)
        assert rec["default_change"]["eligible"] is False and reason in rec["default_change"]["missing"], reason
        assert rec["sample"]["sufficient_for_a_default_change"] is False
    # Without a comparison passed in (a single arm), nothing is eligible.
    assert ab_runs.verdict_record(_clean(), True, 5)["default_change"]["missing"] == ["NO_COMPARISON"]
    assert ab_runs.verdict_record(_clean(), True, 5)["sample"]["size_met"] is True
