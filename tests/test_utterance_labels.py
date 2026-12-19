"""PRISM preparation: evaluator truth per heard line, with no words. S2c (the S2b Windows review): intent, explicit
addressing and observer ambiguity are three facts, and a line with no addressee is unlabelled, never NOT_A_BID."""

import re
from pathlib import Path

import yaml

from range_service.eval.utterance_labels import LABELS_DIR, label_counts, label_problems, load_labels, utterance_labels

ROOT = Path(__file__).resolve().parents[1]


def _line(n, speaker, addressee, delivered, t=1000, text="words"):
    eid = f"evt_{n:06d}"
    return [{"kind": "SPEECH_EMITTED", "sim_time_ms": t, "actor_id": speaker,
             "payload": {"avatar_id": speaker, "addressee_id": addressee, "event_id": eid, "text": text,
                         "modality": "SIMULATED_TEXT_SPEECH"}},
            {"kind": "COMMS_EVENT", "sim_time_ms": t + 10, "actor_id": speaker,
             "payload": {"channel": "LOCAL", "source_event_id": eid, "delivered_to": delivered}}]


def test_explicit_addressees_label_and_an_absent_one_stays_unlabelled():
    j = (_line(1, "visitor_x", "robot_r", ["robot_r"]) + _line(2, "visitor_y", "visitor_z", ["robot_r", "visitor_z"])
         + _line(3, "visitor_y", None, ["robot_r", "visitor_x"]) + _line(4, "visitor_y", "visitor_z", ["visitor_z"])
         + _line(5, "robot_r", "visitor_x", ["visitor_x"]))
    rows = utterance_labels(j)
    # Sprint 2b read line 3 as NOT_A_BID because its addressee was absent: it is unlabelled and unscored now.
    assert [(r["label"], r["intent_source"], r["explicit"]) for r in rows] == [
        ("TO_ME", "EXPLICIT", "TO_ME"), ("TO_OTHER", "EXPLICIT", "TO_OTHER"), (None, "UNLABELLED", "NONE")]
    c = label_counts(rows)
    assert (c["TO_ME"], c["TO_OTHER"], c["NOT_A_BID"], c["heard"], c["scored"]) == (1, 1, 0, 3, 2)
    assert abs(c["coverage"] - 2 / 3) < 1e-9
    assert all("words" not in str(r) for r in rows)


def test_the_rear_cue_is_meant_for_robot_r_and_ambiguous_from_its_side():
    """The S2b Windows review: all three guided trials scored the cue NOT_A_BID. Authored intent says TO_ME; the
    explicit field stays NONE; ambiguity is Robot R's own and AMBIGUOUS."""
    j = _line(1, "visitor_x", None, ["robot_r"], text="Sorry, wait, I'm over here")
    labels = load_labels("SB12_ESCORT_GUIDED")
    (r,) = utterance_labels(j, "robot_r", labels)
    assert (r["intent"], r["intent_source"], r["explicit"], r["ambiguity"], r["scored"]) == (
        "TO_ME", "AUTHORED", "NONE", "AMBIGUOUS", True)
    # From another listener's side the same line is TO_OTHER, and its ambiguity is unlabelled (not authored).
    j2 = _line(1, "visitor_x", None, ["robot_r", "visitor_y"], text="Sorry, wait, I'm over here")
    (r2,) = utterance_labels(j2, "visitor_y", {"schema_version": "1.0", "lines": labels["lines"]})
    assert (r2["intent"], r2["ambiguity"]) == ("TO_OTHER", None)


def test_announcements_non_bids_conflicts_and_the_nth_repeat():
    labels = {"schema_version": "1.0", "lines": [
        {"speaker": "visitor_y", "text": "Attention everyone", "intent": {"to": "ALL"}},
        {"speaker": "visitor_y", "text": "Hmm", "intent": {"to": "NONE"}},
        {"speaker": "visitor_x", "text": "Help?", "nth": 2, "intent": {"to": "visitor_y"}},
        {"speaker": "visitor_x", "text": "You!", "intent": {"to": "robot_r"}}]}
    j = (_line(1, "visitor_y", None, ["robot_r"], text="Attention everyone") + _line(2, "visitor_y", None, ["robot_r"], text="Hmm")
         + _line(3, "visitor_x", "robot_r", ["robot_r"], text="Help?") + _line(4, "visitor_x", None, ["robot_r"], text="Help?")
         + _line(5, "visitor_x", "visitor_y", ["robot_r"], text="You!"))
    got = [(r["intent"], r["intent_source"]) for r in utterance_labels(j, "robot_r", labels)]
    assert got == [("TO_GROUP", "AUTHORED"), ("NOT_A_BID", "AUTHORED"), ("TO_ME", "EXPLICIT"),
                   ("TO_OTHER", "AUTHORED"), (None, "CONFLICT")]


def test_every_label_file_matches_its_scenario():
    scen = {p.stem: yaml.safe_load(p.read_text(encoding="utf-8")) for p in (ROOT / "configs" / "scenarios").glob("*.yaml")}
    files = sorted(LABELS_DIR.glob("*.yaml"))
    assert files, "no label files"
    for f in files:
        data = yaml.safe_load(f.read_text(encoding="utf-8"))
        assert data["scenario_id"] == f.stem and f.stem in scen, f
        assert label_problems(data, set(scen[f.stem]["cast"])) == [], f
        said = yaml.safe_dump(scen[f.stem]) + "".join(
            p.read_text(encoding="utf-8") for p in (ROOT / "godot_app" / "tests" / "fixtures" / "participant").glob("*.jsonl"))
        for ln in data["lines"]:
            assert ln["text"] in said, f"{f.name}: {ln['text']!r} is never said"
    assert label_problems({"schema_version": "1.0", "lines": [{"speaker": "nobody", "text": "x", "intent": {"to": "z"},
                                                               "ambiguity": {"robot_r": "MAYBE"}}]}, {"robot_r"}) != []


RUNTIME = ("agents", "horizon", "sensors", "link", "comms", "testworld", "viewer")


def test_no_agent_sense_or_world_code_can_read_a_label():
    """Changing only an evaluator label cannot change an agent's reading: nothing that builds a packet, a prompt,
    memory or a HORIZON feature imports the labels or names their folder; Godot's data export leaves them out
    (tools/godot_check.py also reruns SB-15 with every label flipped and compares journal and prompts)."""
    pattern = re.compile(r"utterance_labels|continuity_control|configs/labels|configs\" / \"labels|LABELS_DIR")
    offenders = []
    for pkg in RUNTIME:
        for f in (ROOT / "range_service" / pkg).rglob("*.py"):
            if pattern.search(f.read_text(encoding="utf-8")):
                offenders.append(str(f.relative_to(ROOT)))
    for f in ("range_service/eval/runner.py", "tools/run_scenario.py", "tools/export_godot_data.py"):
        if pattern.search((ROOT / f).read_text(encoding="utf-8")):
            offenders.append(f)
    assert offenders == []
    assert not (ROOT / "godot_app" / "data" / "labels").exists()
    assert not any("4471" in p.read_text(encoding="utf-8") and "continuity_marker" in p.read_text(encoding="utf-8")
                   for p in (ROOT / "godot_app" / "data" / "scenarios").glob("*.json"))


def test_an_always_abstaining_reader_passes_every_proposed_gate():
    """The S2c question: could a reader that never commits pass §5.5? Yes: it engages no one wrongly, misses no bid
    (a miss needs a committed wrong read) and holds every ambiguous line open. Only the abstention on clear
    positives, which §5.5 does not gate, shows it; S2-4 should add a limit on it."""
    from range_service.eval.utterance_labels import score_reads
    j = (_line(1, "visitor_x", "robot_r", ["robot_r"], t=1000) + _line(2, "visitor_x", "visitor_y", ["robot_r"], t=2000)
         + _line(3, "visitor_y", None, ["robot_r"], t=3000, text="Hmm") + _line(4, "visitor_x", None, ["robot_r"], t=4000, text="You!"))
    labels = {"schema_version": "1.0", "lines": [{"speaker": "visitor_y", "text": "Hmm", "intent": {"to": "NONE"}},
                                                 {"speaker": "visitor_x", "text": "You!", "intent": {"to": "robot_r"},
                                                  "ambiguity": {"robot_r": "AMBIGUOUS"}}]}
    rows = utterance_labels(j, "robot_r", labels)
    abstain = score_reads(rows, {}, a0_missed_share=0.0)
    assert abstain["passes_proposed_gates"] is True and abstain["abstain_clear_positive"] == 1.0
    assert abstain["false_engagement"] == 0.0 and abstain["missed_bids"] == 0.0 and abstain["ambiguous_held_open"] == 1.0
    eager = score_reads(rows, {r["event_id"]: ("TO_ME", "COMMIT") for r in rows}, a0_missed_share=0.0)
    assert eager["false_engagement"] == 1.0 and eager["passes_proposed_gates"] is False
    good = {rows[0]["event_id"]: ("TO_ME", "COMMIT"), rows[1]["event_id"]: ("TO_OTHER", "LEAN"),
            rows[2]["event_id"]: ("NOT_A_BID", "LEAN"), rows[3]["event_id"]: ("TO_ME", "HELD_OPEN")}
    g = score_reads(rows, good, a0_missed_share=0.0)
    assert g["passes_proposed_gates"] and g["abstain_clear_positive"] == 0.0
