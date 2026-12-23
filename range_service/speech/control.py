"""A small, fast rule for a robot's own voice: go on, hold, resume, stop, or never start (SPEECH-0, D-206).

It runs on every packet and needs no language model. It reads one observer's evidence (``ears.Heard``) and gives orders for that
robot's own mouth only. It decides nothing about safety, movement or who somebody was talking to.

**"Stop" is the hard word**, because "Robot, stop" and "Robot, stop by the desk" begin alike. So a possible stop is *held* at once,
and becomes a real stop only when the voice is then heard to be quiet. The sound ends just as soon either way; only the rest of the
line waits for the answer.

**Three rules came from Codex's review of the first version (2026-12-23):**

- *Everybody is heard before it goes on.* Each voice that gave a reason to hold keeps its own claim. One decision is made from all of
  them, and settling one speaker never settles another. Voices are compared by what they said, never by their name or place in a list.
- *Not knowing never makes it surer.* An unplaced voice is nobody's partner. While sound it cannot place is going on, nobody is
  confirmed quiet: it stays held. Unplaced words that follow straight on a speaker's own may be the rest of the sentence.
- *An open question stays open.* Another's words settle a waiting reply only if they carry the answer, about the same thing, without a
  "not" or a question. Otherwise the reply waits a little longer and is then given.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .ears import SAMPLE_MS, Heard, Span
from .source import Plan

SMALL = {"please", "okay", "ok", "now", "just", "oh", "hey", "sorry", "robot", "excuse", "me"}
STOPS = {("stop",), ("stop", "talking"), ("stop", "it"), ("be", "quiet"), ("quiet",), ("that's", "enough"), ("shush",), ("enough",),
         ("you", "can", "stop"), ("can", "you", "stop"), ("can", "you", "stop", "talking"), ("stop", "speaking")}
CLOSES = {("never", "mind"), ("nevermind",), ("i", "see", "it"), ("never", "mind", "i", "see", "it"), ("got", "it"), ("found", "it")}
TURNS = {"wait", "actually", "no", "hold", "but"}                       # a first word that may begin a correction
COUNTS = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"}
NODS = {"mm-hm", "mhm", "uh-huh", "yeah", "yes", "yep", "right", "okay", "ok", "oh", "wow", "sure", "haha", "hm", "cool", "really"}
CLAIMS = ("STOP", "CLOSES", "CONTEST", "CALL", "TURNS", "MAYBE_STOP")   # what is worth a hold, the strongest first
ENDS = ("ASKED_TO_STOP", "NO_LONGER_NEEDED", "YIELDED")
UNREAD = ("NOTHING", "OPENING")                                          # sound with no word yet, or only a name begun
NOT_SO = {"not", "no", "never", "don't", "isn't", "doesn't", "didn't", "won't", "wasn't", "can't", "maybe", "might", "unless", "if"}
ASKS = {"is", "does", "did", "do", "was", "are", "what", "when", "where", "who", "which", "how", "why", "isn't", "doesn't"}
FILLER = SMALL | NODS | {"it", "it's", "its", "that", "that's", "the", "a", "an", "at", "on", "in", "by", "to", "of", "is", "are", "i", "i'm", "we", "you",
                         "think", "believe", "say", "said", "about", "around", "be", "will", "and", "so", "well", "for", "from", "your", "my", "this"}


@dataclass(frozen=True)
class Order:
    kind: str                     # HOLD, RESUME, STOP, START, DROP, DEFER
    why: str
    at_ms: int                    # the packet it was decided on
    voice: str | None = None
    word_from_ms: int | None = None
    word_to_ms: int | None = None


@dataclass
class Reply:
    """Something this robot is ready to say and has not started. Being ready obliges it to nothing."""
    plan: Plan
    asker: str | None             # its own name for the voice that asked; None when it could not tell
    gist: frozenset[str]          # the words that carry the answer, from its own plan
    topic: frozenset[str] = frozenset()       # what the question and the answer are about
    since_ms: int = 0             # when the question began: nothing said before it can answer it


@dataclass(frozen=True)
class Reading:
    kind: str
    spans: tuple[Span, ...]
    words: tuple[str, ...]


class Controller:
    PARAMS = {"quiet_stop_ms": 300, "quiet_resume_ms": 600, "give_up_ms": 4000, "gap_ms": 300, "unsure_gap_ms": 1000, "contest_words": 3,
              "same_talk_ms": 700}

    def __init__(self, me: str, partner: str | None = None, others: tuple[str, ...] = ()) -> None:
        self.me = tuple(me.lower().split())
        self.others = tuple(tuple(o.lower().split()) for o in others)
        self.partner = partner
        self.heard = Heard()
        self.claims: dict[str | None, int] = {}                               # each voice that gave a reason to hold, and since when
        self.holding: int | None = None
        self.read: dict[str, int] = {}                                        # words already dealt with: span -> the revision that was read
        self.line_from: int | None = None                                     # when its own open line began
        self.reply: Reply | None = None
        self.deferred = False
        self.notes: list[dict[str, Any]] = []                                 # for the replay: a restart it did not make, and why

    # ---------- reading ----------

    @staticmethod
    def _has(words: list[str], name: tuple[str, ...]) -> bool:
        return any(tuple(words[i:i + len(name)]) == name for i in range(len(words)))

    def named(self, words: list[str]) -> str:
        """ME, ANOTHER or NOBODY. The robot's own full name is its own (FN-41 is about readers that take it for somebody else's)."""
        if self._has(words, self.me):
            return "ME"
        if any(self._has(words, o) for o in self.others):
            return "ANOTHER"
        return "NOBODY"

    def is_partner(self, voice: str | None) -> bool:
        """Two unknowns are not a match: an unplaced voice is not the partner, and no partner is nobody's."""
        return voice is not None and voice == self.partner

    def kind(self, voice: str | None, words: list[str], around: list[str] | None = None) -> str:
        """``around``: the same talk with the words already dealt with, so a name said just before still counts."""
        if not words:
            return "NOTHING"
        here, name = self.named(words), self.named(around or words)
        if name == "ANOTHER":
            return "ASIDE"
        core = list(words)
        for i in range(len(core) - len(self.me) + 1):
            if tuple(core[i:i + len(self.me)]) == self.me:
                del core[i:i + len(self.me)]
                break
        while core and core[0] in SMALL:
            core.pop(0)
        while core and core[-1] in SMALL:
            core.pop()
        mine = name == "ME" or self.is_partner(voice)
        if tuple(core) in STOPS:
            return "STOP" if mine else "MAYBE_STOP"
        if all(w in NODS for w in words):
            return "NOD"
        if not core:
            return "CALL" if here == "ME" else "OPENING"
        if not mine:
            return "NOD" if all(w in NODS for w in core) else "ASIDE"
        if tuple(core) in CLOSES or tuple(core[-2:]) == ("never", "mind"):
            return "CLOSES"
        if core[0] in TURNS:
            return "TURNS"
        if all(w in NODS for w in core):
            return "CALL" if here == "ME" else "NOD"
        return "CONTEST" if len(core) >= self.PARAMS["contest_words"] else "SOMETHING"

    def _talks(self, voice: str | None) -> list[list[Span]]:
        """The voice's words in stretches: a pause of more than 700 ms begins a new one."""
        out: list[list[Span]] = []
        for s in self.heard.words(voice):
            if out and s.heard_from_ms - out[-1][-1].heard_to_ms <= self.PARAMS["same_talk_ms"]:
                out[-1].append(s)
            else:
                out.append([s])
        return out

    def reading(self, voice: str | None) -> Reading:
        """The strongest claim in what this voice has said and this robot has not dealt with yet; with no claim, its latest words."""
        found = [Reading("NOTHING", (), ())]
        for talk in self._talks(voice):
            fresh = [s for s in talk if self.read.get(s.span_id) != s.revision]
            if fresh:
                words = [w.lower() for s in fresh for w in s.words]
                found.append(Reading(self.kind(voice, words, [w.lower() for s in talk for w in s.words]), tuple(fresh), tuple(words)))
        claims = [r for r in found if r.kind in CLAIMS]
        return min(claims, key=lambda r: CLAIMS.index(r.kind)) if claims else found[-1]

    def quiet(self, voice: str | None) -> tuple[int, str]:
        """How long this voice is known to have been quiet. A gap in hearing ends the count, and so does sound that could not be placed:
        it may have been this voice."""
        ms, later = 0, None
        for t, activity in reversed(self.heard.samples):
            if activity is None or (later is not None and later - t > SAMPLE_MS):
                return ms, "GAP"
            if activity.get(voice, False):
                return ms, "SOUND"
            if activity.get(None, False):
                return ms, "UNPLACED_SOUND"
            ms, later = ms + SAMPLE_MS, t
        return ms, "START"

    def _voices(self, said: list[str]) -> list[str | None]:
        known = {s.voice for s in self.heard.spans.values()} | set(self.heard.samples[-1][1] or {})
        mine = {w.lower() for w in said}
        echo = said and all(w.lower() in mine for s in self.heard.words(None) for w in s.words)
        return sorted((v for v in known if v is not None or not echo), key=str)     # an unplaced voice that only repeats this robot is its echo

    def _deal_with_all(self) -> None:
        self.read = {s.span_id: s.revision for s in self.heard.spans.values()}
        self.claims, self.holding = {}, None

    # ---------- one packet ----------

    def step(self, packet: dict[str, Any] | None) -> Order | None:
        if packet is None:
            return None                                                       # nothing arrived: nothing is learned, least of all quiet
        own = packet.get("own") or {}
        if own.get("began_ms") is not None and own["began_ms"] != self.line_from:
            self._deal_with_all()                                             # what it knew when it began is what it is answering
        self.line_from = own.get("began_ms")
        self.heard.receive(packet)
        now, voices = int(packet["delivered_ms"]), self._voices(own.get("said") or [])
        if own.get("held") or own.get("speaking"):
            return self._own_line(now, voices, bool(own.get("held")))
        self.claims, self.holding = {}, None
        return self._before_speaking(now, voices)

    def _own_line(self, now: int, voices: list[str | None], held: bool) -> Order | None:
        reads = {v: self.reading(v) for v in voices}
        for v, r in reads.items():
            if r.kind in CLAIMS:
                self.claims.setdefault(v, now)
        if not self.claims:
            return None
        if self.holding is None:
            self.holding = now
            return self._order("HOLD", None, now, [(r.kind, r, v) for v, r in reads.items() if v in self.claims], CLAIMS)
        # Every claim, and every voice whose words have not come yet, from this one packet. Then one decision.
        ends, waits, free = [], [], []
        for v in self.claims:
            r = self._perhaps_longer(v, reads.get(v) or Reading("NOTHING", (), ()))
            verdict, why = self._claim(v, r, now)
            {"END": ends, "WAIT": waits, "FREE": free}[verdict].append((why, r, v))
        for v, r in reads.items():
            if v not in self.claims and (r.kind in UNREAD or (r.kind == "SOMETHING" and self.is_partner(v))) and self.quiet(v)[0] < self.PARAMS["quiet_stop_ms"]:
                waits.append(("NOT_READ_YET", r, v))
        if ends:
            return self._finish("STOP", now, ends, ENDS)
        if now - self.holding >= self.PARAMS["give_up_ms"]:
            return self._finish("STOP", now, [("HELD_TOO_LONG", r, v) for _, r, v in waits + free], ("HELD_TOO_LONG",))
        if waits:
            if free and held:
                self.notes.append({"at_ms": now, "what": "RESTART_WITHHELD", "why": sorted({w for w, _, _ in waits})})
            return None
        return self._finish("RESUME", now, free, ("NOT_FOR_ME", "NOTHING_ASKED", "NOT_CLEARLY_FOR_ME")) if held else None

    def _perhaps_longer(self, v: str | None, r: Reading) -> Reading:
        """Words it could not place, following straight on this voice's own, may be the rest of its sentence. If they would make a
        request of a fragment, the fragment is not waved away as nothing."""
        if v is None or not r.spans or r.kind not in ("SOMETHING", "TURNS", "MAYBE_STOP"):
            return r
        end, more = r.spans[-1].heard_to_ms, []
        for s in self.heard.words(None):
            if self.read.get(s.span_id) != s.revision and s.heard_from_ms >= end and s.heard_from_ms - end <= self.PARAMS["same_talk_ms"]:
                more, end = [*more, s], s.heard_to_ms
        words = r.words + tuple(w.lower() for s in more for w in s.words)
        longer = self.kind(v, list(words)) if more else r.kind
        return Reading(longer, r.spans, words) if longer in ("STOP", "CLOSES", "CONTEST", "CALL") else r

    def _claim(self, v: str | None, r: Reading, now: int) -> tuple[str, str]:
        p, (quiet, _) = self.PARAMS, self.quiet(v)
        settled = quiet >= p["quiet_stop_ms"]
        if r.kind in ("STOP", "CLOSES", "CONTEST", "CALL"):
            why = {"STOP": "ASKED_TO_STOP", "CLOSES": "NO_LONGER_NEEDED"}.get(r.kind, "YIELDED")
            return ("END", why) if settled else ("WAIT", r.kind)
        if r.kind == "TURNS":
            return ("END", "YIELDED") if settled and len(r.words) >= p["contest_words"] else ("WAIT", r.kind)
        if r.kind in ("ASIDE", "NOD", "NOTHING"):
            return ("FREE", "NOT_FOR_ME" if r.kind == "ASIDE" else "NOTHING_ASKED") if settled else ("WAIT", r.kind)
        return ("FREE", "NOT_CLEARLY_FOR_ME" if r.kind == "MAYBE_STOP" else "NOTHING_ASKED") if quiet >= p["quiet_resume_ms"] else ("WAIT", r.kind)

    @staticmethod
    def _order(kind: str, why: str | None, now: int, among: list[tuple[str, Reading, str | None]], ranks: tuple[str, ...]) -> Order:
        """The strongest reason; between equals the one said first. A voice's name decides nothing but which equal one is written down."""
        def place(x: tuple[str, Reading, str | None]) -> tuple[Any, ...]:
            last = x[1].spans[-1] if x[1].spans else None
            return ranks.index(x[0]) if x[0] in ranks else len(ranks), last.heard_to_ms if last else 0, last.heard_from_ms if last else 0, str(x[2])
        reason, r, v = min(among, key=place)
        last = r.spans[-1] if r.spans else None
        return Order(kind, why or reason, now, v, last.heard_from_ms if last else None, last.heard_to_ms if last else None)

    def _finish(self, kind: str, now: int, among: list[tuple[str, Reading, str | None]], ranks: tuple[str, ...]) -> Order:
        o = self._order(kind, None, now, among, ranks)
        self._deal_with_all()
        return o

    # ---------- before it speaks ----------

    def _before_speaking(self, now: int, voices: list[str | None]) -> Order | None:
        r = self.reply
        if r is None:
            return None
        unsure = None
        for v in voices:
            known = v is not None and r.asker is not None
            for talk in self._talks(v):
                if talk[0].heard_from_ms < r.since_ms:
                    continue
                words = [w.lower() for s in talk for w in s.words]
                if tuple(w for w in words if w not in SMALL) in CLOSES | STOPS or words[-2:] == ["never", "mind"]:
                    if known and v == r.asker:
                        return self._drop("WITHDRAWN", now, v)
                    unsure = unsure or ("MAYBE_WITHDRAWN" if v is None else None)
                elif v != r.asker or not known:
                    found = answers(words, r, self.named(words))
                    if found == "ANSWERED" and known:
                        return self._drop("ALREADY_ANSWERED", now, v)
                    unsure = "MAYBE_ANSWERED" if found else unsure
        if unsure and not self.deferred:
            self.deferred = True
            return Order("DEFER", unsure, now)
        if self.heard.samples[-1][1] is None:
            return None
        gap = self.PARAMS["unsure_gap_ms" if unsure else "gap_ms"]
        return Order("START", "STILL_OPEN" if unsure else "GAP", now) if all(self.quiet(v)[0] >= gap for v in voices) else None

    def _drop(self, why: str, now: int, v: str | None) -> Order:
        self.reply = None
        return Order("DROP", why, now, v)


def _plain(word: str) -> str:
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "'s")) else word


def content(text: str) -> frozenset[str]:
    """What a line is about: its words without the small ones."""
    return frozenset(_plain(w) for w in re.findall(r"[a-z0-9'’-]+", text.lower()) if w not in FILLER | ASKS)


def answers(words: list[str], r: Reply, name: str = "NOBODY") -> str | None:
    """ANSWERED: these words carry the whole answer and speak of nothing else. MAYBE: they hold its key words, but with a "not", as a
    question, to somebody named, or about something this robot cannot tie to the question. None: they do not hold it."""
    said = {_plain(w) for w in words}
    key = {_plain(w) for w in r.gist}
    if not key or not key <= said:
        return None
    if said & NOT_SO or words[0] in ASKS or name == "ANOTHER" or said - key - {_plain(w) for w in FILLER} - r.topic:
        return "MAYBE"
    return "ANSWERED"


def gist(text: str) -> frozenset[str]:
    """The words of a reply that carry its answer: a number with the word after it, or else its longer words."""
    words = re.findall(r"[a-z0-9'’]+", text.lower())
    numbers = {i for i, w in enumerate(words) if w.isdigit() or w in COUNTS}
    if numbers:
        return frozenset(words[j] for i in numbers for j in (i, i + 1) if j < len(words))
    return frozenset(w for w in words if len(w) > 4)
