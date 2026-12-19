"""Evaluator truth for PRISM's first question, "who is this line for?" (G5_SPRINT2_PLAN §5; preparation, shadow only).

From a run's journal, one record per line an observer could hear: who said it, whom the speaker meant (the world's
``addressee_id``: evaluator truth, never in an A0 packet), whether the observer heard it (the COMMS event's
``delivered_to``), and the candidate label PRISM v0 will be graded against:

- ``TO_ME``: the line was meant for the observer;
- ``TO_OTHER``: meant for someone else the observer could hear it beside;
- ``NOT_A_BID``: meant for no one in particular (no addressee: a cheer, an announcement, talk to a group).

A fourth class, ``AMBIGUOUS`` (the evidence a person would have does not decide it), cannot be derived from the
journal: it is written by hand per scenario (``configs/labels/``, evaluator-only) once S2-4 is approved. Nothing
here reaches an agent; the records hold no words (the event id ties them to the journal). Keep the output local.
"""

from __future__ import annotations

from typing import Any


def utterance_labels(journal: list[dict[str, Any]], observer: str = "robot_r") -> list[dict[str, Any]]:
    heard: dict[str, list[str]] = {}
    for e in journal:
        if e["kind"] == "COMMS_EVENT" and e["payload"].get("channel") == "LOCAL":
            heard[e["payload"].get("source_event_id")] = list(e["payload"].get("delivered_to") or [])
    out = []
    for e in journal:
        if e["kind"] != "SPEECH_EMITTED":
            continue
        p = e["payload"]
        speaker = p.get("avatar_id")
        if speaker == observer or p.get("event_id") not in heard:
            continue
        listeners = heard[p["event_id"]]
        if observer not in listeners:
            continue
        addressee = p.get("addressee_id")
        label = "NOT_A_BID" if addressee is None else ("TO_ME" if addressee == observer else "TO_OTHER")
        out.append({"event_id": p["event_id"], "at_ms": int(e["sim_time_ms"]), "speaker": speaker,
                    "addressee": addressee, "observer": observer, "label": label,
                    "listeners": len(listeners), "modality": p.get("modality")})
    return out


def label_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
    counts = {"TO_ME": 0, "TO_OTHER": 0, "NOT_A_BID": 0}
    for r in rows:
        counts[r["label"]] += 1
    return counts
