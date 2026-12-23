"""CT-0A: what one observer heard and did, on one time axis, from a recording that already exists (read only; D-205).

It reads the packets that reached the observer, its own requests and their results. It never opens another observer's packets, the
journal's truth or a scenario's labels, and it changes nothing.

**Two things in today's recordings are not what they look like, and every row says so:**

- ``LEGACY_FULL_TEXT``: the host delivers a line's *whole* text with its first sound. No row can say when a word was heard.
- ``HOST_ESTIMATE``: a line's end is the host's sum (70 ms a character, at least 1 s), not a measured end. On the oracle arm no end
  is delivered at all (``NOT_REPORTED``).

No word timing is made up here. Giving an old recording word times would be a new, synthetic condition with its own name.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

MS_PER_CHAR, SHORTEST_MS, TICK_HZ = 70, 1000, 60


def _read(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


class NoRecording(ValueError):
    pass


def observers(run: Path) -> list[str]:
    return sorted({m["payload"]["observer_id"] for m in _read(run / "sidecar" / "sidecar_received.jsonl") if m["type"] == "world.observation"})


def timeline(run: Path, observer: str, words: bool = False) -> dict[str, Any]:
    received = _read(run / "sidecar" / "sidecar_received.jsonl")
    packets = [m["payload"] for m in received if m["type"] == "world.observation" and m["payload"]["observer_id"] == observer]
    if not packets:
        raise NoRecording(f"no packets for {observer!r} in {run} (it has: {', '.join(observers(run)) or 'none'})")
    hello = next((m["payload"] for m in received if m["type"] == "link.hello"), {})
    period = 1000 // int(hello.get("sample_hz") or 10)
    packets.sort(key=lambda p: p["sim_time_ms"])
    sent = [m for m in _read(run / "sidecar" / "sidecar_sent.jsonl")
            if m["type"] == "agent.action_request" and m["payload"]["agent_id"] == observer]
    results = {r["action_request_id"]: r for r in _read(run / "sidecar" / "sidecar_results.jsonl") if r["agent_id"] == observer}

    heard: dict[tuple[str, int], dict[str, Any]] = {}
    for p in packets:
        now = int(p["sim_time_ms"])
        for o in p["observations"]:
            if o["kind"] not in ("AUDIO_SPEECH", "AUDIO_SPEECH_END"):
                continue
            v = o.get("value") or {}
            onset = v.get("onset_ms")
            key = (str(o["event_id"]), int(onset) if onset is not None else -1)            # an echo of a line has its own onset
            if o["kind"] == "AUDIO_SPEECH_END":
                if key in heard:
                    heard[key] |= {"end_ms": now, "end_source": "HOST_ESTIMATE"}
                continue
            text = v.get("text") or ""
            row = {"event": o["event_id"], "voice": o.get("track_id"), "voice_reason": o.get("validity_reason"),
                   "onset_ms": int(onset) if onset is not None else now, "onset_source": "REPORTED" if onset is not None else "FIRST_DELIVERY",
                   "text_ms": now, "text_access": "LEGACY_FULL_TEXT", "chars": len(text), "words": len(text.split()),
                   "end_ms": None, "end_source": "NOT_REPORTED"}
            if words:
                row["text"] = text
            heard.setdefault(key, row)
    lines = sorted(heard.values(), key=lambda r: (r["onset_ms"], str(r["event"])))
    for r in lines:
        r["text_early_ms"] = None if r["end_ms"] is None else r["end_ms"] - r["text_ms"]

    own = []
    for m in sent:
        p, res = m["payload"], results.get(m["payload"]["action_request_id"])
        row = {"request": p["action_request_id"], "action": p["action"], "proposed_ms": int(m["sim_time_ms"]),
               "outcome": "NO_RESULT" if res is None else ("EXECUTED" if res["executed"] else "REFUSED"),
               "reason": None if res is None else res["reason_code"],
               "resolved_ms": None if res is None else int(res["resolved_at_tick_id"]) * 1000 // TICK_HZ}
        if p["action"] == "SPEAK":
            text = str((p.get("args") or {}).get("text") or "")
            row |= {"chars": len(text), "words": len(text.split())}
            if row["outcome"] == "EXECUTED":
                row |= {"end_ms": row["resolved_ms"] + max(SHORTEST_MS, MS_PER_CHAR * len(text)), "end_source": "HOST_ESTIMATE"}
            if words:
                row["text"] = text
        own.append(row)

    times = [int(p["sim_time_ms"]) for p in packets]
    gaps = [{"from_ms": a, "to_ms": b, "lost_samples": (b - a) // period - 1} for a, b in zip(times, times[1:]) if b - a > period]

    spoken = ([{"who": r["voice"], "a": r["onset_ms"], "b": r["end_ms"], "id": r["event"]} for r in lines if r["end_ms"] is not None]
              + [{"who": "self", "a": r["resolved_ms"], "b": r["end_ms"], "id": r["request"]} for r in own if r.get("end_ms")])
    spoken.sort(key=lambda s: (s["a"], str(s["id"])))
    overlaps = [{"first": s["id"], "second": t["id"], "from_ms": t["a"], "to_ms": min(s["b"], t["b"]), "own": "self" in (s["who"], t["who"]),
                 "ends": "HOST_ESTIMATE"} for i, s in enumerate(spoken) for t in spoken[i + 1:] if t["a"] < s["b"]]
    ended = [r for r in lines if r["text_early_ms"] is not None]
    over = [r for r in own if r.get("end_ms") and any(h["onset_ms"] <= r["resolved_ms"] < h["end_ms"] for h in ended)]
    said = [r for r in own if r["action"] == "SPEAK" and r["outcome"] == "EXECUTED"]
    counts: dict[str, int] = {}
    for r in own:
        counts[r["outcome"]] = counts.get(r["outcome"], 0) + 1
    return {"observer": observer, "sample_ms": period, "from_ms": times[0], "to_ms": times[-1], "packets": len(packets),
            "heard": lines, "own": own, "coverage_gaps": gaps, "overlaps": overlaps,
            "summary": {"lines_heard": len(lines), "with_an_end": len(ended), "unplaced": sum(r["voice"] is None for r in lines),
                        "whole_text_early_ms": {"least": min((r["text_early_ms"] for r in ended), default=None),
                                                "most": max((r["text_early_ms"] for r in ended), default=None)},
                        "own_actions": dict(sorted(counts.items())), "own_lines": len(said),
                        "own_lines_begun_before_a_heard_line_ended": None if not ended else len(over),
                        "lost_samples": sum(g["lost_samples"] for g in gaps), "overlaps": len(overlaps)},
            "notes": ["LEGACY_FULL_TEXT: the whole line arrived with its first sound; when each word was said is unknown.",
                      "HOST_ESTIMATE: 70 ms a character, at least 1 s; not a measured end.",
                      "An overlap of estimated ends is an estimate too."]}


def _names(tl: dict[str, Any]) -> dict[str | None, str]:
    voices = list(dict.fromkeys(r["voice"] for r in tl["heard"]))
    return {v: "a voice it could not place" if v is None else f"voice {i}" for i, v in enumerate([v for v in voices if v] + [None], 1)}


def as_text(tl: dict[str, Any]) -> str:
    name = _names(tl)
    rows: list[tuple[int, str]] = []
    for r in tl["heard"]:
        end = f"end reported at {r['end_ms'] / 1000:.1f} s (estimate)" if r["end_ms"] is not None else "no end reported"
        early = "" if r["text_early_ms"] is None else f"; its whole text came {r['text_early_ms'] / 1000:.1f} s before that"
        rows.append((r["onset_ms"], f"heard  {name[r['voice']]}: {r['text'] if 'text' in r else str(r['words']) + ' words'}; {end}{early}"))
    for r in tl["own"]:
        if r["action"] in ("LOOK_AT", "WAIT") and r["outcome"] == "EXECUTED":
            continue
        what = r["action"] + (f" {r['text'] if 'text' in r else str(r['words']) + ' words'}" if r["action"] == "SPEAK" else "")
        rows.append((r["proposed_ms"], f"own    {what}: {r['outcome'].lower()}" + (f" ({r['reason']})" if r["outcome"] == "REFUSED" else "")))
    for g in tl["coverage_gaps"]:
        rows.append((g["from_ms"], f"gap    no packet for {g['lost_samples']} samples: nothing is known here, and it was not quiet"))
    for o in tl["overlaps"]:
        rows.append((o["from_ms"], f"over   two lines at once until {o['to_ms'] / 1000:.1f} s" + (", one its own" if o["own"] else "") + " (estimate)"))
    out = [f"{tl['observer']}, {tl['from_ms'] / 1000:.1f} to {tl['to_ms'] / 1000:.1f} s, {tl['packets']} packets"]
    out += [f"{t / 1000:7.1f} s  {line}" for t, line in sorted(rows, key=lambda r: r[0])]
    return "\n".join(out + [""] + [f"{k}: {v}" for k, v in tl["summary"].items()] + [""] + tl["notes"])


def as_page(tl: dict[str, Any], title: str) -> dict[str, Any]:
    """The same rows as lanes for ``score_page``."""
    name = _names(tl)
    lanes: dict[str, dict[str, Any]] = {}
    for r in tl["heard"]:
        lane = lanes.setdefault(name[r["voice"]], {"name": name[r["voice"]], "marks": []})
        lane["marks"].append({"a": r["onset_ms"], "b": r["end_ms"] or r["onset_ms"] + 300, "kind": "legacy",
                              "label": r.get("text") or f"{r['words']} words",
                              "tip": "whole text at the first sound; the end is " + ("an estimate" if r["end_ms"] else "not reported")})
    mine, acts = [], []
    for r in tl["own"]:
        if r.get("end_ms"):
            mine.append({"a": r["resolved_ms"], "b": r["end_ms"], "kind": "own", "label": r.get("text") or f"{r['words']} words", "tip": "its own line; the end is an estimate"})
        elif r["outcome"] != "EXECUTED" or r["action"] not in ("LOOK_AT", "WAIT"):
            acts.append({"a": r["proposed_ms"], "b": r["proposed_ms"] + 250, "kind": "act" if r["outcome"] == "EXECUTED" else "refused",
                         "label": r["action"], "tip": f"{r['outcome'].lower()} {r['reason'] or ''}"})
    out = list(lanes.values()) + [{"name": f"{tl['observer']} speaks", "marks": mine}, {"name": "its other actions", "marks": acts}]
    if tl["coverage_gaps"]:
        out.append({"name": "no packets", "marks": [{"a": g["from_ms"], "b": g["to_ms"], "kind": "gap", "label": "unknown", "tip": "nothing arrived"} for g in tl["coverage_gaps"]]})
    return {"title": title, "about": "A recording from before speech took time. " + " ".join(tl["notes"]), "until_ms": tl["to_ms"], "lanes": out}
