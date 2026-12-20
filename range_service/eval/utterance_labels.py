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
#
# The Sprint 2c Windows review: a reader that left out its output for an ambiguous line got full credit for holding
# it open, and one with no output at all passed. Absence is now never restraint: a read is frozen at the reply
# deadline (the latest revision published by then), and a line with no read by then (MISSING), only later ones
# (LATE) or a malformed one (MALFORMED) earns nothing and fails coverage. Every number below is PROPOSED (S2-4).

CANDIDATES = ("TO_ME", "TO_OTHER", "NOT_A_BID", "UNKNOWN")
STRENGTHS = ("COMMIT", "LEAN", "HELD_OPEN", "UNKNOWN")
OPEN = ("HELD_OPEN", "UNKNOWN")
REPLY_DUE_MS = 4000          # a reply is due this long after the line (D-87's deadline)
PROPOSED_GATES = {"coverage_min": 1.0, "false_engagement_max": 0.05, "ambiguous_held_open_min": 0.70,
                  "abstain_clear_positive_max": 0.20, "min_lines_per_group": 10}


def _revisions(read: Any) -> list[dict[str, Any]]:
    """A reader's output for one line: a (candidate, strength) pair (published at once), or a list of revisions
    {candidate, strength, at_ms[, revision]}."""
    if read is None:
        return []
    if isinstance(read, tuple):
        return [{"candidate": read[0], "strength": read[1] if len(read) > 1 else None, "at_ms": None}]
    return list(read) if isinstance(read, list) else [read]


def freeze_read(row: dict[str, Any], read: Any, due_ms: int = REPLY_DUE_MS) -> dict[str, Any]:
    """The read that counts for ``row``: the latest revision published by the reply deadline. status READ, MISSING
    (nothing), LATE (only after the deadline) or MALFORMED (a candidate or strength outside the categories, or a
    committed UNKNOWN)."""
    due = row["at_ms"] + due_ms if row.get("at_ms") is not None else None
    revs = _revisions(read)
    if not revs:
        return {"status": "MISSING", "candidate": None, "strength": None}
    timely = [r for r in revs if r.get("at_ms") is None or due is None or r["at_ms"] <= due]
    if not timely:
        return {"status": "LATE", "candidate": None, "strength": None}
    r = max(timely, key=lambda x: (x.get("at_ms") or 0, x.get("revision") or 0))
    cand, strength = r.get("candidate"), r.get("strength")
    if cand not in CANDIDATES or strength not in STRENGTHS or (cand == "UNKNOWN" and strength not in OPEN):
        return {"status": "MALFORMED", "candidate": cand, "strength": strength}
    return {"status": "READ", "candidate": cand, "strength": strength}


def score_reads(rows: list[dict[str, Any]], reads: dict[str, Any], a0_effective_miss: float | None = None,
                due_ms: int = REPLY_DUE_MS, min_lines: int | None = None) -> dict[str, Any]:
    """Score a reader against the labels at the reply deadline.

    Groups (scored lines only): clear positives (TO_ME, rated CLEAR), clear negatives (TO_OTHER or NOT_A_BID, rated
    CLEAR), ambiguous (rated AMBIGUOUS, any intent), and apart: TO_GROUP (announcements), and lines whose ambiguity
    was never rated (``unrated``: not clear until the observer's evidence has been assessed).

    - **coverage**: the share of required lines (clear and ambiguous) with a READ by the deadline;
    - **false engagement**: committed (COMMIT/LEAN) TO_ME on clear negatives;
    - **effective miss**: clear positives without a committed TO_ME by the deadline, split into wrong commitment,
      explicit abstention and absent output (missing, late, malformed), compared with A0's on the same lines and
      cutoff (``a0_effective_miss``, required for a PASS);
    - **abstention on clear positives**: explicit HELD_OPEN/UNKNOWN reads (proposed ceiling 20%);
    - **ambiguous held open**: explicit HELD_OPEN/UNKNOWN reads on ambiguous lines (an absent read is not one).

    ``verdict``: FAIL when any gate fails, INCONCLUSIVE when a gate cannot be computed, a group is under
    ``min_lines`` or A0 is missing, else PASS. A missing denominator never counts as success."""
    need = PROPOSED_GATES["min_lines_per_group"] if min_lines is None else min_lines
    scored = [r for r in rows if r.get("scored")]
    group = {"clear_positive": [], "clear_negative": [], "ambiguous": [], "to_group": [], "unrated": []}
    for r in scored:
        if r["intent"] == "TO_GROUP":
            group["to_group"].append(r)
        elif r.get("ambiguity") == "AMBIGUOUS":
            group["ambiguous"].append(r)
        elif r.get("ambiguity") != "CLEAR":
            group["unrated"].append(r)
        elif r["intent"] == "TO_ME":
            group["clear_positive"].append(r)
        else:
            group["clear_negative"].append(r)
    frozen = {r["event_id"]: freeze_read(r, reads.get(r["event_id"]), due_ms) for r in scored}
    status_counts: dict[str, int] = {}
    required = group["clear_positive"] + group["clear_negative"] + group["ambiguous"]
    for r in required:
        st = frozen[r["event_id"]]["status"]
        status_counts[st] = status_counts.get(st, 0) + 1

    def share(n: int, d: int) -> float | None:
        return n / d if d else None

    def committed(r, cand=None):
        f = frozen[r["event_id"]]
        return f["status"] == "READ" and f["strength"] not in OPEN and (cand is None or f["candidate"] == cand)

    def opened(r):
        f = frozen[r["event_id"]]
        return f["status"] == "READ" and f["strength"] in OPEN

    pos, neg, amb = group["clear_positive"], group["clear_negative"], group["ambiguous"]
    miss_split = {"wrong_commitment": sum(1 for r in pos if committed(r) and not committed(r, "TO_ME")),
                  "explicit_abstention": sum(1 for r in pos if opened(r)),
                  "absent": sum(1 for r in pos if frozen[r["event_id"]]["status"] != "READ")}
    m = {"coverage": share(status_counts.get("READ", 0), len(required)),
         "false_engagement": share(sum(1 for r in neg if committed(r, "TO_ME")), len(neg)),
         "effective_miss": share(sum(miss_split.values()), len(pos)),
         "abstain_clear_positive": share(miss_split["explicit_abstention"], len(pos)),
         "ambiguous_held_open": share(sum(1 for r in amb if opened(r)), len(amb))}
    g = PROPOSED_GATES

    def gate(value, ok):
        return None if value is None else ok(value)
    gates = {"coverage": gate(m["coverage"], lambda v: v >= g["coverage_min"]),
             "false_engagement": gate(m["false_engagement"], lambda v: v <= g["false_engagement_max"]),
             "abstain_clear_positive": gate(m["abstain_clear_positive"], lambda v: v <= g["abstain_clear_positive_max"]),
             "ambiguous_held_open": gate(m["ambiguous_held_open"], lambda v: v >= g["ambiguous_held_open_min"]),
             "effective_miss_vs_a0": None if m["effective_miss"] is None or a0_effective_miss is None
             else m["effective_miss"] <= a0_effective_miss}
    short = [k for k in ("clear_positive", "clear_negative", "ambiguous") if len(group[k]) < need]
    if any(v is False for v in gates.values()):
        verdict = "FAIL"
    elif short or any(v is None for v in gates.values()):
        verdict = "INCONCLUSIVE"
    else:
        verdict = "PASS"
    return {"lines": {k: len(v) for k, v in group.items()}, "read_status": status_counts, **m,
            "effective_miss_split": miss_split, "a0_effective_miss": a0_effective_miss, "gates": gates,
            "short_groups": short, "min_lines_per_group": need, "verdict": verdict}
