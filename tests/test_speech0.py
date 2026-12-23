"""SPEECH-0 (D-206): speech takes time, a listener has only what has reached it, and a robot can stop itself."""

from __future__ import annotations

import copy
import random
from dataclasses import replace

import pytest

from range_service.eval import speech_cases as cases
from range_service.speech.control import Controller, gist
from range_service.speech.ears import Heard, audit
from range_service.speech.mouth import Mouth, Room
from range_service.speech.source import Pace, log_line, ms_at, next_tick_ms, plan
from range_service.speech.visitor import Visitor


def packet(now: int, updates: tuple = (), active: bool | None = False, voice: str | None = "v1", coverage: str = "VALID") -> dict:
    return {"observer": "X", "delivered_ms": now, "coverage": coverage,
            "voice_activity": [{"voice": voice, "active": active}] if coverage == "VALID" else None, "updates": list(updates)}


def upd(span: str, rev: int, words: list[str], op: str | None = None, at: tuple[int, int] = (0, 200), voice: str | None = "v1") -> dict:
    return {"span_id": span, "revision": rev, "op": op or ("append" if rev == 1 else "replace"), "voice": voice,
            "heard_from_ms": at[0], "heard_to_ms": at[1], "words": words}


def talk(lines: list[tuple[str, int, str]], until: int, cut: tuple[str, int] | None = None, faults: tuple = ()) -> tuple[Room, list]:
    room = Room(sorted({w for w, _, _ in lines}), {"X": faults})
    packets, todo = [], sorted(lines, key=lambda s: s[1])
    while room.now < until:
        for ln in [ln for ln in todo if ln[1] < room.now + 100]:
            if room.mouths[ln[0]].say(plan(ln[2]), ln[1]):
                todo.remove(ln)
                if cut and cut[0] == ln[0]:
                    room.mouths[ln[0]].cut(cut[1], room.mouths[ln[0]].generation)
        packets.append(room.step()["X"])
    return room, packets


def sounds(room: Room) -> list:
    return [s for m in room.mouths.values() for u in m.done + ([m.live] if m.live else []) for s in u.sounds]


# ---------- the source ----------

def test_the_plan_is_repeatable_and_words_carry_no_punctuation():
    a, b = plan("Well, I was going to [600] ask you something?", seed=3), plan("Well, I was going to [600] ask you something?", seed=3)
    assert a == b and a != plan("Well, I was going to [600] ask you something?", seed=4)
    assert [w.text for w in a.words] == ["Well", "I", "was", "going", "to", "ask", "you", "something"]
    gaps = [y.start_ms - x.end_ms for x, y in zip(a.words, a.words[1:])]
    assert gaps == [0, 0, 0, 0, 600, 0, 0]


def test_a_cut_keeps_what_was_said_before_it_and_starts_nothing_after():
    m = Mouth("Y")
    p = plan("take the second door on the left")
    g = m.say(p, 0)
    w = p.words[2]
    at = next_tick_ms((w.start_ms + w.end_ms) // 2)                         # inside "second"
    assert m.cut(at, g)
    m.advance(5000)
    u = m.done[0]
    assert [s.word for s in u.sounds] == ["take", "the", None] and u.sounds[-1].end_ms == at == u.closed_ms
    line = log_line(u)
    assert line["text"] == "take the—" and line["complete"] is False and line["unfinished_word_ms"] == at - w.start_ms
    assert "second" not in str(line) and "door" not in str(line)


def test_a_cut_exactly_at_the_end_of_a_word_keeps_the_word():
    p = plan("one two three")
    m = Mouth("Y")
    g = m.say(p, 0)
    at = next_tick_ms(p.words[0].end_ms)
    m.cut(at, g)
    m.advance(3000)
    assert [s.word for s in m.done[0].sounds][0] == "one"
    assert all(s.start_ms < at and s.end_ms <= at for s in m.done[0].sounds)


def test_a_hold_stops_within_200_ms_and_a_resume_says_the_broken_word_again():
    pace = Pace(ms_per_char=80, spread=0)
    p = plan("the extraordinarily long hall", pace)
    m = Mouth("X")
    g = m.say(p, 0)
    w = p.words[1]
    asked = next_tick_ms(w.start_ms + 100)
    m.advance(asked)
    stop = m.hold(asked, g)
    m.advance(asked + 1000)
    assert stop - asked <= 201 and m.live.held_from_ms == stop and not m.speaking
    assert not m.sounding(stop, asked + 1000)
    assert m.resume(asked + 1000, g)
    m.advance(9000)
    assert [s.word for s in m.done[0].sounds] == ["the", None, "extraordinarily", "long", "hall"]


def test_an_order_for_an_earlier_line_is_refused():
    m = Mouth("X")
    first = m.say(plan("first line here"), 0)
    m.cut(100, first)
    m.advance(200)
    second = m.say(plan("second line here"), 300)
    assert not m.resume(400, first) and not m.cut(400, first) and m.hold(400, first) is None
    m.advance(5000)
    assert log_line(m.done[1])["complete"] and second == 2 and len(m.refused) == 3


@pytest.mark.parametrize("order", [("hold", "cut"), ("cut", "hold")])
def test_a_cut_and_a_hold_on_one_tick_is_a_cut(order: tuple[str, str]):
    m = Mouth("X")
    g = m.say(plan("go down the hall and turn left"), 0)
    m.advance(500)
    for o in order:
        getattr(m, o)(500, g)
    m.advance(3000)
    assert m.live is None and not log_line(m.done[0])["complete"]
    assert max(s.end_ms for s in m.done[0].sounds) <= 500


# ---------- what a listener gets ----------

def test_no_word_arrives_before_it_was_said_and_the_audit_is_clean():
    room, packets = talk([("Y", 200, "Could you [900] tell me where the, the exit is?"), ("Z", 1500, "Robot, over here.")], 6000)
    assert audit(packets, sounds(room), room.ears["X"].voices) == []
    for p in packets:
        assert all(u["heard_to_ms"] <= p["delivered_ms"] for u in p["updates"])


def test_two_endings_give_the_same_packets_until_the_ending_is_heard():
    a = talk([("Y", 200, "Could you please call the other robot?")], 6000)[1]
    b = talk([("Y", 200, "Could you please stop?")], 6000)[1]
    split = next(i for i, (p, q) in enumerate(zip(a, b)) if p != q)
    shared = plan("Could you please").length_ms + 200
    assert a[split]["delivered_ms"] > shared                                # nothing differed while the words were the same


def test_a_cut_looks_like_quiet_and_nothing_more():
    """The same words with the same silence after them: one line was cut there, the other ended there. The packets are equal."""
    whole = plan("Hey could you")
    room, cut = talk([("Y", 200, "Hey could you please help")], 4000, cut=("Y", next_tick_ms(200 + whole.length_ms)))
    _, ended = talk([("Y", 200, "Hey could you")], 4000)
    assert not log_line(room.mouths["Y"].done[0])["complete"]
    assert cut == ended


def test_the_audit_catches_a_leak():
    room, packets = talk([("Y", 200, "Could you tell me?")], 3000)
    s, names = sounds(room), room.ears["X"].voices
    for change, what in ((lambda p: p.update(remaining_words=2), "unknown key"),
                         (lambda p: p["updates"].append(upd("s99", 1, ["tell"], at=(900, 9000))), "ends at"),
                         (lambda p: p["updates"].append(upd("s98", 1, ["me?"], at=(0, 100))), "punctuation"),
                         (lambda p: p["voice_activity"][0].update(ending=True), "voice activity with"),
                         (lambda p: p["voice_activity"][0].update(active=not p["voice_activity"][0]["active"]), "and it was not")):
        bad = copy.deepcopy(packets)
        change(bad[8])
        assert any(what in line for line in audit(bad, s, names)), what


def test_a_lost_or_unusable_sample_is_never_quiet():
    h = Heard()
    for t in range(100, 600, 100):
        h.receive(packet(t, active=t == 100))
    assert h.quiet("v1") == (400, "SOUND")
    h.receive(packet(900))                                                  # 600 to 800 never came
    assert h.quiet("v1") == (100, "GAP")
    h.receive(packet(1000, coverage="UNUSABLE"))
    assert h.quiet("v1") == (0, "GAP") and h.active("v1") is None


def test_a_held_world_adds_no_quiet():
    room = Room(["Y"], {"X": ()})
    h = Heard()
    h.receive(room.step()["X"])
    before = h.quiet("v1")
    assert h.quiet("v1") == before and len(h.samples) == 1                 # no step, no sample, however long the wall clock runs


def test_corrections_repeats_conflicts_and_early_revisions():
    h = Heard()
    h.receive(packet(100, [upd("s1", 1, ["two", "her"])]))
    earlier = h.view()
    h.receive(packet(200, [upd("s1", 1, ["two", "her"])]))                 # an exact repeat
    h.receive(packet(300, [upd("s1", 3, ["tours"])]))                      # before revision 2
    assert h.view() == earlier and h.waiting["s1"]
    h.receive(packet(400, [upd("s1", 2, ["tour"])]))
    assert [s.words for s in h.words("v1")] == [("tours",)]
    h.receive(packet(500, [upd("s1", 2, ["to", "her"])]))                  # another copy of 2
    assert h.words("v1")[0].words == ("tours",) and h.problems[-1]["what"] == "CONFLICTING_COPIES"
    h.receive(packet(600, [upd("s1", 4, [], op="retract")]))
    assert h.words("v1") == [] and earlier[0][5] == ("two", "her")          # what was known at 100 ms is still what was known


def test_two_different_copies_in_one_packet_are_both_refused_in_either_order():
    a, b = upd("s1", 1, ["two"]), upd("s1", 1, ["to"])
    views = []
    for order in ([a, b], [b, a]):
        h = Heard()
        h.receive(packet(100, order))
        views.append((h.view(), h.problems))
    assert views[0] == views[1] and views[0][0] == ()


def test_the_order_of_updates_in_a_packet_decides_nothing():
    ups = [upd(f"s{i}", r, [f"w{i}{r}"], at=(i * 100, i * 100 + 90)) for i in range(1, 6) for r in (1, 2)]
    seen = set()
    for k in range(20):
        random.Random(k).shuffle(ups)
        h = Heard()
        h.receive(packet(1000, ups))
        seen.add(h.view())
    assert len(seen) == 1


def test_a_word_said_before_a_cut_may_still_arrive_after_it():
    p = plan("Hey could you please help")
    at = next_tick_ms(200 + p.words[2].end_ms)
    room, packets = talk([("Y", 200, "Hey could you please help")], 3000, cut=("Y", at), faults=({"kind": "LATE", "by_ms": 600},))
    got = [(pk["delivered_ms"], w) for pk in packets for u in pk["updates"] for w in u["words"]]
    assert [w for _, w in got] == ["Hey", "could", "you"] and got[-1][0] > at


# ---------- a robot that listens while it speaks ----------

@pytest.mark.parametrize("case", cases.CASES + cases.REVIEW, ids=lambda c: c.id)
def test_the_scripted_cases(case: cases.Case):
    r = cases.run(case)
    assert r.outcome == case.expect
    if not case.faults:                                                     # with a hearing fault the packets are meant to be wrong
        assert audit(r.packets, r.sounds(), r.room.ears["X"].voices) == []


def test_every_decision_comes_on_the_packet_that_holds_its_word_and_sound_ends_in_time():
    r = cases.report()
    assert r["sim_ms"]["heard_to_decision_ms"]["worst"] == 0 and r["sim_ms"]["decision_to_silence_ms"]["worst"] <= 201


def test_stop_is_held_at_once_and_settled_by_what_follows():
    def first(text: str) -> list[tuple[str, str]]:
        c = cases.Case("t", "", (cases.Said("Y", 3000, text),), "")
        return [(o.kind, o.why) for o in cases.run(c).orders]
    assert first("Stop.")[0] == ("HOLD", "STOP") == first("Stop by the desk later.")[0]
    assert first("Stop.")[1] == ("STOP", "ASKED_TO_STOP") and first("Stop by the desk later.")[1] == ("STOP", "YIELDED")


def test_the_rest_of_a_stopped_line_never_comes_back():
    r = cases.run(next(c for c in cases.CASES if c.id == "never_mind"))
    x = r.room.mouths["X"]
    assert x.live is None and len(x.done) == 1 and "coffee" not in str(log_line(x.done[0]))
    assert not x.resume(r.room.now, x.generation)


def test_an_answer_is_dropped_only_when_its_words_were_said():
    assert gist("It starts at two o'clock.") == {"two", "o'clock"} and gist("Past the big coffee stand") == {"coffee", "stand"}
    assert "two" not in Controller("Robot R").kind(None, ["two"])


def test_the_same_run_twice_is_the_same():
    for c in cases.CASES[:6]:
        a, b = cases.run(c), cases.run(c)
        assert a.packets == b.packets and a.orders == b.orders and a.log() == b.log()


# ---------- the visitor ----------

def _visitor_room(typed: bool) -> list:
    room = Room(["Y"], {"X": ()})
    v = Visitor(room.mouths["Y"])
    packets = []
    while room.now < 4000:
        if room.now == 500:
            if typed:
                v.type("Could you tell me where the exit is?")
                assert v.enter(500) == "SPEAKING"
                v.type("another thought")
                assert v.enter(500) == "BUSY" and v.draft == "another thought"
            else:
                room.mouths["Y"].say(plan("Could you tell me where the exit is?"), 500)
        if room.now == 1500:
            v.stop_speaking(1500) if typed else room.mouths["Y"].cut(1500, 1)
        packets.append(room.step()["X"])
    if typed:
        assert v.history()[0]["complete"] is False and "exit" not in str(v.history())
        assert v.stop_speaking(4000) == "NOT_SPEAKING"
        assert "TEXT_TYPED" in str(v.record) and v.screen()["can_stop"] is False
    return packets


def test_a_typed_line_reaches_others_exactly_like_a_spoken_one():
    assert _visitor_room(typed=True) == _visitor_room(typed=False)
    assert "TYPED" not in str(_visitor_room(typed=True))


def test_enter_with_nothing_typed_says_nothing():
    v = Visitor(Mouth("Y"))
    v.type(" ...  ")
    assert v.enter(0) == "EMPTY" and v.screen()["can_stop"] is False


def test_the_host_clock():
    assert [ms_at(t) for t in (0, 1, 6, 60)] == [0, 16, 100, 1000] and next_tick_ms(101) == 116 and next_tick_ms(100) == 100


def test_pace_is_a_setting():
    slow, quick = plan("over by the entrance", Pace(90)), plan("over by the entrance", replace(Pace(), ms_per_char=45))
    assert slow.length_ms > quick.length_ms


@pytest.mark.parametrize("seed", range(40))
def test_random_talk_keeps_the_rules(seed: int):
    """Lines begun, held, resumed and cut at random: sound never overlaps itself or outlives a cut, and no packet knows too much."""
    r = random.Random(seed)
    words = "stop wait never mind robot R the hall please I see it extraordinarily complicated no by".split()
    room, cuts, packets = Room(["Y", "Z"], {"X": ()}), [], []
    for k in range(80):
        for m in room.mouths.values():
            q, g = r.random(), m.generation
            if q < 0.08:
                m.say(plan(" ".join(r.choice(words) for _ in range(r.randrange(1, 10))), seed=k), room.now + r.randrange(100))
            elif q < 0.12:
                at = room.now + r.randrange(100)
                if m.cut(at, g):
                    cuts.append((m, g, next_tick_ms(at)))
            elif q < 0.17:
                m.hold(room.now, g)
            elif q < 0.22:
                m.resume(room.now, g)
        packets.append(room.step()["X"])
    for m in room.mouths.values():
        m.advance(room.now + 1500)                                         # let the word being said end, so the audit can see it
        mine = [s for u in m.done + ([m.live] if m.live else []) for s in u.sounds]
        assert all(a.end_ms <= b.start_ms for a, b in zip(mine, mine[1:])) and all(s.start_ms < s.end_ms for s in mine)
    for m, g, at in cuts:
        assert all(s.end_ms <= at for u in m.done if u.generation == g for s in u.sounds)
    assert audit(packets, sounds(room), room.ears["X"].voices) == []
