"""G4c-2 Part B4, P5 replay tapes (D-128): capture, the contract's checks beyond the schema, the
scenario a replay plays. No Godot (the replay itself: tools/godot_check.py, two stepped runs)."""

from __future__ import annotations

import json

import pytest
import yaml

from range_service import contracts
from range_service.agents.factory import build_runtimes
from range_service.tapes import CaptureError, capture, replay_scenario, request_of, tape_problems, to_yaml
from tests.agent_helpers import CONFIGS

MAPS, BODIES = CONFIGS.items["maps"], CONFIGS.items["bodies"]
TRACK = "anon_robotrrrr1"


def _resolved(t, rid, action, args, accepted=True, who="visitor_x"):
    return {"kind": "ACTION_RESOLVED", "sim_time_ms": t, "actor_id": who,
            "payload": {"request": {"action_request_id": rid, "agent_id": who, "action": action, "args": args},
                        "result": {"action_request_id": rid, "agent_id": who, "accepted": accepted,
                                   "reason_code": "OK" if accepted else "RATE_LIMITED"}}}


def _run(tmp_path, participant=True):
    manifest = {"run_id": "sb12_human_visitor_4212_x", "scenario_id": "SB12_HUMAN_VISITOR",
                "avatars": [{"avatar_id": "visitor_x", "body_id": "human_walker"}, {"avatar_id": "robot_r", "body_id": "wheeled_humanoid"}]}
    if participant:
        manifest["participant"] = {"avatar_id": "visitor_x", "entry": "INCOGNITO", "spawn": "spawn_walk_behind", "scripted": True}
    (tmp_path / "run_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    journal = [
        {"kind": "RUN_STARTED", "sim_time_ms": 66, "actor_id": None, "payload": {}},
        {"kind": "SCENARIO_EVENT", "sim_time_ms": 8066, "actor_id": "visitor_x",
         "payload": {"index": 4, "event_type": "participant_joins", "actor_id": "visitor_x", "reason_code": "OK"}},
        _resolved(9066, "hum_visitor_x_00001", "MOVE_TO", {"destination": {"x": 15.4, "z": 8.9}, "face_yaw_rad": 2.4}),
        _resolved(9100, "act_robot_r_00001", "LOOK_AT", {"target_id": "anon_x"}, who="robot_r"),
        _resolved(12066, "hum_visitor_x_00002", "SPEAK", {"channel": "LOCAL", "text": "Too soon", "addressee_id": TRACK}, False),
        _resolved(17066, "hum_visitor_x_00003", "SPEAK", {"channel": "LOCAL", "text": "Hi! Where is the cafe?", "addressee_id": TRACK}),
        _resolved(19066, "hum_visitor_x_00004", "GESTURE", {"gesture": "WAVE", "target_id": "anon_gonegone01"}),
    ]
    (tmp_path / "journal.jsonl").write_text("".join(json.dumps(e) + "\n" for e in journal), encoding="utf-8")
    (tmp_path / "viewer").mkdir()
    (tmp_path / "viewer" / "truth_tracks.json").write_text(json.dumps({"visitor_x": {TRACK: "robot_r"}}), encoding="utf-8")
    return tmp_path


def test_capture_keeps_the_persons_accepted_steps_with_times_facing_and_real_names(tmp_path):
    tape = capture(_run(tmp_path), "visitor_x", "my_visit")
    assert contracts.problems("replay_tape", tape) == []
    assert tape["start"] == {"spawn_id": "spawn_walk_behind", "at_ms": 8000}
    assert [(s["at_ms"], s["action"]) for s in tape["steps"]] == [(9000, "MOVE_TO"), (17000, "SPEAK"), (19000, "GESTURE")]
    assert tape["steps"][0]["args"]["face_yaw_rad"] == 2.4                  # D-122 facing kept
    assert tape["steps"][1]["args"]["addressee_id"] == "robot_r"            # the person's track id, named
    assert "target_id" not in tape["steps"][2]["args"]                      # someone it can't name: done at no one
    assert tape["source"]["scripted"] is True and tape["body_id"] == "human_walker"
    assert tape_problems(tape, MAPS, BODIES) == []
    assert yaml.safe_load(to_yaml(tape)) == tape                            # the file reads back as the same tape


def test_capture_refuses_a_run_without_that_participant(tmp_path):
    with pytest.raises(CaptureError):
        capture(_run(tmp_path, participant=False), "visitor_x", "my_visit")


def test_tape_problems_beyond_the_schema():
    tape = {"schema_version": "1.0", "tape_id": "t", "about": "x", "body_id": "no_body",
            "start": {"spawn_id": "nowhere", "at_ms": 0},
            "steps": [{"at_ms": 500, "action": "SPEAK", "args": {"channel": "LOCAL", "text": "Hi"}},
                      {"at_ms": 100, "action": "MOVE_TO", "args": {"destination": {"x": "far"}}}]}
    found = " | ".join(tape_problems(tape, MAPS, BODIES))
    assert "no_body" in found and "nowhere" in found and "before the step before it" in found and "steps[1] (MOVE_TO)" in found
    assert request_of("t", 0, "visitor_x", tape["steps"][0], 5)["action_request_id"] == "tape_t_0001"


def test_a_replay_plays_the_avatar_as_a_tape_not_an_agent():
    tape = CONFIGS.items["tapes"]["sb12_scripted_visit"]
    scen = replay_scenario(CONFIGS.items["scenarios"]["SB04_POLITE_BID"], tape, "visitor_x")
    assert scen["cast"]["visitor_x"]["controller"] == "REPLAY_TAPE" and scen["cast"]["visitor_x"]["spawn"] == tape["start"]["spawn_id"]
    assert not [e for e in scen["events"] if e.get("actor") == "visitor_x"]
    assert "visitor_x" not in build_runtimes(scen, CONFIGS)
