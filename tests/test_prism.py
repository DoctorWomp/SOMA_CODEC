"""L6 PRISM v0, the question "who is this line for?", in shadow (S2-4, D-196). Its evaluation is frozen apart
(tests/test_prism_frozen.py)."""

import ast
import copy
import json
from pathlib import Path

import pytest
import yaml

from range_service import contracts
from range_service.eval import prism_corpus as pc
from range_service.eval import prism_eval as pe
from range_service.horizon.observer import DEFAULTS, HorizonObserver
from range_service.horizon.prism import DEFAULTS as RULES
from range_service.horizon.prism import Prism

ROOT = Path(__file__).resolve().parents[1]
BODY = {"sensors": {"fov_deg": 120}}


def _make():
    return Prism("robot_r")


def _person(track, rng, bearing, obs):
    return {"observation_id": obs, "kind": "VISUAL_PRESENCE", "track_id": track, "range_m": rng, "bearing_rad": bearing}


def _line(text, track="anon_aaaa1", rng=1.5, bearing=0.0, event="evt_1", obs="obs_s", channel="LOCAL", **value):
    placed = track is not None
    return {"observation_id": obs, "kind": "AUDIO_SPEECH", "track_id": track, "event_id": event,
            "range_m": rng if placed else None, "bearing_rad": bearing, "value": {"channel": channel, "text": text, **value}}


def _read(packets, partner=None):
    p = _make()
    for t, items in packets:
        p.on_packet({"sim_time_ms": t, "observations": items}, {"partner": partner})
    return p


@pytest.mark.parametrize("split", ["dev", "heldout"])
def test_equivalent_evidence_gives_equivalent_reads(split):
    assert pe.equivalence_problems(_make, pc.scene_ids(split)) == []


def test_every_record_meets_the_hypothesis_contract_and_holds_no_words():
    n = 0
    for sid in pc.scene_ids("dev"):
        s = pc.build_scene(sid, 0)
        p = _make()
        pe.feed(p, s["packets"], s["situation"])
        for r in p.records:
            n += 1
            assert not contracts.problems("hypothesis", r["hypothesis"]), sid
            assert not any(ln["text"] in json.dumps(r) for ln in s["labels"]["lines"])
            assert r["hypothesis"]["probability"] is None and r["hypothesis"]["calibrated"] is False
    assert n > 50


def test_copies_of_one_observation_are_one_vote():
    """Within a family the strongest item counts; across families, items on the same observations count once."""
    a = {"rule": "a", "family": "DIALOGUE", "cand": ("TO_ME", None), "w": 3, "obs": ("obs_1",)}
    weaker = dict(a, rule="b", w=1)
    copy_elsewhere = dict(a, rule="c", family="TASK_CONTEXT", w=2)
    other = dict(a, rule="d", family="BODY_SPACE", w=2, obs=("obs_2",))
    tally = Prism.tally({"DIALOGUE": [weaker, a, a], "TASK_CONTEXT": [copy_elsewhere], "BODY_SPACE": [other]})
    assert [it["rule"] for it in tally[("TO_ME", None)]] == ["a", "d"]


def test_the_same_words_read_differently_with_company_and_loudness_is_no_feature():
    x, y = _person("anon_aaaa1", 1.5, 0.0, "obs_1"), _person("anon_bbbb2", 1.9, 0.4, "obs_2")
    alone = _read([(1000, [x, _line("Can you help me?")])]).records[-1]
    together = _read([(1000, [x, y, _line("Can you help me?")])]).records[-1]
    assert (alone["candidate"], alone["strength"]) == ("TO_ME", "LEAN")
    assert together["candidate"] == "TO_OTHER" and together["other"] == "anon_bbbb2"
    loud = _read([(1000, [x, _line("Can you help me?", voice={"level_db": 90.0})])]).records[-1]
    assert (loud["candidate"], loud["strength"]) == (alone["candidate"], alone["strength"])


def test_a_voice_it_cannot_place_stays_open_and_missing_evidence_is_no_evidence_against():
    p = _read([(1000, [_line("Sorry, wait, I'm over here.", track=None, bearing=3.0)])], partner="anon_aaaa1")
    (r,) = p.records
    h = r["hypothesis"]
    assert r["strength"] == "HELD_OPEN" and h["coverage"] == "VOICE_ONLY" and h["would_resolve"] == ["SEE_THE_SPEAKER"]
    assert "BODY_SPACE" in h["unavailable_evidence"] and h["contradicting_evidence"] == [] and h["competing_candidates"] == []
    silent = _read([(1000, [_line("", track=None, bearing=3.0)])]).records[-1]
    assert (silent["candidate"], silent["strength"]) == ("UNKNOWN", "UNKNOWN")


def test_a_later_observation_revises_and_never_rewrites():
    x, y = _person("anon_aaaa1", 1.5, 0.0, "obs_1"), _person("anon_bbbb2", 1.9, 0.4, "obs_2")
    p = _read([(1000, [x, _line("Can you help me?")]), (1100, [x]), (1200, [x, y]), (1300, [x, y])])
    first, second = p.records
    assert (first["at_ms"], first["candidate"]) == (1000, "TO_ME") and (second["at_ms"], second["candidate"]) == (1200, "TO_OTHER")
    assert second["hypothesis"]["revises_hypothesis_id"] == first["hypothesis"]["hypothesis_id"]
    assert first["hypothesis"]["revision_cause"] == "OPENED" and second["hypothesis"]["revision_cause"] == "NEW_EVIDENCE"
    done = _read([(1000, [x, _line("Can you help me?")]), (6000, [x, y])])
    assert len(done.records) == 1 and done.open == [] and done.stats["closed_ttl"] == 1      # expired: no late revision


def test_limits_hold():
    items = [_line("Hi?", event=f"evt_{k}", obs=f"obs_{k}") for k in range(9)]
    p = _read([(1000, items)])
    assert len(p.open) == RULES["limits"]["open_questions"] and p.stats["closed_capacity"] == 5
    crowd = [_person(f"anon_cr{k:03d}", 2.0, 0.05 * k, f"obs_c{k}") for k in range(20)]
    q = _read([(1000, crowd + [_line("Can you help me?", rng=2.0)])])
    assert len(q.open[0]["body"]) <= RULES["limits"]["other_candidates"]


def test_the_oracle_field_and_evaluator_truth_are_never_read():
    """On AO a packet says whom a line was for: PRISM's reads must not move with it, nor name it."""
    x = _person("anon_aaaa1", 1.5, 0.0, "obs_1")
    reads = [_read([(1000, [x, _line("Can you help me?", **extra)])]).reads()
             for extra in ({}, {"addressed_to_observer": True}, {"addressed_to_observer": False})]
    assert reads[0] == reads[1] == reads[2]
    tree = ast.parse((ROOT / "range_service" / "horizon" / "prism.py").read_text(encoding="utf-8"))
    names = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
             and len(n.value) < 60}
    assert not names & {"addressed_to_observer", "addressee_id", "level_db", "voice", "quality", "pending", "L4_focus"}
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {
        n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert imported == {"__future__", "math", "re", "typing"}                 # no labels, no model, no lanes


def test_nothing_outside_horizon_and_the_evaluator_reads_prism():
    """Shadow: no agent, prompt, sense, link or world code touches it (the observer holds it; replay writes it)."""
    allowed = {"range_service/horizon/observer.py", "range_service/horizon/prism.py", "range_service/horizon/replay.py",
               "range_service/eval/prism_corpus.py", "range_service/eval/prism_eval.py",
               "range_service/horizon/prism_v1.py", "range_service/eval/prism_dev.py", "range_service/eval/prism_pairs.py",
               "range_service/horizon/prism_v2.py",      # D-197, D-198
               "range_service/eval/repair.py"}           # D-199: evaluator-only; tests/test_repair.py shows no run imports it
    for path in (ROOT / "range_service").rglob("*.py"):
        rel = path.relative_to(ROOT).as_posix()
        if rel in allowed:
            continue
        for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            touched = (isinstance(n, ast.ImportFrom) and n.module in ("range_service.horizon.prism", "range_service.horizon.prism_v1",
                                                                         "range_service.horizon.prism_v2")
                       or isinstance(n, ast.Attribute) and n.attr == "prism"
                       or isinstance(n, ast.Constant) and n.value in ("L6_prism", "prism.jsonl", "prism"))
            assert not touched, (rel, getattr(n, "lineno", None))
    for path in (ROOT / "godot_app" / "scripts").rglob("*.gd"):
        assert "L6_prism" not in path.read_text(encoding="utf-8"), path


def test_config_matches_the_defaults_and_has_no_live_mode():
    cfg = yaml.safe_load((ROOT / "configs" / "horizon.yaml").read_text(encoding="utf-8"))
    assert cfg["prism"] == RULES and not contracts.problems("horizon", cfg)
    live = copy.deepcopy(cfg)
    live["prism"]["mode"] = "LIVE"
    assert contracts.problems("horizon", live)


def test_the_observer_records_it_in_the_cut_and_replay_rebuilds_it():
    s = pc.build_scene(pc.scene_ids("dev")[8], 0)
    h = HorizonObserver("robot_r", BODY)
    for p in s["packets"][:25]:
        h.on_packet(p)
    cut = h.cut("dec_1", h.now_ms, None)
    assert cut["layers"]["L6_prism"]["mode"] == "SHADOW" and cut["layers"]["L6_prism"]["open"]
    again = HorizonObserver("robot_r", BODY)
    packets = {p["sim_time_ms"]: p for p in s["packets"]}
    for e in h.inputs:
        again.replay_input(e, packets.get(e["t"]), None, None)
    assert again.cuts == h.cuts and again.prism.records == h.prism.records
    off = HorizonObserver("robot_r", BODY, config={**DEFAULTS, "prism": {**RULES, "mode": "OFF"}})
    for p in s["packets"][:25]:
        off.on_packet(p)
    assert "L6_prism" not in off.cut("dec_1", off.now_ms, None)["layers"]


def test_engaging_because_of_a_line_is_not_evidence_about_that_line():
    """Found on SB-15, SB-04 and the guided escort (FN-31): a line read LEAN, its agent engaged and made the speaker its
    partner, and 100 ms later that partnership raised the same line to COMMIT. Only the state before the line counts."""
    x = _person("anon_aaaa1", 1.5, 0.0, "obs_1")
    p = _make()
    p.on_packet({"sim_time_ms": 1000, "observations": [x, _line("Can you help me?")]}, {"partner": None})
    for t in (1100, 1200, 1300):
        p.on_packet({"sim_time_ms": t, "observations": [x]}, {"partner": "anon_aaaa1"})      # it engaged
    assert [(r["candidate"], r["strength"]) for r in p.records] == [("TO_ME", "LEAN")]
    p.on_packet({"sim_time_ms": 7000, "observations": [x, _line("And then?", event="evt_2", obs="obs_t")]},
                {"partner": "anon_aaaa1"})
    assert p.records[-1]["strength"] == "COMMIT"                       # the next line: the partnership came before it
    q = _make()
    q.on_packet({"sim_time_ms": 1000, "observations": [x, _line("And then?")]}, {"partner": "anon_aaaa1"})
    q.on_packet({"sim_time_ms": 1100, "observations": [x]}, {"partner": None})
    assert len(q.records) == 1                                          # nor does dropping them afterwards rewrite it


# ---------- the S2d Windows review (FN-32, FN-33) ----------

def _recorded_run(tmp_path, records=True):
    """A minimal shadow run on disk, as a run writes it. ``records`` False: nobody spoke, so PRISM published nothing."""
    from types import SimpleNamespace

    from range_service.horizon import replay

    (tmp_path / "run_manifest.json").write_text(json.dumps({"scenario_id": "SB04_POLITE_BID"}), encoding="utf-8")
    s = pc.build_scene(pc.scene_ids("dev")[0], 0)
    h = replay.maker_for_run(tmp_path)("robot_r")
    packets = s["packets"][:25 if records else 5]
    for p in packets:
        h.on_packet(p)
    h.cut("dec_1", h.now_ms, None)
    assert bool(h.prism.records) is records
    (tmp_path / "journal.jsonl").write_text("".join(json.dumps(
        {"kind": "OBSERVATION_DELIVERED", "actor_id": "robot_r", "payload": p}) + "\n" for p in packets), encoding="utf-8")
    replay.write_horizon(tmp_path, {"robot_r": SimpleNamespace(horizon=h)})
    return tmp_path / "horizon"


@pytest.mark.parametrize("records", [True, False])
def test_a_shadow_run_without_its_revision_log_does_not_replay(tmp_path, records):
    """FN-32: a missing log replayed as a match, as if the run were from before S2-4."""
    from range_service.horizon.replay import replay_run

    h = _recorded_run(tmp_path, records)
    assert replay_run(tmp_path)["match"]
    log = (h / "prism.jsonl").read_text(encoding="utf-8")
    (h / "prism.jsonl").unlink()
    assert not replay_run(tmp_path)["match"]
    (h / "recorded.json").unlink()                      # recorded by the first S2-4 build: the cuts still say it ran
    assert not replay_run(tmp_path)["match"]
    (h / "prism.jsonl").write_text(log, encoding="utf-8")
    assert replay_run(tmp_path)["match"]
    if records:
        (h / "prism.jsonl").write_text("", encoding="utf-8")
        assert not replay_run(tmp_path)["match"]


def test_a_run_from_before_prism_still_replays_and_nothing_is_guessed_from_an_absence(tmp_path):
    from range_service.horizon.replay import replay_run

    h = _recorded_run(tmp_path)
    cuts = [json.loads(x) for x in (h / "cuts.jsonl").read_text(encoding="utf-8").splitlines()]
    for c in cuts:
        del c["layers"]["L6_prism"]
    (h / "cuts.jsonl").write_text("".join(json.dumps(c) + "\n" for c in cuts), encoding="utf-8")
    (h / "prism.jsonl").unlink()
    assert not replay_run(tmp_path)["match"]             # its own record says PRISM ran
    (h / "recorded.json").unlink()
    old = replay_run(tmp_path)
    assert old["match"] and old["legacy"]                # a real old run: cuts, and no L6 in any of them
    (h / "cuts.jsonl").write_text("", encoding="utf-8")
    assert not replay_run(tmp_path)["match"]             # no cuts, no record: it cannot be told, so it is no match
    (h / "inputs.jsonl").unlink()
    assert not replay_run(tmp_path)["match"]             # nothing recorded is not "everything matched"


def test_a_run_recorded_with_other_rules_says_so(tmp_path):
    from range_service.horizon.replay import replay_run

    h = _recorded_run(tmp_path)
    meta = json.loads((h / "recorded.json").read_text(encoding="utf-8"))
    meta["agents"]["robot_r"]["prism"]["rules_version"] = "prism_rules_other"
    (h / "recorded.json").write_text(json.dumps(meta), encoding="utf-8")
    assert any("prism_rules_other" in p for p in replay_run(tmp_path)["problems"])


def test_one_event_is_one_question_however_often_a_packet_repeats_it():
    """FN-33: two copies of one speech event in a packet opened two questions with two revision-zero records."""
    x = _person("anon_aaaa1", 1.5, 0.0, "obs_1")
    a, b = _line("Can you help me?", obs="obs_s"), _line("Can you help me?", obs="obs_t")
    one = _read([(1000, [x, a])])
    for items in ([x, a, b], [x, b, a], [b, x, a]):
        p = _read([(1000, items)])
        assert p.reads() == one.reads() and len(p.open) == 1 and p.stats["questions"] == 1 and len(p._turns) == 1


def test_copies_that_disagree_keep_only_what_they_agree_on():
    x, y = _person("anon_aaaa1", 1.5, 0.0, "obs_1"), _person("anon_bbbb2", 5.0, 0.9, "obs_2")
    a = _line("Can you help me?", obs="obs_s")
    reads = []
    for b in (_line("Can you help me?", track="anon_bbbb2", rng=5.0, bearing=0.9, obs="obs_t"),      # another speaker
              _line("Woohoo!", obs="obs_t")):                                                        # other words
        ps = [_read([(1000, items)]) for items in ([x, y, a, b], [y, b, x, a])]
        assert ps[0].reads() == ps[1].reads() and len(ps[0].records) == 1
        reads.append(ps[0].records[0])
    assert reads[0]["strength"] == "HELD_OPEN" and reads[0]["hypothesis"]["coverage"] == "VOICE_ONLY"
    assert "asks_you" not in reads[1]["hypothesis"]["basis"] and "exclaims" not in reads[1]["hypothesis"]["basis"]
    unplaced = _line("Can you help me?", track=None, bearing=0.0, obs="obs_t")                       # says less, not otherwise
    assert _read([(1000, [x, unplaced, a])]).reads() == _read([(1000, [x, a])]).reads()
