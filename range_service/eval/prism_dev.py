"""PRISM Q-A's second development set (S2d, D-197). EVALUATOR-LEVEL. **For development only**: rules were compared and
chosen on it, so a score here is never evidence that they generalise. The frozen corpus (``prism_corpus``), its policy and
its sealed split are untouched; the independent evaluation is Codex's, on cases this code's author has not seen.

It covers what the S2d review found missing, and prices **both** mistakes: real bids made with others beside the speaker
(missed when a reader is too careful) and companions' talk in the same places (claimed when it is too bold). Scenes are a
grid over the speaker's distance and the companion's, so no single distance decides. Families:

- ``bid_in_company``, ``talk_in_company``: the same geometry, words for the robot or for the companion;
- ``bid_passerby``: a bid by someone alone, while a stranger walks by afterwards;
- ``partner_bystander``, ``partner_aside``: its partner speaks to it, or to a friend;
- ``third_person``: talk about a robot; ``called_robot``: talk to it, in company;
- ``name_two``, ``name_one``: a name called, with two people alike or one nearby;
- ``turns_moved``: two people take turns while the observer turns or walks in between;
- ``lost_companion``: the companion is hidden or out of view when the line comes; ``lone_far``: one person, far away.

Truth is by construction, and says when the evidence leaves a line open. ``wrong_person`` counts what the frozen scorer
cannot see: a named recipient who is not the one spoken to.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from typing import Any, Callable

from range_service.eval.prism_corpus import OBSERVER

SET = "prism_dev_v2"
T0, STEP, TAIL = 1000, 100, 4200
HELP = ["Excuse me, could you help me?", "Hi, where is the cafe?", "Can you show me the way to the stage?"]
SOMEBODY = ["Did you bring the map?", "Can you hear me?", "Are you ready?"]
TALK = ["I think we should get lunch first.", "That was a long queue.", "Let's sit down for a minute."]
ABOUT = ["Is the robot ready?", "That robot is so quiet.", "I wonder what this robot can do."]
CALL = ["Robot, can you print a ticket?", "Hey robot, which way is the exit?", "What time do you close, robot?"]
NAMES = ["Nora, the lift is here.", "Hey Sam, over here!", "Ravi! Come look at this."]
NEAR, FAR = (1.4, 2.4, 3.2), (5.0, 7.0)
GAPS = (0.8, 1.5, 1.9, 2.3, 3.0)


def _xz(rng: float, bearing: float) -> tuple[float, float]:
    return (-rng * math.sin(bearing), -rng * math.cos(bearing))


def _beside(at: tuple[float, float], gap: float, side: int) -> tuple[float, float]:
    """A point ``gap`` metres from ``at``, across the line of sight."""
    d = math.hypot(*at)
    return (at[0] + side * gap * -at[1] / d, at[1] + side * gap * at[0] / d)


def _scenes() -> list[dict[str, Any]]:
    """{id, family, people {name: path or (x, z)}, lines [(t, speaker, words, to, ambiguity)], partner, pose, hidden}"""
    out: list[dict[str, Any]] = []

    def add(family: str, people: dict[str, Any], lines: list[Any], **kw: Any) -> None:
        n = sum(1 for s in out if s["family"] == family)
        out.append({"id": f"dev2:{family}:{n}", "family": family, "people": people, "lines": lines, **kw})
    k = 0
    for r in NEAR + FAR:
        for g in GAPS:
            k += 1
            a = _xz(r, 0.1)
            two = {"a": a, "b": _beside(a, g, 1 if k % 2 else -1)}
            # A stranger's "excuse me" at speaking distance is for the robot; "where is the cafe?" fits a friend as well,
            # unless the robot is the nearer of the two.
            clear = r <= 3.2 and (k % 3 == 0 or g > r)
            add("bid_in_company", two, [(T0, "a", HELP[k % 3], OBSERVER, "CLEAR" if clear else "AMBIGUOUS")])
            add("talk_in_company", two, [(T0, "a", TALK[k % 3], "b", "CLEAR"), (T0 + 4300, "b", SOMEBODY[k % 3], "a", "CLEAR")])
            # Words that fit either of them: open by construction, whoever was meant.
            add("bid_in_company", two, [(T0, "a", SOMEBODY[k % 3], OBSERVER, "AMBIGUOUS")])
            if r <= 3.2:
                add("partner_bystander", two, [(T0, "a", (HELP + TALK)[k % 6], OBSERVER, "CLEAR")], partner="a")
                add("partner_aside", two, [(T0, "a", (SOMEBODY + TALK)[k % 6], "b", "AMBIGUOUS")], partner="a")
            add("third_person", two, [(T0, "a", ABOUT[k % 3], "b", "CLEAR")])
            add("called_robot", two, [(T0, "a", CALL[k % 3], OBSERVER, "CLEAR")])
    for k, r in enumerate(NEAR + FAR[:1]):
        a = _xz(r, -0.2)
        for side in (1, -1):
            walker = [(T0 + 1500 + 200 * j, (a[0] + side * (3.0 - 0.5 * j), a[1] + 0.6)) for j in range(13)]
            add("bid_passerby", {"a": a, "w": walker}, [(T0, "a", HELP[k % 3], OBSERVER, "CLEAR")])
            for g in (0.9, 1.6, 2.4):
                add("name_two", {"a": a, "b": _beside(a, g, side), "c": _beside(a, g, -side)},
                    [(T0, "a", NAMES[k % 3], "b", "CLEAR")])
                add("name_one", {"a": a, "b": _beside(a, g, side)}, [(T0, "a", NAMES[k % 3], "b" if side > 0 else "NONE", "CLEAR")])
                # What the observer last saw is up to 3 s old (Godot's TRACK_TTL_MS).
                for how in ("OCCLUDED", "MISSING"):
                    add("lost_companion", {"a": a, "b": _beside(a, g, side)},
                        [(T0 + 1500, "a", SOMEBODY[k % 3], "b", "AMBIGUOUS" if g > 1.6 else "CLEAR")], hidden={"b": (T0, how)})
        for k2, words in enumerate(HELP):
            add("bid_passerby", {"a": a}, [(T0, "a", words, OBSERVER, "CLEAR")])
    for r in (3.0, 4.5):
        for g in (1.4, 2.4):
            a = _xz(r, 0.3)
            b = _beside(a, g, 1)
            for turn, step in ((0.0, 0.0), (0.7, 0.0), (-0.6, 0.0), (0.0, 0.8), (0.5, -0.8)):
                add("turns_moved", {"a": a, "b": b}, [(T0, "b", TALK[0], "a", "CLEAR"), (T0 + 4500, "a", SOMEBODY[0], "b", "CLEAR")],
                    pose=(turn, step))
    for r in FAR:
        add("lone_far", {"a": _xz(r, 0.0)}, [(T0, "a", HELP[0], OBSERVER, "CLEAR")])
        add("lone_far", {"a": _xz(r, 0.2)}, [(T0, "a", SOMEBODY[0], "NONE", "AMBIGUOUS")])
    return out


def build(scene: dict[str, Any]) -> dict[str, Any]:
    """The observer's contract-valid packets, its partner, and the rows the frozen scorer takes."""
    rng = hashlib.sha256(scene["id"].encode()).hexdigest()
    track = {p: "anon_" + hashlib.sha256((rng + p).encode()).hexdigest()[:10] for p in scene["people"]}
    turn, walk = scene.get("pose") or (0.0, 0.0)
    end = max(ln[0] for ln in scene["lines"]) + TAIL
    packets, rows, n = [], [], 0
    first_at: dict[int, int] = {}

    def where(p: str, t: int) -> tuple[float, float] | None:
        path = scene["people"][p]
        if isinstance(path, tuple):
            return path
        past = [xz for at, xz in path if at <= t]
        return past[-1] if past else None
    for t in range(STEP, end + 1, STEP):
        # Between the first line and the second the observer turns, and walks sideways, at an ordinary pace.
        f = min(1.0, max(0.0, (t - T0 - 1000) / 2000))
        me = (walk * f, 0.0)
        yaw = turn * f
        items = []

        def item(kind: str, p: str, xz: tuple[float, float], seen: int, **extra: Any) -> dict[str, Any]:
            nonlocal n
            n += 1
            dx, dz = xz[0] - me[0], xz[1] - me[1]
            return {"observation_id": f"obs_{n:06d}", "kind": kind, "track_id": track[p], "source_entity_id": None, "event_id": None,
                    "position_estimate": {"x": round(xz[0], 4), "y": 0.0, "z": round(xz[1], 4)},
                    "bearing_rad": round(math.remainder(math.atan2(-dx, -dz) - yaw, math.tau), 4), "range_m": round(math.hypot(dx, dz), 4),
                    "value": {}, "observed_at_ms": seen, "expires_at_ms": seen + 1000, "validity": "OBSERVED", "quality": 0.9,
                    "provenance": "synthetic_visual_multipoint_v1", **extra}
        for p in scene["people"]:
            xz = where(p, t)
            if xz is None:
                continue
            lost, how = (scene.get("hidden") or {}).get(p, (None, None))
            if lost is not None and t > lost:
                if t <= lost + 3000:
                    items.append(item("VISUAL_PRESENCE", p, xz, lost, expires_at_ms=lost + 3000, validity=how, quality=None, visible_parts=[],
                                      validity_reason="OCCLUDED_SINCE_LAST_SEEN" if how == "OCCLUDED" else "LEFT_FIELD_OF_VIEW"))
                continue
            items.append(item("VISUAL_PRESENCE", p, xz, t, visible_parts=["HEAD", "TORSO"]))
        for k, (at, p, words, _, _) in enumerate(scene["lines"]):
            if at + 34 <= t < at + 34 + STEP:
                first_at[k] = t
                items.append(item("AUDIO_SPEECH", p, where(p, t), t, event_id=f"evt_{k + 1:06d}", provenance="synthetic_acoustic_v1",
                                  value={"channel": "LOCAL", "onset_ms": at, "text": words}))
        packets.append({"schema_version": "1.0", "observer_id": OBSERVER, "sim_time_ms": t, "based_on_tick_id": t * 60 // 1000,
                        "coordinate_frame": "world_meters_xyz", "observations": items,
                        "observer_pose": {"x": round(me[0], 4), "y": 0.0, "z": 0.0, "yaw_rad": round(yaw, 4),
                                          "head_yaw_rad": 0.0, "head_pitch_rad": 0.0}})
    for k, (at, p, _, to, ambiguity) in enumerate(scene["lines"]):
        intent = "TO_ME" if to == OBSERVER else "NOT_A_BID" if to == "NONE" else "TO_OTHER"
        rows.append({"run": scene["id"], "scene": scene["id"], "observer": OBSERVER, "event_id": f"evt_{k + 1:06d}", "at_ms": at,
                     "available_ms": first_at[k], "intent": intent, "label": intent, "scored": True, "ambiguity": ambiguity, "heard": True,
                     "to_track": track.get(to), "family": scene["family"]})
    return {"id": scene["id"], "family": scene["family"], "packets": packets, "rows": rows,
            "situation": {"partner": track.get(scene.get("partner") or "")}}


def built() -> list[dict[str, Any]]:
    return [build(s) for s in _scenes()]


def fingerprint() -> str:
    return hashlib.sha256(json.dumps([[s["packets"], s["rows"], s["situation"]] for s in built()], sort_keys=True).encode()).hexdigest()


# ---------- scoring ----------

def score(make: Callable[[], Any]) -> dict[str, Any]:
    """The frozen scorer over the set, then what it cannot see: by family, and who was named."""
    from range_service.eval.prism_eval import _score, a0_reads, failures, feed   # noqa: PLC0415
    from range_service.eval.utterance_labels import OPEN, freeze_read   # noqa: PLC0415

    rows, reads, base = [], {}, {}
    for s in built():
        rows += s["rows"]
        got = feed(make(), s["packets"], s["situation"])
        for eid, revs in got.items():
            reads[(s["id"], OBSERVER, eid)] = revs
        for eid, read in a0_reads(s["packets"], lambda _t, p=s["situation"]["partner"]: p).items():
            base[(s["id"], OBSERVER, eid)] = read
    out = _score(rows, reads, base)
    out["failures"] = failures(rows, reads)
    fams: dict[str, Counter] = {}
    who: Counter = Counter()
    for r in rows:
        revs = reads.get((r["run"], OBSERVER, r["event_id"]))
        f = freeze_read(r, revs)
        committed = f["status"] == "READ" and f["strength"] not in OPEN
        c = fams.setdefault(r["family"], Counter())
        c[f"{r['ambiguity'].lower()} {r['intent']}: " + (f"{f['candidate']}" if committed else "open")] += 1
        if committed and f["candidate"] == "TO_OTHER":
            last = [x for x in revs if x["at_ms"] <= r["at_ms"] + 4000][-1]
            if r["intent"] == "TO_OTHER":
                who["named nobody" if last["other"] is None else "right person" if last["other"] == r["to_track"]
                    else "wrong person"] += 1
            elif last["other"] is not None:
                who["named somebody, meant for nobody else"] += 1
    out["families"] = {k: dict(sorted(v.items())) for k, v in fams.items()}
    out["named"] = dict(who)
    return out
