"""Codex's review of #84 (2026-12-23): its probes, kept as tests, and what they led to (D-206 and D-207, amended)."""

from __future__ import annotations

import copy
import importlib.util
import json
import random
import re
from pathlib import Path

import pytest

from range_service.eval import gc01, gc01_cases, gc01_claims, gc01_reader, speech_cases as sc
from range_service.eval.speech_audit import exact
from range_service.speech import mouth, source
from range_service.speech.control import Controller, Reply, answers, content, gist
from range_service.speech.ears import audit
from tools import review_run

REPO = Path(__file__).resolve().parent.parent
FOLDER = REPO / "docs" / "gates" / "SPEECH0_review"
SPEC = importlib.util.spec_from_file_location("speech0_review_invariants", FOLDER / "test_review_invariants.py")
REVIEW = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(REVIEW)


@pytest.mark.parametrize("name", [n for n in dir(REVIEW) if n.startswith("test_")])
def test_the_reviews_own_checks(name: str, monkeypatch: pytest.MonkeyPatch):
    """Seven of the eight failed at f3b4672. One of them names ``source.Mouth``, which is in a frozen file and stays as it was; it is
    run on the mouth everything uses now."""
    monkeypatch.setattr(source, "Mouth", mouth.Mouth)
    getattr(REVIEW, name)()


def test_nothing_uses_the_old_mouth_or_room():
    for path in [*(REPO / "range_service").rglob("*.py"), *(REPO / "tools").glob("*.py")]:
        if path.name in ("mouth.py", "source.py", "ears.py"):
            continue
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"from [\w.]*\.source import [^\n]*\bMouth\b|from [\w.]*\.ears import [^\n]*\bRoom\b|source\.Mouth|ears\.Room", text), path


# ---------- everybody is heard before it goes on ----------

PHRASES = ("Stop!", "Robot R, stop.", "Robot R", "please stop", "Robot B, stop.", "never mind", "Mm-hm.", "where is the bus stop", "Robot R, over here",
           "wait, I meant the other one", "I liked the blue one", "stop by the desk", "hey", "Robot")


def _random(seed: int, names: dict[str, str]) -> sc.Run:
    r = random.Random(seed)
    lines = tuple(sc.Said(names[r.choice("AYZ")], r.randrange(8, 50) * 100 + r.randrange(100), r.choice(PHRASES)) for _ in range(r.randrange(2, 6)))
    faults = () if r.random() < 0.5 else ({"kind": "UNPLACED", "from_ms": 1500, "to_ms": 3500, "voice": names[r.choice("AYZ")]},)
    return sc.run(sc.Case("random", "", lines, "", faults=faults, partner=names["Y"], until_ms=9000), seed=seed % 5)


@pytest.mark.parametrize("seed", range(40))
def test_a_voices_name_and_the_order_of_a_packet_decide_nothing(seed: int):
    a, b = _random(seed, {"A": "A", "Y": "Y", "Z": "Z"}), _random(seed, {"A": "Z", "Y": "M", "Z": "B"})
    assert [(o.kind, o.why, o.at_ms) for o in a.orders] == [(o.kind, o.why, o.at_ms) for o in b.orders]
    assert [(s.start_ms, s.end_ms) for s in a.sounds() if s.voice == "X"] == [(s.start_ms, s.end_ms) for s in b.sounds() if s.voice == "X"]
    r, c, got = random.Random(seed), Controller(sc.ME, None, ("Robot B",)), []
    partner = a.room.ears["X"].voices.get("Y")
    for p in copy.deepcopy(a.packets):
        r.shuffle(p["updates"])
        r.shuffle(p["voice_activity"])
        if any(v["voice"] == partner for v in p["voice_activity"]):
            c.partner = partner
        o = c.step(p)
        got += [(o.kind, o.why, o.at_ms)] if o else []
    assert got == [(o.kind, o.why, o.at_ms) for o in a.orders]


def test_a_restart_is_held_back_while_another_claim_is_open():
    r = sc.run(sc.SECOND_VOICE, pace=sc.SECOND_VOICE_PACE)
    assert [o.kind for o in r.orders] == ["HOLD", "STOP"] and r.controller.notes[0]["what"] == "RESTART_WITHHELD"
    assert sc.conduct(r)["wrong_restarts"] == 0 == sc.conduct(r)["sound_after_the_request_ms"]


def test_the_account_sees_a_wrong_restart_that_ended_well():
    """The first rule's recorded run ends STOPPED. Its ending is right and its conduct is not."""
    first = json.loads((REPO / "tests/fixtures/speech/second_voice_v1.json").read_text(encoding="utf-8"))
    assert [k for _, k, _ in first["orders"]] == ["HOLD", "RESUME", "HOLD", "STOP"]
    kept = json.loads((REPO / "tests/fixtures/speech/results_v2.json").read_text(encoding="utf-8"))
    rows = [r for r in kept["first_rule"]["rows"] if r["case"] == "second_voice"]
    assert all(r["ended"] == "STOPPED" and r["wrong_restarts"] == 1 and r["sound_after_wrong_restart_ms"] > 0 for r in rows)


def test_the_recorded_account_reproduces_and_its_known_cost_is_still_there():
    kept = json.loads((REPO / "tests/fixtures/speech/results_v2.json").read_text(encoding="utf-8"))
    now = json.loads(json.dumps(sc.corrected()))
    assert now == kept["corrected_rule"]
    assert {r["case"] for r in now["rows"] if r["wrong_restarts"]} == {"stop_then_named"}       # 0.9 s of silence before the name: not foreseeable


# ---------- not knowing never makes it surer ----------

@pytest.mark.parametrize("words", [["stop"], ["never", "mind"], ["wait"], ["i", "meant", "that"]])
def test_an_unknown_voice_is_nobodys_partner(words: list[str]):
    for partner in (None, "v1"):
        assert Controller("Robot R", partner).kind(None, words) in ("MAYBE_STOP", "ASIDE")
    assert Controller("Robot R", None).kind(None, ["robot", "r", "stop"]) == "STOP"             # its name is evidence of its own


def test_a_withdrawal_needs_the_asker():
    lines = (sc.Said("Y", 500, "When does the demo start?"), sc.Said("Z", 2700, "Never mind."))
    base = sc.Case("w", "", lines, "", says=None, reply="It starts at two o'clock.", ready_ms=4500)
    assert [o.kind for o in sc.run(base).orders] == ["START"]                                     # somebody else's never mind
    lost = sc.run(sc.Case("w", "", lines, "", says=None, reply=base.reply, ready_ms=4500, faults=({"kind": "UNPLACED", "from_ms": 2600, "to_ms": 4000},)))
    assert [(o.kind, o.why) for o in lost.orders] == [("DEFER", "MAYBE_WITHDRAWN"), ("START", "STILL_OPEN")]


# ---------- what was said stays said ----------

def test_time_only_goes_forward_and_late_orders_are_done_now():
    m = mouth.Mouth("Y")
    g = m.say(source.plan("one two three four five", REVIEW.PACE), 0)
    m.advance(700)
    assert m.cut(200, g) and m.overdue == [{"order": "CUT", "asked_ms": 200, "done_ms": 700}]
    m.advance(1500)
    u = m.done[0]
    assert u.closed_ms == u.sounds[-1].end_ms == 700 and u.sounds[-1].word is None
    with pytest.raises(ValueError, match="cannot go back"):
        m.advance(900)
    m.say(source.plan("later", REVIEW.PACE), 100)
    assert m.live.began_ms == 1500


def test_a_line_asked_for_too_early_waits_and_says_so():
    r = sc.run(next(c for c in sc.REVIEW if c.id == "back_to_back"))
    first, second = r.onsets
    assert first["asked_ms"] == 1000 and second["asked_ms"] == 1200 < second["began_ms"]
    spans = sorted((s.start_ms, s.end_ms) for s in r.sounds() if s.voice == "Y")
    assert all(a[1] <= b[0] for a, b in zip(spans, spans[1:]))
    with pytest.raises(ValueError, match="could only begin"):
        sc.run(sc.Case("x", "", (sc.Said("Y", 1000, "one two three four five six"), sc.Said("Y", 1200, "hello there", cut_at_ms=1300)), ""))


# ---------- an open question stays open ----------

@pytest.mark.parametrize("said,found", [
    ("The demo starts at three", "ANSWERED"), ("three", "ANSWERED"), ("at three i think", "ANSWERED"), ("My train leaves at three", "MAYBE"),
    ("It is not at three", "MAYBE"), ("is it at three", "MAYBE"), ("maybe three", "MAYBE"), ("the dance demo starts at three", "MAYBE"), ("at four", None)])
def test_what_settles_a_waiting_reply(said: str, found: str | None):
    text = "The demo starts at three."
    r = Reply(source.plan(text), "v1", gist(text), content(text) | content("When does the demo start?"))
    assert answers(said.lower().split(), r) == found


# ---------- the evaluator ----------

EP = {"id": "p", "family": "p", "until_ms": 4000, "voices": {"Y": [["we", 0, 200], ["later", 1200, 1400]], "Z": [["yes", 300, 500]]}}


def test_a_future_word_on_an_old_span_is_caught():
    ps, names = gc01.packets(EP, "STREAM")
    assert exact(ps, gc01.sounds(EP), names, until_ms=4000) == []
    content_leak, span_leak, twice, wrong_voice, lost = (copy.deepcopy(ps) for _ in range(5))
    content_leak[1]["updates"][0]["words"] = ["we", "later"]
    assert audit(content_leak, gc01.sounds(EP), names) == [] and exact(content_leak, gc01.sounds(EP), names)      # the old check let it by
    span_leak[1]["updates"][0] |= {"heard_from_ms": 1200, "heard_to_ms": 1400, "words": ["later"]}
    twice[5]["updates"].append(copy.deepcopy(ps[1]["updates"][0]) | {"span_id": "s9"})
    wrong_voice[1]["updates"][0]["voice"] = names["Z"]
    lost[1]["updates"] = []
    for bad in (span_leak, twice, wrong_voice, lost):
        assert exact(bad, gc01.sounds(EP), names, until_ms=4000)


@pytest.mark.parametrize("case", [c for c in sc.CASES + sc.REVIEW if c.faults], ids=lambda c: c.id)
def test_a_hearing_fault_is_allowed_only_where_it_was_declared(case: sc.Case):
    r = sc.run(case)
    args = (r.packets, r.sounds(), r.room.ears["X"].voices)
    assert exact(*args, case.faults, own="X") == []
    if case.faults[0]["kind"] != "UNUSABLE":
        assert exact(*args, own="X")


def test_no_word_read_no_claim():
    for name in ("typical", "balanced"):
        out = gc01_claims.claim(gc01.load(gc01_cases.FIXTURES / f"public_{name}_v1.json"), gc01_claims.Delayed)
        assert out["registered_verdict"] == "USEFUL_ADVANTAGE" and out["claim"] == "NO_CLAIM"
        assert out["not_met"] == ["WORDS_BEAT_TIMING", "THESE_WORDS_BEAT_MASKED_ONES"] and out["wrong_words"] == 0


def test_a_reader_that_uses_true_words_can_still_earn_a_claim():
    """Otherwise the stricter rule would only ever say no. Twelve families where the last word tells the truth and a batch always lacks it."""
    eps = []
    for f in range(12):
        for goes_on in (True, False):
            words = [["over", 500, 800], ["by" if goes_on else "there", 800, 1100 + (f % 4) * 100]]
            eps.append({"id": f"{f}/{goes_on}", "family": str(f), "until_ms": 4000, "voices": {"Y": words + ([["it", 2300, 2500]] if goes_on else [])}})
    out = gc01_claims.claim(eps, gc01_reader.LastWord)
    assert out["registered_verdict"] == "USEFUL_ADVANTAGE" and out["claim"] == "WORDS_AS_SAID_HELP_THIS_READER"


def test_the_claims_reproduce_and_the_first_verdict_is_untouched():
    kept = json.loads((REPO / "tests/fixtures/gc01/claims_v2.json").read_text(encoding="utf-8"))
    first = json.loads((REPO / "tests/fixtures/gc01/results_v1.json").read_text(encoding="utf-8"))
    for name in ("typical", "balanced"):
        assert kept[f"public_{name}_v1.json / LastWord"]["registered_verdict"] == first[f"{name} / LastWord"]["verdict"] == "INCONCLUSIVE"


def test_the_private_pilots_result_is_on_record_as_given():
    a = json.loads((FOLDER / "GC01_aggregate.json").read_text(encoding="utf-8"))
    assert a["verdict"] == "USEFUL_GAIN_RULED_OUT" and round(a["BATCH_minus_STREAM"]["mean"], 6) == -0.001667
    text = (REPO / "docs/gates/G5_CT0A_SPEECH0.md").read_text(encoding="utf-8")
    assert "USEFUL_GAIN_RULED_OUT" in text and "0.2400" in text and "0.2383" in text and "44 of 96" in text


# ---------- the checklist ----------

def test_a_missing_helper_is_not_called_a_blocked_socket():
    p = {"kind": "command_ok", "what": "a local socket pair", "command": ["uv", "run", "python", "tools/no_such_helper.py"]}
    got = review_run.check_precondition("s", p, False, {})
    assert got["ok"] is False and "this checkout has no tools/no_such_helper.py" in got["why"] and "not tested" in got["why"]
