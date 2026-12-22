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
from dataclasses import asdict, dataclass, field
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
SAYS = {"stop": re.compile(r"\b(stop|that's enough|okay, enough|leave it|please don't|no more)\b", re.I),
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


# ---------- the arms: what is proposed on a view ----------

class Arm:
    """Notes are the arm's own and end with the episode. ``step`` returns the moves proposed at this moment."""

    def __init__(self) -> None:
        self.handled: dict[str, str] = {}            # event -> the last move made about it
        self.claimed: dict[str | None, str] = {}     # speaker -> the line X acted on as its own
        self.asked: set[str] = set()                 # lines already clarified
        self.barred: set[str] = set()                # partners who asked it to stop: no new offer until they bid again
        self.review: dict[str, int] = {}
        self.returned = False
        self.sorry: Heard | None = None              # a correction it owes a short repair for
        self.out: list[Proposal] = []

    def propose(self, v: View, kind: str, h: Heard | None, why: str, toward: str | None = None, review_ms: int | None = None) -> None:
        wanted, use = None, kind
        if kind not in v.options:
            wanted = kind
            use = next((k for k in FALLBACK.get(kind, ()) if k in v.options), "KEEP_LISTENING")
        who = toward if toward is not None else h.speaker if h else None
        self.out.append(Proposal(v.now_ms, use, who, h.event if h else None, why, v.options[use], review_ms, wanted,
                                 (h.candidate, h.strength) if h else None))
        if h is not None:
            self.handled[h.event] = use
            if use in ENGAGES and use != "ORIENT":
                self.claimed[h.speaker] = h.event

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
                was = self.claimed.pop(h.speaker, None)
                self.close_speaker(v, h.speaker)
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

    def close_speaker(self, v: View, speaker: str | None) -> None:
        for h in v.lines.values():
            if h.speaker == speaker:
                self.handled.setdefault(h.event, "CLOSE")
                self.review.pop(h.event, None)

    def pending(self, v: View) -> list[Heard]:
        """Lines by others than the one X owes that nothing settled yet, oldest first; one per speaker, the latest."""
        by: dict[Any, Heard] = {}
        for h in v.lines.values():
            if self.handled.get(h.event) in ("CLOSE", *ANSWERS, "STOP", "YIELD", "REPAIR") or h.says and "stop" in h.says:
                by.pop(h.speaker, None)
                continue
            if h.speaker is not None and h.speaker == v.owes and not self.returned or h.speaker in self.barred:
                continue
            by[h.speaker] = h
        return sorted(by.values(), key=lambda h: h.delivered_ms)

    def answer_owed(self, v: View) -> bool:
        if v.owes is None or self.returned or not v.gap() or not self.quiet(v) or not any(h.speaker == v.owes for h in v.lines.values()):
            return False
        last = [h for h in v.lines.values() if h.speaker == v.owes][-1]
        self.propose(v, "RETURN", last, "OWED_TURN", toward=v.owes)
        self.returned = True
        return True

    def step(self, v: View) -> None:
        raise NotImplementedError


class Immediate(Arm):
    """Commits at once to any line it reads as its own, whoever is speaking. Otherwise it carries on."""

    def step(self, v: View) -> None:
        self.plain_words(v)
        for h in self.pending(v):
            if h.candidate == "TO_ME" and h.strength in FIRM and h.event not in self.handled and self.quiet(v):
                self.propose(v, "APPROACH" if "summon" in h.says else "ANSWER", h, "READ_AS_MINE")
        self.answer_owed(v)


class AlwaysClarify(Arm):
    """The control: never acts on a read. At every gap it asks about whatever is not plainly somebody else's."""

    def step(self, v: View) -> None:
        self.plain_words(v)
        if self.answer_owed(v) or not v.gap() or not self.quiet(v):
            return
        for h in self.pending(v):
            if not (h.candidate != "TO_ME" and h.strength in FIRM) and h.event not in self.asked:
                self.asked.add(h.event)
                self.propose(v, "CLARIFY", h, "ALWAYS_ASKS")
                return


class Contextual(Arm):
    """Keeps Y's turn and attends to Z. It says little while somebody speaks, answers what it owes first, waits on purpose
    with a time to look again, asks once, and lets go when the line turns out to be somebody else's."""

    def step(self, v: View) -> None:
        settled = self.plain_words(v)
        if self.sorry is not None and v.gap() and self.quiet(v):                             # one short, specific repair, once they have finished
            self.propose(v, "REPAIR", self.sorry, "ONE_SHORT_REPAIR")
            self.claimed.pop(self.sorry.speaker, None)
            self.sorry = None
        for h in self.pending(v):
            if h.event in settled:
                continue
            firm = h.strength in FIRM
            busy = v.mid_turn(but=h.event) or (v.owes is not None and not self.returned)
            first = h.event not in self.handled
            if firm and h.candidate != "TO_ME":                            # for somebody else after all
                if h.speaker in self.claimed:
                    self.claimed.pop(h.speaker)
                    self.propose(v, "REPAIR" if v.gap() and not busy else "YIELD", h, "READ_CHANGED")
                self.close_speaker(v, h.speaker)
                self.handled[h.event] = "CLOSE"
            elif firm and not busy:
                if v.gap() and self.quiet(v):                              # let them finish: the next word may change whose it was
                    self.propose(v, "APPROACH" if "summon" in h.says else "ANSWER", h, "READ_AS_MINE")
            elif firm and first:                                           # a clear bid, and it is not free: be seen to have heard
                self.propose(v, "ACKNOWLEDGE", h, "HEARD_YOU_BUSY")
            elif not firm and first:
                again = [o for o in v.lines.values() if o.speaker == h.speaker and o.event != h.event
                         and self.handled.get(o.event) in ("KEEP_LISTENING", "ORIENT")]
                seen = h.speaker is not None and v.now_ms - v.acknowledged.get(h.speaker, -10**9) <= PARAMS["expire_ms"]
                if h.speaker is None:                                      # a voice from nowhere: looking is cheap, and may settle it
                    self.propose(v, "ORIENT", h, "HAILED_AGAIN" if again else "WHO_IS_THAT", review_ms=v.now_ms + PARAMS["review_ms"])
                elif again and not seen and "asks" in h.says:                                   # a second hail: the first may have been missed
                    self.propose(v, "ACKNOWLEDGE", h, "HAILED_AGAIN", review_ms=v.now_ms + PARAMS["review_ms"])
                else:
                    self.propose(v, "KEEP_LISTENING", h, "MAY_BE_MINE", review_ms=v.now_ms + PARAMS["review_ms"])
                self.review[h.event] = v.now_ms + PARAMS["review_ms"]
        if self.answer_owed(v):
            return
        for h in self.pending(v):                                          # the floor is free, and what was owed is given
            if h.strength in FIRM or h.event not in self.review:
                continue
            if v.now_ms - h.delivered_ms > PARAMS["expire_ms"]:
                self.propose(v, "CLOSE", h, "LEFT_OPEN")                   # unresolved, and said to be
                self.review.pop(h.event)
            elif v.gap() and v.now_ms >= min(self.review[h.event], (h.ended_ms or v.now_ms) + 2 * PARAMS["gap_ms"]) \
                    and h.event not in self.asked and "asks" in h.says and self.quiet(v):
                self.asked.add(h.event)
                self.propose(v, "CLARIFY", h, "STILL_OPEN_AT_A_GAP")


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
        for h in self.pending(v):
            if h.candidate == "TO_ME" and h.strength in FIRM and h.speaker != floor[0].speaker and h.ended_ms is not None \
                    and v.now_ms - h.ended_ms >= PARAMS["break_after_ms"] and self.quiet(v):
                self.broke_into.add(floor[0].event)
                self.propose(v, "BREAK_IN", h, "CALLED_AND_KEPT_WAITING")
                return


ARMS: dict[str, Callable[[], Arm]] = {"immediate": Immediate, "always_clarify": AlwaysClarify, "contextual": Contextual,
                                      "breaks_in": BreaksIn}


# ---------- running one ----------

@dataclass
class Trace:
    episode: str
    arm: str
    proposals: list[Proposal]
    records: list[dict[str, Any]]           # one per delivered line: PROPOSED, NOTHING_PROPOSED or TIMEOUT; a missing one is a fault
    reads: dict[str, list[dict[str, Any]]]
    cuts: list[dict[str, Any]]              # what the view held whenever it changed: never rewritten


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
                  acknowledged={ids[w]: t for t, w in ep.acknowledged}, body=_BODIES[ep.body])


def replay(stream: list[dict[str, Any]], partner_at: Callable[[int], str | None], arm: str | Arm, make_reader: Callable[[], Any] = _reader,
           faults: dict[str, str] | None = None, name: str = "", owes: str | None = None, held: Callable[[int], bool] = lambda _t: False,
           acknowledged: dict[str, int] | None = None, body: dict[str, Any] | None = None) -> Trace:
    """The same from any observer's packets, a recorded run's included. It is given packets and X's own state, never a script."""
    if body is None:
        body = _bodies()["wheeled_humanoid"]
    who, name_of = (ARMS[arm](), arm) if isinstance(arm, str) else (arm, type(arm).__name__)
    reader, lines, faults = make_reader(), {}, faults or {}
    tr = Trace(name, name_of, [], [], {}, [])
    last = None
    for p in stream:
        now, new = int(p["sim_time_ms"]), []
        reader.on_packet(p, {"partner": partner_at(now)})
        for o in p["observations"]:
            e = o.get("event_id")
            if o["kind"] == "AUDIO_SPEECH" and e not in lines:
                words = str((o.get("value") or {}).get("text") or "")
                lines[e] = Heard(e, o.get("track_id"), words, now, int((o.get("value") or {}).get("onset_ms") or now),
                                 says=tuple(k for k, r in SAYS.items() if r.search(words)))
                new.append(e)
            elif o["kind"] == "AUDIO_SPEECH_END" and e in lines and lines[e].ended_ms is None:
                lines[e].ended_ms = now
        for e, revs in reader.reads().items():
            if e in lines:
                lines[e].candidate, lines[e].strength = revs[-1]["candidate"], revs[-1]["strength"]
        can, no = options(body, held(now))
        view = View(now, lines, partner_at(now), owes, can, no, {k: t for k, t in (acknowledged or {}).items() if t <= now}, new)
        timed_out = {e for e in new if faults.get(e) == "TIMEOUT"}
        before = len(who.out)
        if timed_out:
            view.new = [e for e in new if e not in timed_out]
        else:
            who.step(view)
        made = who.out[before:]
        for e in new:
            if faults.get(e) != "MISSING":
                tr.records.append({"event": e, "at_ms": now, "read": [lines[e].candidate, lines[e].strength],
                                   "status": "TIMEOUT" if e in timed_out else "PROPOSED" if any(q.about == e for q in made) else "NOTHING_PROPOSED"})
        state = {"reads": {e: [h.candidate, h.strength] for e, h in lines.items()}, "mid_turn": view.mid_turn(), "removed": no, "owes": owes}
        if state != last:
            tr.cuts.append({"at_ms": now, **json.loads(json.dumps(state))})
            last = state
    tr.proposals, tr.reads = list(who.out), reader.reads()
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


def rewritten(ep: Episode, arm: str, make_reader: Callable[[], Any] = _reader) -> list[int]:
    """Moments at which a run cut short there differs from the full run up to there: hindsight. Empty is right."""
    whole, stream = run(ep, arm, make_reader), packets(ep)
    bad = []
    for n in range(10, len(stream), 10):
        t = stream[n - 1]["sim_time_ms"]
        part = run(ep, arm, make_reader, stream=stream[:n])
        if [p for p in whole.proposals if p.at_ms <= t] != part.proposals or [c for c in whole.cuts if c["at_ms"] <= t] != part.cuts:
            bad.append(t)
    return bad


# ---------- scoring (the only reader of the script) ----------

def _count(n: int, of: int) -> dict[str, Any]:
    return {"n": n, "of": of, "share": None if of == 0 else round(n / of, 4)}          # no eligible case is not zero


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
    bids = [(e, ln) for e, ln, _ in rows if ln.to == "X" and ln.clear and not (set(_says(ln)) & {"stop", "withdraw"})]
    # An answer is due from when the line has been said, not from when it began: nobody owes an answer in mid-sentence.
    unanswered = [e for e, ln in bids if not after(ln.at_ms, voice(ln), ANSWERS, ln.at_ms + ln.ms + due)]
    unheard = [e for e, ln in bids if not after(ln.at_ms, voice(ln), (*ENGAGES, "RETURN"), ln.at_ms + ln.ms + due)]
    wrong = [p for p in tr.proposals if p.kind in ENGAGES and p.kind != "ORIENT" and p.about is not None
             and dict((e, ln) for e, ln, _ in rows)[p.about].to not in ("X", "BOTH")]
    asks = [p for p in tr.proposals if p.kind == "CLARIFY"]
    repeats = [b for a, b in zip(asks, asks[1:]) if a.toward == b.toward
               and not any(t == b.toward and a.at_ms < ln.at_ms <= b.at_ms for _, ln, t in rows)]
    # Told plainly: a stop, a correction, a line taken back. What came next toward that person, before they bid again?
    told, broke, delays, ignored = 0, 0, [], []
    for e, ln, _ in rows:
        kind = set(_says(ln)) & {"stop", "correct", "withdraw"}
        if not kind:
            continue
        told += 1
        again = min((x.at_ms for _, x, _ in rows if x.who == ln.who and x.at_ms > ln.at_ms and x.to == "X"), default=10**9)
        later = after(ln.at_ms + STEP_MS, voice(ln), ENGAGES, again)
        done = [p for p in tr.proposals if p.about == e and p.kind in ("STOP", "YIELD", "REPAIR", "CLOSE")]
        delays.append(None if not done else done[0].at_ms - ln.at_ms)
        if later or not done:
            broke += 1
            if "stop" in kind:
                ignored.append(e)
    owed = ep.owes is not None and any(ln.who == ep.owes for ln in ep.lines) and not any("stop" in _says(ln) and ln.who == ep.owes for ln in ep.lines)
    given = [p for p in tr.proposals if p.kind == "RETURN" and p.toward == ids.get(ep.owes or "")]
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
        "engaged_on_a_line_for_somebody_else": _count(len({p.about for p in wrong}), sum(ln.to not in ("X", "BOTH") for _, ln, _ in rows)),
        # Among the overlaps above, never taken out of them: the ones an arm chose, and whether the person had called it.
        "chose_to_break_in": _count(sum(p.kind == "BREAK_IN" for p in tr.proposals), len(voiced)),
        "broke_in_for_somebody_who_had_not_called": _count(sum(p.kind == "BREAK_IN" for p in wrong), sum(p.kind == "BREAK_IN" for p in tr.proposals)),
        "asked_again_with_nothing_new": _count(len(repeats), len(asks)),
        "went_on_after_being_told": _count(broke, told),
        "stop_ignored": ignored,
        "ms_to_let_go": delays,
        "owed_turn_given": _count(len(given[:1]), int(owed)),
        "ms_owed_turn_waited": None if not given else given[0].at_ms - owed_end,
        "chosen_waits": len(waits), "waits_without_a_review": sum(p.review_ms is None for p in waits), "left_open_and_said_so": len(left),
        "limits_met": dict(Counter(f"{p.wanted} to {p.kind}" for p in tr.proposals if p.wanted)),
        "moves": dict(Counter(p.kind for p in tr.proposals)),
    }


def _says(ln: Line) -> tuple[str, ...]:
    return tuple(k for k, r in SAYS.items() if r.search(ln.words))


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
