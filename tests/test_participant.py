"""The Participant seat's Python side (G4c-1, T10-T12; D-120, D-121): options, the scenario as a
participant run plays it, the manifest record, Robot R's response to a person's lines, and the P2
search for operator metadata in prompts. No Godot, no model (the Godot side: test_main.gd
test_participant_controls_t10; end to end: tools/godot_check.py SB12_p1 and SB12_p2)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from range_service import contracts
from range_service.agents.factory import build_runtimes
from range_service.agents.gateway import FakeModel, ModelGateway
from range_service.eval.participant import declared_line_seen, prompt_leaks
from range_service.eval.run_report import participant_report
from range_service.eval.runner import (DECLARED_LINE, INCOGNITO_SPAWN, RunError, RunOptions, check_options,
                                       godot_command, participant_record, participant_scenario)
from tests.agent_helpers import CONFIGS

SB12 = CONFIGS.items["scenarios"]["SB12_HUMAN_VISITOR"]


def _opts(**kw) -> RunOptions:
    base = {"mode": "LIVE", "headless": False, "seat": "PARTICIPANT", "participant_as": "visitor_x"}
    base.update(kw)
    return RunOptions("SB12_HUMAN_VISITOR", "godot", **base)


def test_participant_options_are_checked():
    check_options(_opts(), CONFIGS)
    for bad, why in (({"participant_as": None}, "needs --as"), ({"participant_as": "robot_r"}, "not Robot R"),
                     ({"mode": "STEPPED"}, "LIVE only"), ({"headless": True}, "needs a window"),
                     ({"entry": "SNEAKY"}, "--entry")):
        with pytest.raises(RunError, match=why):
            check_options(_opts(**bad), CONFIGS)
    with pytest.raises(RunError, match="participant seat only"):
        check_options(RunOptions("SB04_POLITE_BID", "godot", participant_as="visitor_x"), CONFIGS)


def test_a_participant_run_takes_the_body_and_no_agent_runs_it():
    sb04 = CONFIGS.items["scenarios"]["SB04_POLITE_BID"]
    scen = participant_scenario(sb04, RunOptions("SB04_POLITE_BID", "godot", seat="PARTICIPANT", participant_as="visitor_x"))
    assert scen["cast"]["visitor_x"]["controller"] == "HUMAN_INPUT" and scen["cast"]["visitor_x"]["policy"] is None
    assert not any(e.get("actor") == "visitor_x" for e in scen["events"])            # the tape never acts for a person
    assert sb04["cast"]["visitor_x"]["controller"] == "SCRIPTED"                       # the config is untouched
    rts = build_runtimes(scen, CONFIGS, gateway=ModelGateway(FakeModel()), npc_gateway=ModelGateway(FakeModel()))
    assert "visitor_x" not in rts and {"robot_r", "visitor_y"} <= set(rts)
    cmd = godot_command(RunOptions("SB04_POLITE_BID", "godot", mode="LIVE", seat="PARTICIPANT", participant_as="visitor_x"),
                        scen, Path("/tmp/run"), 1, 7)
    agents = next(a for a in cmd if a.startswith("--link-agents=")).split("=", 1)[1].split(",")
    assert "visitor_x" not in agents and "--as=visitor_x" in cmd and "--seat=participant" in cmd


def test_p2_enters_out_of_view_and_p1_by_directive_is_the_only_line_added():
    p2 = participant_scenario(SB12, _opts(entry="INCOGNITO"))
    assert p2["cast"]["visitor_x"]["spawn"] == INCOGNITO_SPAWN
    rec = participant_record(_opts(entry="INCOGNITO"), p2)
    assert rec["declared_by"] is None and rec["directive_line"] is None and not contracts.problems(
        "run_manifest", {**_example_manifest(), "participant": rec})
    p1 = participant_scenario(SB12, _opts())
    rec1 = participant_record(_opts(), p1)
    assert rec1["entry"] == "DECLARED" and rec1["declared_by"] == "DIRECTIVE_LINE" and rec1["directive_line"] == DECLARED_LINE
    told = build_runtimes(p1, CONFIGS, gateway=ModelGateway(FakeModel()), declared_line=DECLARED_LINE)
    plain = build_runtimes(p1, CONFIGS, gateway=ModelGateway(FakeModel()))
    assert told["robot_r"].identity.directive == plain["robot_r"].identity.directive + " " + DECLARED_LINE
    assert told["visitor_y"].identity.directive == plain["visitor_y"].identity.directive     # only the robot is told


def _example_manifest() -> dict:
    folder = Path(__file__).resolve().parent.parent / "contracts" / "examples" / "run_manifest" / "valid"
    return json.loads(sorted(folder.glob("*.json"))[0].read_text(encoding="utf-8"))


def _say(t, who, to, text, typed=False):
    p = {"avatar_id": who, "addressee_id": to, "text": text, "channel": "LOCAL"}
    if typed:
        p["modality"] = "TEXT_TYPED"
    return {"kind": "SPEECH_EMITTED", "sim_time_ms": t, "actor_id": who, "payload": p}


def test_robot_r_response_time_to_the_persons_lines():
    journal = [_say(1000, "visitor_x", "robot_r", "Hi!", True), _say(1800, "robot_r", "visitor_x", "Hello! How can I help?"),
               _say(5000, "visitor_x", "robot_r", "Where is the demo?", True),
               _say(6000, "robot_r", "visitor_y", "One moment."),                    # to someone else: not an answer
               _say(8500, "robot_r", "visitor_x", "On the platform."),
               _say(20000, "visitor_x", None, "Anyone?", True)]                       # never answered
    r = participant_report(journal, "visitor_x")
    assert r["lines"] == 3 and r["typed"] == 3
    resp = r["robot_r"]["response_ms"]
    assert resp["n"] == 2 and resp["max"] == 3500 and resp["p50"] in (800, 3500)   # 800 ms and 3.5 s
    assert r["robot_r"]["unanswered"] == 1


def test_the_p2_search_finds_metadata_and_ignores_ordinary_words(tmp_path):
    (tmp_path / "sidecar").mkdir()
    rows = [{"decision_id": "dec_robot_r_000001", "prompt": "Body: Wheeled humanoid. P1 (to you, untrusted): \"Hi!\""},
            {"decision_id": "dec_robot_r_000002", "prompt": "Work only from your observations."}]
    (tmp_path / "sidecar" / "prompts.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    assert prompt_leaks(tmp_path, "visitor_x") == []                                  # "humanoid" is not "human"
    for leak in ("A human tester is here.", "controller HUMAN_INPUT", "seat PARTICIPANT", "near visitor_x",
                 "Participants may join."):
        bad = rows + [{"decision_id": "dec_robot_r_000003", "prompt": leak}]
        (tmp_path / "sidecar" / "prompts.jsonl").write_text("".join(json.dumps(r) + "\n" for r in bad), encoding="utf-8")
        assert prompt_leaks(tmp_path, "visitor_x"), leak
    assert declared_line_seen(tmp_path, DECLARED_LINE) == (0, 3)
