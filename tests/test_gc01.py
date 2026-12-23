"""GC-01 (D-207): the protocol is the frozen one, its controls catch what they should, and no reader can win by default."""

from __future__ import annotations

import copy
import json
from typing import Any

import pytest

from range_service.eval import gc01, gc01_cases, gc01_design

FIX = gc01_cases.FIXTURES
TYPICAL, BALANCED = FIX / "public_typical_v1.json", FIX / "public_balanced_v1.json"
REPO = FIX.parents[2]


class Constant:
    def __init__(self, p: Any = 0.5) -> None:
        self.p = p

    def reset(self, identity: dict[str, str]) -> None:
        pass

    def observe(self, packet: dict[str, Any]) -> Any:
        return self.p


def test_the_protocol_and_the_cases_are_the_frozen_ones():
    frozen = json.loads((FIX / "freeze.json").read_text(encoding="utf-8"))["sha256"]
    assert {f: gc01.fingerprint(REPO / f) for f in frozen} == frozen


def test_the_fixtures_are_what_their_author_wrote():
    for name, made in gc01_cases.build().items():
        assert gc01.load(FIX / f"public_{name}_v1.json") == made["episodes"]


@pytest.mark.parametrize("path", [TYPICAL, BALANCED], ids=["typical", "balanced"])
def test_the_controls_hold(path):
    c = gc01.checks(gc01.load(path))
    assert c["leaks"] == [] == c["arms_differ_beyond_word_timing"]
    assert 0 < c["cuts_that_differ"] < c["cuts"] and c["legacy_leak_caught"] == [c["cuts"]] * 2


def test_the_question_and_its_answer_come_from_sound_alone():
    ep = {"id": "a", "family": "a", "until_ms": 5000, "voices": {"Y": [["go", 200, 500], ["on", 500, 800], ["then", 1400, 1700]]}}
    assert gc01.question(ep) == (1200, 1)
    late = copy.deepcopy(ep)
    late["voices"]["Y"][2] = ["then", 2400, 2700]                           # its first frame ends at 2,500; the window closed at 2,400
    assert gc01.question(late) == (1200, 0)
    just = copy.deepcopy(ep)
    just["voices"]["Y"][2] = ["then", 2390, 2700]
    assert gc01.question(just) == (1200, 1)
    short = {**ep, "until_ms": 2300}
    with pytest.raises(ValueError, match="before the answer"):
        gc01.question(short)


def test_when_a_batch_leaves():
    ep = {"id": "a", "family": "a", "until_ms": 4000, "voices": {"Y": [["one", 200, 600], ["two", 600, 1000], ["three", 1000, 1300]]}}
    when = {arm: {u["words"][0]: p["delivered_ms"] for p in gc01.packets(ep, arm)[0] for u in p["updates"]} for arm in gc01.ARMS}
    assert when["STREAM"] == {"one": 600, "two": 1000, "three": 1300}
    assert when["BATCH"] == {"one": 1000, "two": 1000, "three": 2000}       # a word ending on the second leaves with it
    assert when["TIMING"] == {} and set(when["LEGACY"].values()) == {300}
    later = {"id": "b", "family": "b", "until_ms": 4000, "voices": {"Y": [["three", 800, 1100]]}}
    assert next(p["delivered_ms"] for p in gc01.packets(later, "BATCH")[0] if p["updates"]) == 1900       # 800 ms of quiet comes first


def test_a_constant_answer_has_no_gain_and_a_quarter_loss():
    out = gc01.evaluate(gc01.load(TYPICAL), Constant)
    assert out["loss"] == {"STREAM": 0.25, "BATCH": 0.25} and out["gain"] == 0 == out["lower"] == out["upper"]
    assert out["verdict"] == "USEFUL_GAIN_RULED_OUT" and out["broken"] == []


@pytest.mark.parametrize("bad", [True, None, float("nan"), 1.01, -0.1, "0.5"])
def test_an_answer_that_is_no_probability_is_missing_and_never_left_out(bad):
    out = gc01.evaluate(gc01.load(TYPICAL)[:8], lambda: Constant(bad))
    assert out["verdict"] == "INCONCLUSIVE" and "INCOMPLETE_COVERAGE" in out["broken"] and out["loss"]["STREAM"] is None
    assert len(out["missing"]) == 16


def test_one_failure_among_many_is_enough():
    class Once(Constant):
        def observe(self, packet):
            if any("badge" in u["words"] for u in packet["updates"]):
                raise RuntimeError("lost my place")
            return 0.5
    out = gc01.evaluate(gc01.load(TYPICAL), Once)
    assert out["verdict"] == "INCONCLUSIVE" and {m["why"] for m in out["missing"]} == {"RAISED_RuntimeError"}


def test_a_reader_that_remembers_the_last_episode_is_caught():
    class Carries(Constant):
        seen = 0

        def observe(self, packet):
            self.seen += 1
            return min(self.seen / 1000, 1)
    out = gc01.evaluate(gc01.load(TYPICAL)[:8], Carries)
    assert "READER_CARRIES_STATE" in out["broken"] and out["verdict"] == "INCONCLUSIVE"


def test_changing_the_packet_given_to_a_reader_changes_nothing_for_the_other_arm():
    class Vandal(Constant):
        def observe(self, packet):
            packet["updates"].clear()
            packet["voice_activity"].clear()
            return 0.5
    assert gc01.evaluate(gc01.load(TYPICAL)[:8], Vandal)["broken"] == []


def test_the_reader_gets_no_label_case_or_arm():
    given = []

    class Looks(Constant):
        def reset(self, identity):
            given.append(json.dumps(identity))

        def observe(self, packet):
            given.append(json.dumps(packet))
            return 0.5
    ep = gc01.load(TYPICAL)[0]
    t, _ = gc01.question(ep)
    gc01.forecast(ep, "BATCH", Looks())
    text = "".join(given)
    assert max(json.loads(g).get("delivered_ms", 0) for g in given) == t
    assert not any(w in text for w in ("entrance/1", "family", "BATCH", "until", "stand", '"Y"'))


def test_equal_evidence_gets_an_equal_answer_whatever_happens_next():
    """The same words and sound up to the question, then one speaker goes on and the other never does."""
    a = gc01.load(BALANCED)[0]                                             # goes on after 800 ms
    t, y = gc01.question(a)
    b = copy.deepcopy(a)
    b["voices"]["Y"] = [w for w in a["voices"]["Y"] if w[1] < t]
    assert y == 1 and gc01.question(b) == (t, 0)
    for arm in gc01.CAUSAL:
        assert gc01.packets(a, arm)[0][:t // 100] == gc01.packets(b, arm)[0][:t // 100]
    assert gc01.packets(a, "LEGACY")[0][:t // 100] != gc01.packets(b, "LEGACY")[0][:t // 100]       # today's world tells them apart


@pytest.mark.parametrize("lower,upper,verdict", [(0.021, 0.1, "USEFUL_ADVANTAGE"), (0.02, 0.1, "INCONCLUSIVE"), (-0.01, 0.019, "USEFUL_GAIN_RULED_OUT"),
                                                (0.0, 0.02, "INCONCLUSIVE"), (-0.2, -0.001, "RULED_OUT_AND_HARM"), (-0.2, 0.0, "USEFUL_GAIN_RULED_OUT")])
def test_the_rule(lower, upper, verdict):
    assert gc01.decide(lower, upper) == verdict


def test_the_bounds_repeat():
    g = [0.1, -0.02, 0.0, 0.07, 0.03]
    assert gc01.bounds(g) == gc01.bounds(g) and gc01.bounds(g)[0] < sum(g) / 5 < gc01.bounds(g)[1]


def test_half_the_cuts_can_never_differ():
    assert gc01_design.cuts_that_can_differ() == [100, 200, 300, 400, 500]
