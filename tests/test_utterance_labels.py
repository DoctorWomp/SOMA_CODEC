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


def _row(key, intent, ambiguity="CLEAR", at=5000, run="r1", scene=None):
    return {"event_id": key, "intent": intent, "ambiguity": ambiguity, "scored": True, "at_ms": at,
            "observer": "robot_r", "run": run, "scene": scene or key}


CASES = [_row("p", "TO_ME"), _row("n", "TO_OTHER"), _row("a", "TO_ME", "AMBIGUOUS")]
# Enough clear negatives that a clean count clears the false-engagement upper bound (0 of 59: 4.95%).
NEGATIVES = [_row(f"m{i}", "NOT_A_BID") for i in range(59)]


def _rev(cand, strength, at=5100, rev=1):
    return [{"candidate": cand, "strength": strength, "at_ms": at, "revision": rev}]


def _key(k, run="r1"):
    return (run, "robot_r", k)


GOOD = {_key("p"): _rev("TO_ME", "COMMIT"), _key("n"): _rev("TO_OTHER", "COMMIT"),
        _key("a"): _rev("UNKNOWN", "HELD_OPEN"), **{_key(f"m{i}"): _rev("NOT_A_BID", "LEAN") for i in range(59)}}


def _score(reads, rows=CASES + NEGATIVES, a0_miss=0.5, **kw):
    """Scored with a matched A0 baseline whose effective miss is ``a0_miss`` (built on the same clear positives)."""
    from range_service.eval.utterance_labels import matched_baseline, score_reads
    pos = [r for r in rows if r.get("intent") == "TO_ME" and r.get("ambiguity") == "CLEAR"]
    a0 = None
    if a0_miss is not None:
        a0 = matched_baseline(rows, {})
        a0["effective_miss"] = a0_miss if pos else None
    return score_reads(rows, reads, a0, min_lines=kw.pop("min_lines", 1), min_scenes=kw.pop("min_scenes", 1), **kw)


def test_absence_is_never_restraint():
    """The Sprint 2c Windows review's matrix: the control passes; leaving out the ambiguous read, giving no reads, or
    UNKNOWN everywhere must not."""
    ok = _score(GOOD)
    assert ok["verdict"] == "PASS" and ok["coverage"] == 1.0 and ok["effective_miss"] == 0.0, ok["reasons"]
    no_amb = _score({k: v for k, v in GOOD.items() if k != _key("a")})
    assert no_amb["verdict"] == "FAIL" and no_amb["gates"]["coverage"] is False
    assert no_amb["read_status"] == {"READ": 61, "MISSING": 1}
    empty = _score({})
    assert empty["verdict"] == "FAIL" and empty["coverage"] == 0.0 and empty["effective_miss_split"]["absent"] == 1
    unknown = _score({k: _rev("UNKNOWN", "UNKNOWN") for k in GOOD})
    assert unknown["verdict"] == "FAIL" and unknown["gates"]["abstain_clear_positive"] is False


def test_missing_denominators_unrated_ambiguity_and_an_unmatched_baseline_are_not_success():
    one_negative = _score(GOOD, rows=[CASES[1]])
    assert one_negative["verdict"] == "INCONCLUSIVE"
    unrated = _score(GOOD, rows=[_row("p", "TO_ME", None)])
    assert unrated["lines"]["unrated"] == 1 and unrated["lines"]["clear_positive"] == 0 and unrated["verdict"] == "INCONCLUSIVE"
    assert "A0_MISSING" in _score(GOOD, a0_miss=None)["reasons"]
    from range_service.eval.utterance_labels import score_reads
    scalar = score_reads(CASES, GOOD, {"effective_miss": 0.5}, min_lines=1, min_scenes=1)
    assert scalar["verdict"] == "INCONCLUSIVE" and "A0_UNMATCHED" in scalar["reasons"]
    from range_service.eval.utterance_labels import matched_baseline
    stale = matched_baseline(CASES, {})              # built on fewer clear positives than the reader is scored on
    assert "A0_UNMATCHED" in score_reads(CASES + [_row("p2", "TO_ME")], GOOD, stale, min_lines=1, min_scenes=1)["reasons"]
    group = _score(GOOD, rows=CASES + NEGATIVES + [_row("g", "TO_GROUP")])
    assert group["lines"]["to_group"] == 1 and group["verdict"] == "PASS"


def test_reads_are_frozen_between_availability_and_the_deadline():
    """The S2c2 recheck: a revision stamped before the line (100 ms, line at 5,000 ms) got full credit, an unstamped
    one passed, a string timestamp and a null revision crashed. On the deadline (inclusive) still counts."""
    on_deadline = {**GOOD, _key("a"): _rev("UNKNOWN", "HELD_OPEN", at=9000)}
    assert _score(on_deadline)["verdict"] == "PASS"
    late = {**GOOD, _key("p"): _rev("TO_ME", "COMMIT", at=9001)}
    assert _score(late)["read_status"]["LATE"] == 1 and _score(late)["verdict"] == "FAIL"
    early = {**GOOD, _key("p"): _rev("TO_ME", "COMMIT", at=100)}
    r = _score(early)
    assert r["read_status"]["PREMATURE"] == 1 and r["forecasts"] == 1 and r["verdict"] == "FAIL"
    # A forecast beside a timely revision is reported, never credited as the attribution.
    both = {**GOOD, _key("p"): _rev("TO_ME", "COMMIT", at=100) + _rev("TO_ME", "LEAN", at=5200)}
    assert _score(both)["verdict"] == "PASS" and _score(both)["forecasts"] == 1
    # Availability later than the line (heard late) moves the lower bound.
    heard_late = [dict(CASES[0], available_ms=5800)] + CASES[1:] + NEGATIVES
    assert _score(GOOD, rows=heard_late)["read_status"]["PREMATURE"] == 1
    for bad, reason in (([{"candidate": "TO_ME", "strength": "COMMIT", "revision": 1}], "BAD_CLOCK"),
                        ([{"candidate": "TO_ME", "strength": "COMMIT", "at_ms": "yesterday", "revision": 1}], "BAD_CLOCK"),
                        ([{"candidate": "TO_ME", "strength": "COMMIT", "at_ms": 5100, "revision": None}], "BAD_CLOCK"),
                        ([None], "NOT_A_MAPPING"), ("TO_ME", "NOT_A_REVISION_LIST"),
                        (("TO_ME", "COMMIT"), "INSTANT_SHORTHAND"),
                        (_rev("TO_ME", "SURE"), "UNKNOWN_CATEGORY"), (_rev("UNKNOWN", "COMMIT"), "COMMITTED_UNKNOWN"),
                        (_rev("TO_ME", "COMMIT") + _rev("TO_OTHER", "COMMIT"), "CONFLICTING_REVISIONS")):
        out = _score({**GOOD, _key("p"): bad})
        assert out["read_status"].get("MALFORMED") == 1 and out["malformed"] == {reason: 1}, (bad, out["malformed"])
    # The same time with a higher revision number wins (a deterministic tie rule).
    tie = {**GOOD, _key("p"): _rev("TO_OTHER", "LEAN", rev=1) + _rev("TO_ME", "COMMIT", rev=2)}
    assert _score(tie)["verdict"] == "PASS"
    # The instant shorthand is for synthetic tests only.
    assert _score({k: ("TO_ME", "COMMIT") for k in GOOD}, rows=CASES, allow_instant=True)["read_status"] == {"READ": 3}


def test_repeats_never_add_to_a_denominator_and_scenes_are_counted():
    """The S2c2 recheck: one example per group repeated ten times passed as 30 reads. Opportunities are unique by
    (run, observer, event); one copied scene is still one scene; a clean 0/10 does not show a rate below 5%."""
    from range_service.eval.utterance_labels import score_reads, upper_bound_95
    copies = [dict(r) for r in CASES for _ in range(10)]
    r = score_reads(copies, GOOD, None, min_lines=10, min_scenes=3)
    assert r["unique_opportunities"] == 3 and r["duplicate_rows"] == 27 and r["verdict"] == "INCONCLUSIVE"
    assert {"FEW_LINES:clear_positive", "FEW_SCENES:clear_negative"} <= set(r["reasons"])
    # The same event in another run is another opportunity (keyed by run), but the same scene.
    rows = [_row("p", "TO_ME", run=f"r{i}", scene="one_scene") for i in range(10)]
    reads = {_key("p", f"r{i}"): _rev("TO_ME", "COMMIT") for i in range(10)}
    out = score_reads(rows, reads, None, min_lines=10, min_scenes=3)
    assert out["lines"]["clear_positive"] == 10 and out["scenes"]["clear_positive"] == 1
    assert "FEW_SCENES:clear_positive" in out["reasons"]
    assert upper_bound_95(0, 10) > 0.25 and upper_bound_95(0, 60) < 0.05 and abs(upper_bound_95(0, 59) - 0.0495) < 0.001
    many = [_row(f"n{i}", "TO_OTHER", scene=f"s{i % 5}") for i in range(10)]
    few_neg = score_reads(many, {_key(f"n{i}"): _rev("TO_OTHER", "COMMIT") for i in range(10)}, None,
                          min_lines=1, min_scenes=1)
    assert few_neg["false_engagement"] == 0.0 and "FALSE_ENGAGEMENT_UNDERPOWERED" in few_neg["reasons"]
