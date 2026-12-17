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
    assert "| tail | – | – | INCOMPLETE (no run completed) |" in joined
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


def test_d87_verdicts():
    assert ab_runs.d87_verdict({"total_ms_p95": 3000, "calls": 20, "fallbacks": 1}, True) == "MET"
    assert ab_runs.d87_verdict({"total_ms_p95": 4100, "calls": 20, "fallbacks": 1}, True) == "BORDERLINE (NOT MET, repeat)"
    assert ab_runs.d87_verdict({"total_ms_p95": 3000, "calls": 20, "fallbacks": 4}, True) == "NOT MET"
    assert ab_runs.d87_verdict({"total_ms_p95": 3000, "calls": 20, "fallbacks": 1}, False) == "INCOMPLETE"


def test_main_prints_planned_ids_on_a_dry_run(capsys):
    assert ab_runs.main(["--dry-run", "--batch", "x", "--runs", "1"]) == 0
    assert "planned run ids: x_01_default x_02_tail" in capsys.readouterr().out
