"""Was every delivered word the word that was said, there, by that voice, and in time? (D-206, D-207; Codex's review of #84)

``ears.audit`` asks whether a packet could have held something at that moment, and lets recognition mistakes through. So a *future word
laid over an old span* passed it. This check compares the text as well. Hearing faults are allowed only where they were declared.
"""

from __future__ import annotations

from typing import Any, Iterable

from range_service.speech.ears import SAMPLE_MS
from range_service.speech.source import Sound


def exact(packets: Iterable[dict[str, Any] | None], sounds: Iterable[Sound], names: dict[str, str], faults: Iterable[dict[str, Any]] = (),
          wait_ms: int = 0, until_ms: int | None = None, own: str | None = None) -> list[str]:
    """Problems, in order. ``wait_ms``: how long a delivery may be kept back by design (a batch). ``until_ms``: when given, every whole
    word that had to arrive by then must have. ``own``: the observer's own voice, heard only through a declared ECHO."""
    faults = list(faults)

    def fault(kind: str, s: Sound) -> dict[str, Any] | None:
        return next((f for f in faults if f["kind"] == kind and f.get("from_ms", 0) <= s.end_ms < f.get("to_ms", 10**12)
                     and f.get("voice") in (None, s.voice) and f.get("word") in (None, s.word)), None)

    said = {(s.start_ms, s.end_ms, s.voice): s for s in sounds if s.word is not None}
    out, first = [], {}
    spans: dict[str, Sound] = {}
    for p in packets:
        if p is None:
            continue
        now = p["delivered_ms"]
        for u in p["updates"]:
            where = f"{now} ms: {u['span_id']}"
            fits = [s for (a, b, v), s in said.items() if a == u["heard_from_ms"] and b == u["heard_to_ms"]
                    and (u["voice"] == names.get(v) or u["voice"] is None)]
            s = spans.get(u["span_id"]) or next((x for x in fits if x not in first or x.voice == own), None)
            if s is None:
                out.append(f"{where}: no such word was said there, or it was delivered already")
                continue
            wrong, late = fault("MISHEARD", s), fault("LATE", s)
            due = s.end_ms + (late["by_ms"] if late else 0)
            if s.voice == own:
                echo = next((f for f in faults if f["kind"] == "ECHO"), None)
                if echo is None:
                    out.append(f"{where}: the observer's own word, with no echo declared")
                    continue
                due += echo.get("by_ms", 200)
            elif u["voice"] is None and not fault("UNPLACED", s):
                out.append(f"{where}: a word without its voice, and no such fault declared")
            revision = int(u["revision"])
            if revision == 1:
                first[s], spans[u["span_id"]] = now, s
                want = list(wrong["as"]) if wrong else [s.word]
            else:
                want = list(wrong.get("fixed", [s.word])) if wrong and revision == 2 else None
                due += int(wrong.get("fixed_after_ms", 0)) if wrong else 0
            if u["words"] != want:
                out.append(f"{where}: {u['words']} where {want} was said")
            if now < due:
                out.append(f"{where}: {due - now} ms before it could be known")
            if now >= due + 2 * SAMPLE_MS + wait_ms and not any(f["kind"] in ("DROP", "UNUSABLE") for f in faults):
                out.append(f"{where}: {now - due} ms late, and no such fault declared")
    if until_ms is not None:
        out += [f"never delivered: the word at {s.start_ms} to {s.end_ms} ms" for s in said.values()
                if s not in first and s.voice != own and s.end_ms + wait_ms + SAMPLE_MS <= until_ms]
    return out
