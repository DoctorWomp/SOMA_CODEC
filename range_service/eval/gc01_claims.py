"""What it takes to say "words as they are said help" (D-207, amended after Codex's review of #84). Version 2 of the *claim*, not of
the experiment: the frozen protocol, its verdict and every earlier result stay as they are, and are printed beside this.

The registered rule compares STREAM with BATCH. That can favour STREAM for a reason that has nothing to do with words: ``Delayed``, below,
reads no word at all, only that an update came late, and wins by 0.25. So a claim needs three things, all on the same family draws:

1. the registered gain: BATCH minus STREAM, lower bound above 0.02;
2. words beat timing: TIMING minus STREAM, lower bound above 0;
3. *these* words beat any words: the same reader on the same packets with every word masked, minus STREAM, lower bound above 0.

And every delivered word must be the one that was said (``speech_audit.exact``). A claim is still only about the reader and cases at hand.
"""

from __future__ import annotations

import math
from typing import Any, Callable

from . import gc01
from .speech_audit import exact

VERSION, MASK = "gc01_claims_v2", "x"


class Masked:
    """A reader that gets everything but the words: how many, whose, when said and when delivered stay as they were."""

    def __init__(self, inner: gc01.Reader) -> None:
        self.inner = inner

    def reset(self, identity: dict[str, str]) -> None:
        self.inner.reset(identity)

    def observe(self, packet: dict[str, Any]) -> float:
        for u in packet["updates"]:
            u["words"] = [MASK for _ in u["words"]]
        return self.inner.observe(packet)


class Delayed:
    """The negative control, from Codex's review: it looks for a late update and never at a word."""

    def reset(self, identity: dict[str, str]) -> None:
        self.late = False

    def observe(self, packet: dict[str, Any]) -> float:
        self.late |= any(u["heard_to_ms"] < packet["delivered_ms"] - 100 for u in packet["updates"])
        return 1.0 if self.late else 0.5


def by_family(episodes: list[dict[str, Any]], arm: str, make: Callable[[], gc01.Reader]) -> list[float] | None:
    """Mean loss in each family, families in order of name. None when any forecast is missing."""
    rows: dict[str, list[float]] = {}
    for ep in episodes:
        p = gc01.forecast(ep, arm, make())["p"]
        if p is None:
            return None
        rows.setdefault(ep["family"], []).append((p - gc01.question(ep)[1]) ** 2)
    return [math.fsum(v) / len(v) for _, v in sorted(rows.items())]


def wording(episodes: list[dict[str, Any]]) -> list[str]:
    out = []
    for ep in episodes:
        for arm, wait in (("STREAM", 0), ("BATCH", gc01.GRID_MS)):
            ps, names = gc01.packets(ep, arm)
            out += [f"{ep['id']} {arm}: {x}" for x in exact(ps, gc01.sounds(ep), names, wait_ms=wait, until_ms=ep["until_ms"])]
    return out


def claim(episodes: list[dict[str, Any]], make: Callable[[], gc01.Reader]) -> dict[str, Any]:
    registered = gc01.evaluate(episodes, make)
    loss = {"STREAM": by_family(episodes, "STREAM", make), "BATCH": by_family(episodes, "BATCH", make), "TIMING": by_family(episodes, "TIMING", make),
            "MASKED": by_family(episodes, "STREAM", lambda: Masked(make()))}
    contrasts = {}
    for name in ("BATCH", "TIMING", "MASKED"):
        if loss[name] is None or loss["STREAM"] is None:
            contrasts[name] = None
            continue
        gains = [a - b for a, b in zip(loss[name], loss["STREAM"])]
        lo, hi = gc01.bounds(gains)                                          # one seed and one number of families: the same draws each time
        contrasts[name] = {"mean": math.fsum(gains) / len(gains), "lower": lo, "upper": hi}
    wrong = wording(episodes)
    not_met = [why for why, bad in (
        ("REGISTERED_GAIN", registered["verdict"] != "USEFUL_ADVANTAGE"),
        ("WORDS_BEAT_TIMING", contrasts["TIMING"] is None or contrasts["TIMING"]["lower"] <= 0),
        ("THESE_WORDS_BEAT_MASKED_ONES", contrasts["MASKED"] is None or contrasts["MASKED"]["lower"] <= 0),
        ("DELIVERED_WORDS_ARE_THE_SPOKEN_ONES", bool(wrong))) if bad]
    return {"version": VERSION, "registered_verdict": registered["verdict"], "claim": "NO_CLAIM" if not_met else "WORDS_AS_SAID_HELP_THIS_READER",
            "not_met": not_met, "mean_loss": {k: None if v is None else math.fsum(v) / len(v) for k, v in loss.items()},
            "minus_stream": contrasts, "wrong_words": len(wrong)}
