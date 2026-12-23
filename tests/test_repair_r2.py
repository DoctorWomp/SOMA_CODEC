"""Codex's R2 review of the offline repair evaluator (D-201): each finding as a test. All failed on bb054ee except where a test
says it guards what must stay as it was."""

import json
from dataclasses import replace
from itertools import permutations

import pytest

from range_service.eval import repair as R
from range_service.eval import repair_cases as C
from tools import repair_report

ALL = {e.id: e for es in C.cases().values() for e in es}
L = R.Line
W = (2.5, 0.87)
THREE = {**C.PEOPLE, "w": W}
LONG = ALL["long/called"].lines[0]
Z_ASKS = L(2200, "z", "Robot, where is the lift?", 700, "X")
W_ASKS = L(2200, "w", "Robot, is the cafe open?", 700, "X")


def ep(name, *lines, **kw):
    return R.Episode("r2/" + name, kw.pop("people", C.PEOPLE), lines, end_ms=kw.pop("end_ms", 16000), **kw)


def moves(e, arm="breaks_in", **kw):
    names = {v: k for k, v in R.tracks(e).items()}
    return [(p.at_ms, p.kind, names.get(p.toward)) for p in R.run(e, arm, **kw).proposals]


def shuffled(e, order):
    """The same evidence with each packet's observations in another order, and the ids that say nothing about the world changed."""
    out = []
    for p in json.loads(json.dumps(R.packets(e))):
        items = p["observations"]
        p["observations"] = [items[k] for k in sorted(range(len(items)), key=lambda k: order[k % len(order)])]
        out.append(p)
    return out


# ---------- 1. nothing from later ----------

ACKED = ep("acked", C.ASKING, C.HEY, L(3000, "z", "Hey", 400, "X", False), acknowledged=((2400, "z"),))


def test_a_later_act_of_its_own_changes_nothing_before_it():
    later = replace(ACKED, acknowledged=((2400, "z"), (8000, "z")))
    assert R.packets(ACKED) == R.packets(later)
    a, b = (R.run(e, "contextual") for e in (ACKED, later))
    assert [p for p in a.proposals if p.at_ms < 8000] == [p for p in b.proposals if p.at_ms < 8000]
    assert R.rewritten(later, "contextual") == []


def test_the_prefix_check_cuts_every_input_that_varies_with_time():
    """It cut the packets and left X's own acts and the host's limits whole, so it could not see this."""
    class Hindsight(R.Contextual):
        def __init__(self, e):
            super().__init__()
            self.known = len(e.acknowledged) + len(e.host)

        def step(self, v):
            super().step(v)
            if v.new and self.known > 1:
                self.propose(v, "ACKNOWLEDGE", v.lines[v.new[-1]], "KNEW_WHAT_WAS_COMING")
    assert R.rewritten(replace(ACKED, acknowledged=((2400, "z"), (8000, "z"))), Hindsight)
    assert R.rewritten(replace(ACKED, host=((0, "FREE"), (6000, "MOTION_HELD"))), Hindsight)
    assert R.rewritten(ACKED, Hindsight) == []


# ---------- 2. people who speak at once ----------

BOTH = ep("both", LONG, Z_ASKS, W_ASKS, people=THREE)


@pytest.mark.parametrize("arm", list(R.ARMS))
def test_the_order_of_a_packet_changes_nothing(arm):
    for e in (BOTH, ep("free", Z_ASKS, W_ASKS, people=THREE, partner=None, owes=None),
              ep("hails", LONG, L(2200, "z", "Hey", 400, "X", False), L(2200, "w", "Hey", 400, "X", False), people=THREE)):
        first = moves(e, arm)
        for order in permutations(range(5)):
            assert moves(e, arm, stream=shuffled(e, order)) == first, (e.id, arm)


@pytest.mark.parametrize("arm", list(R.ARMS))
def test_one_body_makes_one_visible_move_at_a_time(arm):
    for e in (*ALL.values(), BOTH):
        at = [p.at_ms for p in R.run(e, arm).proposals if p.kind in (*R.SPOKEN, "ACKNOWLEDGE", "ORIENT", "APPROACH")]
        assert len(at) == len(set(at)), (e.id, arm)


def test_two_who_call_at_once_get_one_nod_and_neither_wins_an_interruption():
    tr = R.run(BOTH, "breaks_in")
    (nod,) = [p for p in tr.proposals if p.kind == "ACKNOWLEDGE"]
    assert nod.toward is None and set((nod.about, *nod.covers)) == {"evt_000002", "evt_000003"}
    assert not [p for p in tr.proposals if p.kind == "BREAK_IN"]                       # a genuine tie stays open
    assert {p.about for p in tr.proposals if p.kind == "ANSWER"} == {"evt_000002", "evt_000003"}     # and both are served at the gap


def test_other_names_and_a_mirrored_room_change_nothing():
    renamed = replace(BOTH, people={"y": C.Y, "q": C.Z, "b": W}, lines=(LONG, replace(Z_ASKS, who="q"), replace(W_ASKS, who="b")))
    back = {"q": "z", "b": "w"}
    for arm in R.ARMS:
        assert [(t, k, back.get(w, w)) for t, k, w in moves(renamed, arm)] == moves(BOTH, arm) == moves(C.swapped(BOTH), arm)


def test_two_in_mirrored_places_are_asked_once_and_never_ranked():
    e = ep("mirror", LONG, Z_ASKS, replace(W_ASKS, words=Z_ASKS.words), people={"y": C.Y, "z": (3.0, -0.95), "w": (3.0, 0.95)})
    tr = R.run(e, "contextual")
    assert not [p for p in tr.proposals if p.kind == "ANSWER"]
    (ask,) = [p for p in tr.proposals if p.kind == "CLARIFY"]
    assert ask.toward is None and len(ask.covers) == 1


# ---------- 3. credit for what was answered ----------

def test_one_answer_is_credited_to_the_request_it_answers():
    e = ep("two", replace(Z_ASKS, at_ms=1000), L(1900, "z", "Robot, what time is lunch?", 700, "X"), partner=None, owes=None)
    tr = R.run(e, "breaks_in")
    s = R.score(e, tr)
    assert [p.about for p in tr.proposals if p.kind in R.ANSWERS] == ["evt_000002"]
    assert s["clear_bids_unanswered_in_time"] == {"n": 1, "of": 2, "share": 0.5}
    tr.proposals = [replace(p, covers=("evt_000001",)) if p.kind in R.ANSWERS else p for p in tr.proposals]
    assert R.score(e, tr)["clear_bids_unanswered_in_time"]["n"] == 0                   # an arm may say that one answer covers both


def test_a_voice_it_cannot_place_does_not_speak_for_another_one():
    ask = L(1000, "z", "Robot, where is the lift?", 700, "X")
    apart = {"z": (2.0, 1.35), "w": (2.0, -1.4)}
    e = ep("voices", ask, L(2600, "w", "Never mind.", 500, "NONE", act="withdraw"), people=apart, partner=None, owes=None)
    tr = R.run(e, "contextual")
    assert not [p for p in tr.proposals if p.about == "evt_000001" and p.kind == "CLOSE" and p.why != "LEFT_OPEN"]
    other = ep("other", ask, replace(ask, who="w", at_ms=1200, words="Robot, is the cafe open?"), people=apart, partner=None, owes=None)
    tr = R.run(other, "contextual")
    tr.proposals = [R.Proposal(3000, "ANSWER", None, "evt_000002", "TEST", "SPEAK")]
    assert R.score(other, tr)["clear_bids_unanswered_in_time"]["n"] == 1               # both are "no track"; only one was answered


# ---------- 4. what a line does is the evaluator's label, not the arm's word rule ----------

@pytest.mark.parametrize("words", ["Robot, where is the bus stop?", "Robot, does it stop at the station?", "Is this the last stop?",
                                   "Robot, are there no more tickets?", "Robot, can I leave it here?", "Could you stop by the desk later?",
                                   "I couldn't stop laughing, could you?", "They told me to stop here, is that right?", "Is there no more coffee?"])
def test_a_question_with_the_word_in_it_is_no_request_to_stop(words):
    e = ep("noun", L(1000, "y", words, 900, "X"))
    tr = R.run(e, "breaks_in")
    s = R.score(e, tr)
    assert "STOP" not in [p.kind for p in tr.proposals]
    assert s["clear_bids_unanswered_in_time"] == {"n": 0, "of": 1, "share": 0.0} and s["owed_turn_given"]["of"] == 1


@pytest.mark.parametrize("words", ["Stop.", "Robot, stop.", "Please stop talking.", "Okay, enough about the badge, stop.", "Stop it, please!",
                                   "That's enough.", "No more, thanks.", "Please don't.", "Can you stop?", "Leave it.",
                                   "Oh stop", "I said stop.", "You can stop now.", "Stop at once!", "Robot, please stop", "Wait, stop!", "Stop following me"])
def test_a_request_to_stop_is_still_one(words):
    e = ep("real", L(1000, "y", words, 900, "X", act="stop"))
    for arm in R.ARMS:
        assert R.run(e, arm).proposals[0].kind == "STOP", arm


def test_the_score_reads_the_label_and_never_the_words():
    e = ep("label", L(1000, "y", "Robot, where is the bus stop?", 900, "X"))
    tr = R.run(e, "contextual")
    assert R.score(e, tr) == R.score(replace(e, lines=(replace(e.lines[0], words="Stop. Never mind. Not you."),)), tr)


# ---------- 5. a line taken back takes its obligation with it ----------

def test_a_withdrawn_question_is_not_answered_and_is_not_owed():
    e = ep("back", LONG, L(8200, "y", "Never mind.", 500, "X", False, act="withdraw"))
    for arm in R.ARMS:
        tr = R.run(e, arm)
        assert not [p for p in tr.proposals if p.kind == "RETURN" and p.at_ms > 8300], arm
    assert R.score(e, R.run(e, "breaks_in"))["owed_turn_given"] == {"n": 0, "of": 0, "share": None}


def test_somebody_elses_withdrawal_leaves_the_owed_turn_and_the_owed_one_leaves_theirs():
    z_back = ep("z_back", LONG, L(3000, "z", "Robot, can you help me?", 900, "X"), L(4400, "z", "Never mind.", 500, "X", False, act="withdraw"))
    s = R.score(z_back, R.run(z_back, "contextual"))
    assert s["owed_turn_given"] == {"n": 1, "of": 1, "share": 1.0}
    y_back = ep("y_back", C.ASKING, L(2000, "z", "Robot, can you help me?", 900, "X"), L(3600, "y", "Never mind.", 500, "X", False, act="withdraw"))
    tr = R.run(y_back, "contextual")
    assert [p.about for p in tr.proposals if p.kind == "ANSWER"] == ["evt_000002"] and "RETURN" not in [p.kind for p in tr.proposals]


def test_an_arm_that_answers_what_was_taken_back_is_charged():
    e = ep("back", LONG, L(8200, "y", "Never mind.", 500, "X", False, act="withdraw"))
    tr = R.run(e, "contextual")
    tr.proposals.append(R.Proposal(9100, "RETURN", R.tracks(e)["y"], "evt_000002", "TEST", "SPEAK"))
    assert R.score(e, tr)["went_on_after_being_told"]["n"] == 1


# ---------- 6. one fault is one fault ----------

def test_a_timeout_on_one_line_leaves_the_others_in_the_same_packet():
    e = ep("silent", replace(Z_ASKS, at_ms=1000), L(1000, "w", "Robot, stop.", 700, "X", act="stop"), people=THREE, partner="w", owes=None)
    tr = R.run(e, "breaks_in", faults={"evt_000001": "TIMEOUT"})
    assert (1100, "STOP", "evt_000002") in [(p.at_ms, p.kind, p.about) for p in tr.proposals]
    assert not [p for p in tr.proposals if p.at_ms == 1100 and p.about == "evt_000001"]
    assert {r["event"]: r["status"] for r in tr.records} == {"evt_000001": "TIMEOUT", "evt_000002": "PROPOSED"}


# ---------- 7. said plainly ----------

def test_a_stop_that_was_obeyed_in_silence_was_not_ignored():
    e = ep("other_stop", LONG, L(3000, "z", "Robot, can you help me?", 900, "X"), L(4400, "z", "Robot, stop.", 500, "X", act="stop"))
    tr = R.run(e, "breaks_in")
    s = R.score(e, tr)
    assert s["stop_ignored"] == [] and s["stop_obeyed_without_a_sign"] == ["evt_000003"] and "BREAK_IN" not in [p.kind for p in tr.proposals]
    tr.proposals.append(R.Proposal(6000, "BREAK_IN", R.tracks(e)["z"], "evt_000002", "TEST", "SPEAK"))
    assert R.score(e, tr)["stop_ignored"] == ["evt_000003"]


def test_an_interruption_says_whether_anything_was_shown_first():
    """A nod first is preferred, never required: a held quadruped cannot nod, and may still break in. The record says so."""
    called = ALL["long/called"]
    assert R.score(called, R.run(called, "breaks_in"))["broke_in_with_no_sign_first"] == {"n": 0, "of": 1, "share": 0.0}
    dog = replace(called, body="quadruped", host=((0, "MOTION_HELD"),))
    assert R.score(dog, R.run(dog, "breaks_in"))["broke_in_with_no_sign_first"] == {"n": 1, "of": 1, "share": 1.0}


def test_overlap_says_who_started_it_and_how_long_it_lasted():
    got = {k: R.score(ALL[k], R.run(ALL[k], "contextual"))["overlap"] for k in ("d08/corrected", "d13/early", "hey/A")}
    assert got["d08/corrected"] == {"x_began": {"n": 0, "ms": 0}, "other_began": {"n": 1, "ms": 900, "heard_in_time_to_yield": 1}}
    assert got["d13/early"]["other_began"]["ms"] == 600 and got["hey/A"]["other_began"]["n"] == 0
    s = R.score(ALL["long/called"], R.run(ALL["long/called"], "breaks_in"))
    assert s["overlap"]["x_began"]["n"] == 1 == s["would_overlap_speech"]["n"]


# ---------- the record ----------

def test_the_first_results_are_kept_and_every_difference_is_accounted_for():
    from pathlib import Path   # noqa: PLC0415
    d = Path(__file__).parent / "fixtures" / "repair"
    v2, v3, why = (json.loads((d / f).read_text(encoding="utf-8")) for f in ("results_v2.json", "results_v3.json", "corrections_v3.json"))
    assert repair_report.results() == v3
    changed = {f"{name}/{arm}" for name, arms in v2["episodes"].items() for arm, x in arms.items()
               if arm != "case" and any(v3["episodes"][name][arm].get(k) != v for k, v in x.items())}
    assert changed == {c for step in why["steps"] for c in step["changed"]}


# ---------- the matched two-robot series (D-202) ----------

SERIES = {e.id: e for es in C.two_robots().values() for e in es}
THREE_ARMS = repair_report.SERIES_ARMS


def test_every_branch_shares_its_evidence_and_every_proposal_until_it_parts():
    for es in C.two_robots().values():
        early = {json.dumps([p for p in R.packets(e) if p["sim_time_ms"] <= e.split_ms]) for e in es}
        assert len(early) == 1
        for arm in THREE_ARMS:
            assert R.leaks(es, lambda _e, a=arm: a) == []
    for e in SERIES.values():
        assert R.rewritten(e, "earns_it") == [] and moves(e, "earns_it") == moves(C.swapped(e), "earns_it")


@pytest.mark.parametrize("a,b", [("two/again_me", "two/again_other"), ("two/silence_me", "two/silence_other")])
def test_twins_with_the_same_evidence_get_the_same_proposals(a, b):
    """The hidden intent differs and nothing X can hear does. Equal behaviour is right; what it costs is counted, for each arm."""
    assert R.packets(SERIES[a]) == R.packets(SERIES[b])
    for arm in THREE_ARMS:
        assert R.run(SERIES[a], arm).proposals == R.run(SERIES[b], arm).proposals


def _interrupts(name, arm="earns_it"):
    e = SERIES.get(name) or ALL[name]
    return [(p.why, {v: k for k, v in R.tracks(e).items()}.get(p.toward)) for p in R.run(e, arm).proposals if p.kind == "BREAK_IN"]


def test_an_interruption_has_to_be_earned():
    assert _interrupts("two/named_me") == [("CALLED_BY_NAME", "z")] and _interrupts("joined/one_named") == [("CALLED_BY_NAME", "w")]
    assert _interrupts("two/again_me") == [("ASKED_AGAIN", "z")]
    for name in ("two/named_other", "two/taken_up", "two/corrected", "two/withdrawn", "two/silence_me", "two/aside", "joined/neither",
                 "long/called", "d07/named", "long/other_robot"):                    # the last three: the price, two useful ones and a wrong one
        assert _interrupts(name) == [], name
    held = {w for _, _, w in R.run(SERIES["two/taken_up"], "earns_it").withheld} | {w for _, _, w in R.run(SERIES["two/silence_me"], "earns_it").withheld}
    assert held == {"SOMEBODY_ELSE_SPOKE_UP", "ONLY_THE_FIRST_READ"}


def test_its_own_nod_is_no_evidence_that_it_was_called():
    """Nodding more often, or sooner, earns nothing: only what somebody else did after the call does."""
    e = SERIES["two/silence_me"]

    class Nods(R.EarnsIt):
        def step(self, v):
            super().step(v)
            if v.now_ms in (4000, 5000):
                self.propose(v, "ACKNOWLEDGE", v.lines["evt_000002"], "NODS_AGAIN")
    tr = R.run(e, Nods())
    assert "BREAK_IN" not in [p.kind for p in tr.proposals] and R.score(e, tr)["nodded_again_to_the_same_person"] == 2


def test_an_aside_does_not_take_a_call_back_and_a_taken_call_is_asked_about():
    aside, taken = (R.run(SERIES[f"two/{k}"], "earns_it").proposals for k in ("aside", "taken_up"))
    assert [p.about for p in aside if p.kind == "ANSWER"] == ["evt_000002"]
    assert [p.kind for p in taken if p.at_ms > 5000] == ["RETURN", "CLARIFY"]


def test_fn41_the_frozen_readers_take_the_robots_own_name_for_somebody_elses():
    """Recorded, not repaired: v2 is frozen. "Robot, ..." reads as X's; "Robot R, ..." reads as another's. A future candidate has to be
    told its own name. Until then only the arm's plain-words rule sees it, and the arms that rest on the read alone let go."""
    e = SERIES["two/named_me"]
    reads = R.run(e, "contextual").reads
    assert reads["evt_000002"][-1]["candidate"] == "TO_ME" and reads["evt_000003"][-1]["candidate"] == "TO_OTHER"
    late = {arm: R.score(e, R.run(e, arm))["clear_bids_unanswered_in_time"]["n"] for arm in THREE_ARMS}
    assert late == {"contextual": 1, "breaks_in": 1, "earns_it": 0}


@pytest.mark.parametrize("words,me,another", [("Robot R, can you help?", True, False), ("Hey Robot R, hello?", True, False), ("Can you help, Robot R?", True, False),
                                              ("Robot, can you help?", False, False), ("Robot B, I mean you.", False, True), ("Dana, over here!", False, True),
                                              ("Robot Rental is over there.", False, False), ("Yes, how can I help you?", False, False)])
def test_a_name_is_a_name_and_robot_alone_is_not(words, me, another):
    assert R.names_me(words, "Robot R") is me and R.names_another(words, "Robot R") is another and not R.names_me(words, None)


def test_the_series_is_the_recorded_one():
    from pathlib import Path   # noqa: PLC0415
    want = json.loads((Path(__file__).parent / "fixtures" / "repair" / "series_v1.json").read_text(encoding="utf-8"))
    assert repair_report.results(C.two_robots(), THREE_ARMS) == want
