"""The next shadow candidate, prism_rules_v1 (D-197): what the S2d review found in v0, and the freeze.

Its scores come from scenes its author has seen; the independent evaluation is Codex's (docs/gates/S2d_PRISM_V1.md)."""

import ast
import copy
import json
import math
from pathlib import Path

import pytest
import yaml

from range_service import contracts
from range_service.eval import prism_corpus as pc
from range_service.eval import prism_dev as dev
from range_service.eval import prism_eval as pe
from range_service.horizon.observer import DEFAULTS as HORIZON
from range_service.horizon.observer import HorizonObserver
from range_service.horizon.prism import Prism
from range_service.horizon.prism_v1 import DEFAULTS, RULES_VERSION, PrismV1, make_prism, world_place
from tools import prism_freeze

ROOT = Path(__file__).resolve().parents[1]
A, B, C = "anon_aaaa1", "anon_bbbb2", "anon_cccc3"
FIRM = ("LEAN", "COMMIT")


def _make():
    return PrismV1("robot_r")


def _at(rng, bearing):
    """World place of a range and bearing from the origin, yaw 0."""
    return (-rng * math.sin(bearing), -rng * math.cos(bearing))


def _packet(t, people, lines=(), me=(0.0, 0.0), yaw=0.0, frame=True):
    """``people``: {track: (x, z) or ((x, z), validity, seen_ms)}; ``lines``: [(track, event, words)]. World places."""
    items, n = [], 0

    def item(kind, track, xz, seen, validity, **extra):
        nonlocal n
        n += 1
        dx, dz = xz[0] - me[0], xz[1] - me[1]
        return {"observation_id": f"obs_{t * 100 + n:07d}", "kind": kind, "track_id": track, "validity": validity, "observed_at_ms": seen,
                "expires_at_ms": seen + (1000 if validity == "OBSERVED" else 3000), "range_m": math.hypot(dx, dz),
                "bearing_rad": math.remainder(math.atan2(-dx, -dz) - yaw, math.tau),
                "position_estimate": {"x": xz[0], "y": 0.0, "z": xz[1]} if frame else None, "event_id": None, "value": {}, **extra}
    for track, p in people.items():
        xz, validity, seen = p if isinstance(p[0], tuple) else (p, "OBSERVED", t)
        items.append(item("VISUAL_PRESENCE", track, xz, seen, validity))
    for track, event, words in lines:
        p = people[track]
        items.append(item("AUDIO_SPEECH", track, p[0] if isinstance(p[0], tuple) else p, t, "OBSERVED", event_id=event,
                          value={"channel": "LOCAL", "text": words, "onset_ms": t - 50}))
    pose = {"x": me[0], "y": 0.0, "z": me[1], "yaw_rad": yaw} if frame else None
    return {"sim_time_ms": t, "observations": items, "observer_pose": pose}


def _run(*packets, partner=None, make=_make):
    p = make()
    for x in packets:
        p.on_packet(x, {"partner": partner})
    return p


def _last(p, event="evt_1"):
    return [r for r in p.records if r["event_id"] == event][-1]


def _said(r):
    return (r["candidate"], r["strength"], r["other"])


# ---------- the same demands as v0 ----------

@pytest.mark.parametrize("split", ["dev", "heldout"])
def test_equivalent_evidence_gives_equivalent_reads(split):
    assert pe.equivalence_problems(_make, pc.scene_ids(split)) == []


def test_every_record_meets_the_contract_and_keeps_each_persons_evidence_apart():
    n = 0
    for s in dev.built():
        p = _make()
        pe.feed(p, s["packets"], s["situation"])
        words = [o["value"]["text"] for k in s["packets"] for o in k["observations"] if o["kind"] == "AUDIO_SPEECH"]
        for r in p.records:
            h = r["hypothesis"]
            assert not contracts.problems("hypothesis", h), s["id"]
            assert not any(w in json.dumps(r) for w in words) and h["rules_version"] == RULES_VERSION
            tracks = h.get("recipient_tracks") or []
            seen = [set(t["supporting_evidence"]) for t in tracks]
            assert not (len(seen) == 2 and seen[0] & seen[1]), s["id"]
            named = [t for t in tracks if t["track_id"] == h["candidate_track_id"]]
            assert (h["candidate_track_id"] is None) or (h["read"] in FIRM and named[0]["read"] in FIRM)
            if h["candidate_track_id"] is None and h["candidate"] == "TO_OTHER":
                assert not set().union(*seen) & set(h["supporting_evidence"]), s["id"]
            n += 1
    assert n > 300


def test_the_development_scenes_are_contract_valid():
    for s in dev.built()[::7]:
        for p in s["packets"][::9]:
            assert not contracts.problems("observation", p), s["id"]


# ---------- the observer moves ----------

@pytest.mark.parametrize("words", ["Did you save a seat?", "That was a long queue."])
@pytest.mark.parametrize("gap", [1.2, 2.6])
def test_a_turning_or_walking_observer_reads_the_same_pair_the_same(words, gap):
    a = _at(3.2, 0.0)
    pair = {A: a, B: (a[0] + gap, a[1])}
    final = _packet(6000, pair, [(A, "evt_1", words)])
    want = _said(_last(_run(_packet(1000, pair, [(B, "evt_0", "Did you bring the map?")]), final)))
    for me, yaw in (((0.0, 0.0), 0.9), ((0.0, 0.0), -2.0), ((0.6, 0.4), 0.0), ((-0.5, 0.3), 1.3)):
        first = _packet(1000, pair, [(B, "evt_0", "Did you bring the map?")], me, yaw)
        assert _said(_last(_run(first, final))) == want, (me, yaw)
    two = lambda yaw: _run(_packet(1000, pair, [(B, "evt_0", "Did you bring the map?")], yaw=yaw), final,   # noqa: E731
                           make=lambda: Prism("robot_r"))
    if gap == 2.6 and words.startswith("Did"):
        assert _said(_last(two(0.0))) != _said(_last(two(-0.68)))                # v0: this is what the review found


def test_without_a_common_frame_the_turn_cue_is_unavailable_never_guessed():
    a = _at(3.2, 0.0)
    pair = {A: a, B: (a[0] + 1.2, a[1])}
    lines = [(B, "evt_0", "Did you bring the map?")], [(A, "evt_1", "That was a long queue.")]
    with_frame = _last(_run(_packet(1000, pair, lines[0]), _packet(6000, pair, lines[1])))["hypothesis"]
    without = _last(_run(_packet(1000, pair, lines[0], frame=False), _packet(6000, pair, lines[1], frame=False)))["hypothesis"]
    assert "turns_with" in with_frame["basis"] and "turns_with" not in without["basis"]
    assert "VOICE_TIMING" in without["unavailable_evidence"]


def test_a_place_from_range_and_bearing_is_the_position_estimate():
    for me, yaw, xz in (((0.0, 0.0), 0.0, (1.0, -2.0)), ((3.0, -1.0), 0.8, (1.0, 4.0)), ((-2.0, 5.0), -2.6, (0.5, 0.5))):
        o = _packet(1000, {A: xz}, me=me, yaw=yaw)["observations"][0]
        got = world_place(dict(o, position_estimate=None), {"x": me[0], "z": me[1], "yaw_rad": yaw})
        assert math.dist(got, xz) < 1e-9
    assert world_place(dict(o, position_estimate=None), None) is None


# ---------- last seen is not seen ----------

def test_a_companion_no_longer_in_view_weakens_and_never_counts_as_seen():
    a, friend = _at(3.0, 0.0), _at(3.0, 0.3)
    ask = [(A, "evt_1", "Are you ready?")]

    def read(p):
        return _last(_run(_packet(2000, {A: a, **p}, ask)))
    alone, seen = read({}), read({B: friend})
    assert (alone["candidate"], alone["strength"]) == ("TO_ME", "LEAN") and "company" in seen["hypothesis"]["basis"]
    for how in ("OCCLUDED", "MISSING"):
        lost = read({B: (friend, how, 500)})
        assert lost["strength"] == "HELD_OPEN" and "company_last_seen" in lost["hypothesis"]["basis"]
        assert "company" not in lost["hypothesis"]["basis"]
        assert [t["read"] for t in lost["hypothesis"]["recipient_tracks"]] == ["HELD_OPEN"]
    gone = _packet(4000, {A: a, B: (friend, "OCCLUDED", 500)}, ask)                          # expired at 3500
    assert _said(_last(_run(gone))) == _said(alone)


def test_a_companion_seen_again_a_moment_later_counts_as_seen():
    a, friend = _at(3.0, 0.0), _at(3.0, 0.3)
    p = _run(_packet(2000, {A: a, B: (friend, "OCCLUDED", 900)}, [(A, "evt_1", "That was a long queue.")]),
             _packet(2300, {A: a, B: friend}))
    assert p.open[0]["near"][B]["rule"] == "company"
    p.on_packet(_packet(2600, {A: a, B: (friend, "MISSING", 2300)}), {"partner": None})     # lost again: it was still there then
    assert p.open[0]["near"][B]["rule"] == "company"


# ---------- somebody else, and which somebody ----------

@pytest.mark.parametrize("words", ["Nora, the lift is here.", "Hey Sam, over here!"])
def test_a_name_nobody_matches_is_firmly_not_for_me_and_names_nobody(words):
    a = _at(3.0, 0.0)
    said = set()
    for left, right in ((B, C), (C, B)):
        r = _last(_run(_packet(1000, {A: a, left: _at(3.0, 0.35), right: _at(3.0, -0.35)}, [(A, "evt_1", words)])))
        said.add(_said(r))
        tracks = r["hypothesis"]["recipient_tracks"]
        assert {t["track_id"] for t in tracks} == {B, C} and {t["read"] for t in tracks} == {"HELD_OPEN"}
    assert said == {("TO_OTHER", "COMMIT", None)}
    one = _last(_run(_packet(1000, {A: a, B: _at(3.0, 0.35)}, [(A, "evt_1", words)])))
    assert one["candidate"] == "TO_OTHER" and one["strength"] in FIRM and one["other"] is None
    nobody = _last(_run(_packet(1000, {A: a}, [(A, "evt_1", words)])))
    assert nobody["candidate"] == "TO_OTHER" and nobody["other"] is None


def test_taking_turns_names_the_person_by_their_own_evidence():
    a = _at(3.0, 0.0)
    people = {A: a, B: _at(3.0, 0.35), C: _at(3.0, -0.35)}
    r = _last(_run(_packet(1000, people, [(B, "evt_0", "That was a long queue.")]),
                   _packet(5000, people, [(A, "evt_1", "I think we should get lunch first.")])))
    assert _said(r) == ("TO_OTHER", "LEAN", B)
    b, c = r["hypothesis"]["recipient_tracks"]
    assert (b["track_id"], b["read"], c["read"]) == (B, "LEAN", "HELD_OPEN") and "turns_with" not in c["basis"]
    assert set(c["supporting_evidence"]).isdisjoint(r["hypothesis"]["supporting_evidence"])


# ---------- degrees, words, and the moment ----------

@pytest.mark.parametrize("words", ["Did you bring the map?", "Excuse me, could you help me?", "That was a long queue."])
@pytest.mark.parametrize("r", [1.4, 3.2, 7.0])
def test_no_small_move_flips_a_read_from_one_person_to_the_other(r, words):
    last = None
    for k in range(50, 450):
        gap = k / 100
        a = _at(r, 0.0)
        got = _last(_run(_packet(1000, {A: a, B: (a[0] + gap, a[1])}, [(A, "evt_1", words)])))
        now = got["candidate"] if got["strength"] in FIRM else "OPEN"
        assert not {last, now} == {"TO_ME", "TO_OTHER"}, gap
        last = now


def test_talk_about_a_robot_is_not_talk_to_one():
    a = _at(2.0, 0.0)
    two = {A: a, B: _at(2.0, 0.35)}
    for words in ("Robot, can you print a ticket?", "Hey robot, which way is the exit?", "What time do you close, robot?"):
        assert _last(_run(_packet(1000, two, [(A, "evt_1", words)])))["candidate"] == "TO_ME"
        assert _last(_run(_packet(1000, two, [(A, "evt_1", words)])))["strength"] in FIRM
    for words in ("Is the robot ready?", "Robots are everywhere now.", "This robot is quiet."):
        for people in (two, {A: a}):
            r = _last(_run(_packet(1000, people, [(A, "evt_1", words)])))
            assert not (r["candidate"] == "TO_ME" and r["strength"] in FIRM), words


def test_nearness_alone_is_never_a_lean_and_an_unseen_absence_never_a_commitment():
    a = _at(1.5, 0.0)
    for people in ({A: a}, {A: a, B: _at(1.5, 0.4)}):
        assert _last(_run(_packet(1000, people, [(A, "evt_1", "That was a long queue.")])))["strength"] == "HELD_OPEN"
    assert _last(_run(_packet(1000, {A: a}, [(A, "evt_1", "Excuse me, could you help me?")])))["strength"] == "LEAN"
    assert _last(_run(_packet(1000, {A: a}, [(A, "evt_1", "And then left?")]), partner=A))["strength"] == "COMMIT"


def test_someone_who_walks_past_later_changes_nothing():
    a, beside = _at(3.0, 0.0), _at(3.0, 0.3)
    first = _packet(1000, {A: a}, [(A, "evt_1", "Excuse me, could you help me?")])
    p = _run(first, *[_packet(t, {A: a, B: beside}) for t in range(2100, 4900, 100)])
    assert len(p.records) == 1
    v0 = _run(first, *[_packet(t, {A: a, B: beside}) for t in range(2100, 4900, 100)], make=lambda: Prism("robot_r"))
    assert len(v0.records) > 1                                                  # v0 was turned by the passer-by


def test_engaging_because_of_a_line_is_not_evidence_about_that_line():
    a = _at(1.5, 0.0)                                                            # FN-31 holds here as well
    p = _run(_packet(1000, {A: a}, [(A, "evt_1", "Can you help me?")]))
    for t in (1100, 1200, 1300):
        p.on_packet(_packet(t, {A: a}), {"partner": A})
    assert [r["strength"] for r in p.records] == ["LEAN"]


def test_one_event_is_one_question_here_too():
    a = _at(2.0, 0.0)
    pkt = _packet(1000, {A: a}, [(A, "evt_1", "Can you hear me?"), (A, "evt_1", "Can you hear me?")])
    flip = dict(pkt, observations=list(reversed(pkt["observations"])))
    assert len(_run(pkt).records) == 1 and _run(pkt).reads() == _run(flip).reads() and len(_run(pkt)._turns_v1) == 1


# ---------- shadow, defaults, isolation ----------

def test_v0_is_still_the_default_and_v1_is_named_whole():
    cfg = yaml.safe_load((ROOT / "configs" / "horizon.yaml").read_text(encoding="utf-8"))
    assert cfg["prism"]["rules_version"] == "prism_rules_v0" and HORIZON["prism"]["rules_version"] == "prism_rules_v0"
    assert type(HorizonObserver("robot_r", {"sensors": {"fov_deg": 120}}).prism) is Prism
    v1 = {**cfg, "prism": {"rules_version": RULES_VERSION, "mode": "SHADOW"}}
    assert not contracts.problems("horizon", v1)
    for bad in ({"mode": "LIVE"}, {"near_m": 9.0}, {"rules_version": "prism_rules_v2"}):
        broken = copy.deepcopy(v1)
        broken["prism"].update(bad)
        assert contracts.problems("horizon", broken), bad


def test_an_observer_on_v1_records_and_replays_it():
    cfg = {**HORIZON, "prism": {"rules_version": RULES_VERSION, "mode": "SHADOW"}}
    s = dev.built()[0]
    h, again = (HorizonObserver("robot_r", {"sensors": {"fov_deg": 120}}, config=cfg) for _ in range(2))
    for p in s["packets"][:20]:
        h.on_packet(p)
    cut = h.cut("dec_1", h.now_ms, None)
    assert cut["layers"]["L6_prism"]["rules_version"] == RULES_VERSION and h.prism.records
    packets = {p["sim_time_ms"]: p for p in s["packets"]}
    for e in h.inputs:
        again.replay_input(e, packets.get(e["t"]), None, None)
    assert again.cuts == h.cuts and again.prism.records == h.prism.records


def test_v1_reads_nothing_it_must_not():
    tree = ast.parse((ROOT / "range_service" / "horizon" / "prism_v1.py").read_text(encoding="utf-8"))
    names = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and len(n.value) < 60}
    assert not names & {"addressed_to_observer", "addressee_id", "level_db", "voice", "quality", "pending", "L4_focus", "gesture",
                        "source_entity_id"}
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {
        n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert imported == {"__future__", "math", "typing", "range_service.horizon.prism"}


# ---------- the freeze ----------

def test_the_candidate_is_the_frozen_one():
    """Any change to the reader, its numbers and words, the scorer, the gates or the scenes is a new rules or policy
    version with a decision, never an edit after the independent run was asked for."""
    frozen = json.loads((ROOT / "tests" / "fixtures" / "prism" / "candidate_v1.json").read_text(encoding="utf-8"))
    assert prism_freeze.fingerprints() == frozen["fingerprints"]
    assert make_prism("robot_r", {"rules_version": RULES_VERSION, "mode": "SHADOW"}).cfg == DEFAULTS == frozen["config"]
