"""G5b Part D: conversational continuity with an established partner, opt-in (D-164).

On the honest arm A0 a heard line's words reach the next decision only (D-140), so Robot R loses its
partner's words one decision later. The named condition ``--continuity partner`` keeps a **short-lived
turn** for an established partner in the same interaction; ``--continuity off`` (the default, the
control) is G5a's one-decision A0, unchanged.

Two things stay separate (the review, §4): **counting an exchange** (D-139: a line from the partner while
Robot R faces them; unchanged here) and **keeping the words** (this module). A line's words are kept only
when all of these hold at the moment it is heard:

- **the active partner track**: it came from the conversation partner's own track (never a voice it could
  not place, never a track held as ``possibly_same_as`` another);
- **present orientation**: Robot R faces them now (within 60 degrees, D-139's test);
- **a recent exchange**: Robot R spoke to them, or they counted as an exchange, within ``recent_ms``;
- **no competing speaker**: no line from anyone else within ``competing_ms`` before it in the same
  packet window (who it was for stays open; the senses do not say, D-137).

Otherwise the words reach the next decision only, as on A0 today. Facing someone alone never keeps their
words. Ambiguity is held open: a failed condition is recorded with its reason, never guessed past. The
evaluator's addressee is never read.

What is kept is the minimum: the source track, the words, why they were kept (the uncertainty: "partner,
facing, no one else speaking"), the situation (partner and conversation start), and an expiry. The store
is cleared at a partner change, an uncertain identity (the partner's track lost or re-associated), the
end of the interaction, or the timeout. Kept words are never memory, never an episode card, and never
told to anyone (the prompt says so); they appear on the DECISION line, labelled, until they are cleared.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

DEFAULTS = {"ttl_ms": 20000, "recent_ms": 10000, "competing_ms": 3000, "max_lines": 3}


@dataclass
class Kept:
    track: str
    text: str
    at_ms: int
    expires_ms: int
    situation: dict[str, Any]
    why: str = "your conversation partner, you were facing them, no one else speaking; whether they faced you is not known"


@dataclass
class Continuity:
    """One agent's short-lived turns. ``enabled`` False (the control) keeps nothing."""

    enabled: bool = False
    cfg: dict[str, Any] = field(default_factory=lambda: dict(DEFAULTS))
    kept: list[Kept] = field(default_factory=list)
    log: list[dict[str, Any]] = field(default_factory=list)       # decisions to keep or not, and clears (evaluator)
    _others_ms: list[tuple[str | None, int]] = field(default_factory=list)

    def consider(self, line: dict[str, Any], *, partner: str | None, facing: bool, last_exchange_ms: int | None,
                 since_ms: int | None, possibly_same: bool, now_ms: int, simultaneous: list[Any] = ()) -> bool:
        """Keep this heard line's words? Records the answer and its reason either way. ``simultaneous``: the
        sources of every other line heard in the same packet (a track, or a voice it could not place), so
        the answer never depends on the order the packet lists them in (the Windows review, D-168)."""
        speaker = line.get("track_id")
        if not self.enabled:
            return False
        competing = [s for s, t in self._others_ms if s != speaker and now_ms - t <= self.cfg["competing_ms"]] + \
            [s for s in simultaneous if s != speaker or s is None]
        reason = None
        if partner is None or speaker is None or speaker != partner:
            reason = "NOT_THE_PARTNER"
        elif possibly_same:
            reason = "IDENTITY_UNCERTAIN"
        elif not facing:
            reason = "NOT_FACING"
        elif last_exchange_ms is None or now_ms - last_exchange_ms > self.cfg["recent_ms"]:
            reason = "NO_RECENT_EXCHANGE"
        elif competing:
            reason = "COMPETING_SPEAKER"
        self.log.append({"event": "KEEP" if reason is None else "NOT_KEPT", "at_ms": now_ms, "track": speaker,
                         "reason": reason})
        if reason is not None:
            return False
        self.kept.append(Kept(speaker, line["text"], now_ms, now_ms + self.cfg["ttl_ms"],
                              {"partner": partner, "conversation_since_ms": since_ms}))
        del self.kept[:-self.cfg["max_lines"]]
        return True

    def heard(self, sources: list[Any], now_ms: int) -> None:
        """After a packet's lines were all considered: they are recent speech for the next packets."""
        if not self.enabled:
            return
        self._others_ms = [(s, t) for s, t in self._others_ms if now_ms - t <= self.cfg["competing_ms"]] + \
            [(s, now_ms) for s in sources]

    def clear(self, why: str, now_ms: int) -> None:
        if self.kept:
            self.log.append({"event": "CLEARED", "at_ms": now_ms, "reason": why, "lines": len(self.kept)})
        self.kept = []

    def expire(self, now_ms: int) -> None:
        if any(k.expires_ms <= now_ms for k in self.kept):
            self.log.append({"event": "CLEARED", "at_ms": now_ms, "reason": "TIMEOUT",
                             "lines": sum(1 for k in self.kept if k.expires_ms <= now_ms)})
        self.kept = [k for k in self.kept if k.expires_ms > now_ms]

    def lines(self, now_ms: int, exclude_at: set[int] | None = None) -> list[str]:
        """The kept turns for a prompt, each with its source, why it was kept and when it expires."""
        self.expire(now_ms)
        out = []
        for k in self.kept:
            if exclude_at and k.at_ms in exclude_at:
                continue
            out.append(f'{k.track} ({k.why}; {(now_ms - k.at_ms) // 1000}s ago; kept until {k.expires_ms // 1000}s '
                       f'or this conversation ends): "{k.text}"')
        return out
