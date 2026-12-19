"""Evaluator truth for PRISM's first question, "who is this line for?" (G5_SPRINT2_PLAN §5; preparation, shadow only).

S2c correction (the S2b Windows review): sprint 2b labelled any line without the world's ``addressee_id`` as
NOT_A_BID, so all three real-model guided trials scored the owner's rear cue "Sorry, wait, I'm over here" (said to
anyone nearby, meant for Robot R) as no bid at all. Three evaluator-only facts are now kept apart for each line an
observer heard:

- **intent**: whom the speaker meant to reach. From the scenario author's label (``configs/labels/<SCENARIO>.yaml``,
  ``AUTHORED``), else from the world's explicit addressee (``EXPLICIT``: the speaker's action named a recipient),
  else **unlabelled** (``UNLABELLED``: excluded from scored truth and reported as coverage, never guessed). An
  authored label that disagrees with the explicit addressee is a ``CONFLICT``, also unscored. Per observer it reads
  ``TO_ME``, ``TO_OTHER``, ``TO_GROUP`` (an announcement to everyone present, the observer among them) or
  ``NOT_A_BID`` (an authored non-bid: self-talk, a remark to no one);
- **explicit**: whether the speaker explicitly addressed anyone (``TO_ME``, ``TO_OTHER`` or ``NONE``): the world's
  ``addressee_id``, which never reaches an A0 packet (D-137);
- **ambiguity**: whether the evidence available to *this* observer when a reply was due left the recipient open
  (``CLEAR`` or ``AMBIGUOUS``), authored per observer; unlabelled when the author said nothing. The rear cue is
  intended for Robot R and AMBIGUOUS from Robot R's side: holding it open is right, missing it entirely is not.

Nothing here reaches an agent: the label files are read only by evaluators (never by the runner, the agents, the
senses, HORIZON or Godot; tests/test_utterance_labels.py checks the imports and that changing only a label changes
no journal or prompt). The records hold no words (the event id ties them to the journal). Keep the output local.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

import yaml

LABELS_DIR = Path(__file__).resolve().parents[2] / "configs" / "labels"
INTENT_TARGETS = ("ALL", "NONE")          # besides a cast id: everyone present, or no one (a genuine non-bid)
AMBIGUITY = ("CLEAR", "AMBIGUOUS")


def load_labels(scenario_id: str, labels_dir: Path | None = None) -> dict[str, Any] | None:
    """The scenario's authored labels, or None when it has none (every line then falls back to EXPLICIT or
    UNLABELLED)."""
    path = (labels_dir or LABELS_DIR) / f"{scenario_id}.yaml"
    if not path.is_file():
        return None
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def label_problems(labels: dict[str, Any], cast: set[str]) -> list[str]:
    """What is wrong with a label file, against its scenario's cast."""
    out = []
    if labels.get("schema_version") != "1.0":
        out.append("schema_version must be \"1.0\"")
    seen = set()
    for i, ln in enumerate(labels.get("lines") or []):
        where = f"lines[{i}]"
        if not isinstance(ln, dict):
            out.append(f"{where}: not a mapping")
            continue
        unknown = set(ln) - {"id", "speaker", "text", "nth", "intent", "ambiguity", "note"}
        if unknown:
            out.append(f"{where}: unknown keys {sorted(unknown)}")
        if ln.get("speaker") not in cast:
            out.append(f"{where}: speaker {ln.get('speaker')!r} is not in the cast")
        if not isinstance(ln.get("text"), str) or not ln["text"]:
            out.append(f"{where}: text is required")
        key = (ln.get("speaker"), ln.get("text"), int(ln.get("nth", 1)))
        if key in seen:
            out.append(f"{where}: the same speaker, text and nth twice")
        seen.add(key)
        to = (ln.get("intent") or {}).get("to") if isinstance(ln.get("intent"), dict) else None
        if "intent" in ln and to not in cast and to not in INTENT_TARGETS:
            out.append(f"{where}: intent.to must be a cast id, ALL or NONE")
        for obs, amb in (ln.get("ambiguity") or {}).items():
            if obs not in cast or amb not in AMBIGUITY:
                out.append(f"{where}: ambiguity {obs}: {amb} (an observer in the cast: CLEAR or AMBIGUOUS)")
    return out


def _authored(labels: dict[str, Any] | None) -> dict[tuple[str, str, int], dict[str, Any]]:
    return {(ln["speaker"], ln["text"], int(ln.get("nth", 1))): ln for ln in (labels or {}).get("lines") or []}


def _relative(target: str | None, observer: str) -> str | None:
    if target is None:
        return None
    if target == "NONE":
        return "NOT_A_BID"
    if target == "ALL":
        return "TO_GROUP"
    return "TO_ME" if target == observer else "TO_OTHER"


def utterance_labels(journal: list[dict[str, Any]], observer: str = "robot_r",
                     labels: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """One record per line ``observer`` heard (the COMMS event's ``delivered_to``), with intent, explicit
    addressing and ambiguity kept apart. ``label`` is the scored truth (the intent), None when unscored."""
    heard: dict[str, list[str]] = {}
    for e in journal:
        if e["kind"] == "COMMS_EVENT" and e["payload"].get("channel") == "LOCAL":
            heard[e["payload"].get("source_event_id")] = list(e["payload"].get("delivered_to") or [])
    authored = _authored(labels)
    nth: Counter = Counter()
    out = []
    for e in journal:
        if e["kind"] != "SPEECH_EMITTED":
            continue
        p = e["payload"]
        speaker, text = p.get("avatar_id"), p.get("text") or ""
        nth[(speaker, text)] += 1
        if speaker == observer or p.get("event_id") not in heard:
            continue
        listeners = heard[p["event_id"]]
        if observer not in listeners:
            continue
        addressee = p.get("addressee_id")
        explicit = "NONE" if addressee is None else ("TO_ME" if addressee == observer else "TO_OTHER")
        line = authored.get((speaker, text, nth[(speaker, text)]))
        authored_to = ((line or {}).get("intent") or {}).get("to")
        if authored_to is not None and addressee is not None and authored_to != addressee:
            source, intent = "CONFLICT", None
        elif authored_to is not None:
            source, intent = "AUTHORED", _relative(authored_to, observer)
        elif addressee is not None:
            source, intent = "EXPLICIT", _relative(addressee, observer)
        else:
            source, intent = "UNLABELLED", None
        ambiguity = ((line or {}).get("ambiguity") or {}).get(observer)
        out.append({"event_id": p["event_id"], "at_ms": int(e["sim_time_ms"]), "speaker": speaker,
                    "addressee": addressee, "observer": observer, "line_id": (line or {}).get("id"),
                    "intent": intent, "intent_source": source, "explicit": explicit, "ambiguity": ambiguity,
                    "label": intent, "scored": intent is not None,
                    "listeners": len(listeners), "modality": p.get("modality")})
    return out


def label_counts(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Scored labels, sources, ambiguity, and coverage: the share of heard lines that carry a scored intent."""
    counts: dict[str, Any] = {"TO_ME": 0, "TO_OTHER": 0, "TO_GROUP": 0, "NOT_A_BID": 0}
    for r in rows:
        if r["scored"]:
            counts[r["label"]] += 1
    counts["by_source"] = dict(Counter(r["intent_source"] for r in rows))
    counts["ambiguity"] = dict(Counter(r["ambiguity"] or "UNLABELLED" for r in rows))
    counts["heard"] = len(rows)
    counts["scored"] = sum(1 for r in rows if r["scored"])
    counts["coverage"] = counts["scored"] / len(rows) if rows else None
    return counts


# ---------- Scoring a reader against the labels (S2c: the gates PRISM v0 would face; no PRISM here) ----------

PROPOSED_GATES = {"false_engagement_max": 0.05, "ambiguous_held_open_min": 0.70}   # G5_SPRINT2_PLAN §5.5 (S2-4)
OPEN = ("HELD_OPEN", "UNKNOWN")


def score_reads(rows: list[dict[str, Any]], reads: dict[str, tuple[str, str]],
                a0_missed_share: float | None = None) -> dict[str, Any]:
    """Score a reader's published reads, ``reads[event_id] = (candidate, strength)`` with candidate TO_ME,
    TO_OTHER, NOT_A_BID or UNKNOWN and strength COMMIT, LEAN, HELD_OPEN or UNKNOWN, on the scored lines.

    - false engagement: COMMIT or LEAN TO_ME on a clear line not for the observer (TO_OTHER, NOT_A_BID);
    - missed bid: a clear TO_ME line read COMMIT or LEAN as something else;
    - abstention on clear positives: a clear TO_ME line held open (S2c: §5.5 has no gate on this, so an
      always-abstaining reader passes every proposed gate; ``abstain_clear_positive`` is reported beside them);
    - ambiguous held open: AMBIGUOUS lines read HELD_OPEN or UNKNOWN.
    TO_GROUP lines are reported apart (an announcement includes the observer but solicits no reply). Lines with no
    ambiguity label count as clear only when their intent is EXPLICIT or AUTHORED and no one said AMBIGUOUS."""
    def read(r):
        return reads.get(r["event_id"], ("UNKNOWN", "UNKNOWN"))
    scored = [r for r in rows if r["scored"]]
    clear = [r for r in scored if r["ambiguity"] != "AMBIGUOUS"]
    amb = [r for r in scored if r["ambiguity"] == "AMBIGUOUS"]
    neg = [r for r in clear if r["intent"] in ("TO_OTHER", "NOT_A_BID")]
    pos = [r for r in clear if r["intent"] == "TO_ME"]
    committed = [r for r in pos if read(r)[1] not in OPEN]

    def share(n, d):
        return n / d if d else None
    fe = share(sum(1 for r in neg if read(r)[1] not in OPEN and read(r)[0] == "TO_ME"), len(neg))
    missed = share(sum(1 for r in committed if read(r)[0] != "TO_ME"), len(pos))
    abstain = share(sum(1 for r in pos if read(r)[1] in OPEN), len(pos))
    held = share(sum(1 for r in amb if read(r)[1] in OPEN), len(amb))
    gates = {"false_engagement": None if fe is None else fe <= PROPOSED_GATES["false_engagement_max"],
             "missed_bids": None if missed is None or a0_missed_share is None else missed <= a0_missed_share,
             "ambiguous_held_open": None if held is None else held >= PROPOSED_GATES["ambiguous_held_open_min"]}
    return {"lines": {"clear_negative": len(neg), "clear_positive": len(pos), "ambiguous": len(amb),
                      "to_group": sum(1 for r in scored if r["intent"] == "TO_GROUP")},
            "false_engagement": fe, "missed_bids": missed, "abstain_clear_positive": abstain,
            "ambiguous_held_open": held, "proposed_gates": gates,
            "passes_proposed_gates": all(v is not False for v in gates.values()) and any(v for v in gates.values())}
