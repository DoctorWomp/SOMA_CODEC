"""Who a focal agent answered, from the journal's evaluator truth (G5a A7, D-149).

On the honest senses arm A0 no packet says whom a line was for (D-137), so an agent can answer a
line that was not for it, or miss one that was. These measures read the journal, where
``SPEECH_EMITTED`` keeps the true addressee (evaluator truth, never shown to an agent):

- **bids**: lines from someone else addressed to the agent; **missed**: no line from the agent to
  that speaker within ``MISSED_BID_MS``;
- **wrong-recipient replies**: a line from the agent to someone within ``REPLY_MS`` of that person's
  line to a third avatar (it answered a line that was not for it). A reply to the wrong one of two
  people is not counted here: from the journal alone it cannot be told from a reply to a wave or a
  kept promise; it shows as the other person's missed bid;
- **"Me?" checks**: the agent asking whether a line was for it (``ME_LINE``), split by whether it was;
- **re-greetings**: greetings to an avatar the agent had already greeted in this run (FN-12: a
  person who comes back as a stranger is greeted again).

A line to "anyone nearby" (no addressee) is a line for whoever is there: answering it is never
counted as wrong, and it is never a bid. Measures only: nothing here changes what an agent does.
"""

from __future__ import annotations

import re
from typing import Any

from range_service.agents.policy_demo import ME_LINE

REPLY_MS = 4_000
MISSED_BID_MS = 8_000
GREETING = re.compile(r"^\s*(hello|hi|hey|welcome|good (morning|afternoon|evening))\b", re.IGNORECASE)


def _lines(journal: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{"t": e["sim_time_ms"], "by": e["payload"]["avatar_id"], "to": e["payload"].get("addressee_id"),
             "text": e["payload"]["text"]}
            for e in journal if e["kind"] == "SPEECH_EMITTED" and e["payload"].get("channel", "LOCAL") == "LOCAL"]


def is_me_check(text: str) -> bool:
    return text.strip() == ME_LINE or "talking to me" in text.lower()


def addressing_report(journal: list[dict[str, Any]], agent: str) -> dict[str, Any]:
    lines = _lines(journal)
    mine = [x for x in lines if x["by"] == agent]
    others = [x for x in lines if x["by"] != agent]
    bids = [x for x in others if x["to"] == agent]
    missed = [b for b in bids if not any(m["to"] == b["by"] and b["t"] < m["t"] <= b["t"] + MISSED_BID_MS for m in mine)]
    not_for_it, me_needed, me_not_needed = [], 0, 0
    greeted: dict[str, int] = {}
    regreetings: list[dict[str, Any]] = []
    for m in mine:
        before = [x for x in others if m["t"] - REPLY_MS <= x["t"] < m["t"]]
        if is_me_check(m["text"]):
            heard = [x for x in before if x["by"] == m["to"]]
            if heard and heard[-1]["to"] in (agent, None):
                me_needed += 1
            else:
                me_not_needed += 1
        elif m["to"] is not None:
            theirs = [x for x in before if x["by"] == m["to"]]
            if theirs and theirs[-1]["to"] not in (agent, None):
                not_for_it.append({"at_ms": m["t"], "to": m["to"], "their_line_was_to": theirs[-1]["to"]})
        if m["to"] is not None and GREETING.match(m["text"]):
            if m["to"] in greeted:
                regreetings.append({"at_ms": m["t"], "to": m["to"], "first_at_ms": greeted[m["to"]]})
            else:
                greeted[m["to"]] = m["t"]
    return {
        "lines": len(mine),
        "bids": len(bids),
        "missed_bids": len(missed),
        "missed": [{"at_ms": b["t"], "from": b["by"]} for b in missed],     # times and ids: no words (summaries are shared)
        "wrong_recipient": len(not_for_it),
        "answered_a_line_not_for_it": not_for_it,
        "me_checks": {"when_it_was_for_it": me_needed, "when_it_was_not": me_not_needed},
        "greetings": len(greeted) + len(regreetings),
        "regreetings": len(regreetings),
        "regreeted": regreetings,
    }


def addressing_summary(journal: list[dict[str, Any]], agents: list[str]) -> dict[str, dict[str, Any]]:
    """One report per focal agent (evaluator-level: real avatar ids)."""
    return {a: addressing_report(journal, a) for a in agents}


def identity_report(run_dir, agents: list[str]) -> dict[str, dict[str, Any]]:
    """How many anonymous ids each focal agent gave each avatar, and its re-associations (G5a, D-143),
    from Godot's evaluator-only ``viewer/truth_tracks.json`` and ``viewer/reassociations.json``.
    Counts only (no ids): one id per person is FN-12 fixed; more is a person met again as a stranger."""
    import json
    from pathlib import Path

    folder = Path(run_dir) / "viewer"
    tracks_path, returns_path = folder / "truth_tracks.json", folder / "reassociations.json"
    if not tracks_path.is_file():
        return {}
    tracks = json.loads(tracks_path.read_text(encoding="utf-8"))
    returns = json.loads(returns_path.read_text(encoding="utf-8")) if returns_path.is_file() else {}
    out: dict[str, dict[str, Any]] = {}
    for agent in agents:
        ids: dict[str, int] = {}
        for avatar in (tracks.get(agent) or {}).values():
            ids[avatar] = ids.get(avatar, 0) + 1
        record = returns.get(agent) or []
        kept = [r for r in record if "same_person" in r]
        held = [r for r in record if "possibly_same_as" in r]
        out[agent] = {"ids_per_person": dict(sorted(ids.items())),
                      "reassociated": len(kept), "reassociated_wrongly": sum(1 for r in kept if not r["same_person"]),
                      "held_open": len(held),
                      "held_open_truly_same": sum(1 for r in held if r["now"] in r["truth"])}
    return out
