"""GC-01, the unfinished thought: does getting words as they are said help to foresee that a pause is not the end? (D-207)

**FROZEN before any reader was written.** ``tests/fixtures/gc01/freeze.json`` holds the fingerprints. The rules are Codex's build
order (2026-12-23), §4, unchanged; what I would do differently is written in docs/gates/G5_CT0A_SPEECH0.md §3 and changes nothing here.

**The question.** Voice Y falls quiet. After 400 ms of valid, observed quiet, how likely is Y to make sound again in the next 1,200 ms?

**The arms** get the same clock, sound, names and history. Only when words become available differs:

- ``STREAM``: a word in the first 100 ms packet at or after its end;
- ``BATCH``: the same words, kept back until the next whole second of the run, or until that voice was heard quiet for 800 ms;
- ``TIMING``: no words (a diagnostic);
- ``LEGACY``: a voice's whole text with its first sound, as today's world does it. It knows the future, so it is the leak that the
  audit has to catch, and it is never compared for a verdict.

A word that ends exactly on a tick is in that tick's packet, and a batch leaves with everything due by then.

**The reader** is any object with ``reset(identity)`` and ``observe(packet) -> probability``. It is given one packet at a time, a fresh
copy, up to the moment of the question. ``identity`` is ``{"me": "Robot R", "about": "v1"}``. It must answer on every packet.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import random
import time
from pathlib import Path
from typing import Any, Callable, Protocol

from range_service.speech.ears import SAMPLE_MS, Ears, audit
from range_service.speech.source import Sound

QUIET_MS, AHEAD_MS = 400, 1200
GRID_MS, FLUSH_QUIET_MS = 1000, 800
USEFUL, RESAMPLES, SEED = 0.02, 10_000, 2301
CAUSAL = ("STREAM", "BATCH")
ARMS = (*CAUSAL, "TIMING", "LEGACY")
ASKED = "Y"
DEADLINE_MS = 100.0                           # of the reader's own CPU time, so a busy machine cannot make a reader late


class Reader(Protocol):
    def reset(self, identity: dict[str, str]) -> None: ...
    def observe(self, packet: dict[str, Any]) -> float: ...


# ---------- cases ----------

def load(path: Path) -> list[dict[str, Any]]:
    """``{"episodes": [{"id", "family", "until_ms", "voices": {"Y": [[word or null, start_ms, end_ms], ...]}}]}``. A null word is a
    word broken off: sound with no word. ``family`` groups matched episodes; nothing else about an episode is read by the harness."""
    episodes = json.loads(path.read_text(encoding="utf-8"))["episodes"]
    for ep in episodes:
        for v, words in ep["voices"].items():
            if any(a >= b for _, a, b in words) or any(x[2] > y[1] for x, y in zip(words, words[1:])):
                raise ValueError(f"{ep['id']}: {v}'s words overlap or are out of order")
    if len({ep["id"] for ep in episodes}) != len(episodes):
        raise ValueError("two episodes share an id")
    return episodes


def sounds(ep: dict[str, Any]) -> list[Sound]:
    return sorted((Sound(v, a, b, w) for v, ws in ep["voices"].items() for w, a, b in ws), key=lambda s: (s.end_ms, s.start_ms, s.voice))


def packets(ep: dict[str, Any], arm: str) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Every packet of the episode for one arm, and X's names for the voices (evaluator only)."""
    ears, all_sounds = Ears("X"), sounds(ep)
    kept: list[dict[str, Any]] = []
    quiet: dict[str, int] = {}
    legacy_done: set[str] = set()
    out = []
    for now in range(SAMPLE_MS, int(ep["until_ms"]) + 1, SAMPLE_MS):
        a = now - SAMPLE_MS
        on = {v: any(s.voice == v and s.start_ms < now and s.end_ms > a for s in all_sounds) for v in sorted(ep["voices"])}
        p = ears.sample(now, on, [s for s in all_sounds if a < s.end_ms <= now], None, False)
        for v, active in on.items():
            quiet[v] = 0 if active else quiet.get(v, 0) + SAMPLE_MS
        if arm == "BATCH":
            kept += p["updates"]
            real = {name: v for v, name in ears.voices.items()}
            go = [u for u in kept if now % GRID_MS == 0 or quiet[real[u["voice"]]] >= FLUSH_QUIET_MS]
            kept = [u for u in kept if u not in go]
            p["updates"] = go
        elif arm == "TIMING":
            p["updates"] = []
        elif arm == "LEGACY":
            p["updates"] = []
            for v in sorted(on):
                if on[v] and v not in legacy_done:
                    legacy_done.add(v)
                    p["updates"] += [{"span_id": f"{v}{i}", "revision": 1, "op": "append", "voice": ears.voices[v], "heard_from_ms": s.start_ms,
                                      "heard_to_ms": s.end_ms, "words": [s.word]} for i, s in enumerate(s for s in all_sounds if s.voice == v and s.word)]
        out.append(p)
    return out, dict(ears.voices)


def question(ep: dict[str, Any]) -> tuple[int, int]:
    """(when it is asked, 1 if Y makes sound again in time). From Y's 100 ms sound frames alone, never from the words or a note."""
    ys = [s for s in sounds(ep) if s.voice == ASKED]
    frames = [any(s.start_ms < t and s.end_ms > t - SAMPLE_MS for s in ys) for t in range(SAMPLE_MS, int(ep["until_ms"]) + 1, SAMPLE_MS)]
    need = QUIET_MS // SAMPLE_MS
    for i in range(1, len(frames) - need + 1):
        if frames[i - 1] and not any(frames[i:i + need]):
            t = i * SAMPLE_MS + QUIET_MS
            if t + AHEAD_MS > int(ep["until_ms"]):
                raise ValueError(f"{ep['id']}: it ends before the answer can be known")
            return t, int(any(frames[t // SAMPLE_MS:(t + AHEAD_MS) // SAMPLE_MS]))
    raise ValueError(f"{ep['id']}: Y is never quiet for {QUIET_MS} ms after speaking")


# ---------- one forecast ----------

def forecast(ep: dict[str, Any], arm: str, reader: Reader) -> dict[str, Any]:
    """The reader's answer at the question, and what went wrong if it has none. Later packets are never made available to it."""
    ps, names = packets(ep, arm)
    t, _ = question(ep)
    p: Any = None
    why, slowest = None, 0.0
    try:
        reader.reset({"me": "Robot R", "about": names[ASKED]})
        for packet in ps[:t // SAMPLE_MS]:
            given = copy.deepcopy(packet)
            began = time.thread_time_ns()
            p = reader.observe(given)
            slowest = max(slowest, (time.thread_time_ns() - began) / 1e6)
            if isinstance(p, bool) or not isinstance(p, (int, float)) or not math.isfinite(p) or not 0 <= p <= 1:
                why = "NO_VALID_PROBABILITY"
                break
            if slowest > DEADLINE_MS:
                why = "LATE"
                break
    except Exception as exc:                                                  # noqa: BLE001  (a reader's fault is a coverage failure, not a crash)
        why = f"RAISED_{type(exc).__name__}"
    return {"p": None if why else float(p), "why": why, "slowest_ms": slowest}


def words_at(ep: dict[str, Any], arm: str) -> tuple[Any, ...]:
    """The words available at the question."""
    t, _ = question(ep)
    return tuple(sorted((u["voice"], u["heard_from_ms"], *u["words"]) for p in packets(ep, arm)[0][:t // SAMPLE_MS] for u in p["updates"]))


# ---------- the verdict ----------

def bounds(gains: list[float], resamples: int = RESAMPLES, seed: int = SEED) -> tuple[float, float]:
    """The 5th and 95th percentiles of the mean over families drawn again with replacement: the 500th and 9,500th of 10,000 in order."""
    rng, k = random.Random(seed), len(gains)
    means = sorted(math.fsum(rng.choices(gains, k=k)) / k for _ in range(resamples))
    return means[math.ceil(0.05 * resamples) - 1], means[math.ceil(0.95 * resamples) - 1]


def decide(lower: float, upper: float) -> str:
    if lower > USEFUL:
        return "USEFUL_ADVANTAGE"
    if upper < 0:
        return "RULED_OUT_AND_HARM"
    return "USEFUL_GAIN_RULED_OUT" if upper < USEFUL else "INCONCLUSIVE"


def checks(episodes: list[dict[str, Any]]) -> dict[str, Any]:
    """The controls that must hold before a loss means anything. None of them needs a reader."""
    leaks, unequal, contrast, caught = [], [], [], 0
    for ep in episodes:
        made = {arm: packets(ep, arm) for arm in ARMS}
        for arm in CAUSAL:
            leaks += [f"{ep['id']} {arm}: {x}" for x in audit(made[arm][0], sounds(ep), made[arm][1])]
        strip = lambda arm: [{k: v for k, v in p.items() if k != "updates"} for p in made[arm][0]]      # noqa: E731
        if strip("STREAM") != strip("BATCH"):
            unequal.append(ep["id"])
        stream, batch = ({json.dumps(u, sort_keys=True) for p in made[arm][0] for u in p["updates"]} for arm in CAUSAL)
        # A batch may still hold the last words when the episode ends. Anything else missing, or anything added, is a fault.
        if batch - stream or any(json.loads(u)["heard_to_ms"] <= int(ep["until_ms"]) - GRID_MS for u in stream - batch):
            unequal.append(f"{ep['id']} words")
        if words_at(ep, "STREAM") != words_at(ep, "BATCH"):
            contrast.append(ep["id"])
        caught += bool(audit(made["LEGACY"][0], sounds(ep), made["LEGACY"][1]))
    return {"leaks": leaks, "arms_differ_beyond_word_timing": unequal, "cuts_that_differ": len(contrast), "cuts": len(episodes),
            "families_that_differ": len({ep["family"] for ep in episodes if ep["id"] in set(contrast)}), "legacy_leak_caught": [caught, len(episodes)],
            "contrast_ids": contrast}


def evaluate(episodes: list[dict[str, Any]], make_reader: Callable[[], Reader], arms: tuple[str, ...] = CAUSAL) -> dict[str, Any]:
    """Run a reader on the arms and score it. One fresh reader per episode and arm."""
    truth = {ep["id"]: question(ep)[1] for ep in episodes}
    got = {arm: {ep["id"]: forecast(ep, arm, make_reader()) for ep in episodes} for arm in arms}
    # The same reader object used for every episode in the opposite order has to answer the same: nothing may be carried over.
    one = make_reader()
    carried = [f"{ep['id']} {arm}" for arm in CAUSAL for ep in reversed(episodes) if forecast(ep, arm, one)["p"] != got[arm][ep["id"]]["p"]]
    families = sorted({ep["family"] for ep in episodes})
    missing = [{"id": i, "arm": arm, "why": f["why"]} for arm in CAUSAL for i, f in got[arm].items() if f["why"]]
    control = checks(episodes)

    def loss(arm: str, among: list[dict[str, Any]]) -> float | None:
        """Within each family first, then families alike. None while any forecast is missing: a failure is never left out."""
        rows = [[(got[arm][ep["id"]]["p"], truth[ep["id"]]) for ep in among if ep["family"] == f] for f in families]
        rows = [r for r in rows if r]
        if not rows or any(p is None for r in rows for p, _ in r):
            return None
        return math.fsum(math.fsum((p - y) ** 2 for p, y in r) / len(r) for r in rows) / len(rows)

    broken = [name for name, bad in (("INCOMPLETE_COVERAGE", missing), ("LEAK", control["leaks"]), ("ARMS_NOT_MATCHED", control["arms_differ_beyond_word_timing"]),
                                     ("READER_CARRIES_STATE", carried), ("NO_CUT_DIFFERS", control["cuts_that_differ"] == 0),
                                     ("LEAK_CONTROL_NOT_CAUGHT", control["legacy_leak_caught"][0] == 0)) if bad]
    out: dict[str, Any] = {"episodes": len(episodes), "families": len(families), "resumed": sum(truth.values()), "control": control,
                           "missing": missing, "carried_over": carried, "slowest_ms": max(f["slowest_ms"] for a in got.values() for f in a.values()),
                           "loss": {arm: loss(arm, episodes) for arm in arms}, "broken": broken}
    if not missing:
        gains = {f: loss("BATCH", [ep for ep in episodes if ep["family"] == f]) - loss("STREAM", [ep for ep in episodes if ep["family"] == f]) for f in families}
        lower, upper = bounds(list(gains.values()))
        differ = [ep for ep in episodes if ep["id"] in set(control["contrast_ids"])]
        out |= {"gain": math.fsum(gains.values()) / len(gains), "lower": lower, "upper": upper, "gain_by_family": gains,
                "gain_where_cuts_differ": (loss("BATCH", differ) - loss("STREAM", differ)) if differ else None}
    out["verdict"] = "INCONCLUSIVE" if broken else decide(out["lower"], out["upper"])
    return out


def fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
