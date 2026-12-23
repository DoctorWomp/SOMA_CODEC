"""What one observer receives of a conversation, and how it reads it (SPEECH-0, D-206).

``Ears`` makes the packets, one per 100 ms sample. ``Heard`` is the observer's own record of them. A packet says:

- ``coverage``: could this observer hear during the sample? A sample that never arrived is not a packet, and not quiet either;
- ``voice_activity``: which voices it knows made sound in the sample that just ended;
- ``updates``: word hypotheses: ``append``, ``replace`` or ``retract`` on an opaque span, each with a revision number;
- ``own``: its own confirmed output, which it knows because it made it.

No packet ever says that a line finished, paused, was cut off or will go on. Nothing in it comes from the speaker's plan.
"""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field
from typing import Any, Iterable

from .source import Mouth, Sound

SAMPLE_MS = 100
PACKET_KEYS = {"observer", "delivered_ms", "coverage", "coverage_reason", "voice_activity", "updates", "own"}
UPDATE_KEYS = {"span_id", "revision", "op", "voice", "heard_from_ms", "heard_to_ms", "words"}
FAULTS = ("DROP", "UNUSABLE", "LATE", "MISHEARD", "UNPLACED", "ECHO", "TWICE")


class Ears:
    """One observer's hearing. ``faults`` are the evaluator's, each ``{"kind", "from_ms", "to_ms", ...}``: they decide what is lost,
    late, wrong or not placed. They never appear in a packet by name."""

    def __init__(self, observer: str, faults: Iterable[dict[str, Any]] = ()) -> None:
        self.observer = observer
        self.faults = list(faults)
        for f in self.faults:
            if f["kind"] not in FAULTS:
                raise ValueError(f"unknown hearing fault {f['kind']!r}")
        self.voices: dict[str, str] = {}                       # who really spoke -> this observer's own name for that voice
        self.spans = 0
        self.queue: list[tuple[int, dict[str, Any]]] = []      # (deliver at, update)

    def _fault(self, kind: str, at_ms: int, voice: str | None = None, word: str | None = None) -> dict[str, Any] | None:
        for f in self.faults:
            if (f["kind"] == kind and f.get("from_ms", 0) <= at_ms < f.get("to_ms", 10**12)
                    and f.get("voice") in (None, voice) and (word is None or f.get("word") in (None, word))):
                return f
        return None

    def _name(self, voice: str) -> str:
        return self.voices.setdefault(voice, f"v{len(self.voices) + 1}")

    def _word(self, s: Sound, voice: str | None, now: int) -> None:
        self.spans += 1
        span = f"s{self.spans}"
        base = {"span_id": span, "voice": voice, "heard_from_ms": s.start_ms, "heard_to_ms": s.end_ms}
        late = self._fault("LATE", s.end_ms, s.voice, s.word)
        at = now + (int(late["by_ms"]) if late else 0)
        wrong = self._fault("MISHEARD", s.end_ms, s.voice, s.word)
        self.queue.append((at, {**base, "revision": 1, "op": "append", "words": list(wrong["as"]) if wrong else [s.word]}))
        if wrong and wrong.get("fixed_after_ms") is not None:
            fixed = list(wrong.get("fixed", [s.word]))
            self.queue.append((at + int(wrong["fixed_after_ms"]),
                               {**base, "revision": 2, "op": "replace" if fixed else "retract", "words": fixed}))

    def sample(self, now: int, others: dict[str, bool], made: list[Sound], own: Mouth | None, own_active: bool) -> dict[str, Any] | None:
        """The packet for ``[now - 100, now)``. ``others``: who made sound in it. ``made``: whole sounds that ended in it."""
        dropped, deaf = self._fault("DROP", now), self._fault("UNUSABLE", now)
        activity: dict[str | None, bool] = {self.voices[v]: False for v in sorted(self.voices, key=lambda v: self.voices[v])}
        echo = self._fault("ECHO", now)
        if not (dropped or deaf):
            for v in sorted(others):
                if others[v]:
                    activity[None if self._fault("UNPLACED", now, v) else self._name(v)] = True
            if echo and own_active:
                activity[None] = True
            for s in made:
                if s.word is None:
                    continue                                    # a broken-off word: sound was heard, no word was
                if own is not None and s.voice == own.voice:
                    if echo:
                        self._word(s, None, now + int(echo.get("by_ms", 200)))
                    continue
                self._word(s, None if self._fault("UNPLACED", s.end_ms, s.voice) else self._name(s.voice), now)
        due = [u for at, u in self.queue if at <= now]
        self.queue = [(at, u) for at, u in self.queue if at > now]
        if dropped:
            return None                                         # what was due in it is lost with it
        packet: dict[str, Any] = {"observer": self.observer, "delivered_ms": now, "coverage": "UNUSABLE" if deaf else "VALID"}
        if deaf:
            packet |= {"coverage_reason": deaf.get("reason", "TOO_NOISY"), "voice_activity": None, "updates": []}
        else:
            if self._fault("TWICE", now):
                due = due + due
            packet |= {"voice_activity": [{"voice": v, "active": a} for v, a in activity.items()], "updates": copy.deepcopy(due)}
        if own is not None:
            u = own.live or (own.done[-1] if own.done else None)
            packet["own"] = {"speaking": own.speaking, "began_ms": u.began_ms if own.live is not None else None, "held": own.live is not None and own.live.held_from_ms is not None,
                             "said": [s.word for s in u.sounds if s.word] if u else [],
                             "said_until_ms": u.sounds[-1].end_ms if u and u.sounds else None}
        return packet


class Room:
    """Mouths and ears on one clock. ``step()`` runs one 100 ms sample and returns each observer's packet (or None if it never came)."""

    def __init__(self, voices: Iterable[str], observers: dict[str, Iterable[dict[str, Any]]]) -> None:
        self.mouths = {v: Mouth(v) for v in voices}
        self.ears = {o: Ears(o, f) for o, f in observers.items()}
        self.now = 0

    def step(self) -> dict[str, dict[str, Any] | None]:
        a, self.now = self.now, self.now + SAMPLE_MS
        made = {v: m.advance(self.now) for v, m in self.mouths.items()}
        active = {v: m.sounding(a, self.now) for v, m in self.mouths.items()}
        out = {}
        for o, ear in self.ears.items():
            own = self.mouths.get(o)
            sounds = sorted((s for ss in made.values() for s in ss), key=lambda s: (s.end_ms, s.start_ms, s.voice))
            out[o] = ear.sample(self.now, {v: on for v, on in active.items() if v != o}, sounds, own, active.get(o, False))
        return out


@dataclass
class Span:
    span_id: str
    revision: int
    voice: str | None
    heard_from_ms: int
    heard_to_ms: int
    words: tuple[str, ...]
    received_ms: int


@dataclass
class Heard:
    """What the observer has made of its packets so far. ``view()`` is a frozen copy: a later correction never changes an earlier one."""
    spans: dict[str, Span] = field(default_factory=dict)
    waiting: dict[str, dict[int, dict[str, Any]]] = field(default_factory=dict)       # revisions that came before the one they follow
    copies: dict[tuple[str, int], str] = field(default_factory=dict)                  # what was accepted, to tell a repeat from a conflict
    problems: list[dict[str, Any]] = field(default_factory=list)
    samples: list[tuple[int, dict[str | None, bool] | None]] = field(default_factory=list)   # (time, activity; None = could not hear)

    def receive(self, packet: dict[str, Any]) -> None:
        now = int(packet["delivered_ms"])
        if self.samples and now <= self.samples[-1][0]:
            self.problems.append({"at_ms": now, "what": "SAMPLE_OUT_OF_ORDER"})
            return
        valid = packet["coverage"] == "VALID"
        self.samples.append((now, {a["voice"]: bool(a["active"]) for a in packet["voice_activity"]} if valid else None))
        same: dict[tuple[str, int], set[str]] = {}
        for u in packet["updates"]:
            same.setdefault((u["span_id"], int(u["revision"])), set()).add(json.dumps(u, sort_keys=True))
        # Sorted, so the order of updates inside one packet decides nothing.
        for (span, rev), texts in sorted(same.items(), key=lambda kv: (len(kv[0][0]), kv[0])):
            known = self.copies.get((span, rev))
            if len(texts) > 1 or (known is not None and texts != {known}):
                self.problems.append({"at_ms": now, "what": "CONFLICTING_COPIES", "span_id": span, "revision": rev})
                continue                                        # neither new copy is believed; what was accepted before stands
            if known is not None:
                continue                                        # an exact repeat
            self.copies[(span, rev)] = next(iter(texts))
            self._take(json.loads(next(iter(texts))), now)

    def _take(self, u: dict[str, Any], now: int) -> None:
        span, rev = u["span_id"], int(u["revision"])
        have = self.spans[span].revision if span in self.spans else 0
        if rev <= have:
            self.problems.append({"at_ms": now, "what": "STALE_REVISION", "span_id": span, "revision": rev})
            return
        if rev > have + 1 or (rev == 1) != (u["op"] == "append"):
            self.waiting.setdefault(span, {})[rev] = u
            return
        words = () if u["op"] == "retract" else tuple(u["words"])
        self.spans[span] = Span(span, rev, u["voice"], int(u["heard_from_ms"]), int(u["heard_to_ms"]), words, now)
        after = self.waiting.get(span, {}).pop(rev + 1, None)
        if after is not None:
            self._take(after, now)

    # ---------- reading it ----------

    def words(self, voice: str | None, since_ms: int = 0) -> list[Span]:
        """The current words of a voice in the order they were said (never the order they arrived in)."""
        return sorted((s for s in self.spans.values() if s.voice == voice and s.words and s.heard_to_ms > since_ms),
                      key=lambda s: (s.heard_from_ms, len(s.span_id), s.span_id))

    def active(self, voice: str | None) -> bool | None:
        """Is this voice making sound? None when the last sample could not tell, or never came with a word about it."""
        return None if not self.samples or self.samples[-1][1] is None else self.samples[-1][1].get(voice, False)

    def quiet(self, voice: str | None) -> tuple[int, str]:
        """How long this voice has been *heard to be* quiet, and what ends that stretch: SOUND, a GAP in hearing, or the START.

        Only valid samples count. A lost or unusable sample ends the count: it is never evidence of quiet."""
        ms, later = 0, None
        for t, activity in reversed(self.samples):
            if later is not None and later - t > SAMPLE_MS:
                return ms, "GAP"
            if activity is None:
                return ms, "GAP"
            if activity.get(voice, False):
                return ms, "SOUND"
            ms, later = ms + SAMPLE_MS, t
        return ms, "START"

    def began(self, voice: str | None, pause_ms: int = 700) -> int | None:
        """When the voice's present stretch of sound began, bridging pauses shorter than ``pause_ms``. None if it was not heard."""
        start = last = None
        for t, activity in reversed(self.samples):
            if activity and activity.get(voice, False):
                if last is not None and last - t > pause_ms:
                    break
                start = last = t
        return None if start is None else start - SAMPLE_MS

    def view(self) -> tuple[Any, ...]:
        return tuple((s.span_id, s.revision, s.voice, s.heard_from_ms, s.heard_to_ms, s.words) for s in
                     sorted(self.spans.values(), key=lambda s: (len(s.span_id), s.span_id)))


def audit(packets: list[dict[str, Any]], sounds: list[Sound], names: dict[str, str]) -> list[str]:
    """Evaluator check: does any packet hold something its listener could not have had at that moment?

    ``sounds`` is what was really made; ``names`` is the observer's name for each voice. Words may be wrong (a hearing fault), but a
    span must lie over sound that had already ended, and no key may be one the evidence contract does not know."""
    problems = []
    ended = sorted((s.start_ms, s.end_ms, names.get(s.voice)) for s in sounds if s.word is not None)
    for p in packets:
        now = p["delivered_ms"]
        for k in sorted(set(p) - PACKET_KEYS):
            problems.append(f"{now} ms: unknown key {k!r}")
        for a in p["voice_activity"] or []:
            if set(a) != {"voice", "active"}:
                problems.append(f"{now} ms: voice activity with {sorted(set(a) - {'voice', 'active'})}")
            real = [s for s in sounds if names.get(s.voice) == a["voice"] and s.start_ms < now and s.end_ms > now - SAMPLE_MS]
            if a["voice"] is not None and a["active"] != bool(real):
                problems.append(f"{now} ms: {a['voice']} reported {'active' if a['active'] else 'quiet'}, and it was not")
        for u in p["updates"]:
            for k in sorted(set(u) - UPDATE_KEYS):
                problems.append(f"{now} ms: {u.get('span_id')}: unknown key {k!r}")
            if u["heard_to_ms"] > now:
                problems.append(f"{now} ms: {u['span_id']}: a word that ends at {u['heard_to_ms']} ms")
            if not any(a == u["heard_from_ms"] and b == u["heard_to_ms"] and (u["voice"] is None or v == u["voice"]) for a, b, v in ended):
                problems.append(f"{now} ms: {u['span_id']}: no whole word was said there")
            for w in u["words"]:
                if any(c in w for c in ".,?!;:—…"):
                    problems.append(f"{now} ms: {u['span_id']}: punctuation in {w!r}")
    return problems
