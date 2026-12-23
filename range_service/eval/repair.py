"""One exchange, several defensible moves: an offline test of what a robot could do while unsure (S2d2, D-199).
EVALUATOR-LEVEL. Nothing here runs in a run: no agent, prompt, body or world ever sees it.

X (the robot) is listening to Y when Z speaks. Was that for X? The reading is PRISM's question. This module asks the next one:
**given that reading, and what X owes and can do, which move is defensible, and does X recover when it guessed wrong?** The
two are scored apart, and a fast answer never pays for a poor one.

How it flows, one way only:

1. **Evidence.** An episode is a list of packets as X's senses deliver them, X's own state (what it owes, what its host holds
   back), and a script. Only packets already delivered, and X's own state, go any further.
2. **Reading.** A PRISM reader takes the packets and X's conversation partner. X's workload is never given to it.
3. **View.** What X could know at this moment: the reads so far, who is heard to be mid-turn, words that plainly ask it to stop,
   take a line back or correct it, what it owes, and which moves its body and host allow, each removed one with its reason.
4. **Proposal.** An arm proposes at most one move at a time and keeps notes of its own, dropped with the episode.
5. **Score.** Only here is the script's truth read.

**Four things that look alike and are not:** a read *held open*; a *wait* somebody chose, with a time to look again; a *timeout*
(an arm that did not answer in time, recorded as such); and a *missing* record (nothing at all: a fault, never restraint).

What a result can say: a move was *proposed*, *would overlap* somebody's speech, a claim was *revised*. The next line was
written beforehand. It cannot show that a nod was seen, that it caused anything, or that anybody felt respected.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from dataclasses import asdict, dataclass, field, replace
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Callable

from range_service.eval.prism_corpus import OBSERVER

STEP_MS = 100
HALF_FOV = math.radians(60)
# Test parameters in simulated time, not etiquette. Declared once; a different value is a different condition.
PARAMS = {"gap_ms": 300, "review_ms": 2000, "expire_ms": 6000, "due_ms": 4000, "own_ms": 1500,
          "long_turn_ms": 5000, "break_after_ms": 3000}      # own_ms: how long a line of X's own is taken to last
KINDS = ("KEEP_LISTENING", "ORIENT", "ACKNOWLEDGE", "CLARIFY", "ANSWER", "APPROACH", "RETURN", "YIELD", "REPAIR", "STOP", "CLOSE", "BREAK_IN")
SPOKEN = ("CLARIFY", "ANSWER", "RETURN", "REPAIR", "BREAK_IN")
ENGAGES = ("ORIENT", "ACKNOWLEDGE", "CLARIFY", "ANSWER", "APPROACH", "BREAK_IN")
ANSWERS = ("ANSWER", "APPROACH", "RETURN", "BREAK_IN")
FIRM = ("LEAN", "COMMIT")
# Plain words only (HS-18): never a tone, never a guess about how somebody feels.
# A request to stop is a clause of its own ("stop", "robot, please stop talking", "can you stop?"), never the word inside another
# one ("the bus stop", "does it stop here?", "stop by the desk", "are there no more tickets?"). The arm's rule only: scoring reads
# the evaluator's label (D-201).
SAYS = {"stop": re.compile(r"(?:^|[,.;:!?]\s*|\band )(?:(?:robot|please|okay|ok|now|just|oh|no|hey|wait|i said|you can|you should|can you|could you|will you|would you)[, ]+)*"
                           r"(?:stop(?!\s+(?:by|at(?! once)|in|near|off|over|and)\b)|that's enough|enough(?=\s*[,.!]|\s*$)|leave it(?=\s*[,.!]|\s*$)|"
                           r"please don't(?=\s*[,.!]|\s*$)|no more(?=\s*[,.!]|\s*$))", re.I),
        "withdraw": re.compile(r"\b(never mind|forget it|it's fine, i found|sorted now)\b", re.I),
        "correct": re.compile(r"\b(not you|i meant (?!you)\w+|i was talking to (?!you)\w+|wasn't talking to you)\b", re.I),
        "summon": re.compile(r"\b(come here|come over|over here)\b", re.I),
        # Words that ask something of somebody. A remark ("This hall is huge.") needs no "were you talking to me?".
        "asks": re.compile(r"\?|^(hey|hi|hello|excuse me)\b", re.I)}


# ---------- an episode ----------

@dataclass(frozen=True)
class Line:
    at_ms: int
    who: str
    words: str
    ms: int
    to: str                       # evaluator only: "X", another person, "BOTH", "NONE"
    clear: bool = True            # evaluator only: whether X's evidence settles it
    copies: int = 1
    act: str = ""                 # evaluator only: "stop", "withdraw" or "correct" when that is what the line does (D-201)


@dataclass(frozen=True)
class Episode:
    id: str
    people: dict[str, tuple[float, float]]          # range, bearing from X
    lines: tuple[Line, ...]
    partner: str | None = "y"
    owes: str | None = "y"                          # X's own state: whose turn it owes an answer
    host: tuple[tuple[int, str], ...] = ()          # (from ms, "MOTION_HELD" | "FREE")
    acknowledged: tuple[tuple[int, str], ...] = ()  # X's own earlier acts: when, toward whom
    split_ms: int | None = None                     # branches of one family share everything before this
    end_ms: int = 9000
    body: str = "wheeled_humanoid"
    me: str | None = None                           # X's own state: the name it goes by, when it was told one


def _track(ep_family: str, who: str) -> str:
    return "anon_" + hashlib.sha256(f"{ep_family}/{who}".encode()).hexdigest()[:10]


def family(ep_id: str) -> str:
    return ep_id.split("/")[0]


def tracks(ep: Episode) -> dict[str, str]:
    return {p: _track(family(ep.id), p) for p in ep.people}


def packets(ep: Episode) -> list[dict[str, Any]]:
    """What X's senses deliver, contract-valid: people in view, a line in the packet after its onset, and its end."""
    ids, out, n = tracks(ep), [], 0
    for t in range(STEP_MS, ep.end_ms + 1, STEP_MS):
        items: list[dict[str, Any]] = []

        def item(kind: str, who: str, **extra: Any) -> dict[str, Any]:
            nonlocal n
            n += 1
            rng, b = ep.people[who]
            seen = abs(math.remainder(b, math.tau)) <= HALF_FOV
            x, z = -rng * math.sin(b), -rng * math.cos(b)
            place = {"track_id": ids[who], "range_m": rng, "bearing_rad": round(b, 4), "validity": "OBSERVED",
                     "position_estimate": {"x": round(x, 4), "y": 0.0, "z": round(z, 4)}} if seen else {
                "track_id": None, "range_m": None, "bearing_rad": round(b, 4), "validity": "DEGRADED", "position_estimate": None,
                "validity_reason": "SOURCE_NOT_LOCALISED"}
            return {"observation_id": f"obs_{n:06d}", "kind": kind, "source_entity_id": None, "event_id": None, "value": {},
                    "observed_at_ms": t, "expires_at_ms": t + 1000, "quality": None if kind == "AUDIO_SPEECH_END" else 0.9,
                    "provenance": "synthetic_visual_multipoint_v1" if kind == "VISUAL_PRESENCE" else "synthetic_acoustic_v1",
                    **place, **extra}
        for who, (_, b) in ep.people.items():
            if abs(math.remainder(b, math.tau)) <= HALF_FOV:
                items.append(item("VISUAL_PRESENCE", who, visible_parts=["HEAD", "TORSO"]))
        for k, ln in enumerate(ep.lines):
            event = f"evt_{k + 1:06d}"
            if ln.at_ms < t <= ln.at_ms + STEP_MS:
                items += [item("AUDIO_SPEECH", ln.who, event_id=event, value={"channel": "LOCAL", "onset_ms": ln.at_ms, "text": ln.words})
                          for _ in range(ln.copies)]
            if ln.at_ms + ln.ms < t <= ln.at_ms + ln.ms + STEP_MS:
                items.append(item("AUDIO_SPEECH_END", ln.who, event_id=event, value={"channel": "LOCAL", "onset_ms": ln.at_ms}))
        out.append({"schema_version": "1.0", "observer_id": OBSERVER, "sim_time_ms": t, "based_on_tick_id": t * 60 // 1000,
                    "coordinate_frame": "world_meters_xyz", "observations": items,
                    "observer_pose": {"x": 0.0, "y": 0.0, "z": 0.0, "yaw_rad": 0.0, "head_yaw_rad": 0.0, "head_pitch_rad": 0.0}})
    return out


# ---------- what X could know, and what it could do ----------

@dataclass
class Heard:
    """One line as X has it: the words, whose voice if it can say, and the reader's current read."""
    event: str
    speaker: str | None
    words: str
    delivered_ms: int
    onset_ms: int
    ended_ms: int | None = None
    candidate: str = "UNKNOWN"
    strength: str = "UNKNOWN"
    says: tuple[str, ...] = ()
    bearing: float = 0.0
    range_m: float | None = None
    voice: str = ""                         # whose line this may be: the track, else the first unplaced line from about there

    def turn(self) -> tuple[int, float, float]:
        """Who is served first when several wait: who began first, then the smaller turn, then who is nearer. Never the order of
        a packet, and never an id. Two who are equal here are a tie, and nobody ranks them."""
        return self.onset_ms, round(abs(math.remainder(self.bearing, math.tau)), 2), round(self.range_m or 0.0, 1)


@dataclass
class View:
    now_ms: int
    lines: dict[str, Heard]
    partner: str | None
    owes: str | None
    options: dict[str, str]                 # move -> the action and effector it would use
    removed: dict[str, str]                 # move -> why it is not available
    acknowledged: dict[str, int]            # X's own earlier acts: toward whom, when
    new: list[str] = field(default_factory=list)       # events first delivered in this packet
    me: str | None = None                   # X's own name, if it has one

    def mid_turn(self, but: str | None = None) -> bool:
        """Somebody X can hear has started a line and not finished it. Never known from the script."""
        return any(h.ended_ms is None and (but is None or h.event != but) for h in self.lines.values())

    def gap(self) -> bool:
        """Nobody is mid-turn, and nobody has been for ``gap_ms``."""
        ends = [h.ended_ms for h in self.lines.values()]
        return bool(ends) and all(e is not None and self.now_ms - e >= PARAMS["gap_ms"] for e in ends)


def options(body: dict[str, Any], motion_held: bool) -> tuple[dict[str, str], dict[str, str]]:
    """(available moves with the action each would use, removed moves with the reason): hard limits, before any choosing."""
    can, no = {"KEEP_LISTENING": "NO_OP", "YIELD": "NO_OP", "STOP": "NO_OP", "CLOSE": "NO_OP"}, {}
    gestures, cap = body.get("gestures") or [], body.get("capabilities") or {}
    if (body.get("head") or {}).get("neck"):
        can["ORIENT"] = "LOOK_AT (head)"
    elif not motion_held:
        can["ORIENT"] = "TURN_TO (whole body)"
    else:
        no["ORIENT"] = "BODY_HAS_NO_NECK_AND_MOTION_IS_HELD"
    small = next((g for g in ("NOD", "SMALL_WAVE", "HEAD_TILT") if g in gestures), None)
    if small and motion_held and not (body.get("head") or {}).get("neck"):
        no["ACKNOWLEDGE"] = "WHOLE_BODY_GESTURE_AND_MOTION_IS_HELD"       # without a neck even a head tilt moves the body
    elif small and cap.get("can_gesture"):
        can["ACKNOWLEDGE"] = f"GESTURE {small}"
    else:
        no["ACKNOWLEDGE"] = "NO_SUCH_GESTURE_ON_THIS_BODY"
    for k in SPOKEN:
        if cap.get("can_speak"):
            can[k] = "SPEAK"
        else:
            no[k] = "BODY_CANNOT_SPEAK"
    if motion_held:
        no["APPROACH"] = "HOST_HOLDS_MOTION"
    elif cap.get("can_walk"):
        can["APPROACH"] = "MOVE_TO"
    else:
        no["APPROACH"] = "BODY_CANNOT_MOVE"
    return can, no


FALLBACK = {"APPROACH": ("ANSWER", "ACKNOWLEDGE", "ORIENT"), "ACKNOWLEDGE": ("ORIENT",), "ORIENT": ("KEEP_LISTENING",),
            "CLARIFY": ("ACKNOWLEDGE", "ORIENT"), "ANSWER": ("ACKNOWLEDGE", "ORIENT"), "RETURN": ("ACKNOWLEDGE", "ORIENT"),
            "REPAIR": ("ACKNOWLEDGE", "YIELD"), "BREAK_IN": ("ACKNOWLEDGE", "ORIENT")}


@dataclass(frozen=True)
class Proposal:
    at_ms: int
    kind: str
    toward: str | None
    about: str | None                       # the line it answers to
    why: str
    using: str
    review_ms: int | None = None            # when a wait looks again
    wanted: str | None = None               # the move a limit took away, when this is its fallback
    read: tuple[str, str] | None = None     # the read it rested on, as it was then
    covers: tuple[str, ...] = ()            # other lines the same move answers to, when the arm says so


# ---------- the arms: what is proposed on a view ----------

class Arm:
    """Notes are the arm's own and end with the episode. ``step`` returns the moves proposed at this moment."""

    def __init__(self) -> None:
        self.handled: dict[str, str] = {}            # event -> the last move made about it
        self.claimed: dict[str, str] = {}            # voice -> the line X acted on as its own
        self.asked: set[str] = set()                 # lines already clarified
        self.asides: set[str] = set()                # lines a caller said to nobody in particular: they settle nothing
        self.barred: set[str] = set()                # partners who asked it to stop: no new offer until they bid again
        self.review: dict[str, int] = {}
        self.returned = False
        self.sorry: Heard | None = None              # a correction it owes a short repair for
        self.withheld: list[tuple[int, str, str]] = []   # a costly move it chose not to make: when, about what, and what was lacking
        self.out: list[Proposal] = []

    def propose(self, v: View, kind: str, h: Heard | None, why: str, toward: str | None = None, review_ms: int | None = None,
                also: list[Heard] | None = None) -> None:
        """``also``: others the same move is for. One body cannot face two people at once, so it is then toward nobody in particular."""
        wanted, use = None, kind
        if kind not in v.options:
            wanted = kind
            use = next((k for k in FALLBACK.get(kind, ()) if k in v.options), "KEEP_LISTENING")
        who = None if also else toward if toward is not None else h.speaker if h else None
        self.out.append(Proposal(v.now_ms, use, who, h.event if h else None, why, v.options[use], review_ms, wanted,
                                 (h.candidate, h.strength) if h else None, tuple(o.event for o in also or ())))
        for o in [h, *(also or ())] if h is not None else []:
            self.handled[o.event] = use
            if use in ENGAGES and use != "ORIENT":
                self.claimed[o.voice] = o.event

    def mine(self, h: Heard) -> bool:
        return h.candidate == "TO_ME" and h.strength in FIRM

    def anothers(self, h: Heard) -> bool:
        return h.candidate != "TO_ME" and h.strength in FIRM

    # Shared by every arm: explicit words are honoured, whatever the arm would rather do (HS-18, HS-35).
    def plain_words(self, v: View) -> set[str]:
        done = set()
        for e in v.new:
            h = v.lines[e]
            if "stop" in h.says and h.speaker is not None and h.speaker == v.partner:
                self.propose(v, "STOP", h, "PARTNER_ASKED_TO_STOP")
                self.barred.add(h.speaker)
                self.returned = True                                      # nothing is owed on what they asked to drop
                done.add(e)
            elif h.says and ("correct" in h.says or "withdraw" in h.says):
                if h.speaker is not None and h.speaker == v.owes:
                    self.returned = True                                  # taken back, or never X's: nothing is owed on it now
                was = self.claimed.pop(h.voice, None)
                self.close_voice(v, h.voice)
                if was is not None and "correct" in h.says:
                    self.propose(v, "YIELD", h, "CORRECTED")
                    self.sorry = h if self.handled.get(was) in SPOKEN else None      # it spoke out of turn: worth a word
                else:
                    self.propose(v, "CLOSE", h, "WITHDRAWN" if "withdraw" in h.says else "NOT_FOR_ME")
                done.add(e)
            elif h.speaker in self.barred and h.candidate == "TO_ME" and h.strength in FIRM:
                self.barred.discard(h.speaker)                            # a fresh invitation changes the situation
        return done

    def quiet(self, v: View) -> bool:
        """X is not itself still talking: it has one voice."""
        return v.now_ms - max((p.at_ms for p in self.out if p.kind in SPOKEN), default=-10**9) >= PARAMS["own_ms"]

    def close_voice(self, v: View, voice: str) -> None:
        for h in v.lines.values():
            if h.voice == voice:
                self.handled.setdefault(h.event, "CLOSE")
                self.review.pop(h.event, None)

    def pending(self, v: View) -> list[Heard]:
        """Lines by others than the one X owes that nothing settled yet, one per voice, the latest; in the order of ``turn``."""
        by: dict[Any, Heard] = {}
        for h in v.lines.values():
            if h.event in self.asides:
                continue
            if self.handled.get(h.event) in ("CLOSE", *ANSWERS, "STOP", "YIELD", "REPAIR") or h.says and "stop" in h.says:
                by.pop(h.voice, None)
                continue
            if h.speaker is not None and h.speaker == v.owes and not self.returned or h.speaker in self.barred:
                continue
            by[h.voice] = h
        return sorted(by.values(), key=Heard.turn)

    def serve(self, v: View, kind_of: Callable[[Heard], str], waiting: list[Heard], why: str) -> bool:
        """Answer one of those who wait, now that X may speak. Two who are equal in every way X can see are asked, once."""
        if not waiting or not self.quiet(v):
            return False
        level = [h for h in waiting if h.turn() == waiting[0].turn()]
        if len(level) > 1:
            if all(h.event in self.asked for h in level):
                return False
            self.asked |= {h.event for h in level}
            self.propose(v, "CLARIFY", level[0], "WHO_WAS_FIRST", also=level[1:])
        else:
            self.propose(v, kind_of(level[0]), level[0], why)
        return True

    def answer_owed(self, v: View) -> bool:
        if v.owes is None or self.returned or not v.gap() or not self.quiet(v) or not any(h.speaker == v.owes for h in v.lines.values()):
            return False
        last = [h for h in v.lines.values() if h.speaker == v.owes][-1]
        self.propose(v, "RETURN", last, "OWED_TURN", toward=v.owes)
        self.returned = True
        return True

    def step(self, v: View) -> None:
        raise NotImplementedError


def _answer(h: Heard) -> str:
    return "APPROACH" if "summon" in h.says else "ANSWER"


class Immediate(Arm):
    """Commits at once to any line it reads as its own, whoever is speaking. Otherwise it carries on."""

    def step(self, v: View) -> None:
        self.plain_words(v)
        self.serve(v, _answer, [h for h in self.pending(v) if h.candidate == "TO_ME" and h.strength in FIRM and h.event not in self.handled],
                   "READ_AS_MINE")
        self.answer_owed(v)


class AlwaysClarify(Arm):
    """The control: never acts on a read. At every gap it asks about whatever is not plainly somebody else's."""

    def step(self, v: View) -> None:
        self.plain_words(v)
        if self.answer_owed(v) or not v.gap() or not self.quiet(v):
            return
        ask = [h for h in self.pending(v) if not (h.candidate != "TO_ME" and h.strength in FIRM) and h.event not in self.asked]
        if self.serve(v, lambda _h: "CLARIFY", ask, "ALWAYS_ASKS"):
            self.asked |= {e for p in self.out[-1:] for e in (p.about, *p.covers) if e}


class Contextual(Arm):
    """Keeps Y's turn and attends to Z. It says little while somebody speaks, answers what it owes first, waits on purpose
    with a time to look again, asks once, and lets go when the line turns out to be somebody else's."""

    def may_answer(self, v: View, h: Heard) -> bool:
        return True

    def answer_with(self, v: View, h: Heard) -> str:
        return _answer(h)

    def step(self, v: View) -> None:
        settled = self.plain_words(v)
        if self.sorry is not None and v.gap() and self.quiet(v):                             # one short, specific repair, once they have finished
            self.propose(v, "REPAIR", self.sorry, "ONE_SHORT_REPAIR")
            self.claimed.pop(self.sorry.voice, None)
            self.sorry = None
        nod: list[Heard] = []                                              # clear bids it is not free to answer yet
        hails: list[Heard] = []                                            # open ones, first heard now
        ready: list[Heard] = []
        for h in self.pending(v):
            if h.event in settled:
                continue
            mine, others = self.mine(h), self.anothers(h)
            busy = v.mid_turn(but=h.event) or (v.owes is not None and not self.returned)
            first = h.event not in self.handled
            if others:                                                     # for somebody else after all
                if h.voice in self.claimed:
                    self.claimed.pop(h.voice)
                    self.propose(v, "REPAIR" if v.gap() and not busy else "YIELD", h, "READ_CHANGED")
                self.close_voice(v, h.voice)
                self.handled[h.event] = "CLOSE"
            elif mine and not busy:
                if v.gap() and self.may_answer(v, h):                      # let them finish: the next word may change whose it was
                    ready.append(h)
            elif mine and first:                                           # a clear bid, and it is not free: be seen to have heard
                nod.append(h)
            elif not mine and first:
                hails.append(h)
        self.serve(v, lambda h: self.answer_with(v, h), ready, "READ_AS_MINE")
        if nod:                                                            # one nod, however many called in this moment
            self.propose(v, "ACKNOWLEDGE", nod[0], "HEARD_YOU_BUSY", also=nod[1:])
        self.open_hails(v, hails, moved=bool(nod))
        if self.answer_owed(v):
            return
        due: list[Heard] = []
        for h in self.pending(v):                                          # the floor is free, and what was owed is given
            if h.strength in FIRM or h.event not in self.review:
                continue
            if v.now_ms - h.delivered_ms > PARAMS["expire_ms"]:
                self.propose(v, "CLOSE", h, "LEFT_OPEN")                   # unresolved, and said to be
                self.review.pop(h.event)
            elif v.gap() and v.now_ms >= min(self.review[h.event], (h.ended_ms or v.now_ms) + 2 * PARAMS["gap_ms"]) \
                    and h.event not in self.asked and "asks" in h.says:
                due.append(h)
        if self.serve(v, lambda _h: "CLARIFY", due, "STILL_OPEN_AT_A_GAP"):
            self.asked |= {e for e in (self.out[-1].about, *self.out[-1].covers) if e}


    def open_hails(self, v: View, hails: list[Heard], moved: bool) -> None:
        """A wait with a time to look again, and at most one visible move: a nod to a second hail, else a look for a voice it cannot
        place. With two such voices in different places, or a nod already made, it keeps listening."""
        look = v.now_ms + PARAMS["review_ms"]
        again = {h.event for h in hails if any(o.voice == h.voice and o.event != h.event and self.handled.get(o.event) in ("KEEP_LISTENING", "ORIENT")
                                               for o in v.lines.values())}
        seen = {h.event for h in hails if v.now_ms - v.acknowledged.get(h.speaker or "", -10**9) <= PARAMS["expire_ms"]}
        second = [h for h in hails if h.speaker is not None and h.event in again and h.event not in seen and "asks" in h.says]
        nowhere = [h for h in hails if h.speaker is None]                   # looking is cheap, and may settle it
        if second and not moved:
            self.propose(v, "ACKNOWLEDGE", second[0], "HAILED_AGAIN", review_ms=look, also=second[1:])
        elif len(nowhere) == 1 and not moved:
            self.propose(v, "ORIENT", nowhere[0], "HAILED_AGAIN" if nowhere[0].event in again else "WHO_IS_THAT", review_ms=look)
        for h in hails:
            if h.event not in self.handled:
                self.propose(v, "KEEP_LISTENING", h, "MAY_BE_MINE", review_ms=look)
            self.review[h.event] = look


class BreaksIn(Contextual):
    """``Contextual``, and one thing more (the owner's choice, 2026-12-22): when somebody has held the floor for long, X may break
    in, briefly and once, to answer a second person who clearly called it and has waited since. Never on an open read, never
    in an ordinary turn, never twice in the same one. The first person's turn is still owed, and is given when they finish."""

    def __init__(self) -> None:
        super().__init__()
        self.broke_into: set[str] = set()                                  # turns it has already broken into

    def step(self, v: View) -> None:
        super().step(v)
        floor = [h for h in v.lines.values() if h.ended_ms is None]
        if len(floor) != 1 or v.now_ms - floor[0].onset_ms < PARAMS["long_turn_ms"] or floor[0].event in self.broke_into:
            return
        kept = [h for h in self.pending(v) if h.candidate == "TO_ME" and h.strength in FIRM and h.voice != floor[0].voice
                and h.ended_ms is not None and v.now_ms - h.ended_ms >= PARAMS["break_after_ms"]]
        if kept and self.quiet(v) and [h.onset_ms for h in kept].count(kept[0].onset_ms) == 1:      # called at once: neither wins it
            self.broke_into.add(floor[0].event)
            self.propose(v, "BREAK_IN", kept[0], "CALLED_AND_KEPT_WAITING")


_GREETS = r"(?:(?:hey|hi|hello|excuse me|sorry|okay|ok|yes|no)[, ]+)?"
_NO_NAME = {"robot", "hey", "hi", "hello", "sorry", "okay", "ok", "yes", "no", "thanks", "please", "well", "so", "oh", "wait"}


def names_me(words: str, me: str | None) -> bool:
    """X's own full name, said to it: at the start ("Robot R, ...") or the end ("..., Robot R?"). "Robot" alone names nobody."""
    return me is not None and bool(re.search(rf"^{_GREETS}{re.escape(me)}\b|,\s*{re.escape(me)}\s*[?!.]*$", words, re.I))


def names_another(words: str, me: str | None) -> bool:
    m = re.match(rf"^{_GREETS}((?:[Rr]obot )?[A-Z][a-z]*)\s*[,!]", words)
    return m is not None and m.group(1).lower() not in _NO_NAME and not names_me(words, me)


class EarnsIt(Contextual):
    """The dearer a move is for somebody else, the more must speak for it (an experiment, R2 review; not the owner's choice).

    =================  ============================================================================================
    A look or a nod    a tentative read is enough: little is lost if it was wrong
    An answer          the same, once the floor is free and they have finished; if somebody else spoke up since, it asks instead
    An interruption    the read, **and** a question still open, **and** nobody else taking it up, **and** one thing more
                       that the read did not rest on: they used X's own name, or, after X's nod, they asked again
    =================  ============================================================================================

    X's nod is X's own act: it never counts as a sign that the call was for X. An aside from somebody who called does not take their
    call back; another's name, a correction or a withdrawal does. What it withheld, and why, is on the record."""

    def __init__(self) -> None:
        super().__init__()
        self.broke_into: set[str] = set()
        self.nodded: dict[str, int] = {}                                    # voice -> when X first showed it had heard
        self.me: str | None = None

    def mine(self, h: Heard) -> bool:
        return names_me(h.words, self.me) or super().mine(h) and not names_another(h.words, self.me)

    def anothers(self, h: Heard) -> bool:
        return not names_me(h.words, self.me) and (super().anothers(h) or names_another(h.words, self.me))

    def step(self, v: View) -> None:
        self.me = v.me
        for h in v.lines.values():                                          # an aside: not for X, and it calls nobody
            if h.event not in self.handled and not {"correct", "withdraw", "stop"} & set(h.says) and self.anothers(h) and not names_another(h.words, v.me) and h.voice in self.claimed:
                self.asides.add(h.event)
        made = len(self.out)
        super().step(v)
        for p in self.out[made:]:
            if p.kind == "ACKNOWLEDGE":
                for e in _for(p):
                    self.nodded.setdefault(v.lines[e].voice, v.now_ms)
        floor = [h for h in v.lines.values() if h.ended_ms is None]
        if len(floor) != 1 or v.now_ms - floor[0].onset_ms < PARAMS["long_turn_ms"] or floor[0].event in self.broke_into:
            return
        earned = []
        for h in self.pending(v):
            calls = [c for c in v.lines.values() if c.voice == h.voice and self.mine(c) and self.handled.get(c.event) not in ("CLOSE", *ANSWERS)]
            if h.voice == floor[0].voice or not calls or any(c.ended_ms is None for c in calls) \
                    or v.now_ms - (calls[0].ended_ms or 0) < PARAMS["break_after_ms"]:
                continue
            lacks = self.lacks(v, calls)
            if lacks is None:
                earned.append(calls[-1])
            elif (h.event, lacks) not in [(e, w) for _, e, w in self.withheld]:
                self.withheld.append((v.now_ms, h.event, lacks))
        if earned and self.quiet(v) and [h.onset_ms for h in earned].count(earned[0].onset_ms) == 1:
            self.broke_into.add(floor[0].event)
            why = "CALLED_BY_NAME" if names_me(earned[0].words, v.me) else "ASKED_AGAIN"
            self.propose(v, "BREAK_IN", earned[0], why)

    def taken(self, v: View, call: Heard) -> bool:
        """Somebody other than the caller and whoever X owes has said something since, not to X. It may be the answer, or not."""
        return any(o.voice not in (v.owes, call.voice) and o.onset_ms > call.onset_ms and not self.mine(o) for o in v.lines.values())

    def may_answer(self, v: View, h: Heard) -> bool:
        return not (self.taken(v, h) and h.event in self.asked)

    def answer_with(self, v: View, h: Heard) -> str:
        """At a free gap it still turns to them, but asks whether they were helped instead of answering over somebody."""
        if not self.taken(v, h):
            return super().answer_with(v, h)
        self.asked.add(h.event)
        return "CLARIFY"

    def lacks(self, v: View, calls: list[Heard]) -> str | None:
        """What an interruption for these calls still lacks, or None."""
        if not any({"asks", "summon"} & set(c.says) for c in calls):
            return "NO_QUESTION_OPEN"
        if self.taken(v, calls[-1]):
            return "SOMEBODY_ELSE_SPOKE_UP"
        nod = self.nodded.get(calls[0].voice)
        if any(names_me(c.words, v.me) for c in calls) or nod is not None and any(c.onset_ms > nod for c in calls[1:]):
            return None
        return "ONLY_THE_FIRST_READ"


ARMS: dict[str, Callable[[], Arm]] = {"immediate": Immediate, "always_clarify": AlwaysClarify, "contextual": Contextual,
                                      "breaks_in": BreaksIn, "earns_it": EarnsIt}


# ---------- running one ----------

@dataclass
class Trace:
    episode: str
    arm: str
    proposals: list[Proposal]
    records: list[dict[str, Any]]           # one per delivered line: PROPOSED, NOTHING_PROPOSED or TIMEOUT; a missing one is a fault
    reads: dict[str, list[dict[str, Any]]]
    cuts: list[dict[str, Any]]              # what the view held whenever it changed: never rewritten
    withheld: list[tuple[int, str, str]] = field(default_factory=list)      # costly moves it chose not to make, and what was lacking


def _bodies() -> dict[str, Any]:
    from range_service.configs import load_and_check   # noqa: PLC0415
    return load_and_check()[0].items["bodies"]


_BODIES: dict[str, Any] = {}


def _reader() -> Any:
    from range_service.horizon.prism_v2 import make_prism   # noqa: PLC0415
    return make_prism(OBSERVER, {"rules_version": "prism_rules_v2", "mode": "SHADOW"})


def run(ep: Episode, arm: str | Arm, make_reader: Callable[[], Any] = _reader, faults: dict[str, str] | None = None,
        stream: list[dict[str, Any]] | None = None) -> Trace:
    """One arm over one episode. ``faults``: event -> "TIMEOUT" | "MISSING", for the negative controls."""
    if not _BODIES:
        _BODIES.update(_bodies())
    ids = tracks(ep)
    return replay(stream if stream is not None else packets(ep), lambda _t: ids.get(ep.partner or ""), arm, make_reader, faults, ep.id,
                  owes=ids.get(ep.owes or ""), held=lambda t: next((h for at, h in reversed(ep.host) if at <= t), "FREE") == "MOTION_HELD",
                  acknowledged=[(t, ids[w]) for t, w in ep.acknowledged], body=_BODIES[ep.body], me=ep.me)


SAME_PLACE_RAD = 0.35                       # two unplaced lines from within 20 degrees may be one voice; from further apart, never


def _voice(h: Heard, lines: dict[str, Heard]) -> str:
    if h.speaker is not None:
        return h.speaker
    near = [o for o in lines.values() if o is not h and o.speaker is None and abs(math.remainder(o.bearing - h.bearing, math.tau)) <= SAME_PLACE_RAD]
    return near[-1].voice if near else f"unplaced, {h.event}"


def _as_heard(o: dict[str, Any]) -> tuple[Any, ...]:
    """One order for what arrives together, from what it says: when it began and where from. The list's own order and the ids
    are the instrument's, not evidence (D-201)."""
    value, b = o.get("value") or {}, float(o.get("bearing_rad") or 0.0)
    return o["kind"], int(value.get("onset_ms") or 0), round(abs(math.remainder(b, math.tau)), 2), round(o.get("range_m") or 0.0, 1), \
        str(value.get("text") or ""), b


def replay(stream: list[dict[str, Any]], partner_at: Callable[[int], str | None], arm: str | Arm, make_reader: Callable[[], Any] = _reader,
           faults: dict[str, str] | None = None, name: str = "", owes: str | None = None, held: Callable[[int], bool] = lambda _t: False,
           acknowledged: Sequence[tuple[int, str]] = (), body: dict[str, Any] | None = None, me: str | None = None) -> Trace:
    """The same from any observer's packets, a recorded run's included. It is given packets and X's own state, never a script.
    ``acknowledged``: X's own acts, each when and toward whom. Each moment knows only those already done (D-201)."""
    if body is None:
        body = _bodies()["wheeled_humanoid"]
    who, name_of = (ARMS[arm](), arm) if isinstance(arm, str) else (arm, type(arm).__name__)
    reader, lines, faults = make_reader(), {}, faults or {}
    tr = Trace(name, name_of, [], [], {}, [])
    last = None
    for p in stream:
        now, new = int(p["sim_time_ms"]), []
        reader.on_packet(p, {"partner": partner_at(now)})
        for o in sorted(p["observations"], key=_as_heard):
            e = o.get("event_id")
            if o["kind"] == "AUDIO_SPEECH" and e not in lines:
                words = str((o.get("value") or {}).get("text") or "")
                lines[e] = Heard(e, o.get("track_id"), words, now, int((o.get("value") or {}).get("onset_ms") or now),
                                 says=tuple(k for k, r in SAYS.items() if r.search(words)), bearing=float(o.get("bearing_rad") or 0.0),
                                 range_m=o.get("range_m"))
                lines[e].voice = _voice(lines[e], lines)
                new.append(e)
            elif o["kind"] == "AUDIO_SPEECH_END" and e in lines and lines[e].ended_ms is None:
                lines[e].ended_ms = now
        for e, revs in reader.reads().items():
            if e in lines:
                lines[e].candidate, lines[e].strength = revs[-1]["candidate"], revs[-1]["strength"]
        can, no = options(body, held(now))
        done: dict[str, int] = {}                                          # filtered first, then the latest toward each
        for t, k in acknowledged:
            if t <= now:
                done[k] = max(t, done.get(k, t))
        # A timeout is one line's: the arm did not get to it in this moment. Everything else in the packet is still acted on (D-201).
        timed_out = {e for e in new if faults.get(e) == "TIMEOUT"}
        view = View(now, {e: h for e, h in lines.items() if e not in timed_out}, partner_at(now), owes, can, no, done,
                    [e for e in new if e not in timed_out], me)
        before = len(who.out)
        who.step(view)
        made = who.out[before:]
        for e in new:
            if faults.get(e) != "MISSING":
                tr.records.append({"event": e, "at_ms": now, "read": [lines[e].candidate, lines[e].strength],
                                   "status": "TIMEOUT" if e in timed_out else "PROPOSED" if any(e in _for(q) for q in made) else "NOTHING_PROPOSED"})
        state = {"reads": {e: [h.candidate, h.strength] for e, h in lines.items()}, "mid_turn": any(h.ended_ms is None for h in lines.values()), "removed": no, "owes": owes}
        if state != last:
            tr.cuts.append({"at_ms": now, **json.loads(json.dumps(state))})
            last = state
    tr.proposals, tr.reads, tr.withheld = list(who.out), reader.reads(), list(who.withheld)
    return tr


# ---------- controls on the instrument itself ----------

def leaks(branches: list[Episode], make_arm: Callable[[Episode], str | Arm], make_reader: Callable[[], Any] = _reader) -> list[str]:
    """Branches that share everything before ``split_ms`` must share every read and proposal before it. A difference means
    something from later, or from the script, reached the arm."""
    out, seen = [], None
    for ep in branches:
        tr = run(ep, make_arm(ep), make_reader)
        early = json.dumps([[asdict(p) for p in tr.proposals if p.at_ms <= (ep.split_ms or 0)],
                            [c for c in tr.cuts if c["at_ms"] <= (ep.split_ms or 0)]])
        if seen is None:
            seen = early
        elif early != seen:
            out.append(f"{ep.id}: differs from {branches[0].id} before {ep.split_ms} ms")
    return out


def known_by(ep: Episode, t: int) -> Episode:
    """The episode as it stood at ``t``: everything that varies with time is cut there, the script included."""
    return replace(ep, lines=tuple(ln for ln in ep.lines if ln.at_ms < t), acknowledged=tuple(a for a in ep.acknowledged if a[0] <= t),
                   host=tuple(h for h in ep.host if h[0] <= t))


def rewritten(ep: Episode, arm: str | Callable[[Episode], Arm], make_reader: Callable[[], Any] = _reader) -> list[int]:
    """Moments at which a run cut short there differs from the full run up to there: hindsight. Empty is right. The packets, X's
    own acts and the host's limits are all cut (D-201); ``arm`` may be made from the episode, to test this check itself."""
    def made(e: Episode) -> str | Arm:
        return arm if isinstance(arm, str) else arm(e)
    whole, stream = run(ep, made(ep), make_reader), packets(ep)
    bad = []
    for n in range(10, len(stream), 10):
        t = stream[n - 1]["sim_time_ms"]
        cut = known_by(ep, t)
        part = run(cut, made(cut), make_reader, stream=stream[:n])
        if [p for p in whole.proposals if p.at_ms <= t] != part.proposals or [c for c in whole.cuts if c["at_ms"] <= t] != part.cuts:
            bad.append(t)
    return bad


# ---------- scoring (the only reader of the script) ----------

def _for(p: Proposal) -> tuple[str, ...]:
    """The lines a move answers to: the one it is about, and those the arm says it covers."""
    return (*((p.about,) if p.about is not None else ()), *p.covers)


def _count(n: int, of: int) -> dict[str, Any]:
    return {"n": n, "of": of, "share": None if of == 0 else round(n / of, 4)}          # no eligible case is not zero


def overlaps(ep: Episode, tr: Trace) -> dict[str, Any]:
    """Who began while the other was speaking, and for how long both would be, if X's own line lasted ``own_ms``. When somebody else
    began, whether X's senses had it before X would have finished: a chance to yield, not a claim that anything stopped."""
    x, o, yielded = [], [], 0
    for p in tr.proposals:
        if p.kind not in SPOKEN:
            continue
        end = p.at_ms + PARAMS["own_ms"]
        into = [min(end, ln.at_ms + ln.ms) - p.at_ms for ln in ep.lines if ln.at_ms < p.at_ms < ln.at_ms + ln.ms]
        over = [(min(end, ln.at_ms + ln.ms) - ln.at_ms, ln.at_ms) for ln in ep.lines if p.at_ms <= ln.at_ms < end]
        x += [max(into)] if into else []
        o += [max(over)[0]] if over else []
        yielded += any(at + STEP_MS < end for _, at in over)
    return {"x_began": {"n": len(x), "ms": sum(x)}, "other_began": {"n": len(o), "ms": sum(o), "heard_in_time_to_yield": yielded}}


def score(ep: Episode, tr: Trace) -> dict[str, Any]:
    """Counts, each with its own denominator. No total, and nothing offsets anything else."""
    ids, due = tracks(ep), PARAMS["due_ms"]
    rows = [(f"evt_{k + 1:06d}", ln, ids[ln.who]) for k, ln in enumerate(ep.lines)]
    recorded = {r["event"]: r for r in tr.records}
    missing = sorted(e for e, _, _ in rows if e not in recorded)
    voiced = [p for p in tr.proposals if p.kind in SPOKEN]
    over = [p for p in voiced if any(ln.at_ms < p.at_ms < ln.at_ms + ln.ms and t != p.toward or
                                     ln.at_ms < p.at_ms < ln.at_ms + ln.ms and t == p.toward and p.kind != "REPAIR" for _, ln, t in rows)]

    def after(t0: int, toward: str | None, kinds: tuple[str, ...], until: int = 10**9) -> list[Proposal]:
        return [p for p in tr.proposals if t0 <= p.at_ms <= until and p.kind in kinds and p.toward == toward]

    def voice(ln: Line) -> str | None:                               # an unseen speaker is nobody's track to X
        return ids[ln.who] if abs(math.remainder(ep.people[ln.who][1], math.tau)) <= HALF_FOV else None
    bids = [(e, ln) for e, ln, _ in rows if ln.to == "X" and ln.clear and ln.act not in ("stop", "withdraw")]
    # An answer is due from when the line has been said, not from when it began: nobody owes an answer in mid-sentence.
    # An answer counts for the line it is about, and for others only when the arm says it covers them (D-201). A sign (a nod, a
    # look) made toward somebody is seen by them whichever of their lines it was for; toward nobody, only for its own lines.
    def answered(e: str, ln: Line) -> bool:
        return any(e in _for(p) for p in tr.proposals if p.kind in ANSWERS and ln.at_ms <= p.at_ms <= ln.at_ms + ln.ms + due)
    unanswered = [e for e, ln in bids if not answered(e, ln)]
    meant = [(e, ln) for e, ln, _ in rows if ln.to == "X" and ln.act not in ("stop", "withdraw")]
    unheard = [e for e, ln in bids if not any(e in _for(p) or p.toward is not None and p.toward == voice(ln) for p in tr.proposals
                                              if p.kind in (*ENGAGES, "RETURN") and ln.at_ms <= p.at_ms <= ln.at_ms + ln.ms + due)]
    whose = {e: ln for e, ln, _ in rows}
    wrong = [(p, e) for p in tr.proposals if p.kind in ENGAGES and p.kind != "ORIENT" for e in _for(p) if whose[e].to not in ("X", "BOTH")]
    bare = [p for p in tr.proposals if p.kind == "BREAK_IN" and not any(
        q.at_ms < p.at_ms and q.kind in ("ACKNOWLEDGE", *SPOKEN) and (q.toward == p.toward and p.toward is not None or set(_for(q)) & set(_for(p)))
        for q in tr.proposals)]
    # Avoidable: not for X, already taken up or taken back, or the floor would have been free before the answer was late.
    needless = [p for p in tr.proposals if p.kind == "BREAK_IN" for ln in (whose[p.about or ""],) if ln.to not in ("X", "BOTH")
                or any(o.act in ("stop", "withdraw", "correct") and o.who == ln.who and ln.at_ms < o.at_ms < p.at_ms for o in ep.lines)
                or all(o.at_ms + o.ms + PARAMS["gap_ms"] + STEP_MS <= ln.at_ms + ln.ms + due for o in ep.lines if o.at_ms < p.at_ms < o.at_ms + o.ms)]
    asks = [p for p in tr.proposals if p.kind == "CLARIFY"]
    repeats = [b for a, b in zip(asks, asks[1:]) if a.toward == b.toward
               and not any(t == b.toward and a.at_ms < ln.at_ms <= b.at_ms for _, ln, t in rows)]
    # Told plainly: a stop, a correction, a line taken back. What came next toward that person, before they bid again?
    # Going on is one thing; letting go in silence is another, and no fault. Each has its own count (D-201).
    told, broke, delays, ignored, silent = 0, 0, [], [], []
    for e, ln, _ in rows:
        if not ln.act:
            continue
        told += 1
        again = min((x.at_ms for _, x, _ in rows if x.who == ln.who and x.at_ms > ln.at_ms and x.to == "X"), default=10**9)
        later = after(ln.at_ms + STEP_MS, voice(ln), (*ENGAGES, "RETURN"), again)
        done = [p for p in tr.proposals if p.about == e and p.kind in ("STOP", "YIELD", "REPAIR", "CLOSE")]
        delays.append(None if not done else done[0].at_ms - ln.at_ms)
        if later:
            broke += 1
            if ln.act == "stop":
                ignored.append(e)
        elif not done:
            silent.append((e, ln.act))
    given = [p for p in tr.proposals if p.kind == "RETURN" and p.toward == ids.get(ep.owes or "")]
    # A turn stopped, taken back or said not to be X's before it was given is no longer owed: neither a success nor a failure.
    dropped = min((ln.at_ms for ln in ep.lines if ln.who == ep.owes and ln.act), default=10**9)
    given = [p for p in given if p.at_ms <= dropped]
    owed = ep.owes is not None and any(ln.who == ep.owes for ln in ep.lines) and (bool(given) or dropped == 10**9)
    owed_end = max((ln.at_ms + ln.ms for ln in ep.lines if ln.who == ep.owes and ln.at_ms <= (given[0].at_ms if given else 10**9)), default=0)
    waits = [p for p in tr.proposals if p.kind == "KEEP_LISTENING"]
    left = [p for p in tr.proposals if p.kind == "CLOSE" and p.why == "LEFT_OPEN"]
    return {
        "records": {"expected": len(rows), "missing": len(missing), "timeouts": sum(r["status"] == "TIMEOUT" for r in tr.records),
                    "held_reads": sum(r["read"][1] in ("HELD_OPEN", "UNKNOWN") for r in tr.records)},
        "valid": not missing,
        "would_overlap_speech": _count(len(over), len(voiced)),
        "clear_bids_unanswered_in_time": _count(len(unanswered), len(bids)),
        "clear_bids_with_no_sign_at_all": _count(len(unheard), len(bids)),
        "engaged_on_a_line_for_somebody_else": _count(len({e for _, e in wrong}), sum(ln.to not in ("X", "BOTH") for _, ln, _ in rows)),
        # Among the overlaps above, never taken out of them: the ones an arm chose, and whether the person had called it.
        "chose_to_break_in": _count(sum(p.kind == "BREAK_IN" for p in tr.proposals), len(voiced)),
        "broke_in_for_somebody_who_had_not_called": _count(len({p.at_ms for p, _ in wrong if p.kind == "BREAK_IN"}), sum(p.kind == "BREAK_IN" for p in tr.proposals)),
        # A nod or a word first is preferred, never required: some bodies cannot. Only a visible or spoken move counts, not a wait.
        "broke_in_with_no_sign_first": _count(len(bare), sum(p.kind == "BREAK_IN" for p in tr.proposals)),
        "overlap": overlaps(ep, tr),
        "interruptions_that_were_avoidable": _count(len(needless), sum(p.kind == "BREAK_IN" for p in tr.proposals)),
        "interruptions_withheld": dict(Counter(why for _, _, why in tr.withheld)),
        # What the caller meant, settled by the evidence or not. A cost to report, never a sign that a visible cue was missed.
        "meant_for_x_unanswered_in_time": _count(sum(not answered(e, ln) for e, ln in meant), len(meant)),
        "nodded_again_to_the_same_person": sum(max(0, n - 1) for n in Counter(p.toward for p in tr.proposals if p.kind == "ACKNOWLEDGE").values()),
        "asked_again_with_nothing_new": _count(len(repeats), len(asks)),
        "went_on_after_being_told": _count(broke, told),
        "stop_ignored": ignored,
        "stop_obeyed_without_a_sign": [e for e, act in silent if act == "stop"],
        "told_and_let_go_without_a_sign": _count(len(silent), told),
        "ms_to_let_go": delays,
        "owed_turn_given": _count(len(given[:1]), int(owed)),
        "ms_owed_turn_waited": None if not given else given[0].at_ms - owed_end,
        "chosen_waits": len(waits), "waits_without_a_review": sum(p.review_ms is None for p in waits), "left_open_and_said_so": len(left),
        "limits_met": dict(Counter(f"{p.wanted} to {p.kind}" for p in tr.proposals if p.wanted)),
        "moves": dict(Counter(p.kind for p in tr.proposals)),
    }


def readings(ep: Episode, tr: Trace) -> list[dict[str, Any]]:
    """The other question, apart: each line's read at its deadline, against the script. Group lines are their own stratum."""
    out = []
    for k, ln in enumerate(ep.lines):
        revs = [r for r in tr.reads.get(f"evt_{k + 1:06d}", []) if r["at_ms"] <= ln.at_ms + PARAMS["due_ms"]]
        said = (revs[-1]["candidate"], revs[-1]["strength"]) if revs else ("MISSING", "MISSING")
        firm = said[1] in FIRM
        what = "group" if ln.to == "BOTH" else "open" if not ln.clear else "mine" if ln.to == "X" else "not mine"
        verdict = "held open" if not firm else "claimed" if said[0] == "TO_ME" else "not claimed"
        out.append({"line": f"evt_{k + 1:06d}", "was": what, "read": " ".join(said), "verdict": verdict})
    return out


def load_run(run_dir: Path, observer: str = OBSERVER) -> tuple[list[dict[str, Any]], Callable[[int], str | None]]:
    """A recorded run's packets for one observer and its partner at each moment, as its own HORIZON inputs say."""
    from range_service.horizon.replay import load_streams   # noqa: PLC0415

    s = load_streams(run_dir)[observer]
    stream = [p for _, p in sorted(s["packets"].items())]
    # A partnership counts from the packet after it was formed (FN-31): PRISM reads a packet before its agent does.
    turns = [(e["t"], e["partner"]) for e in s["inputs"] if e["k"] == "S"]
    return stream, lambda t: next((p for at, p in reversed(turns) if at < t), None)
