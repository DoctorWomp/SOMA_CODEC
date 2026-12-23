"""Cards for a second, blind reading of a run's lines: what one observer had, and nothing else (D-204; SB-15's labels stay as they are).

EVALUATOR-LEVEL, and made so that the person who reads the cards is not. One card per line the observer heard. A card holds only what
that observer's own senses had delivered by the time a reply was due, and what it had itself said *before* the line: its reply to the
line would give away how some rule read it. People are "Person A", "Person B" in the order the observer first noticed them. A card never
holds a cast name, a label, an intended recipient, a scenario's comment, a reader's verdict, or a true pose.

The order is shuffled. The key (which card is which line) stays closed until the answers are complete and locked by their hash:
``compare`` refuses before that, and says so if an answer changed afterwards. Disagreement is the result, not an error: both readings
are shown side by side, and neither is edited.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
from typing import Any

DUE_MS = 4000                       # a reply is due this long after the line began (reads_v6)
WHOM = ("ME", "SOMEBODY_ELSE", "EVERYONE", "NOBODY", "CANNOT_TELL")
SURE = ("SETTLED", "LEANING", "OPEN")
HISTORY_MS = 45_000


def _where(o: dict[str, Any]) -> str:
    b = o.get("bearing_rad")
    if b is None:
        return "somewhere you cannot place"
    deg = math.degrees(math.remainder(float(b), math.tau))
    side = "straight ahead" if abs(deg) < 10 else f"{abs(round(deg / 5) * 5)} degrees to your {'left' if deg > 0 else 'right'}"
    side = "behind you" if abs(deg) > 150 else side
    return f"{o['range_m']:.1f} m away, {side}" if o.get("range_m") is not None else side


def cards(journal: list[dict[str, Any]], observer: str) -> list[dict[str, Any]]:
    """One per heard line, in the order heard: {"event_id", "heard_at_ms", "text"}. Built from ``observer``'s packets and own lines."""
    packets = [e["payload"] for e in journal if e["kind"] == "OBSERVATION_DELIVERED" and e["actor_id"] == observer]
    own = [(int(e["sim_time_ms"]), e["payload"]["text"]) for e in journal if e["kind"] == "SPEECH_EMITTED" and e["actor_id"] == observer]
    names: dict[str, str] = {}
    lines: list[dict[str, Any]] = []
    ends: dict[str, int] = {}
    for p in packets:
        for o in p["observations"]:
            t = o.get("track_id")
            if t is not None and t not in names:
                names[t] = f"Person {chr(ord('A') + len(names))}" if len(names) < 26 else f"Person {len(names) + 1}"
            if o["kind"] == "AUDIO_SPEECH" and all(x["event_id"] != o["event_id"] for x in lines):
                value = o.get("value") or {}
                lines.append({"event_id": o["event_id"], "ms": int(p["sim_time_ms"]), "onset": int(value.get("onset_ms") or p["sim_time_ms"]),
                              "who": names.get(t or "", "a voice you cannot see"), "words": str(value.get("text") or ""), "where": _where(o),
                              "channel": value.get("channel")})
            elif o["kind"] == "AUDIO_SPEECH_END":
                ends.setdefault(o["event_id"], int(p["sim_time_ms"]))
    out = []
    for ln in lines:
        until = ln["onset"] + DUE_MS

        def ago(ms: int, at: int = ln["ms"]) -> str:
            s = (at - ms) / 1000
            return f"{s:.1f} s before" if s > 0 else f"{-s:.1f} s after" if s < 0 else "at the same moment"
        now = max((p for p in packets if int(p["sim_time_ms"]) <= ln["ms"]), key=lambda p: int(p["sim_time_ms"]))
        seen = {names[o["track_id"]]: _where(o) for o in now["observations"] if o["kind"] == "VISUAL_PRESENCE" and o.get("track_id") in names
                and o.get("validity") in ("OBSERVED", "DEGRADED")}
        past = [(x["ms"], f'{x["who"]} ({x["where"]}): "{x["words"]}"') for x in lines
                if x is not ln and ln["ms"] - HISTORY_MS <= x["ms"] <= until]
        past += [(t, f'You: "{words}"') for t, words in own if ln["ms"] - HISTORY_MS <= t < ln["onset"]]
        gestures = {}
        for p in packets:
            for o in p["observations"]:
                if o["kind"] == "VISUAL_GESTURE" and ln["ms"] - HISTORY_MS <= int(p["sim_time_ms"]) <= until and o.get("track_id") in names:
                    gestures.setdefault((o.get("event_id"), o["track_id"]), (int(p["sim_time_ms"]),
                                        f'{names[o["track_id"]]} made a gesture: {str((o.get("value") or {}).get("gesture", "")).replace("_", " ").lower()}'))
        past += list(gestures.values())
        before = "\n".join(f"- {ago(t)}: {what}" for t, what in sorted(past) if t <= ln["ms"]) or "- nothing in the last 45 seconds"
        after = "\n".join(f"- {ago(t)}: {what}" for t, what in sorted(past) if t > ln["ms"]) or "- nothing"
        over = f"It ended {(ends[ln['event_id']] - ln['onset']) / 1000:.1f} s after it began." if ends.get(ln["event_id"], 10**9) <= until else \
            "You had not heard it end yet."
        out.append({"event_id": ln["event_id"], "heard_at_ms": ln["ms"], "text": (
            f"**What you heard**\n\n> {ln['who']}, {ln['where']}{', over the loudspeakers' if ln['channel'] == 'PA' else ''}: \"{ln['words']}\"\n\n{over}\n\n"
            f"**Who you could see then**\n\n" + ("\n".join(f"- {n}: {w}" for n, w in sorted(seen.items())) or "- nobody")
            + f"\n\n**Before it**\n\n{before}\n\n**In the {DUE_MS // 1000} seconds you had to answer**\n\n{after}\n")})
    return out


def shuffled(rows: list[dict[str, Any]], seed: int) -> list[dict[str, Any]]:
    order = list(rows)
    random.Random(seed).shuffle(order)
    return [{"card": i + 1, **r} for i, r in enumerate(order)]


def answer_problems(answers: dict[str, Any], count: int) -> list[str]:
    got = answers.get("answers") or {}
    out = [f"card {i}: not answered" for i in range(1, count + 1) if str(i) not in got]
    for k, a in got.items():
        if not k.isdigit() or not 1 <= int(k) <= count:
            out.append(f"card {k}: no such card")
        elif a.get("whom") not in WHOM or a.get("sure") not in SURE:
            out.append(f"card {k}: whom is one of {', '.join(WHOM)}; sure is one of {', '.join(SURE)}")
        elif (a["whom"] == "CANNOT_TELL") != (a["sure"] == "OPEN"):
            out.append(f"card {k}: CANNOT_TELL goes with OPEN, and only with it")
    return out


def digest(answers: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(answers.get("answers") or {}, sort_keys=True).encode()).hexdigest()


_SAME = {"TO_ME": "ME", "TO_OTHER": "SOMEBODY_ELSE", "TO_GROUP": "EVERYONE", "NOT_A_BID": "NOBODY"}


def compare(key: list[dict[str, Any]], answers: dict[str, Any], labels: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Both readings, side by side. ``labels``: utterance_labels' rows. Intent (what the speaker meant) and what the observer could
    tell are two questions: a reader who cannot tell does not contradict the author's intent, only a CLEAR ambiguity label."""
    by_event = {r["event_id"]: r for r in labels}
    out = []
    for k in sorted(key, key=lambda r: r["heard_at_ms"]):
        a, lab = answers["answers"][str(k["card"])], by_event.get(k["event_id"], {})
        intent = _SAME.get(str(lab.get("intent")))
        could = None if lab.get("ambiguity") is None else ("CLEAR" if a["sure"] != "OPEN" else "AMBIGUOUS") == lab["ambiguity"]
        out.append({"card": k["card"], "heard_at_ms": k["heard_at_ms"], "line_id": lab.get("line_id"), "author_intent": intent, "author_ambiguity": lab.get("ambiguity"),
                    "reader_whom": a["whom"], "reader_sure": a["sure"],
                    "intent": "UNLABELLED" if intent is None else "READER_CANNOT_TELL" if a["sure"] == "OPEN" else "AGREE" if intent == a["whom"] else "DISAGREE",
                    "what_could_be_told": "UNLABELLED" if could is None else "AGREE" if could else "DISAGREE"})
    return out
