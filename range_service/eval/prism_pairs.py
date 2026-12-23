"""Matched development pairs for PRISM Q-A (S2d2, D-198). EVALUATOR-LEVEL, **public, for development only**.

R1 left one question: do v1's false claims come from taking "we have been talking" for "this line is for me"? Scenes that
differ in many ways cannot say. Here each **cell** fixes the words, everybody's place and the moment, and only what came
before changes (``STATUS``):

- ``NONE``: strangers so far. ``FLAG``: the speaker is the observer's partner, and nothing recent was heard.
- ``RECENT``: partner, and the speaker's last line was 3.5 s ago. ``STALE``: the same 13 s ago.
- ``INTERRUPTED``: partner, a line 5 s ago, and since then the companion has spoken.
- ``RECENT_STRANGER``: the recent line without the partnership, so the flag and the turn can be told apart.

**Truth is by construction and does not depend on what a reader finds easy.** A partner's words that suit the observer are
CLEAR for it in every partnered status, unless a companion stands nearer. Words that would suit either listener appear twice,
once meant for each, with identical packets: AMBIGUOUS. Asides, self-talk and talk about the robot are CLEAR for what they
say, partner or not. Several phrasings are ones no rule here has a pattern for.

``SELECTION`` was committed with the matrix, before any arm was run on it. The frozen corpus, ``reads_v6``, the gates and the
sealed split are untouched. The next independent evidence must come from a bank this code's author has not seen.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from typing import Any, Callable

from range_service.eval.prism_corpus import OBSERVER
from range_service.eval.prism_dev import _beside, _xz, build

SET = "prism_pairs_v1"
AT = 15000                                        # every scored line is said at the same moment
STATUS = ("NONE", "FLAG", "RECENT", "STALE", "INTERRUPTED", "RECENT_STRANGER")
PARTNERED = ("FLAG", "RECENT", "STALE", "INTERRUPTED")
RANGES = (1.3, 2.2, 3.1)
LAYOUTS = ("ALONE", "FARTHER", "NEARER")          # the companion, against the observer's own distance to the speaker

WORDS: dict[str, tuple[str, list[str]]] = {       # kind: (meant for, phrasings)
    "explicit_robot": ("ME", ["Robot, where do I queue?", "Hey robot, is this the right hall?", "Could you scan this, robot?"]),
    "request": ("ME", ["Could you show me where the exit is?", "Where can I leave my coat?", "How do I get to the second floor?"]),
    "follow_up": ("ME", ["And is that on this floor?", "Okay, and until when?", "So I turn left at the pillar?"]),
    "answer": ("ME", ["I have a booking under Okafor.", "It's the blue one.", "Two tickets, for this afternoon."]),
    "aside": ("OTHER", ["Did you lock the car?", "You still owe me for lunch.", "Let's split up, I'll meet you outside."]),
    "named_aside": ("OTHER", ["Dana, hold this for me.", "Hey Luis, come and look!", "Mira, are you coming?"]),
    "about_robot": ("OTHER", ["The robot says it's upstairs.", "Is that robot even listening?", "I like this robot."]),
    "self_talk": ("NONE", ["Just ticking things off my list.", "Hmm, what was I going to ask?", "Right. Keys, phone, ticket."]),
    "either": ("EITHER", ["Are you ready?", "Shall we go?", "What do you think?"]),
    "group": ("ALL", ["Does anyone here know the way?", "Could one of you help me?", "Everybody ready?"]),
}
# Arms are compared on this, and the choice is made by this rule. Nothing here changes a gate.
SELECTION = {
    "arms": ["C", "P-", "Pctx"],
    "must": {"abstain_clear_positive_max": 0.20, "ambiguous_held_min": 0.70, "effective_miss": "no worse than A0",
             "old_development_scenes": "no gate lost on prism_dev_v2 and the frozen dev split"},
    "then": ["lowest false engagement on clear negatives", "then fewest clear bids missed", "then the simpler arm (C, P-, Pctx)"],
    "if_none_meets_must": "keep C, and say so",
    "report_always": ["counts by kind, layout and status", "paired gains and regressions against C", "who was named",
                      "group lines apart (reads_v6 does not score them)"],
}


def scenes() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for w, (kind, (meant, phrases)) in enumerate(WORDS.items()):
        for l, layout in enumerate(LAYOUTS):
            if layout == "ALONE" and meant in ("OTHER", "EITHER"):
                continue                                                      # nobody else there to mean
            for k, r in enumerate(RANGES):
                a = _xz(r, 0.1)
                people = {"a": a}
                if layout != "ALONE":
                    people["b"] = _beside(a, r + 0.5 if layout == "FARTHER" else 0.6 * r, 1 if (w + l + k) % 2 else -1)
                words = phrases[(k + l) % len(phrases)]
                for status in STATUS:
                    if status == "INTERRUPTED" and layout == "ALONE":
                        continue
                    said: list[Any] = []
                    if status in ("RECENT", "RECENT_STRANGER"):
                        said = [(AT - 3500, "a", "Hi, is this the information desk?", OBSERVER, "CLEAR")]
                    elif status == "STALE":
                        said = [(AT - 13000, "a", "Hi, is this the information desk?", OBSERVER, "CLEAR")]
                    elif status == "INTERRUPTED":
                        said = [(AT - 5000, "a", "Hi, is this the information desk?", OBSERVER, "CLEAR"),
                                (AT - 2000, "b", "Have you got the tickets?", "a", "CLEAR")]
                    partner = "a" if status in PARTNERED else None
                    targets = {"ME": [OBSERVER], "OTHER": ["b"], "NONE": ["NONE"], "ALL": ["ALL"], "EITHER": [OBSERVER, "b"]}[meant]
                    for to in targets:
                        amb = "CLEAR"
                        if meant == "EITHER" or kind in ("request", "follow_up", "answer") and layout == "NEARER":
                            amb = "AMBIGUOUS"
                        elif kind in ("follow_up", "answer") and status not in PARTNERED and layout != "ALONE":
                            amb = "AMBIGUOUS"
                        cell = f"{kind}:{layout}:{r}"
                        out.append({"id": f"pair:{cell}:{status}:{to if meant == 'EITHER' else meant}", "family": kind, "cell": cell,
                                    "status": status, "layout": layout, "people": people, "partner": partner,
                                    "lines": [*said, (AT, "a", words, to, amb)]})
    # Who was meant: one of two companions has just spoken, or both at once. Naming is owed in the first, never in the second.
    for k, r in enumerate((2.4, 3.1, 4.5)):
        for side in (1, -1):
            a = _xz(r, 0.0)
            people = {"a": a, "b": _beside(a, 1.3, side), "c": _beside(a, 1.3, -side)}
            for status in ("NONE", "FLAG"):
                for how, before in (("one_spoke", [(AT - 3000, "b", "That was quick.", "a", "CLEAR")]),
                                    ("both_spoke", [(AT - 3000, "b", "That was quick.", "a", "CLEAR"),
                                                    (AT - 3000, "c", "That was quick.", "a", "CLEAR")])):
                    out.append({"id": f"pair:{how}:{r}:{side}:{status}:OTHER", "family": how, "cell": f"{how}:{r}:{side}", "status": status,
                                "layout": "TWO", "people": people, "partner": "a" if status == "FLAG" else None,
                                "lines": [*before, (AT, "a", "I thought it would take longer.", "b", "CLEAR")]})
    return out


def built() -> list[dict[str, Any]]:
    """Packets, partner and the one scored row of each scene (what led up to it is context, never scored)."""
    out = []
    for s in scenes():
        b = build(s)
        row = dict(b["rows"][-1], cell=s["cell"], status=s["status"], layout=s["layout"])
        if s["lines"][-1][3] == "ALL":
            row.update(intent="TO_GROUP", label="TO_GROUP", to_track=None)
        out.append({"id": s["id"], "packets": b["packets"], "situation": b["situation"], "rows": [row]})
    return out


def fingerprint(items: list[dict[str, Any]] | None = None) -> str:
    items = built() if items is None else items
    return hashlib.sha256(json.dumps([[s["packets"], s["rows"], s["situation"]] for s in items], sort_keys=True).encode()).hexdigest()


# ---------- scoring ----------

def _outcome(row: dict[str, Any], f: dict[str, Any], committed: bool) -> str:
    """One line's outcome for the paired table: GOOD, OPEN or BAD for what it was."""
    if row["ambiguity"] == "AMBIGUOUS":
        return "GOOD" if not committed else "BAD"
    if not committed:
        return "OPEN"
    if row["intent"] == "TO_ME":
        return "GOOD" if f["candidate"] == "TO_ME" else "BAD"
    return "BAD" if f["candidate"] == "TO_ME" else "GOOD"


def score(make: Callable[[], Any], items: list[dict[str, Any]]) -> dict[str, Any]:
    from range_service.eval.prism_eval import _score, a0_reads   # noqa: PLC0415
    from range_service.eval.utterance_labels import OPEN, freeze_read   # noqa: PLC0415

    rows, reads, base = [], {}, {}
    for s in items:
        reader = make()
        for p in s["packets"]:
            reader.on_packet(p, dict(s["situation"]))
        row = s["rows"][0]
        rows.append(row)
        key = (row["run"], OBSERVER, row["event_id"])
        reads[key] = reader.reads().get(row["event_id"])
        base[key] = a0_reads(s["packets"], lambda _t, p=s["situation"]["partner"]: p).get(row["event_id"])
    out = _score(rows, reads, base)
    table: dict[str, Counter] = {}
    named: Counter = Counter()
    strengths: Counter = Counter()
    outcomes: dict[str, str] = {}
    group: Counter = Counter()
    for r in rows:
        revs = reads[(r["run"], OBSERVER, r["event_id"])]
        f = freeze_read(r, revs)
        committed = f["status"] == "READ" and f["strength"] not in OPEN
        said = f"{f['candidate']} {f['strength']}" if f["status"] == "READ" else f["status"]
        if r["intent"] == "TO_GROUP":
            group[said] += 1
            continue
        strengths[said] += 1
        outcomes[r["run"]] = _outcome(r, f, committed)
        what = "ambiguous" if r["ambiguity"] == "AMBIGUOUS" else "for me" if r["intent"] == "TO_ME" else "not for me"
        for key in (f"kind {r['family']}", f"status {r['status']} ({what})", f"layout {r['layout']} ({what})"):
            table.setdefault(key, Counter())[outcomes[r["run"]]] += 1
        if committed and f["candidate"] == "TO_OTHER" and r["intent"] == "TO_OTHER":
            last = [x for x in revs if x["at_ms"] <= r["at_ms"] + 4000][-1]
            tied = r["family"] == "both_spoke"
            named[("tied: " if tied else "") + ("nobody" if last["other"] is None else "right person"
                                                if last["other"] == r["to_track"] and not tied else "wrong or unfounded")] += 1
    out.update(table={k: dict(sorted(v.items())) for k, v in sorted(table.items())}, named=dict(sorted(named.items())),
               strengths=dict(sorted(strengths.items())), group=dict(sorted(group.items())), outcomes=outcomes)
    return out


def paired(a: dict[str, str], b: dict[str, str]) -> dict[str, Any]:
    """The same lines under two arms: better, worse, and where. GOOD beats OPEN beats BAD."""
    order = {"BAD": 0, "OPEN": 1, "GOOD": 2}
    better = sorted(k for k in a if order[b[k]] > order[a[k]])
    worse = sorted(k for k in a if order[b[k]] < order[a[k]])

    def where(keys: list[str]) -> dict[str, int]:
        return dict(sorted(Counter(f"{k.split(':')[1]} {k.split(':')[-2]}" for k in keys).items()))
    return {"better": len(better), "worse": len(worse), "same": len(a) - len(better) - len(worse),
            "better_where": where(better), "worse_where": where(worse)}


def partner_effect(outcomes: dict[str, str]) -> dict[str, Any]:
    """Within one arm: what the partner flag alone changes, and what a recent turn alone changes (words, places and moment
    fixed). Counts of cells whose outcome differs, never a judgement of which is right."""
    def of(status: str) -> dict[str, str]:
        return {k.replace(f":{status}:", ":*:"): v for k, v in outcomes.items() if f":{status}:" in k}
    out = {}
    for name, x, y in (("flag alone", "NONE", "FLAG"), ("recent turn alone", "NONE", "RECENT_STRANGER"),
                       ("recent turn with the flag", "FLAG", "RECENT"), ("interruption", "RECENT", "INTERRUPTED")):
        p, q = of(x), of(y)
        both = p.keys() & q.keys()
        out[name] = {"cells": len(both), **dict(sorted(Counter(f"{p[k]} to {q[k]}" for k in both if p[k] != q[k]).items()))}
    return out


# ---------- one amendment to the rule, made after round 2 (2026-12-22) and applied to every arm ----------

AMENDMENT = ("Made after round 2 was seen. A line is not counted as a clear bid when a line with identical evidence through its "
             "deadline carries another label: seven lines of prism_dev_v2's partner_bystander family are labelled CLEAR and are "
             "the same packets as partner_aside lines labelled AMBIGUOUS. The set stays as frozen; both counts are reported.")


def contradicted(items: list[dict[str, Any]]) -> set[str]:
    """Runs of CLEAR lines whose whole evidence (packets and partner, ids mapped) also appears under another label."""
    seen: dict[str, list[dict[str, Any]]] = {}
    for s in items:
        ids: dict[str, int] = {}

        def anon(x: str | None, ids: dict[str, int] = ids) -> int | None:
            return None if x is None else ids.setdefault(x, len(ids))
        for row in s["rows"]:
            key = json.dumps([[[p["sim_time_ms"], p["observer_pose"],
                                [[o["kind"], anon(o["track_id"]), o["range_m"], o["bearing_rad"], o["position_estimate"], o["validity"],
                                  o["value"].get("text")] for o in p["observations"]]] for p in s["packets"]
                               if p["sim_time_ms"] <= row["at_ms"] + 4000], anon(s["situation"]["partner"]), row["event_id"]])
            seen.setdefault(key, []).append(row)
    return {r["run"] for rows in seen.values() if len({(r["intent"], r["ambiguity"]) for r in rows}) > 1
            for r in rows if r["ambiguity"] == "CLEAR"}


def clear_bids_left_open(make: Callable[[], Any], items: list[dict[str, Any]]) -> dict[str, int]:
    """Clear bids and how many stay open, with and without the contradicted ones."""
    from range_service.eval.utterance_labels import OPEN, freeze_read   # noqa: PLC0415

    skip, n = contradicted(items), Counter()
    for s in items:
        rows = [r for r in s["rows"] if r["intent"] == "TO_ME" and r["ambiguity"] == "CLEAR"]
        if not rows:
            continue
        reader = make()
        for p in s["packets"]:
            reader.on_packet(p, dict(s["situation"]))
        for r in rows:
            is_open = freeze_read(r, reader.reads().get(r["event_id"]))["strength"] in OPEN
            n["all"] += 1
            n["all_open"] += is_open
            if r["run"] not in skip:
                n["consistent"] += 1
                n["consistent_open"] += is_open
    return dict(n)
