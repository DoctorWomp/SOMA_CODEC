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


def _row(key, intent, ambiguity="CLEAR", at=1000):
    return {"event_id": key, "intent": intent, "ambiguity": ambiguity, "scored": True, "at_ms": at}


CASES = [_row("p", "TO_ME"), _row("n", "TO_OTHER"), _row("a", "TO_ME", "AMBIGUOUS")]
GOOD = {"p": ("TO_ME", "COMMIT"), "n": ("TO_OTHER", "COMMIT"), "a": ("UNKNOWN", "HELD_OPEN")}


def _score(reads, rows=CASES, a0=0.5, **kw):
    from range_service.eval.utterance_labels import score_reads
    return score_reads(rows, reads, a0, min_lines=kw.pop("min_lines", 1), **kw)


def test_absence_is_never_restraint():
    """The Sprint 2c Windows review's matrix (S2c_Independent_Probes.py): the control passes; leaving out the
    ambiguous read, giving no reads, or UNKNOWN everywhere all passed on 847ff4b and must not."""
    ok = _score(GOOD)
    assert ok["verdict"] == "PASS" and ok["coverage"] == 1.0 and ok["effective_miss"] == 0.0
    no_amb = _score({k: v for k, v in GOOD.items() if k != "a"})
    assert no_amb["verdict"] == "FAIL" and no_amb["gates"]["coverage"] is False
    assert no_amb["ambiguous_held_open"] == 0.0 and no_amb["read_status"] == {"READ": 2, "MISSING": 1}
    empty = _score({})
    assert empty["verdict"] == "FAIL" and empty["coverage"] == 0.0 and empty["effective_miss_split"]["absent"] == 1
    unknown = _score({k: ("UNKNOWN", "UNKNOWN") for k in GOOD})
    assert unknown["verdict"] == "FAIL" and unknown["gates"]["abstain_clear_positive"] is False
    assert unknown["effective_miss_split"] == {"wrong_commitment": 0, "explicit_abstention": 1, "absent": 0}


def test_missing_denominators_and_unrated_ambiguity_are_not_success():
    one_negative = _score(GOOD, rows=[CASES[1]])
    assert one_negative["verdict"] == "INCONCLUSIVE" and one_negative["gates"]["effective_miss_vs_a0"] is None
    unrated = _score(GOOD, rows=[_row("p", "TO_ME", None)])
    assert unrated["lines"]["unrated"] == 1 and unrated["lines"]["clear_positive"] == 0 and unrated["verdict"] == "INCONCLUSIVE"
    assert _score(GOOD, a0=None)["verdict"] == "INCONCLUSIVE"                 # no A0 comparison, no pass
    assert _score(GOOD, min_lines=10)["short_groups"] == ["clear_positive", "clear_negative", "ambiguous"]
    group = _score(GOOD, rows=CASES + [_row("g", "TO_GROUP")])
    assert group["lines"]["to_group"] == 1 and group["verdict"] == "PASS"       # announcements reported apart


def test_reads_are_frozen_at_the_reply_deadline_and_malformed_reads_count_as_absent():
    late = dict(GOOD, p=[{"candidate": "TO_ME", "strength": "COMMIT", "at_ms": 1000 + 4500}])
    r = _score(late)
    assert r["read_status"]["LATE"] == 1 and r["verdict"] == "FAIL" and r["effective_miss_split"]["absent"] == 1
    # The latest revision by the deadline counts; a later revision cannot rewrite it.
    revised = dict(GOOD, p=[{"candidate": "UNKNOWN", "strength": "HELD_OPEN", "at_ms": 1200},
                            {"candidate": "TO_ME", "strength": "LEAN", "at_ms": 3000},
                            {"candidate": "TO_OTHER", "strength": "COMMIT", "at_ms": 9000}])
    assert _score(revised)["verdict"] == "PASS"
    for bad in (("TO_ME", "SURE"), ("SOMEONE", "COMMIT"), ("UNKNOWN", "COMMIT")):
        assert _score(dict(GOOD, p=bad))["read_status"]["MALFORMED"] == 1
    eager = _score({k: ("TO_ME", "COMMIT") for k in GOOD})
    assert eager["false_engagement"] == 1.0 and eager["verdict"] == "FAIL"
    worse_than_a0 = _score(dict(GOOD, p=("TO_OTHER", "LEAN")), a0=0.0)
    assert worse_than_a0["gates"]["effective_miss_vs_a0"] is False
