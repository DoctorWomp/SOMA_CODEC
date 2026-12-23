"""A mouth that cannot rewrite what it has already said (D-206 amended after Codex's review of #84).

``source.Mouth`` is part of GC-01's frozen protocol files and stays as it is. This one adds a rule about time: sound that was made
stays made. An order stamped earlier than the sound already played is carried out now, at the first boundary still open, and both
times are kept (``overdue``). Time itself can only go forward.
"""

from __future__ import annotations

from typing import Any, Iterable

from . import ears, source
from .source import Plan, Sound, next_tick_ms


class Mouth(source.Mouth):
    def __init__(self, voice: str) -> None:
        super().__init__(voice)
        self.overdue: list[dict[str, Any]] = []

    def _when(self, at_ms: int) -> int:
        return max(at_ms, self.now)

    def _note(self, order: str, at_ms: int, done: bool) -> None:
        if done and at_ms < self.now:
            self.overdue.append({"order": order, "asked_ms": at_ms, "done_ms": next_tick_ms(self.now)})

    def say(self, p: Plan, at_ms: int) -> int | None:
        g = super().say(p, self._when(at_ms))
        self._note("SAY", at_ms, g is not None)
        return g

    def cut(self, at_ms: int, generation: int) -> bool:
        done = super().cut(self._when(at_ms), generation)
        self._note("CUT", at_ms, done)
        return done

    def hold(self, at_ms: int, generation: int) -> int | None:
        stop = super().hold(self._when(at_ms), generation)
        self._note("HOLD", at_ms, stop is not None)
        return stop

    def resume(self, at_ms: int, generation: int) -> bool:
        done = super().resume(self._when(at_ms), generation)
        self._note("RESUME", at_ms, done)
        return done

    def advance(self, now_ms: int) -> list[Sound]:
        if now_ms < self.now:
            raise ValueError(f"{self.voice}: time cannot go back from {self.now} to {now_ms} ms")
        return super().advance(now_ms)


class Room(ears.Room):
    """``ears.Room`` with mouths that keep their own past."""

    def __init__(self, voices: Iterable[str], observers: dict[str, Iterable[dict[str, Any]]]) -> None:
        super().__init__(voices, observers)
        self.mouths = {v: Mouth(v) for v in self.mouths}
