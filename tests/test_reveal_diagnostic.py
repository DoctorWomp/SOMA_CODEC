"""S2c5 review: the Windows suite failed SB12_p3 once and its run folder was deleted with the suite's temporary
root. A failed P3 check now keeps a small typed diagnostic outside it, with no prompts and no words."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

CANARY = "canary-words-4471"


def _run(tmp_path):
    def entry(seq, kind, actor, t, payload):
        return {"schema_version": "1.0", "seq": seq, "tick_id": t * 60 // 1000, "sim_time_ms": t, "kind": kind,
                "actor_id": actor, "payload": payload}
    j = [entry(0, "SPEECH_EMITTED", "visitor_x", 30133,
               {"avatar_id": "visitor_x", "event_id": "evt_000090", "text": "I'm the tester " + CANARY,
                "addressee_id": "robot_r"}),
         entry(1, "OBSERVATION_DELIVERED", "robot_r", 30200,
               {"observer_id": "robot_r", "sim_time_ms": 30200,
                "observations": [{"kind": "AUDIO_SPEECH", "event_id": "evt_000090"}]}),
         entry(2, "ACTION_RESOLVED", "robot_r", 30233,
               {"request": {"action_request_id": "req_1", "action": "SPEAK",
                            "args": {"text": CANARY, "addressee_id": "visitor_x"}},
                "result": {"accepted": True, "reason_code": "OK"}}),
         entry(3, "SPEECH_EMITTED", "robot_r", 30233,
               {"avatar_id": "robot_r", "event_id": "evt_000091", "text": CANARY, "addressee_id": "visitor_x"})]
    (tmp_path / "sidecar").mkdir(parents=True)
    (tmp_path / "journal.jsonl").write_text("\n".join(json.dumps(e) for e in j) + "\n", encoding="utf-8")
    rec = {"agent_id": "robot_r", "decision_id": "dec_robot_r_000031", "based_on_tick_id": 1812,
           "triggers": ["SPEECH_TO_ME"], "fallback": None, "action_request_ids": ["req_1"],
           "model_calls": [{"outcome": "VALID", "response_text": json.dumps(
               {"actions": [{"action": "SPEAK", "args": {"text": CANARY, "addressee_id": "visitor_x"}}]})}]}
    (tmp_path / "sidecar" / "decision_records.jsonl").write_text(json.dumps(rec) + "\n", encoding="utf-8")
    return SimpleNamespace(run_dir=tmp_path, exit_code=0, godot_errors=[], summary={"sidecar_problems": [],
                                                                                    "integrity": {"valid": True}})


def test_the_reveal_diagnostic_holds_the_chain_and_no_words(tmp_path):
    import godot_check   # noqa: PLC0415
    d = godot_check.reveal_diagnostic(_run(tmp_path))
    assert d["reveal"] == {"at_ms": 30133, "event_id": "evt_000090", "addressee_id": "robot_r",
                           "delivered_to_robot_r_ms": 30200}
    (dec,) = d["decisions"]
    assert dec["triggers"] == ["SPEECH_TO_ME"] and dec["call_outcomes"] == ["VALID"]
    assert dec["proposed"] == [{"action": "SPEAK", "addressee_id": "visitor_x"}]
    assert dec["gate"] == [{"request_id": "req_1", "action": "SPEAK", "accepted": True, "reason_code": "OK",
                            "addressee_id": "visitor_x"}]
    assert d["robot_r_next_speech"] == {"at_ms": 30233, "addressee_id": "visitor_x"}
    text = json.dumps(d)
    assert CANARY not in text and "tester" not in text


def test_a_diagnostic_is_kept_outside_the_suites_temporary_root(tmp_path, monkeypatch):
    import godot_check   # noqa: PLC0415
    monkeypatch.setattr(godot_check, "REPO", tmp_path)
    path = godot_check.keep_diagnostic("SB12_p3", {"reveal": None})
    assert path.is_file() and path.parent.parent == tmp_path / "runs" / "_check_failures"


def test_model_text_never_reaches_the_diagnostic(tmp_path):
    """The S2c6 review: arbitrary model text in an action or addressee field was copied into the diagnostic. Only a
    VALID call's actions are read, an action only from the contract's vocabulary, a target only when it is one of
    the run's avatars, a handle or an anonymous track id."""
    import godot_check   # noqa: PLC0415
    r = _run(tmp_path)
    path = tmp_path / "sidecar" / "decision_records.jsonl"
    rec = json.loads(path.read_text(encoding="utf-8"))
    call = rec["model_calls"][0]
    call["response_text"] = json.dumps({"actions": [
        {"action": []}, {"action": {}}, {"action": CANARY}, {"action": "SPEAK", "args": {"addressee_id": CANARY}},
        {"action": "SPEAK", "args": {"addressee_id": "P2"}}, {"action": "TURN_TO", "args": {"addressee_id": "visitor_x"}},
        "not a mapping"]})
    for outcome in ("VALID", "INVALID_OUTPUT"):
        call["outcome"] = outcome
        path.write_text(json.dumps(rec) + "\n", encoding="utf-8")
        d = godot_check.reveal_diagnostic(r)
        (dec,) = d["decisions"]
        assert CANARY not in json.dumps(d) and dec["call_outcomes"] == [outcome]
        if outcome == "VALID":
            assert dec["proposed"] == [{"action": "SPEAK", "addressee_id": None},
                                       {"action": "SPEAK", "addressee_id": "P2"},
                                       {"action": "TURN_TO", "addressee_id": "visitor_x"}]
        else:
            assert dec["proposed"] == []
