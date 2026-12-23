"""A small, fast rule for a robot's own voice: go on, hold, resume, stop, or never start (SPEECH-0, D-206).

It runs on every packet and needs no language model. It reads one observer's evidence (``ears.Heard``) and gives orders for that
robot's own mouth only. It decides nothing about safety, movement or who somebody was talking to.

**"Stop" is the hard word**, because "Robot, stop" and "Robot, stop by the desk" begin alike. So a possible stop is *held* at once,
and becomes a real stop only when the voice is then heard to be quiet. The sound ends just as soon either way; only the rest of the
line waits for the answer.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .ears import Heard
from .source import Plan

SMALL = {"please", "okay", "ok", "now", "just", "oh", "hey", "sorry", "robot", "excuse", "me"}
STOPS = {("stop",), ("stop", "talking"), ("stop", "it"), ("be", "quiet"), ("quiet",), ("that's", "enough"), ("shush",), ("enough",),
         ("you", "can", "stop"), ("can", "you", "stop"), ("can", "you", "stop", "talking"), ("stop", "speaking")}
CLOSES = {("never", "mind"), ("nevermind",), ("i", "see", "it"), ("never", "mind", "i", "see", "it"), ("got", "it"), ("found", "it")}
TURNS = {"wait", "actually", "no", "hold", "but"}                       # a first word that may begin a correction
COUNTS = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"}
NODS = {"mm-hm", "mhm", "uh-huh", "yeah", "yes", "yep", "right", "okay", "ok", "oh", "wow", "sure", "haha", "hm", "cool", "really"}


@dataclass(frozen=True)
class Order:
    kind: str                     # HOLD, RESUME, STOP, START, DROP
    why: str
    at_ms: int                    # the packet it was decided on
    voice: str | None = None
    word_from_ms: int | None = None
    word_to_ms: int | None = None


@dataclass
class Reply:
    """Something this robot is ready to say and has not started. Being ready obliges it to nothing."""
    plan: Plan
    asker: str | None             # its own name for the voice that asked
    gist: frozenset[str]          # the words that carry the answer, from its own plan


class Controller:
    PARAMS = {"quiet_stop_ms": 300, "quiet_resume_ms": 600, "give_up_ms": 4000, "gap_ms": 300, "contest_words": 3}

    def __init__(self, me: str, partner: str | None = None, others: tuple[str, ...] = ()) -> None:
        self.me = tuple(me.lower().split())
        self.others = tuple(tuple(o.lower().split()) for o in others)
        self.partner = partner
        self.heard = Heard()
        self.held: tuple[str | None, str, int] | None = None                 # (whose words, why, since when)
        self.reply: Reply | None = None
        self.mine_from: int | None = None                                     # when its own line began, while one is open
        self.settled: set[tuple[str | None, int]] = set()                     # stretches of talk already dealt with

    # ---------- reading ----------

    def _said(self, voice: str | None) -> tuple[list[Any], list[str]]:
        """The voice's present stretch of talk. While this robot is speaking, only words begun since it began: the question it is
        answering is not somebody taking the floor."""
        start = self.heard.began(voice)
        spans = [] if start is None else [s for s in self.heard.words(voice, start) if s.heard_from_ms >= (self.mine_from or 0)]
        return spans, [w.lower() for s in spans for w in s.words]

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

    def kind(self, voice: str | None, words: list[str]) -> str:
        name = self.named(words)
        if not words:
            return "NOTHING"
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
        mine = name == "ME" or voice == self.partner
        if tuple(core) in STOPS:
            return "STOP" if mine else "MAYBE_STOP"
        if not mine:
            return "NOD" if all(w in NODS for w in words) else "ASIDE"
        if tuple(core) in CLOSES or tuple(core[-2:]) == ("never", "mind"):
            return "CLOSES"
        if core and core[0] in TURNS:
            return "TURNS"
        if not core or all(w in NODS for w in core):
            return "CALL" if name == "ME" else "NOD"
        return "CONTEST" if len(core) >= self.PARAMS["contest_words"] else "SOMETHING"

    # ---------- one packet ----------

    def step(self, packet: dict[str, Any] | None) -> Order | None:
        if packet is None:
            return None                                                       # nothing arrived: nothing is learned, least of all quiet
        self.heard.receive(packet)
        now, own = int(packet["delivered_ms"]), packet.get("own") or {}
        self.mine_from = own.get("began_ms")
        voices = sorted({s.voice for s in self.heard.spans.values()} | set(self.heard.samples[-1][1] or {}), key=str)
        if own.get("said"):
            voices = [v for v in voices if v is not None or not self._my_echo(own["said"])]
        if own.get("held") or self.held:
            return self._while_held(now, own)
        if own.get("speaking"):
            return self._while_speaking(now, voices)
        return self._before_speaking(now, voices)

    def _my_echo(self, said: list[str]) -> bool:
        """An unplaced voice that only repeats what this robot has just said is not somebody taking the floor."""
        words = [w for s in self.heard.words(None) for w in s.words]
        mine = [w.lower() for w in said]
        return all(w.lower() in mine for w in words)

    def _while_speaking(self, now: int, voices: list[str | None]) -> Order | None:
        for v in voices:
            spans, words = self._said(v)
            if not spans or (v, spans[0].heard_from_ms) in self.settled:
                continue
            k = self.kind(v, words)
            if k in ("STOP", "MAYBE_STOP", "CLOSES", "TURNS", "CONTEST", "CALL"):
                self.held = (v, k, now)
                return Order("HOLD", k, now, v, spans[-1].heard_from_ms, spans[-1].heard_to_ms)
        return None

    def _while_held(self, now: int, own: dict[str, Any]) -> Order | None:
        if not own.get("held") and not own.get("speaking"):
            self.held = None                                                  # the line ended before the hold took effect
            return None
        if self.held is None:
            return None
        v, _, since = self.held
        spans, words = self._said(v)
        k, (quiet, _) = self.kind(v, words), self.heard.quiet(v)
        p = self.PARAMS

        def end(kind: str, why: str) -> Order | None:
            if kind == "RESUME" and not own.get("held"):
                return None                                                   # the hold has not taken effect yet; decide again next time
            self.held = None
            if spans:
                self.settled.add((v, spans[0].heard_from_ms))
            return Order(kind, why, now, v, spans[-1].heard_from_ms if spans else None, spans[-1].heard_to_ms if spans else None)

        if k in ("STOP", "CLOSES") and quiet >= p["quiet_stop_ms"]:
            return end("STOP", "ASKED_TO_STOP" if k == "STOP" else "NO_LONGER_NEEDED")
        if k in ("CONTEST", "CALL") and quiet >= p["quiet_stop_ms"]:
            return end("STOP", "YIELDED")
        if k == "TURNS":
            if len(words) >= p["contest_words"] and quiet >= p["quiet_stop_ms"]:
                return end("STOP", "YIELDED")
            return end("STOP", "HELD_TOO_LONG") if now - since >= p["give_up_ms"] else None
        if k in ("ASIDE", "NOD", "NOTHING") and quiet >= p["quiet_stop_ms"]:
            return end("RESUME", "NOT_FOR_ME" if k == "ASIDE" else "NOTHING_ASKED")
        if k in ("MAYBE_STOP", "SOMETHING") and quiet >= p["quiet_resume_ms"]:
            return end("RESUME", "NOT_CLEARLY_FOR_ME" if k == "MAYBE_STOP" else "NOTHING_ASKED")
        return end("STOP", "HELD_TOO_LONG") if now - since >= p["give_up_ms"] else None

    def _before_speaking(self, now: int, voices: list[str | None]) -> Order | None:
        r = self.reply
        if r is None:
            return None
        for v in voices:
            _, words = self._said(v)
            if v == r.asker and self.kind(v, words) in ("CLOSES", "STOP"):
                self.reply = None
                return Order("DROP", "WITHDRAWN", now, v)
            if v != r.asker and r.gist and r.gist <= set(words):
                self.reply = None
                return Order("DROP", "ALREADY_ANSWERED", now, v)              # somebody said every word that carried the answer
        if self.heard.samples[-1][1] is None:
            return None
        if all(self.heard.quiet(v)[0] >= self.PARAMS["gap_ms"] for v in voices):
            return Order("START", "GAP", now)
        return None


def gist(text: str) -> frozenset[str]:
    """The words of a reply that carry its answer: a number with the word after it, or else its longer words."""
    words = re.findall(r"[a-z0-9'’]+", text.lower())
    numbers = {i for i, w in enumerate(words) if w.isdigit() or w in COUNTS}
    if numbers:
        return frozenset(words[j] for i in numbers for j in (i, i + 1) if j < len(words))
    return frozenset(w for w in words if len(w) > 4)
