"""The private plan of an utterance, and the mouth that executes it (SPEECH-0, D-206).

A plan is private to its speaker. A mouth turns it into sound, word by word, on the host's ticks, and can be held, resumed or cut.
All intervals are half open, ``[start, end)``: a cut at ``t`` keeps the sound made before ``t`` and lets nothing start at or after it.

The pace is **invented** (a base per character with a seeded spread). It is repeatable, not a claim about how people talk.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

TICK_HZ = 60
BARE = re.compile(r"[^\w'’-]+")
PAUSE = re.compile(r"^\[(\d+)\]$")


def ms_at(tick: int) -> int:
    """The host's clock (SimClock.ms_at): whole ms at a tick."""
    return tick * 1000 // TICK_HZ


def next_tick_ms(t_ms: int) -> int:
    """The first host tick at or after ``t_ms``."""
    tick = t_ms * TICK_HZ // 1000
    while ms_at(tick) < t_ms:
        tick += 1
    return ms_at(tick)


def bare(word: str) -> str:
    """A word as sound: no comma, full stop, question mark or dash. Punctuation would announce an ending nobody has heard yet."""
    return BARE.sub("", word)


def unit(*parts: object) -> float:
    """A repeatable number in [0, 1) for these parts."""
    return int.from_bytes(hashlib.sha256(":".join(map(str, parts)).encode()).digest()[:6], "big") / 2**48


@dataclass(frozen=True)
class Word:
    text: str
    start_ms: int
    end_ms: int


@dataclass(frozen=True)
class Pace:
    ms_per_char: float = 60.0
    min_word_ms: int = 140
    max_word_ms: int = 700
    spread: float = 0.2                         # each word is up to this much shorter or longer


@dataclass(frozen=True)
class Plan:
    """Private. ``words`` are timed from the plan's own start; ``text`` keeps the punctuation for the speaker's own screen."""
    text: str
    words: tuple[Word, ...]

    @property
    def length_ms(self) -> int:
        return self.words[-1].end_ms if self.words else 0


def plan(text: str, pace: Pace | None = None, seed: int = 0) -> Plan:
    """Words said one after another. ``[600]`` between two words is a pause of 600 ms."""
    pace = pace or Pace()
    t, words = 0, []
    for i, token in enumerate(text.split()):
        rest = PAUSE.match(token)
        if rest:
            t += int(rest.group(1))
            continue
        spoken = bare(token)
        if not spoken:
            continue
        ms = len(spoken) * pace.ms_per_char * (1 + pace.spread * (2 * unit(seed, i, spoken) - 1))
        ms = int(min(max(ms, pace.min_word_ms), pace.max_word_ms))
        words.append(Word(spoken, t, t + ms))
        t += ms
    return Plan(" ".join(k for k in text.split() if not PAUSE.match(k)), tuple(words))


@dataclass(frozen=True)
class Sound:
    """Sound really made. ``word`` is set only when the whole word was said; a broken-off word is sound and nothing more."""
    voice: str
    start_ms: int
    end_ms: int
    word: str | None


@dataclass
class Utterance:
    generation: int
    voice: str
    plan: Plan
    began_ms: int
    offset_ms: int                              # plan time 0 on the host's clock; moves later when a hold is resumed
    next_word: int = 0
    closed_ms: int | None = None                # when the line was over: finished, or cut (after a hold, later than its last sound)
    held_from_ms: int | None = None
    sounds: list[Sound] = field(default_factory=list)


class Mouth:
    """One speaker's voice. ``advance(now)`` makes the sound up to ``now``; everything else changes what comes next.

    Every order names the utterance generation it was meant for. An order or queued piece of work for an earlier one is refused, so
    a late "resume" can never bring a cut line back."""

    HOLD_BY_MS = 200                            # a hold waits for the end of the word, but never longer than this

    def __init__(self, voice: str) -> None:
        self.voice = voice
        self.generation = 0
        self.now = 0
        self.live: Utterance | None = None
        self.done: list[Utterance] = []
        self._stop_at: tuple[int, str] | None = None       # when to stop making sound, and whether it is a HOLD or a CUT
        self.refused: list[tuple[int, str, int]] = []

    # ---------- orders ----------

    def say(self, p: Plan, at_ms: int) -> int | None:
        """Begin an utterance at the first host tick at or after ``at_ms``. None while another one is open (busy or held)."""
        if self.live is not None or not p.words:
            return None
        self.generation += 1
        t = next_tick_ms(at_ms)
        self.live = Utterance(self.generation, self.voice, p, t, t)
        return self.generation

    def _is_live(self, order: str, generation: int, at_ms: int) -> bool:
        if self.live is None or self.live.generation != generation:
            self.refused.append((at_ms, order, generation))
            return False
        return True

    def cut(self, at_ms: int, generation: int) -> bool:
        """No sound starts at or after the first host tick at or after ``at_ms``. The rest of the plan is gone for good."""
        if not self._is_live("CUT", generation, at_ms):
            return False
        t = next_tick_ms(at_ms)
        if self._stop_at is None or t < self._stop_at[0] or self._stop_at[1] == "HOLD":
            self._stop_at = (min(t, self._stop_at[0]) if self._stop_at else t, "CUT")
        return True

    def hold(self, at_ms: int, generation: int) -> int | None:
        """Pause at the end of the word being said, or after ``HOLD_BY_MS``, whichever comes first. Returns when the sound will stop."""
        if not self._is_live("HOLD", generation, at_ms) or self.live.held_from_ms is not None or self._stop_at is not None:
            return None
        t = next_tick_ms(at_ms)
        u = self.live
        stop = t
        if u.next_word < len(u.plan.words):
            w = u.plan.words[u.next_word]
            if w.start_ms + u.offset_ms < t:                               # mid-word
                stop = min(w.end_ms + u.offset_ms, next_tick_ms(t + self.HOLD_BY_MS))
        self._stop_at = (stop, "HOLD")
        return stop

    def resume(self, at_ms: int, generation: int) -> bool:
        """Go on from the word that was reached. A word broken off by the hold is said again from its start."""
        if not self._is_live("RESUME", generation, at_ms) or self.live.held_from_ms is None:
            return False
        u, t = self.live, next_tick_ms(at_ms)
        u.offset_ms = t - u.plan.words[u.next_word].start_ms
        u.held_from_ms = None
        return True

    # ---------- time ----------

    def advance(self, now_ms: int) -> list[Sound]:
        """The sound that ended by ``now_ms`` or was broken off before it. Sound still going on is seen by ``sounding``."""
        out: list[Sound] = []
        self.now = now_ms
        u = self.live
        if u is None:
            return out
        stop, kind = self._stop_at or (10**12, "")
        while u.held_from_ms is None and u.next_word < len(u.plan.words):
            w = u.plan.words[u.next_word]
            a, b = w.start_ms + u.offset_ms, w.end_ms + u.offset_ms
            if b <= min(stop, now_ms):
                out.append(Sound(self.voice, a, b, w.text))
                u.next_word += 1
                continue
            if stop <= now_ms and a < stop:                                # broken off inside the word
                out.append(Sound(self.voice, a, stop, None))
            break
        u.sounds.extend(out)
        if u.next_word == len(u.plan.words):
            self._close(u.sounds[-1].end_ms if u.sounds else now_ms)
        elif stop <= now_ms and u.held_from_ms is None:
            self._stop_at = None
            if kind == "CUT":
                self._close(stop)
            else:
                u.held_from_ms = stop
        elif kind == "CUT" and stop <= now_ms:                             # cut while already held
            self._close(stop)                                              # the sound had ended earlier; the line ends now
        return out

    def _close(self, at_ms: int) -> None:
        self.live.closed_ms = at_ms
        self.done.append(self.live)
        self.live = None
        self._stop_at = None

    def sounding(self, a_ms: int, b_ms: int) -> bool:
        """Was any sound made in ``[a, b)``? Only for times up to ``now``."""
        for u in self.done[-2:] + ([self.live] if self.live else []):
            if any(s.start_ms < b_ms and s.end_ms > a_ms for s in u.sounds):
                return True
            if u is self.live and u.held_from_ms is None and u.next_word < len(u.plan.words):
                w = u.plan.words[u.next_word]
                a = w.start_ms + u.offset_ms
                if a < min(b_ms, self.now) and w.end_ms + u.offset_ms > a_ms:
                    return True
        return False

    @property
    def speaking(self) -> bool:
        return self.live is not None and self.live.held_from_ms is None


def log_line(u: Utterance) -> dict[str, object]:
    """What the authorised log keeps when an utterance closes: only what was said, when it began, when the sound really stopped.

    A broken-off word is an unfinished sound of so many ms. It is never completed from the plan."""
    words = [s.word for s in u.sounds if s.word is not None]
    whole = len(words) == len(u.plan.words)
    broken = [s for s in u.sounds if s.word is None]
    last = u.sounds[-1] if u.sounds else None
    text = u.plan.text if whole else " ".join(words) + "—"
    return {"voice": u.voice, "text": text, "words": words, "complete": whole, "began_ms": u.sounds[0].start_ms if u.sounds else None,
            "stopped_ms": last.end_ms if last else None,
            "unfinished_word_ms": last.end_ms - last.start_ms if last and last.word is None else None, "broken_words": len(broken)}
