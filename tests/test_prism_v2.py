"""The candidate after v1, prism_rules_v2 (D-198): copies reconciled, ties kept, a partner as context. Development scenes are
public; whether it generalises is for an independent bank (docs/gates/S2d2_PRISM_V2.md)."""

import ast
import copy
import itertools
import json
import math
from pathlib import Path

import pytest
import yaml

from range_service import contracts
from range_service.eval import prism_corpus as pc
from range_service.eval import prism_dev as dev
from range_service.eval import prism_eval as pe
from range_service.eval import prism_pairs as pp
from range_service.horizon.observer import DEFAULTS as HORIZON
from range_service.horizon.observer import HorizonObserver
from range_service.horizon.prism import Prism
from range_service.horizon.prism_v1 import PrismV1
from range_service.horizon.prism_v2 import DEFAULTS, RULES_VERSION, PrismV2, make_prism, reconcile
from tests.test_prism_v1 import A, B, C, _at, _packet, _run, _said
from tools import prism_freeze

ROOT = Path(__file__).resolve().parents[1]
FIRM = ("LEAN", "COMMIT")
D = "anon_dddd4"


def _make():
    return PrismV2("robot_r")


def _last(p, event="evt_1"):
    return [r for r in p.records if r["event_id"] == event][-1]


def _full(r, back=None):
    """Everything a read says, with ids mapped back: candidate, strength, who, on what rules, on which evidence."""
    back = back or {}
    h = r["hypothesis"]
    return json.dumps([r["candidate"], r["strength"], back.get(r["other"], r["other"]), h["basis"],
                       sorted(back.get(x, x) for x in h["supporting_evidence"]), sorted(back.get(x, x) for x in h["contradicting_evidence"]),
                       sorted([back.get(t["track_id"], t["track_id"]), t["read"], sorted(back.get(x, x) for x in t["supporting_evidence"])]
                              for t in h.get("recipient_tracks") or [])])


# ---------- the same demands as before ----------

@pytest.mark.parametrize("split", ["dev", "heldout"])
def test_equivalent_evidence_gives_equivalent_reads(split):
    assert pe.equivalence_problems(_make, pc.scene_ids(split)) == []


def test_every_record_meets_the_contract():
    n = 0
    for s in dev.built()[::3] + pp.built()[::5]:
        p = _make()
        for k in s["packets"]:
            p.on_packet(k, dict(s["situation"]))
        for r in p.records:
            assert not contracts.problems("hypothesis", r["hypothesis"]), s["id"]
            n += 1
    assert n > 200


# ---------- copies (FN-36) ----------

def _copies(*changes):
    """A line by B, 5 m off, with one copy per change; then a question by A that B's turn may bear on."""
    b = _at(5.0, 0.95)
    first = _packet(1000, {B: b}, [(B, "evt_0", "Wait up.")])
    line = first["observations"].pop()
    for k, ch in enumerate(changes):
        first["observations"].append(dict(copy.deepcopy(line), observation_id=f"obs_{900 + k:07d}", **ch))
    return first, _packet(6200, {A: _at(3.0, 0.0)}, [(A, "evt_1", "Can you see the rack?")])


WRONG = {"position_estimate": {"x": 0.0, "y": 0.0, "z": -3.0}}
NONE = {"position_estimate": None}


@pytest.mark.parametrize("changes", [
    ({}, WRONG), ({}, NONE), (WRONG, NONE), ({}, WRONG, NONE), ({}, {"range_m": 2.0}), ({}, {"track_id": C}),
    ({}, {"track_id": None, "range_m": None, "bearing_rad": None, "position_estimate": None}), ({}, {"range_m": None}, WRONG)])
@pytest.mark.parametrize("yaw", [0.0, 0.9])
def test_copies_in_any_order_leave_the_same_evidence_and_the_same_later_read(changes, yaw):
    first, later = _copies(*changes)
    first["observer_pose"]["yaw_rad"] = 0.0
    later = _packet(6200, {A: _at(3.0, 0.0)}, [(A, "evt_1", "Can you see the rack?")], yaw=yaw)
    n = len(changes)
    said, merged, turns = set(), set(), set()
    for order in itertools.permutations(range(n)):
        for ids in ([f"obs_{900 + k:07d}" for k in range(n)], [f"obs_{990 - k:07d}" for k in range(n)]):
            speech = [dict(first["observations"][-n:][k], observation_id=ids[k]) for k in order]
            back = {ids[k]: f"copy{k}" for k in range(n)}
            merged.add(json.dumps({k: v for k, v in reconcile(speech, first["observer_pose"]).items() if k not in ("observation_id", "copies")}))
            p = _run(dict(first, observations=first["observations"][:-n] + speech), later, make=_make)
            said.add(_full(_last(p), back) + _full(_last(p, "evt_0"), back))
            turns.add(json.dumps([[t["track"], t["world"], t["began"]] for t in p._turns_v1]))
            assert len([r for r in p.records if r["event_id"] == "evt_0"]) == 1
    assert len(said) == len(merged) == len(turns) == 1


def test_a_contradicted_part_is_rebuilt_only_from_what_the_copies_agree_on():
    first, _ = _copies({}, WRONG, NONE)
    b, pose = _at(5.0, 0.95), first["observer_pose"]
    got = reconcile(first["observations"][-3:], pose)                          # the world places disagree: use range and bearing
    assert math.dist((got["position_estimate"]["x"], got["position_estimate"]["z"]), b) < 1e-6
    polar = reconcile([first["observations"][-1] | {"position_estimate": first["observations"][-3]["position_estimate"]},
                       first["observations"][-3] | {"range_m": 2.0}], pose)     # range disagrees: use the world place they share
    assert abs(polar["range_m"] - 5.0) < 1e-6 and abs(polar["bearing_rad"] - 0.95) < 1e-6
    both = reconcile([first["observations"][-3], first["observations"][-2] | {"range_m": 2.0}], pose)
    assert both["track_id"] == B and both["range_m"] is None and both["position_estimate"] is None    # nothing left to agree on
    who = reconcile([first["observations"][-3], first["observations"][-3] | {"track_id": C}], pose)
    assert who["track_id"] is None and who["range_m"] is None                   # not even whose voice: no place either


def test_v1_took_the_first_copy_and_v0_never_reads_that_part():
    first, later = _copies({}, WRONG)
    flip = dict(first, observations=[*first["observations"][:-2], *reversed(first["observations"][-2:])])
    assert _said(_last(_run(first, later, make=lambda: PrismV1("robot_r")))) != _said(_last(_run(flip, later, make=lambda: PrismV1("robot_r"))))
    assert _full(_last(_run(first, later, make=lambda: Prism("robot_r")))) == _full(_last(_run(flip, later, make=lambda: Prism("robot_r"))))


def test_copies_are_all_cited_and_count_once():
    a = _at(2.0, 0.0)
    one = _packet(1000, {A: a}, [(A, "evt_1", "Can you hear me?")])
    three = dict(one, observations=one["observations"] + [dict(one["observations"][-1], observation_id=f"obs_{k}") for k in ("0000001", "9999999")])
    r1, r3 = _last(_run(one, make=_make)), _last(_run(three, make=_make))
    assert _said(r1) == _said(r3) and r1["hypothesis"]["basis"] == r3["hypothesis"]["basis"]
    assert {"obs_0000001", "obs_9999999"} <= set(r3["hypothesis"]["supporting_evidence"])


def test_a_bystander_whose_copies_disagree_about_where_is_still_somebody():
    a, b = _at(2.0, 0.0), _at(2.4, 0.5)
    pkt = _packet(1000, {A: a, B: b}, [(A, "evt_1", "Are you ready?")])
    alone = _last(_run(_packet(1000, {A: a}, [(A, "evt_1", "Are you ready?")]), make=_make))
    pkt["observations"].insert(0, dict(pkt["observations"][1], observation_id="obs_x", range_m=9.0, bearing_rad=-0.9))
    r = _last(_run(pkt, make=_make))
    assert alone["strength"] in FIRM and r["strength"] == "HELD_OPEN" and not {"alone_near", "nearest"} & set(r["hypothesis"]["basis"])


# ---------- voices heard together (FN-37) ----------

@pytest.mark.parametrize("apart", [0, 60])
def test_two_who_spoke_together_support_somebody_else_and_name_nobody(apart):
    a, said = _at(3.0, 0.0), set()
    for left, right in ((B, C), (C, B)):
        people = {A: a, left: _at(3.0, 0.4), right: _at(3.0, -0.4)}
        for lines in ([(left, "evt_8", "Ready?"), (right, "evt_9", "Ready?")], [(right, "evt_9", "Ready?"), (left, "evt_8", "Ready?")]):
            before = _packet(1000, people, lines)
            before["observations"][-1]["value"]["onset_ms"] += apart
            for flip in (False, True):
                b = dict(before, observations=list(reversed(before["observations"]))) if flip else before
                r = _last(_run(b, _packet(3200, people, [(A, "evt_1", "Let's begin.")]), make=_make))
                said.add((_said(r), tuple(r["hypothesis"]["basis"])))
                assert {t["track_id"] for t in r["hypothesis"]["recipient_tracks"]} == {B, C}
    assert said == {(("TO_OTHER", "LEAN", None), ("company", "turns_with"))}


def test_the_one_who_spoke_is_named_by_their_own_turn():
    """The positive control: a reader that never names anybody would pass every tie."""
    a = _at(3.0, 0.0)
    for left, right in ((B, C), (C, B)):
        people = {A: a, left: _at(3.0, 0.4), right: _at(3.0, -0.4)}
        r = _last(_run(_packet(1000, people, [(left, "evt_8", "Ready?")]), _packet(3200, people, [(A, "evt_1", "Let's begin.")]), make=_make))
        assert _said(r) == ("TO_OTHER", "LEAN", left)
    late = _last(_run(_packet(1000, people, [(right, "evt_8", "Ready?")]), _packet(2000, people, [(left, "evt_9", "Ready?")]),
                      _packet(3200, people, [(A, "evt_1", "Let's begin.")]), make=_make))
    assert late["other"] == left                                                 # a second apart is one after the other


# ---------- alone, and a partner as context ----------

def test_alone_means_nobody_in_reach():
    a = _at(2.2, 0.0)
    read = lambda gap, make=_make: _last(_run(_packet(1000, {A: a, B: (a[0] + gap, a[1])}, [(A, "evt_1", "Did you lock the car?")]), make=make))   # noqa: E731
    assert "alone_near" in read(2.7, lambda: PrismV1("robot_r"))["hypothesis"]["basis"]              # in plain view, 2.7 m away
    assert "alone_near" not in read(2.7)["hypothesis"]["basis"] and read(2.7)["strength"] == "HELD_OPEN"
    assert "alone_near" in read(3.9)["hypothesis"]["basis"]


def _with(words, partner, *before, friend=1.8):
    a = _at(1.3, 0.0)
    people = {A: a} if friend is None else {A: a, B: (a[0] + friend, a[1])}
    packets = [_packet(t, people, [(who, f"evt_{t}", text)]) for t, who, text in before if who in people]
    return _last(_run(*packets, _packet(9000, people, [(A, "evt_1", words)]), partner=partner, make=_make))


def test_with_others_there_a_partner_claims_a_line_only_when_the_words_fit():
    for words in ("Just ticking things off my list.", "You still owe me for lunch.", "Did you lock the car?"):
        assert _with(words, A)["strength"] == "HELD_OPEN", words                 # v1 claimed these
    for words in ("Where can I leave my coat?", "And is that on this floor?", "Great, thanks. Bye!"):
        assert _said(_with(words, A)) == ("TO_ME", "LEAN", None), words
    assert _said(_with("It's the blue one.", A, friend=None))[:2] == ("TO_ME", "LEAN")               # nobody else in reach


def test_an_exchange_somebody_broke_into_no_longer_carries_on():
    ask, cut = (5000, A, "Hi, is this the desk?"), (7000, B, "Have you got the tickets?")
    assert _with("Okay, and until when?", A, ask)["strength"] in FIRM
    assert _with("Okay, and until when?", A, ask, cut)["strength"] == "HELD_OPEN"
    assert _with("Okay, and until when?", A, cut)["strength"] == "HELD_OPEN"


def test_a_partnership_keeps_a_line_open_against_somebody_else_short_of_a_name():
    ask = (6000, B, "Have you got the tickets?")
    assert _with("Let's begin.", None, ask, friend=1.0)["candidate"] == "TO_OTHER"
    assert _with("Let's begin.", None, ask, friend=1.0)["strength"] in FIRM
    assert _with("Let's begin.", A, ask, friend=1.0)["strength"] == "HELD_OPEN"
    named = _with("Dana, hold this for me.", A, friend=1.0)
    assert named["candidate"] == "TO_OTHER" and named["strength"] in FIRM


@pytest.mark.parametrize("partner", [None, A, B])
@pytest.mark.parametrize("friend", [0.8, 1.8, 2.7])
def test_a_call_to_the_robot_is_heard_whoever_was_just_speaking(partner, friend):
    """Found by the repair episodes (D-199): Y is talking to X, Z calls "Robot, when you're free?", and v1 holds it open."""
    r = _with("Robot, when you're free?", partner, (7500, B, "My badge worked this morning."), friend=friend)
    assert r["candidate"] == "TO_ME" and r["strength"] in FIRM


def test_its_own_reply_never_becomes_evidence_about_the_line():
    a = _at(1.5, 0.0)
    p = _run(_packet(1000, {A: a}, [(A, "evt_1", "Can you help me?")]), make=_make)
    for t in range(1100, 4900, 100):
        p.on_packet(_packet(t, {A: a}), {"partner": A, "own_line_to": A})        # it answered, and made them its partner
    assert [r["strength"] for r in p.records] == ["LEAN"]


# ---------- shadow, defaults, isolation, freeze ----------

def test_v0_is_still_the_default_and_v2_is_named_whole():
    cfg = yaml.safe_load((ROOT / "configs" / "horizon.yaml").read_text(encoding="utf-8"))
    assert cfg["prism"]["rules_version"] == "prism_rules_v0"
    assert type(HorizonObserver("robot_r", {"sensors": {"fov_deg": 120}}).prism) is Prism
    v2 = {**cfg, "prism": {"rules_version": RULES_VERSION, "mode": "SHADOW"}}
    assert not contracts.problems("horizon", v2)
    for bad in ({"mode": "LIVE"}, {"partner": "flag"}, {"reach": False}, {"called": False}):
        assert contracts.problems("horizon", {**v2, "prism": {**v2["prism"], **bad}}), bad
    assert make_prism("robot_r", {**v2["prism"], "partner": "flag"}).cfg == DEFAULTS       # a configuration cannot pick an arm
    assert type(make_prism("robot_r", {"rules_version": "prism_rules_v1", "mode": "SHADOW"})) is PrismV1


def test_an_observer_on_v2_records_and_replays_it():
    cfg = {**HORIZON, "prism": {"rules_version": RULES_VERSION, "mode": "SHADOW"}}
    s = dev.built()[0]
    h, again = (HorizonObserver("robot_r", {"sensors": {"fov_deg": 120}}, config=cfg) for _ in range(2))
    for p in s["packets"][:20]:
        h.on_packet(p)
    assert h.cut("dec_1", h.now_ms, None)["layers"]["L6_prism"]["rules_version"] == RULES_VERSION and h.prism.records
    packets = {p["sim_time_ms"]: p for p in s["packets"]}
    for e in h.inputs:
        again.replay_input(e, packets.get(e["t"]), None, None)
    assert again.cuts == h.cuts and again.prism.records == h.prism.records


def test_v2_reads_nothing_it_must_not():
    tree = ast.parse((ROOT / "range_service" / "horizon" / "prism_v2.py").read_text(encoding="utf-8"))
    names = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and len(n.value) < 60}
    assert not names & {"addressed_to_observer", "addressee_id", "level_db", "voice", "quality", "pending", "L4_focus", "gesture",
                        "source_entity_id", "own_line_to"}
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {
        n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert imported == {"__future__", "math", "typing", "range_service.horizon.prism", "range_service.horizon.prism_v1"}


def test_seven_older_lines_contradict_themselves_and_the_new_pairs_do_not():
    assert len(pp.contradicted(dev.built())) == 7 and pp.contradicted(pp.built()) == set()


def test_the_candidate_is_the_frozen_one():
    frozen = json.loads((ROOT / "tests" / "fixtures" / "prism" / "candidate_v2.json").read_text(encoding="utf-8"))
    assert prism_freeze.fingerprints_v2() == frozen["fingerprints"] and DEFAULTS == frozen["config"]
