"""The first test reader for GC-01 (D-207), written after the protocol and the cases were frozen: a simple, fixed rule on the last word.

A line that stops on a word which usually has another one after it ("the", "by", "because", "um") probably goes on. That is all it
knows. Its three probabilities are round numbers set before its first run and not adjusted since. Its author had also written the
cases, so its result says that the harness works and nothing about how people talk.
"""

from __future__ import annotations

from typing import Any

from range_service.speech.ears import SAMPLE_MS, Heard

GOES_ON, ENDS, CANNOT_TELL = 0.7, 0.3, 0.5
OPEN = frozenset("""a an the my your his her its our their this that these those some any every no
    about above across after against along around at before behind below beside between by down for from in inside into near next of off on onto
    out outside over past through to toward under until up upon with without
    and but or so because if when while where who which whose what than as
    is are was were am be been do does did have has had can could will would should shall may might must
    i we they he she um uh er hmm like very really""".split())


class LastWord:
    """``observe`` gives the chance that the voice it was asked about makes sound again soon."""

    notices_it_is_behind = True

    def reset(self, identity: dict[str, str]) -> None:
        self.about = identity["about"]
        self.heard = Heard()

    def observe(self, packet: dict[str, Any]) -> float:
        self.heard.receive(packet)
        words = self.heard.words(self.about)
        if not words:
            return CANNOT_TELL
        if self.notices_it_is_behind:
            sound_until = max((t for t, on in self.heard.samples if on and on.get(self.about)), default=0)
            if words[-1].heard_to_ms <= sound_until - SAMPLE_MS:
                return CANNOT_TELL                                            # it made sound after the last word this reader has
        return GOES_ON if words[-1].words[-1].lower() in OPEN else ENDS


class LastWordNaive(LastWord):
    """The same rule without that check: it takes the newest word it has for the last one said. Shown beside it, never instead."""

    notices_it_is_behind = False


class Half:
    """A constant one half: the smoke test."""

    def reset(self, identity: dict[str, str]) -> None:
        pass

    def observe(self, packet: dict[str, Any]) -> float:
        return CANNOT_TELL
