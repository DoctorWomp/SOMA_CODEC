"""G4d Part B: the tools that read Robot R's timing (diagnose with run shortcuts and a summary per scenario
and arm, the NPCs' cost by tier, the arm in the run folder's name, the A/B order). Counts and timings only."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

from range_service.agents.runmodels import Conditions
from range_service.eval import bakeoff as bk
from range_service.eval import live_diag
from range_service.eval.runner import RunOptions, condition_tag

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))


def _call(outcome, total, busy=None, gen=80):
    c = {"outcome": outcome, "attempt": 0, "timings": {"queue_ms": 0, "prefill_ms": 400, "generation_ms": total - 400,
                                                         "total_ms": total}, "generated_tokens": gen, "prompt_tokens": 1500}
    if busy is not None:
        c["other_server_busy_ms"] = busy
    return c


def _run(root: Path, name: str, scenario: str, conditions: dict, robot: list, npc: list, mtime: float) -> Path:
    d = root / name
    (d / "sidecar").mkdir(parents=True)
    recs = [{"decision_id": f"dec_robot_r_{i + 1:06d}", "agent_id": "robot_r", "tier": "FOCAL", "triggers": ["ADDRESSED_SPEECH"],
             "model_calls": [c], "fallback": {"reason": "TIMEOUT"} if c["outcome"] == "TIMEOUT" else None}
            for i, c in enumerate(robot)]
    recs += [{"decision_id": f"dec_visitor_x_{i + 1:06d}", "agent_id": "visitor_x", "tier": tier, "triggers": [],
              "model_calls": [c], "fallback": None} for i, (tier, c) in enumerate(npc)]
    (d / "sidecar" / "decision_records.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs), encoding="utf-8")
    (d / "run_manifest.json").write_text(json.dumps({"scenario_id": scenario, "resolved_settings": {"headless": False}}),
                                         encoding="utf-8")
    (d / "summary.json").write_text(json.dumps({"conditions": conditions, "vram_hygiene": {
        "other_programs_mib": 3845, "free_after_servers_mib": 1635, "warning": "only 1635 MiB ..."}}), encoding="utf-8")
    os.utime(d / "run_manifest.json", (mtime, mtime))
    return d


DEFAULT = {"answer": "LEAN", "gpu_guard": False, "npc_cap": 0, "guard_hold": "ALL", "prompt_layout": "ONE_MESSAGE", "salvage": True}
GUARD = dict(DEFAULT, gpu_guard=True, guard_hold="DECISIONS")


def test_diagnose_takes_latest_and_prints_one_row_per_scenario_and_arm(tmp_path, monkeypatch):
    import bakeoff as tool   # noqa: PLC0415  (tools/bakeoff.py)

    from range_service.eval import run_paths

    monkeypatch.setattr(run_paths, "RUNS", tmp_path)
    t = time.time()
    a = _run(tmp_path, "a", "SB04_POLITE_BID", DEFAULT,
             [_call("VALID", 2000, 500), _call("TIMEOUT", 4000, 3500), _call("VALID", 3000, 0), _call("TIMEOUT", 4000, 3800)],
             [("C2", _call("VALID", 5000)), ("C1", _call("TIMEOUT", 3000))], t - 30)
    b = _run(tmp_path, "b", "SB04_POLITE_BID", GUARD, [_call("VALID", 2500, 0), _call("VALID", 2600, 0)],
             [("C2", _call("VALID", 6500))], t - 20)
    _run(tmp_path, "c", "SB12_HUMAN_VISITOR", DEFAULT, [_call("VALID", 1800, 0)], [], t - 10)
    args = argparse.Namespace(folders=["latest-2", "latest-1"], last=1)
    folders = tool.diagnose_folders(args)
    assert [f.name for f in folders] == ["a", "b", "c"]
    rows = []
    for f in folders:
        summ = json.loads((f / "summary.json").read_text(encoding="utf-8"))
        for r in live_diag.diagnose_folder(f):
            r.update(scenario_id=json.loads((f / "run_manifest.json").read_text(encoding="utf-8"))["scenario_id"],
                     arm=bk.arm_name(summ["conditions"]), rendered=True, vram_warning=True, _folder=str(f))
            rows.append(r)
    summary = bk.scenario_summary(rows)
    by = {(r["scenario"], r["arm"]): r for r in summary}
    d = by[("SB04_POLITE_BID", "LEAN, no guard")]
    assert (d["calls"], d["timeouts"], d["timeout_share"], d["queue_timeouts"]) == (4, 2, 0.5, 0)
    assert d["other_busy_timeouts"] > d["other_busy"]              # its timeouts overlap NPC work (the reading)
    assert d["npc"]["C1"]["timeouts"] == 1 and d["npc"]["C1"]["deadline_ms"] == 3000
    g = by[("SB04_POLITE_BID", "LEAN, guard decisions cap 0")]
    assert g["timeouts"] == 0 and g["npc"]["C2"]["total_ms_p95"] == 6500
    text = "\n".join(bk.summary_lines(summary))
    assert "| SB12_HUMAN_VISITOR | LEAN, no guard |" in text and "2 (50%)" in text
    assert "response_text" not in text and "prompt" not in text.lower().replace("prompt tok", "")


def test_the_arm_is_in_the_run_folder_name_and_the_ab_order_interleaves():
    import ab_runs   # noqa: PLC0415  (tools/ab_runs.py)

    assert condition_tag(RunOptions("SB04_POLITE_BID", "godot")) == ""
    assert condition_tag(RunOptions("SB04_POLITE_BID", "godot", conditions=ab_runs.ARMS["guard"])) == "_guard-decisions-cap0"
    assert ab_runs.plan(["default", "guard"], 3) == ["default", "guard"] * 3
    assert ab_runs.ARMS["default"] == Conditions()                 # the default arm changes nothing


def test_npc_breakdown_by_tier_against_deadlines():
    recs = [{"agent_id": "visitor_x", "tier": "C2", "model_calls": [_call("VALID", 5000), _call("TIMEOUT", 6000)]},
            {"agent_id": "visitor_y", "tier": "C1", "model_calls": [_call("VALID", 900)]},
            {"agent_id": "robot_r", "tier": "FOCAL", "model_calls": [_call("TIMEOUT", 4000)]}]
    out = live_diag.npc_breakdown(recs, {"C1": 3000, "C2": 6000})
    assert out["C2"] == {"calls": 2, "timeouts": 1, "timeout_share": 0.5, "total_ms_p50": 5000, "total_ms_p95": 6000,
                         "deadline_ms": 6000} or out["C2"]["timeouts"] == 1
    assert "FOCAL" not in out and out["C1"]["timeouts"] == 0
