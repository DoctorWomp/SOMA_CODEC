"""D-204: a staged turn counts only when the body really held it while the line was said."""

import copy
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

from range_service.eval.held_turn import held_turns
from range_service.eval.utterance_labels import label_problems, load_labels
from range_service.scenarios import event_problems
from tests.agent_helpers import CONFIGS

ROOT = Path(__file__).resolve().parents[1]
SCENE = CONFIGS.items["scenarios"]["SB17_HELD_TURN"]
AT = {"visitor_x": (15.0, 8.5), "robot_r": (15.0, 10.0), "visitor_y": (17.0, 8.5)}


def yaw(a, b):
    return math.atan2(-(AT[b][0] - AT[a][0]), -(AT[b][1] - AT[a][1]))


def journal(facing, start=2000, duration=2310, until=6000, said=True):
    """One staged line toward visitor_y: ``facing(t)`` is the speaker's yaw at each packet."""
    j = [{"kind": "SCENARIO_EVENT", "sim_time_ms": start, "actor_id": "visitor_x", "payload": {"index": 1, "resulting_event_ids": ["evt_1"] if said else []}}]
    if said:
        j.append({"kind": "SPEECH_EMITTED", "sim_time_ms": start, "actor_id": "visitor_x", "payload": {"event_id": "evt_1", "duration_ms": duration}})
    for t in range(100, until, 100):
        for who, (x, z) in AT.items():
            j.append({"kind": "OBSERVATION_DELIVERED", "actor_id": who, "sim_time_ms": t, "payload": {
                "sim_time_ms": t, "observations": [], "observer_pose": {"x": x, "z": z, "yaw_rad": facing(t) if who == "visitor_x" else 0.0}}})
    return j


ONE = {"events": [{"event_type": "turn_to", "actor": "visitor_x", "args": {"target": "visitor_y", "hold_s": 6}},
                  {"event_type": "say", "actor": "visitor_x", "args": {"to": "visitor_y", "text": "x"}}]}
TO_Y, TO_R = yaw("visitor_x", "visitor_y"), yaw("visitor_x", "robot_r")


def one(j):
    (row,) = held_turns(ONE, j)
    return row


def test_a_turn_that_lasts_the_line_is_held():
    row = one(journal(lambda t: TO_Y))
    assert row["status"] == "HELD" and row["worst_deg"] < 1 and row["others_deg"]["robot_r"] > 60


@pytest.mark.parametrize("gone", [2000, 3100, 4300])               # at the first word, in the middle, at the last one
def test_one_glance_away_during_the_line_undoes_it(gone):
    row = one(journal(lambda t: TO_R if t == gone else TO_Y))
    assert row["status"] == "NOT_HELD" and row["worst_at_ms"] == gone


def test_a_glance_before_or_after_the_line_does_not():
    assert one(journal(lambda t: TO_R if t < 1900 or t > 4500 else TO_Y))["status"] == "HELD"


def test_missing_poses_or_a_line_never_said_are_not_a_pass():
    j = [e for e in journal(lambda t: TO_Y) if not (e["kind"] == "OBSERVATION_DELIVERED" and e["actor_id"] == "visitor_x" and 3000 <= e["sim_time_ms"] <= 3200)]
    assert (one(j)["status"], one(j)["reason"]) == ("INCONCLUSIVE", "POSES_MISSING")
    j = [e for e in journal(lambda t: TO_Y) if e["actor_id"] != "visitor_y"]
    assert one(j)["status"] == "INCONCLUSIVE"
    assert one(journal(lambda t: TO_Y, said=False))["reason"] == "NOT_SAID"


def test_the_scene_is_balanced_and_its_labels_say_what_robot_r_can_tell():
    says = [e["args"] for e in SCENE["events"] if e["event_type"] == "say"]
    turns = [e["args"] for e in SCENE["events"] if e["event_type"] == "turn_to"]
    assert [a["to"] for a in says] == [a["target"] for a in turns] == ["robot_r", "visitor_y", "visitor_y", "robot_r"]
    assert says[0]["text"] == says[1]["text"] != says[2]["text"] == says[3]["text"] and all(a["hold_s"] for a in turns)
    labels = load_labels("SB17_HELD_TURN")
    assert label_problems(labels, set(SCENE["cast"])) == [] and {ln["ambiguity"]["robot_r"] for ln in labels["lines"]} == {"AMBIGUOUS"}


def test_no_other_scene_holds_a_turn_and_a_hold_has_limits():
    for name, s in CONFIGS.items["scenarios"].items():
        held = [e for e in s["events"] if "hold_s" in (e.get("args") or {})]
        assert bool(held) == (name == "SB17_HELD_TURN"), name
    for bad in (0, -1, 61, "6", True):
        s = copy.deepcopy(SCENE)
        s["events"][1]["args"]["hold_s"] = bad
        assert any("hold_s" in p for p in event_problems(s, 1, s["events"][1])), bad


def test_sb15_its_labels_and_the_frozen_scorer_are_main_s():
    """The original scene, labels and scorer, as on main 2903260 (line endings aside). A second reading is kept beside them, never in them."""
    for name, want in {
        "configs/scenarios/SB15_ADDRESSEE_CASES.yaml":
            "9f63434649cace17e1136a8af5d0410da8be0b24618debf50593d78f6ee9119c",
        "configs/labels/SB15_ADDRESSEE_CASES.yaml":
            "eaad083afaaef40287a01b56ae51c033c351e1d0e06427fa75ccc7dba50bbd73",
        "range_service/eval/utterance_labels.py":
            "275245081a8b359510c35c9072a1e3ea1ede0f2ed5fb789bb7e4402d83c5e708",
    }.items():
        assert hashlib.sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == want, name


def test_the_report_exits_by_what_it_found(tmp_path):
    def run(name, facing):
        d = tmp_path / name
        d.mkdir()
        (d / "run_manifest.json").write_text(json.dumps({"scenario_id": "SB17_HELD_TURN"}), encoding="utf-8")
        (d / "journal.jsonl").write_text("".join(json.dumps(e) + "\n" for e in journal(facing)), encoding="utf-8")
        return subprocess.run([sys.executable, "tools/held_turn_report.py", str(d)], cwd=ROOT, capture_output=True, text=True).returncode
    assert run("nothing_said", lambda t: TO_Y) == 2                  # the scene's own lines are not in this journal
