"""The public development cases for GC-01 (D-207). ``python -m range_service.eval.gc01_cases`` writes the fixtures; it was run before
any reader existed, and they are frozen.

**What these cases can show is what I put in them.** In ``typical`` a line that stops mid-phrase goes on, and a finished one ends, in
three episodes of four, because I wrote it so. In ``balanced`` each ending is followed by both outcomes equally often, so words cannot
help anybody there. A reader that "wins" on the second set would show a fault in the harness.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from range_service.speech.source import Pace, plan

FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "gc01"

# (name, how it begins, a mid-phrase stop, a finished ending, what follows the stop, what follows the ending)
FAMILIES = (
    ("entrance", "I left my bag over", "by the", "by the entrance", "coffee stand I think", "or maybe upstairs"),
    ("badge", "Do I need to show", "my", "my badge", "badge at the door", "or is my name enough"),
    ("talk", "We came to hear", "the talk about", "the talk", "underwater robots", "the one at three"),
    ("friend", "I'm waiting for a friend", "who", "here", "is always late", "she is always late"),
    ("map", "Could you show me", "where the", "a map", "quiet room is", "of the upper floor"),
    ("lunch", "They stop serving lunch", "at", "soon", "two I believe", "so we should hurry"),
    ("ramp", "She can't take the stairs", "because", "today", "her knee hurts", "is there a ramp"),
    ("photo", "Is it all right", "if I", "to take photos", "take a photo of you", "without the flash"),
    ("train", "Our train leaves", "in about", "tonight", "forty minutes", "at a quarter past nine"),
    ("charger", "My phone is almost", "um", "dead", "out of battery", "do you have a charger"),
    ("booth", "The booth we want is", "next to", "closed", "the big screen", "is there another one"),
    ("noise", "It's a little loud", "so", "in here", "could you speak up", "can we step outside"),
)
BALANCED = (
    ("water", "Is there anywhere", "to get", "to sit", "some water", "for a few minutes"),
    ("ticket", "I bought my ticket", "from the", "online", "machine outside", "but it never arrived"),
    ("child", "My daughter wants", "to see the", "to go home", "dancing robot", "she is tired"),
    ("coat", "Can I leave", "my", "my coat", "coat somewhere", "and my umbrella"),
    ("queue", "Is this the line", "for", "to get in", "the docking demo", "or the way out"),
    ("wifi", "The wifi keeps", "uh", "dropping", "asking for a code", "every few minutes"),
)
#            (stops mid-phrase?, ms of quiet before going on; None: never)
TYPICAL_A = ((True, 700), (True, 1000), (False, None), (True, None))      # the last one is the exception
TYPICAL_B = ((True, 600), (False, None), (False, 2300), (False, 900))     # 2,300 ms is too late to count
EVEN = ((True, 800), (True, None), (False, 800), (False, None))


def episode(family: str, row: tuple[str, ...], k: int, stops: bool, rest_ms: int | None, begins_ms: int, pace: Pace, seed: int,
            other: bool) -> dict[str, Any]:
    _, start, stop, end, after_stop, after_end = row
    text = f"{start} {stop if stops else end}"
    if rest_ms is not None:
        text += f" [{rest_ms}] {after_stop if stops else after_end}"
    words = [[w.text, begins_ms + w.start_ms, begins_ms + w.end_ms] for w in plan(text, pace, seed).words]
    voices = {"Y": words}
    if other:                                                              # somebody else talks through the pause
        first = plan(f"{start} {stop if stops else end}", pace, seed).length_ms
        voices["Z"] = [[w.text, begins_ms + first - 300 + w.start_ms, begins_ms + first - 300 + w.end_ms] for w in plan("we should go and look upstairs", pace, seed + 1).words]
    end_ms = max(w[2] for ws in voices.values() for w in ws)
    return {"id": f"{family}/{k + 1}", "family": family, "until_ms": (max(end_ms, words[-1][2] + 1800) // 100 + 2) * 100, "voices": voices}


def build() -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name, rows, pattern in (("typical", FAMILIES, None), ("balanced", BALANCED, EVEN)):
        eps = []
        for i, row in enumerate(rows):
            for k, (stops, rest) in enumerate(pattern or (TYPICAL_A if i % 2 == 0 else TYPICAL_B)):
                # Where a line begins decides whether a batch boundary falls in its pause. It is set by position alone.
                eps.append(episode(row[0], row, k, stops, rest, 200 + (i * 370 + k * 230) % 1000, Pace(ms_per_char=(55.0, 62.0, 70.0)[i % 3]), i,
                                   other=i % 4 == 3))
        out[name] = {"episodes": eps}
    return out


if __name__ == "__main__":
    FIXTURES.mkdir(parents=True, exist_ok=True)
    for name, made in build().items():
        rows = ",\n".join(json.dumps(ep, ensure_ascii=False) for ep in made["episodes"])
        (FIXTURES / f"public_{name}_v1.json").write_text('{"episodes": [\n' + rows + "\n]}\n", encoding="utf-8", newline="\n")
