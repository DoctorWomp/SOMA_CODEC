"""What GC-01's predeclared rule can and cannot tell, worked out without a reader or a case (D-207). Not part of the frozen protocol.

A made-up reader says ``use`` whenever it has the last words, which point the right way in a share ``right`` of cuts; without them it
says one half. Only the cuts whose words differ can gain anything.
"""

from __future__ import annotations

import random
from typing import Any

from . import gc01


def cuts_that_can_differ() -> list[int]:
    """Where, in ms after a whole second, Y's last sound frame may end for STREAM and BATCH to hold different last words."""
    return [e for e in range(0, gc01.GRID_MS, 100) if not any(e <= g <= e + gc01.QUIET_MS for g in (0, gc01.GRID_MS))]


def verdicts(right: float, use: float, families: int, share: float = 0.5, episodes: int = 4, trials: int = 300, resamples: int = 600, seed: int = 7) -> dict[str, Any]:
    rng = random.Random(seed)
    says = {"USEFUL_ADVANTAGE": 0, "RULED_OUT": 0, "INCONCLUSIVE": 0}
    true = share * (0.25 - right * (1 - use) ** 2 - (1 - right) * use ** 2)
    above = 0
    for _ in range(trials):
        gains = [sum(0.25 - ((1 - use) ** 2 if rng.random() < right else use ** 2) for _ in range(episodes) if rng.random() < share) / episodes
                 for _ in range(families)]
        lo, hi = gc01.bounds(gains, resamples, rng.randrange(10**9))
        v = gc01.decide(lo, hi)
        says["RULED_OUT" if "RULED_OUT" in v else v] += 1
        above += lo > true
    return {"right": right, "use": use, "families": families, "true_gain": round(true, 4), **{k: round(v / trials, 2) for k, v in says.items()},
            "lower_bound_too_high": round(above / trials, 3)}


def table() -> list[dict[str, Any]]:
    return [verdicts(r, u, n) for r, u in ((0.5, 0.5), (0.5, 0.8), (0.6, 0.6), (0.7, 0.7), (0.8, 0.8), (0.9, 0.9)) for n in (24, 60)]
