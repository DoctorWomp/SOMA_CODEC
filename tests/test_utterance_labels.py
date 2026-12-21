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


def _row(key, intent, ambiguity="CLEAR", at=5000, run="r1", scene=None, available=None):
    return {"event_id": key, "intent": intent, "ambiguity": ambiguity, "scored": True, "at_ms": at,
            "available_ms": at + 34 if available is None else available,     # the observer's first packet (S2c3)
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


def _score(reads, rows=CASES + NEGATIVES, with_a0=True, **kw):
    """Scored with a matched A0 baseline: a verified absence through the deadline for every clear positive (S2c3), so
    A0 misses every clear positive. Its miss rate comes from that evidence and is never overwritten (S2c5)."""
    from range_service.eval.utterance_labels import matched_baseline, score_reads
    pos = [r for r in rows if r.get("intent") == "TO_ME" and r.get("ambiguity") == "CLEAR"]
    a0 = None
    if with_a0:
        a0 = matched_baseline(rows, {(r["run"], r["observer"], r["event_id"]): {"absent_through_ms": r["at_ms"] + 4000}
                                     for r in pos})
        assert a0["complete"] or not pos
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
    assert "A0_MISSING" in _score(GOOD, with_a0=False)["reasons"]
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


# ---------- S2c3: the scorer's real input path, frozen before any reader is tuned ----------

def _bench(scene_of=lambda i: f"scene{i % 3}"):
    """The review's bench: 59 clear negatives, 10 clear positives, 10 ambiguous; line at 1,000 ms, first packet at
    1,100 ms; reads at 1,120 ms."""
    from range_service.eval.utterance_labels import opportunity
    rows, reads = [], {}
    for i in range(59):
        for event, intent, amb in ((1, "TO_OTHER", "CLEAR"), (2, "TO_ME", "CLEAR"), (3, "TO_ME", "AMBIGUOUS")):
            if event > 1 and i >= 10:
                continue
            r = dict(run=f"r{i}", observer="robot_r", event_id=str(event), at_ms=1000, available_ms=1100,
                     intent=intent, ambiguity=amb, scored=True, scene=scene_of(i))
            rows.append(r)
            reads[opportunity(r)] = _rev(intent if event != 3 else "UNKNOWN", "COMMIT" if event != 3 else "HELD_OPEN",
                                         at=1120)
    return rows, reads


def test_the_evidence_clock_is_the_observers_packet_and_both_boundaries_hold():
    """The S2c3 review: rows carried the emission time only, so a revision 1 ms after emission was READ though no
    packet had reached the observer (17 to 100 ms later in 24 real archives). Availability is the first delivered
    packet; a line without one has no evidence; the deadline stays the emission time + 4 s."""
    from range_service.eval.utterance_labels import freeze_read
    row = dict(run="r", observer="robot_r", event_id="e", at_ms=11383, available_ms=11400)
    st = {t: freeze_read(row, _rev("TO_ME", "COMMIT", at=t))["status"] for t in (11384, 11399, 11400, 15383, 15384)}
    assert st == {11384: "PREMATURE", 11399: "PREMATURE", 11400: "READ", 15383: "READ", 15384: "LATE"}
    no_packet = {k: v for k, v in row.items() if k != "available_ms"}
    assert freeze_read(no_packet, _rev("TO_ME", "COMMIT", at=11400))["status"] == "NO_EVIDENCE"


def test_first_delivery_reads_the_observers_packets():
    from range_service.eval.utterance_labels import first_delivery, utterance_labels
    j = _line(1, "visitor_x", None, ["robot_r"], t=11383)
    pkt = {"kind": "OBSERVATION_DELIVERED", "sim_time_ms": 11400, "actor_id": "robot_r",
           "payload": {"observer_id": "robot_r", "sim_time_ms": 11400,
                       "observations": [{"kind": "AUDIO_SPEECH", "event_id": "evt_000001"}]}}
    later = dict(pkt, sim_time_ms=11500, payload=dict(pkt["payload"], sim_time_ms=11500))
    other = dict(pkt, payload=dict(pkt["payload"], observer_id="visitor_y"))
    assert first_delivery(j + [other, pkt, later], "robot_r") == {"evt_000001": 11400}
    (row,) = utterance_labels(j + [pkt, later], "robot_r", None, run="r1", scene="s1")
    assert (row["available_ms"], row["run"], row["scene"]) == (11400, "r1", "s1")
    (unheard,) = utterance_labels(j, "robot_r", None, run="r1", scene="s1")
    assert "available_ms" not in unheard


def test_an_empty_or_broken_baseline_cannot_be_beaten():
    """The S2c3 review: a reader missing one clear positive failed against a complete A0 but passed against an empty
    or wholly malformed one (the baseline collapsed to a 100% miss rate)."""
    from range_service.eval.utterance_labels import matched_baseline, opportunity, score_reads
    rows, reads = _bench()
    pos = [r for r in rows if r["intent"] == "TO_ME" and r["ambiguity"] == "CLEAR"]
    weaker = {**reads, opportunity(pos[0]): _rev("TO_OTHER", "COMMIT", at=1120)}
    complete = matched_baseline(rows, reads)
    assert complete["complete"] and score_reads(rows, reads, complete)["verdict"] == "PASS"
    assert score_reads(rows, weaker, complete)["verdict"] == "FAIL"
    for broken in ({}, {k: [{}] for k in reads}, {opportunity(r): _rev("TO_ME", "COMMIT", at=1120) for r in pos[:5]}):
        base = matched_baseline(rows, broken)
        out = score_reads(rows, weaker, base)
        assert base["complete"] is False and out["verdict"] == "INCONCLUSIVE" and "A0_INCOMPLETE" in out["reasons"]
    # A verified absence through the deadline is a valid (missed) baseline record; one before it is not.
    absent = matched_baseline(rows, {opportunity(r): {"absent_through_ms": 5000} for r in pos})
    assert absent["complete"] and absent["effective_miss"] == 1.0
    early = matched_baseline(rows, {opportunity(r): {"absent_through_ms": 4999} for r in pos})
    assert early["complete"] is False
    # A hard failure elsewhere still stands with a broken baseline.
    eager = {k: _rev("TO_ME", "COMMIT", at=1120) for k in reads}
    assert score_reads(rows, eager, matched_baseline(rows, {}))["verdict"] == "FAIL"


def test_scenes_must_be_declared_and_never_fall_back_to_runs():
    """The S2c3 review: with no scene ids, 59 runs of one script counted as 59 scenes and passed."""
    from range_service.eval.utterance_labels import matched_baseline, score_reads
    rows, reads = _bench(scene_of=lambda i: None)
    out = score_reads(rows, reads, matched_baseline(rows, reads))
    assert out["verdict"] == "INCONCLUSIVE" and "SCENE_KEY_MISSING" in out["reasons"] and out["scenes"]["clear_negative"] == 0
    one, r1 = _bench(scene_of=lambda i: "the_one_script")
    assert score_reads(one, r1, matched_baseline(one, r1))["scenes"]["clear_negative"] == 1
    unrun = [dict(r, run=None) for r in rows[:3]]
    assert "RUN_KEY_MISSING" in score_reads(unrun, {}, None)["reasons"]


def test_a0_on_a_different_evidence_window_is_never_compared():
    """The S2c4 review (control 1): the join bound ids only. A baseline late on the true clock was INCONCLUSIVE, but
    the same baseline computed on clocks shifted 100 ms later matched the candidate's ids and passed."""
    from range_service.eval.utterance_labels import evidence_window, matched_baseline, opportunity, score_reads
    rows, reads = _bench()
    pos = [r for r in rows if r["intent"] == "TO_ME" and r["ambiguity"] == "CLEAR"]
    weaker = {**reads, opportunity(pos[0]): _rev("TO_OTHER", "COMMIT", at=1120)}
    altered = {**reads, opportunity(pos[0]): {"absent_through_ms": 5100},
               opportunity(pos[1]): _rev("TO_ME", "COMMIT", at=5050)}
    for r in pos[2:]:
        altered[opportunity(r)] = _rev("TO_ME", "COMMIT", at=1300)
    on_truth = score_reads(rows, weaker, matched_baseline(rows, altered))
    assert on_truth["verdict"] == "INCONCLUSIVE" and "A0_INCOMPLETE" in on_truth["reasons"]
    later = [dict(r, at_ms=r["at_ms"] + 100, available_ms=r["available_ms"] + 100) for r in rows]
    shifted = matched_baseline(later, altered)
    assert shifted["complete"]                                    # on its own clocks it is a valid baseline
    out = score_reads(rows, weaker, shifted)
    assert out["verdict"] == "INCONCLUSIVE" and "A0_WINDOWS_DIFFER" in out["reasons"] and out["a0"] is None
    assert out["gates"]["effective_miss_vs_a0"] is None
    # Each opportunity carries its own window and evidence.
    (first,) = [e for e in matched_baseline(rows, reads)["evidence"] if e["window"] == evidence_window(pos[0])]
    assert first["status"] == "READ" and first["window"][-1] == pos[0]["at_ms"] + 4000
    # A record that survives JSON still joins; an independent failure still stands with a differing window.
    import json
    assert score_reads(rows, reads, json.loads(json.dumps(matched_baseline(rows, reads))))["verdict"] == "PASS"
    eager = {k: _rev("TO_ME", "COMMIT", at=1120) for k in reads}
    assert score_reads(rows, eager, shifted)["verdict"] == "FAIL"


def test_one_missing_run_key_in_a_mixed_batch_is_invalid_input_not_a_crash():
    """The S2c4 review (control 2): one row without a run among valid ones raised TypeError while sorting."""
    from range_service.eval.utterance_labels import matched_baseline, opportunity, score_reads
    rows, reads = _bench()
    pos = [r for r in rows if r["intent"] == "TO_ME" and r["ambiguity"] == "CLEAR"]
    mixed = [dict(r, run=None) if opportunity(r) == opportunity(pos[0]) else r for r in rows]
    a0 = matched_baseline(mixed, reads)
    assert a0["complete"] is False and a0["key_problems"] == ["RUN_KEY_MISSING"]
    out = score_reads(mixed, reads, a0)
    assert out["verdict"] == "INCONCLUSIVE" and "RUN_KEY_MISSING" in out["reasons"]
    no_obs = [dict(r, observer="") if opportunity(r) == opportunity(pos[1]) else r for r in rows]
    out = score_reads(no_obs, {k: _rev("TO_ME", "COMMIT", at=1120) for k in reads}, matched_baseline(no_obs, reads))
    assert out["verdict"] == "INCONCLUSIVE" and "OBSERVER_KEY_MISSING" in out["reasons"]   # never FAIL or PASS


def test_a0s_summary_must_agree_with_its_evidence_and_an_event_key_is_required():
    """The S2c5 review: changing only A0's cached miss from 0 to 0.1 let a weaker reader pass, removing it raised
    KeyError, and one row without an event id raised KeyError while grouping."""
    from range_service.eval.utterance_labels import evidence_miss, matched_baseline, opportunity, score_reads
    rows, reads = _bench()
    a0 = matched_baseline(rows, reads)
    assert evidence_miss(a0["evidence"]) == a0["effective_miss"] == 0.0
    pos = [r for r in rows if r["intent"] == "TO_ME" and r["ambiguity"] == "CLEAR"]
    worse = {**reads, opportunity(pos[0]): _rev("TO_OTHER", "COMMIT", at=1120)}
    assert score_reads(rows, worse, a0)["verdict"] == "FAIL"
    damaged = [{**a0, "effective_miss": v} for v in (0.1, None, False, "0.0")]
    damaged.append({k: v for k, v in a0.items() if k != "effective_miss"})
    forged = {**a0, "evidence": [dict(e, candidate="TO_ME", strength="HELD_OPEN") if i == 0 else e
                                 for i, e in enumerate(a0["evidence"])]}
    damaged.append(forged)                      # an evidence entry changed while the summary stayed at 0.0
    for base in damaged:
        out = score_reads(rows, worse, base)
        assert out["verdict"] == "INCONCLUSIVE" and "A0_INCONSISTENT" in out["reasons"], base.get("effective_miss")
    no_event = [{k: v for k, v in r.items() if k != "event_id"} if r is pos[0] else r for r in rows]
    for base in (matched_baseline(no_event, reads), a0):
        out = score_reads(no_event, reads, base)
        assert out["verdict"] == "INCONCLUSIVE" and "EVENT_KEY_MISSING" in out["reasons"]


def test_ids_that_are_not_scalars_are_invalid_input_not_a_crash():
    """The S2c6 review: a list as event id or observer, or a mapping as run id, raised TypeError while grouping."""
    from range_service.eval.utterance_labels import matched_baseline, score_reads
    rows, reads = _bench()
    a0 = matched_baseline(rows, reads)
    for key, value, reason in (("event_id", [], "EVENT_KEY_MISSING"), ("run", {}, "RUN_KEY_MISSING"),
                               ("observer", ["robot_r"], "OBSERVER_KEY_MISSING"), ("event_id", True, "EVENT_KEY_MISSING")):
        bad = [dict(rows[0], **{key: value})] + rows[1:]
        for base in (a0, matched_baseline(bad, reads)):
            out = score_reads(bad, reads, base)
            assert out["verdict"] == "INCONCLUSIVE" and reason in out["reasons"], (key, value)


def test_a_missing_run_with_an_unhashable_event_is_invalid_input():
    """The S2c7 review: a missing run together with a list or mapping event id crashed both score_reads and
    matched_baseline, because the single-run fallback hashed the raw event id."""
    from range_service.eval.utterance_labels import matched_baseline, score_reads
    rows, reads = _bench()
    i = next(i for i, r in enumerate(rows) if r["intent"] == "TO_ME" and r["ambiguity"] == "CLEAR")
    for value in ([], {}):
        bad = rows.copy()
        bad[i] = dict(rows[i], run=None, event_id=value)
        base = matched_baseline(bad, reads)
        out = score_reads(bad, reads, base)
        assert base["complete"] is False and out["verdict"] == "INCONCLUSIVE"
        assert {"RUN_KEY_MISSING", "EVENT_KEY_MISSING"} <= set(out["reasons"])


def test_a_scene_must_be_a_non_blank_string_to_count():
    """The S2c7 review: scene names wrapped in lists satisfied the scene threshold and passed."""
    from range_service.eval.utterance_labels import matched_baseline, score_reads
    for scene_of in (lambda i: [f"scene{i % 3}"], lambda i: {"tag": i % 3}, lambda i: " " * (1 + i % 3), lambda i: 3):
        rows, reads = _bench(scene_of=scene_of)
        base = matched_baseline(rows, reads)
        out = score_reads(rows, reads, base)
        assert base["complete"] is False and out["verdict"] == "INCONCLUSIVE"
        assert "SCENE_KEY_MISSING" in out["reasons"] and out["scenes"]["clear_positive"] == 0
    rows, reads = _bench()
    assert score_reads(rows, reads, matched_baseline(rows, reads))["verdict"] == "PASS"     # valid input unchanged
