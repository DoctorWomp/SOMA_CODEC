"""D-204: the blind second reading. The cards hold what one observer had and nothing else; the labels stay closed until the answers are locked."""

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import annotate_lines  # noqa: E402

from range_service.eval import annotate as A  # noqa: E402


def packet(t, *obs, who="robot_r", yaw=0.0):
    return {"kind": "OBSERVATION_DELIVERED", "actor_id": who, "sim_time_ms": t, "payload": {
        "sim_time_ms": t, "observations": list(obs), "observer_pose": {"x": 1.0, "z": 2.0, "yaw_rad": yaw}}}


def seen(track, b=0.0, r=1.5):
    return {"kind": "VISUAL_PRESENCE", "track_id": track, "range_m": r, "bearing_rad": b, "validity": "OBSERVED", "value": {}}


def heard(event, track, words, onset, b=0.0):
    return {"kind": "AUDIO_SPEECH", "event_id": event, "track_id": track, "range_m": 1.5 if track else None, "bearing_rad": b, "validity": "OBSERVED",
            "value": {"channel": "LOCAL", "onset_ms": onset, "text": words}}


def said(t, who, event, words, to=None):
    return {"kind": "SPEECH_EMITTED", "actor_id": who, "sim_time_ms": t, "payload": {"avatar_id": who, "event_id": event, "text": words, "addressee_id": to}}


def journal():
    x, y = "anon_xxxxxxxxxx", "anon_yyyyyyyyyy"
    return [packet(900, seen(x), seen(y, -0.9)), said(1000, "visitor_x", "evt_1", "Could you help me?", "visitor_y"),
            packet(1100, seen(x), seen(y, -0.9), heard("evt_1", x, "Could you help me?", 1000)),
            said(1200, "robot_r", "evt_2", "SECRET REPLY TO THE LINE", "visitor_x"),
            packet(3000, seen(x), {"kind": "AUDIO_SPEECH_END", "event_id": "evt_1", "track_id": x, "value": {}}),
            said(4000, "visitor_y", "evt_3", "Yes?", "visitor_x"), packet(4100, seen(x), seen(y, -0.9), heard("evt_3", y, "Yes?", 4000, -0.9)),
            said(6000, "visitor_y", "evt_4", "TOO LATE TO COUNT"), packet(6100, seen(y), heard("evt_4", y, "TOO LATE TO COUNT", 6000))]


def test_a_card_is_what_the_observer_had_and_no_more():
    first = A.cards(journal(), "robot_r")[0]["text"]
    assert 'Person A, 1.5 m away, straight ahead: "Could you help me?"' in first and "Person B: 1.5 m away, 50 degrees to your right" in first
    assert "Yes?" in first                                              # inside the four seconds
    assert "SECRET REPLY" not in first and "TOO LATE" not in first      # its own answer to the line, and what came after
    whole = json.dumps([c["text"] for c in A.cards(journal(), "robot_r")])
    assert not re.search(r"visitor_|robot_r|evt_|anon_|addressee|intent|label|yaw|SB-?1", whole, re.I)


def test_changing_whom_a_line_was_for_or_where_a_body_faced_changes_no_card():
    other = journal()
    for e in other:
        if e["kind"] == "SPEECH_EMITTED":
            e["payload"]["addressee_id"] = "robot_r"
    other += [packet(1100, who="visitor_x", yaw=3.0)]
    assert A.cards(other, "robot_r") == A.cards(journal(), "robot_r")


def _run(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    rows = journal()
    for i, e in enumerate(rows):
        e.update(seq=i, tick_id=e["sim_time_ms"] * 60 // 1000)
        if e["kind"] == "SPEECH_EMITTED":
            e["payload"].setdefault("channel", "LOCAL")
    (run / "journal.jsonl").write_text("".join(json.dumps(e) + "\n" for e in rows), encoding="utf-8")
    (run / "run_manifest.json").write_text(json.dumps({"scenario_id": "SB15_ADDRESSEE_CASES"}), encoding="utf-8")
    return run


def test_the_labels_stay_closed_until_every_answer_is_locked(tmp_path, capsys):
    d = tmp_path / "cards"
    tool = annotate_lines.main
    assert tool(["prepare", str(_run(tmp_path)), "--dir", str(d)]) == 0
    assert tool(["prepare", str(tmp_path / "run"), "--dir", str(d)]) == 2                    # never a second set over the first
    n = len(json.loads((d / "cards.json").read_text(encoding="utf-8")))
    path = d / "answers_one.json"
    assert tool(["compare", str(d), "--name", "one"]) == 2
    full = {"answers": {str(i): {"whom": "CANNOT_TELL", "sure": "OPEN", "why": ""} for i in range(1, n + 1)}}
    path.write_text(json.dumps({"answers": {"1": full["answers"]["1"]}}), encoding="utf-8")
    assert tool(["lock", str(d), "--name", "one"]) == 1
    path.write_text(json.dumps(full), encoding="utf-8")
    assert tool(["compare", str(d), "--name", "one"]) == 2                                   # complete, and still not locked
    out = capsys.readouterr().out
    assert "author" not in out.lower().replace("authored", "") and not (d / "compared_one.json").exists()
    assert tool(["lock", str(d), "--name", "one"]) == 0
    assert tool(["compare", str(d), "--name", "one"]) == 0 and (d / "compared_one.json").exists()
    changed = json.loads(path.read_text(encoding="utf-8"))
    changed["answers"]["1"] = {"whom": "ME", "sure": "SETTLED", "why": ""}
    path.write_text(json.dumps(changed), encoding="utf-8")
    assert tool(["compare", str(d), "--name", "one"]) == 2                                   # changed after the lock


def test_both_readings_are_shown_and_neither_is_changed():
    key = [{"card": 1, "event_id": "a", "heard_at_ms": 1}, {"card": 2, "event_id": "b", "heard_at_ms": 2}, {"card": 3, "event_id": "c", "heard_at_ms": 3}]
    answers = {"answers": {"1": {"whom": "ME", "sure": "LEANING"}, "2": {"whom": "CANNOT_TELL", "sure": "OPEN"}, "3": {"whom": "NOBODY", "sure": "SETTLED"}}}
    labels = [{"event_id": "a", "intent": "TO_OTHER", "ambiguity": "CLEAR"}, {"event_id": "b", "intent": "TO_ME", "ambiguity": "CLEAR"}, {"event_id": "c", "intent": None, "ambiguity": None}]
    got = [(r["intent"], r["what_could_be_told"]) for r in A.compare(key, answers, labels)]
    assert got == [("DISAGREE", "AGREE"), ("READER_CANNOT_TELL", "DISAGREE"), ("UNLABELLED", "UNLABELLED")]


@pytest.mark.parametrize("a", [{"whom": "CANNOT_TELL", "sure": "LEANING"}, {"whom": "ME", "sure": "OPEN"}, {"whom": "ROBOT", "sure": "SETTLED"}])
def test_an_answer_says_what_it_can_say(a):
    assert A.answer_problems({"answers": {"1": a}}, 1)


def test_a_readers_name_is_a_short_label():
    with pytest.raises(SystemExit):
        annotate_lines._answers(Path("."), "Some One")


def test_nothing_that_runs_imports_the_cards_or_the_stage_check():
    for path in (ROOT / "range_service").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if path.name not in ("annotate.py", "held_turn.py"):
            assert "eval.annotate" not in text and "eval.held_turn" not in text, path
