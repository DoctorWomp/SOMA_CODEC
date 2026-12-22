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


def first_delivery(journal: list[dict[str, Any]], observer: str) -> dict[str, int]:
    """event id to the sim time of the first packet delivered to ``observer`` that carried that speech (S2c3: the
    evidence clock is the observer's packet, never the line's emission)."""
    out: dict[str, int] = {}
    for e in journal:
        if e["kind"] != "OBSERVATION_DELIVERED":
            continue
        p = e["payload"]
        if p.get("observer_id") != observer:
            continue
        for o in p.get("observations") or []:
            if o.get("kind") == "AUDIO_SPEECH" and o.get("event_id") and o["event_id"] not in out:
                out[o["event_id"]] = int(p["sim_time_ms"])
    return out


def utterance_labels(journal: list[dict[str, Any]], observer: str = "robot_r",
                     labels: dict[str, Any] | None = None, run: str | None = None,
                     scene: str | None = None) -> list[dict[str, Any]]:
    """One record per line ``observer`` heard (the COMMS event's ``delivered_to``), with intent, explicit
    addressing and ambiguity kept apart. ``label`` is the scored truth (the intent), None when unscored."""
    heard: dict[str, list[str]] = {}
    for e in journal:
        if e["kind"] == "COMMS_EVENT" and e["payload"].get("channel") == "LOCAL":
            heard[e["payload"].get("source_event_id")] = list(e["payload"].get("delivered_to") or [])
    authored = _authored(labels)
    delivered = first_delivery(journal, observer)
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
                    # S2c3: the scoring keys and the evidence clock. available_ms is absent when no packet carried the
                    # line to this observer (then the line has no evidence to read, never the emission time).
                    "run": run, "scene": scene, **({"available_ms": delivered[p["event_id"]]}
                                                   if p["event_id"] in delivered else {}),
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


# ---------- Scoring a reader against the labels (no PRISM here; every number is PROPOSED, S2-4) ----------
#
# v2 (the Sprint 2c Windows review): absence is never restraint: a read is frozen at the reply deadline, and a line
# with no read by then (MISSING), only later ones (LATE) or a malformed one earns nothing and fails coverage.
# v3 (the S2c2 recheck): a revision must be stamped on the clock of the evidence it reads, between the moment the
# line was available to this observer and the deadline (inclusive); one published earlier is a forecast, never an
# attribution. Revisions are validated before they are sorted (never a crash), ties are broken by revision number
# and a conflicting duplicate is MALFORMED. Each opportunity is one (run, observer, event): repeats are counted
# apart and never add to a denominator, and scenes are counted so one copied scene stays one scene. The A0 baseline
# must be proven to be on the same opportunities, observer, deadline and definition, else INCONCLUSIVE. A clean
# false-engagement count on a few negatives is not evidence of a low rate: its one-sided 95% upper bound must clear
# the limit too.
# v4 (the S2c3 review): the evidence clock comes from the observer's own packet (``available_ms`` from
# ``first_delivery``); a line no packet carried has no evidence (NO_EVIDENCE: no credit, coverage fails) and is never
# timed from its emission. Run and scene keys must be explicit (no scene falls back to a run). An A0 baseline must
# hold a valid record for every opportunity (a read, or a verified absence through the deadline); an empty, broken or
# partial baseline makes the comparison unavailable, never a 100% miss rate to beat.

SCORER_VERSION = "reads_v6"   # S2c5: A0's miss from its evidence; event keys validated (S2c4: windows, keys)
CANDIDATES = ("TO_ME", "TO_OTHER", "NOT_A_BID", "UNKNOWN")
STRENGTHS = ("COMMIT", "LEAN", "HELD_OPEN", "UNKNOWN")
OPEN = ("HELD_OPEN", "UNKNOWN")
REPLY_DUE_MS = 4000          # a reply is due this long after the line (D-87's deadline)
PROPOSED_GATES = {"coverage_min": 1.0, "false_engagement_max": 0.05, "ambiguous_held_open_min": 0.70,
                  "abstain_clear_positive_max": 0.20, "min_lines_per_group": 10, "min_scenes_per_group": 3}


def opportunity(row: dict[str, Any]) -> tuple[Any, Any, Any]:
    """One scoring opportunity: (run, observer, event). A row without a run is one run."""
    # S2c5: a missing event is flagged, not raised. S2c6: an id that is not a scalar (a list, a mapping) cannot be a
    # key; it becomes None here, and key_problems makes the result INCONCLUSIVE.
    return tuple(v if v is None or isinstance(v, (str, int)) and not isinstance(v, bool) else None
                 for v in (row.get("run"), row.get("observer"), row.get("event_id")))


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _lookup(reads: dict[Any, Any], row: dict[str, Any]) -> Any:
    key = opportunity(row)
    if key in reads:
        return reads[key]
    # S2c7: the single-run fallback uses the same checked event id as the tuple (never the raw, perhaps unhashable,
    # value).
    return reads.get(key[2]) if row.get("run") is None and key[2] is not None else None


def freeze_read(row: dict[str, Any], read: Any, due_ms: int = REPLY_DUE_MS,
                allow_instant: bool = False) -> dict[str, Any]:
    """The read that counts for ``row``: the latest valid revision published between the line's availability to this
    observer (``available_ms``, from its first delivered packet) and the deadline (the line's time + ``due_ms``),
    both inclusive. Status:

    - READ;
    - MISSING (nothing), LATE (only after the deadline), PREMATURE (only before the evidence was available: a
      forecast);
    - NO_EVIDENCE: the row has no ``available_ms`` (no packet carried the line to this observer); emission is never
      substituted;
    - VERIFIED_ABSENCE: an explicit ``{"absent_through_ms": t}`` with t at or past the deadline (a baseline's
      verified no-response; worth nothing as a reader's output);
    - MALFORMED with a reason."""
    def bad(reason: str) -> dict[str, Any]:
        return {"status": "MALFORMED", "reason": reason, "candidate": None, "strength": None, "forecasts": 0}

    def plain(status: str, forecasts: int = 0) -> dict[str, Any]:
        return {"status": status, "reason": None, "candidate": None, "strength": None, "forecasts": forecasts}
    if not _is_int(row.get("at_ms")):
        return bad("ROW_WITHOUT_CLOCK")
    available = row.get("available_ms")
    if available is None:
        return plain("NO_EVIDENCE")
    if not _is_int(available):
        return bad("ROW_WITHOUT_CLOCK")
    due = row["at_ms"] + due_ms
    if read is None:
        return plain("MISSING")
    if isinstance(read, dict) and "absent_through_ms" in read:
        t = read["absent_through_ms"]
        if not _is_int(t) or set(read) != {"absent_through_ms"}:
            return bad("BAD_ABSENCE")
        return plain("VERIFIED_ABSENCE") if t >= due else bad("ABSENCE_BEFORE_DEADLINE")
    if isinstance(read, tuple):
        if not allow_instant:
            return bad("INSTANT_SHORTHAND")
        read = [{"candidate": read[0], "strength": read[1] if len(read) > 1 else None, "at_ms": available,
                 "revision": 0}]
    revs = [read] if isinstance(read, dict) else read if isinstance(read, list) else None
    if revs is None:
        return bad("NOT_A_REVISION_LIST")
    if not revs:
        return plain("MISSING")
    for r in revs:
        if not isinstance(r, dict):
            return bad("NOT_A_MAPPING")
        if not _is_int(r.get("at_ms")) or not _is_int(r.get("revision")) or r["revision"] < 0:
            return bad("BAD_CLOCK")
        if r.get("candidate") not in CANDIDATES or r.get("strength") not in STRENGTHS:
            return bad("UNKNOWN_CATEGORY")
        if r["candidate"] == "UNKNOWN" and r["strength"] not in OPEN:
            return bad("COMMITTED_UNKNOWN")
    forecasts = sum(1 for r in revs if r["at_ms"] < available)
    timely = [r for r in revs if available <= r["at_ms"] <= due]
    if not timely:
        return plain("LATE" if any(r["at_ms"] > due for r in revs) else "PREMATURE", forecasts)
    top = max((r["at_ms"], r["revision"]) for r in timely)
    same = {(r["candidate"], r["strength"]) for r in timely if (r["at_ms"], r["revision"]) == top}
    if len(same) > 1:
        return bad("CONFLICTING_REVISIONS")
    cand, strength = next(iter(same))
    return {"status": "READ", "reason": None, "candidate": cand, "strength": strength, "forecasts": forecasts}


def upper_bound_95(errors: int, n: int) -> float | None:
    """The exact (Clopper-Pearson) one-sided 95% upper bound on a rate seen as ``errors`` of ``n``."""
    if n <= 0:
        return None
    if errors >= n:
        return 1.0
    from math import comb   # noqa: PLC0415

    def cdf(p: float) -> float:
        return sum(comb(n, k) * p ** k * (1 - p) ** (n - k) for k in range(errors + 1))
    lo, hi = errors / n, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if cdf(mid) > 0.05 else (lo, mid)
    return hi


def _groups(rows: list[dict[str, Any]]) -> tuple[dict[str, list], list, int]:
    seen: set = set()
    unique, dup = [], 0
    for r in rows:
        if not r.get("scored"):
            continue
        k = opportunity(r)
        if k in seen:
            dup += 1
            continue
        seen.add(k)
        unique.append(r)
    group: dict[str, list] = {"clear_positive": [], "clear_negative": [], "ambiguous": [], "to_group": [], "unrated": []}
    for r in unique:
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
    return group, unique, dup


BASELINE_VALID = ("READ", "VERIFIED_ABSENCE")


def _has_scene(row: dict[str, Any]) -> bool:
    """S2c7: a scene id is a non-blank string, like ``utterance_labels(..., scene=)``; a list, a mapping or blanks never
    count toward scene coverage."""
    scene = row.get("scene")
    return isinstance(scene, str) and bool(scene.strip())


def _sortable(v: Any) -> tuple:
    """A total order over identifiers of mixed or missing type (S2c4: one missing run among present ones raised
    TypeError while sorting)."""
    if v is None:
        return (0, 0, "")
    if _is_int(v):
        return (1, v, "")
    return (2, 0, str(v))


def _ordered(items: Any) -> list[list[Any]]:
    return sorted((list(w) for w in items), key=lambda w: tuple(_sortable(v) for v in w))


def evidence_window(row: dict[str, Any], due_ms: int = REPLY_DUE_MS) -> list[Any]:
    """One opportunity's evidence window, as A0 and a candidate must share it (S2c4): run, scene, observer, event,
    emission, availability to the observer and the absolute deadline."""
    at = row.get("at_ms")
    return [row.get("run"), row.get("scene"), row.get("observer"), row.get("event_id"), at, row.get("available_ms"),
            at + due_ms if _is_int(at) else None]


def key_problems(rows: list[dict[str, Any]]) -> list[str]:
    """Identifier problems in scored rows, checked before anything is grouped or sorted: a run or observer that is
    missing or not a non-empty string (S2c4)."""
    out = []
    scored = [r for r in rows if r.get("scored")]
    if any(not isinstance(r.get("run"), str) or not r.get("run") for r in scored):
        out.append("RUN_KEY_MISSING")
    if any(not isinstance(r.get("observer"), str) or not r.get("observer") for r in scored):
        out.append("OBSERVER_KEY_MISSING")
    if any(not isinstance(r.get("event_id"), str) or not r.get("event_id") for r in scored):
        out.append("EVENT_KEY_MISSING")
    return out


def evidence_miss(evidence: Any) -> float | None:
    """A0's effective miss recomputed from its per-opportunity evidence (S2c5): a clear positive counts as found only
    when A0 READ it as TO_ME with a committed strength. None when the evidence is empty or any entry is malformed (a
    status outside READ / VERIFIED_ABSENCE, a category outside the vocabulary, a VERIFIED_ABSENCE carrying a read)."""
    if not isinstance(evidence, list) or not evidence:
        return None
    found = 0
    for e in evidence:
        if not isinstance(e, dict):
            return None
        st, cand, strength = e.get("status"), e.get("candidate"), e.get("strength")
        if st == "VERIFIED_ABSENCE":
            if cand is not None or strength is not None:
                return None
            continue
        if st != "READ" or cand not in CANDIDATES or strength not in STRENGTHS or (
                cand == "UNKNOWN" and strength not in OPEN):
            return None
        found += cand == "TO_ME" and strength not in OPEN
    return (len(evidence) - found) / len(evidence)


def matched_baseline(rows: list[dict[str, Any]], reads: dict[Any, Any], due_ms: int = REPLY_DUE_MS,
                     allow_instant: bool = False) -> dict[str, Any]:
    """The A0 baseline as a record ``score_reads`` can join (S2c3): its effective miss on these rows' clear
    positives, the opportunities, observers, deadline and scorer version it was computed on, and **its own evidence
    per opportunity**: each clear positive's evidence window (``evidence_window``) with the status, candidate and
    strength A0 had there (S2c4: the join bound keys only, so A0 computed on shifted clocks still matched).
    ``complete`` is True only when every clear positive has a valid baseline record (a READ, or a VERIFIED_ABSENCE
    through the deadline) and valid keys; an empty, malformed, partial or unkeyed baseline is incomplete, and an
    incomplete baseline cannot carry a comparison."""
    group, _, _ = _groups(rows)
    pos = group["clear_positive"]
    evidence = []
    for r in pos:
        f = freeze_read(r, _lookup(reads, r), due_ms, allow_instant)
        evidence.append({"window": evidence_window(r, due_ms), "status": f["status"], "candidate": f["candidate"],
                         "strength": f["strength"]})
    evidence.sort(key=lambda e: tuple(_sortable(v) for v in e["window"]))
    status: dict[str, int] = {}
    for e in evidence:
        status[e["status"]] = status.get(e["status"], 0) + 1
    out = score_reads(rows, reads, None, due_ms, min_lines=0, min_scenes=0, allow_instant=allow_instant)
    return {"effective_miss": out["effective_miss"], "keys": _ordered(map(opportunity, pos)),
            "observers": sorted({str(r.get("observer")) for r in pos}), "due_ms": due_ms,
            "definition": SCORER_VERSION, "record_status": status, "evidence": evidence,
            "key_problems": key_problems(pos),
            "complete": bool(pos) and not key_problems(pos) and all(map(_has_scene, pos))
            and set(status) <= set(BASELINE_VALID)}


def score_reads(rows: list[dict[str, Any]], reads: dict[Any, Any], a0: dict[str, Any] | None = None,
                due_ms: int = REPLY_DUE_MS, min_lines: int | None = None, min_scenes: int | None = None,
                allow_instant: bool = False) -> dict[str, Any]:
    """Score a reader against the labels at the reply deadline.

    Opportunities are unique (run, observer, event); repeats are counted (``duplicate_rows``) and dropped. Groups:
    clear positives, clear negatives, ambiguous; apart: TO_GROUP and unrated ambiguity. Measures: coverage, false
    engagement (with its 95% upper bound), effective miss (split into wrong commitment, explicit abstention and
    absent output), abstention on clear positives, ambiguous held open. ``a0`` must be ``matched_baseline`` on the
    same opportunities, observers, deadline and definition, else the comparison is INCONCLUSIVE (A0_UNMATCHED), and
    on the same evidence window per opportunity, else A0_WINDOWS_DIFFER (S2c4). A missing run or observer key is
    invalid input: INCONCLUSIVE with RUN_KEY_MISSING / OBSERVER_KEY_MISSING / EVENT_KEY_MISSING, whatever the gates
    say (S2c4, S2c5). A0's effective miss must equal the one recomputed from its evidence (``evidence_miss``), else
    A0_INCONSISTENT (S2c5).

    ``verdict``: FAIL when a gate fails; INCONCLUSIVE when a gate cannot be computed, a group has too few unique
    lines or scenes, A0 is unmatched, or false engagement passes on its point estimate but not its upper bound;
    else PASS. ``reasons`` names each INCONCLUSIVE cause."""
    need = PROPOSED_GATES["min_lines_per_group"] if min_lines is None else min_lines
    need_scenes = PROPOSED_GATES["min_scenes_per_group"] if min_scenes is None else min_scenes
    group, unique, dup = _groups(rows)
    frozen = {opportunity(r): freeze_read(r, _lookup(reads, r), due_ms, allow_instant) for r in unique}
    required = group["clear_positive"] + group["clear_negative"] + group["ambiguous"]
    status_counts: dict[str, int] = {}
    malformed: dict[str, int] = {}
    for r in required:
        f = frozen[opportunity(r)]
        status_counts[f["status"]] = status_counts.get(f["status"], 0) + 1
        if f["reason"]:
            malformed[f["reason"]] = malformed.get(f["reason"], 0) + 1

    def share(n: int, d: int) -> float | None:
        return n / d if d else None

    def committed(r, cand=None):
        f = frozen[opportunity(r)]
        return f["status"] == "READ" and f["strength"] not in OPEN and (cand is None or f["candidate"] == cand)

    def opened(r):
        f = frozen[opportunity(r)]
        return f["status"] == "READ" and f["strength"] in OPEN

    pos, neg, amb = group["clear_positive"], group["clear_negative"], group["ambiguous"]
    fe_count = sum(1 for r in neg if committed(r, "TO_ME"))
    miss_split = {"wrong_commitment": sum(1 for r in pos if committed(r) and not committed(r, "TO_ME")),
                  "explicit_abstention": sum(1 for r in pos if opened(r)),
                  "absent": sum(1 for r in pos if frozen[opportunity(r)]["status"] != "READ")}
    m = {"coverage": share(status_counts.get("READ", 0), len(required)),
         "false_engagement": share(fe_count, len(neg)),
         "false_engagement_upper95": upper_bound_95(fe_count, len(neg)),
         "effective_miss": share(sum(miss_split.values()), len(pos)),
         "abstain_clear_positive": share(miss_split["explicit_abstention"], len(pos)),
         "ambiguous_held_open": share(sum(1 for r in amb if opened(r)), len(amb))}
    g = PROPOSED_GATES
    reasons: list[str] = []
    a0_ok = None
    if a0 is not None and isinstance(a0, dict):
        keys = _ordered(map(opportunity, pos))
        windows = _ordered(evidence_window(r, due_ms) for r in pos)
        ev = a0.get("evidence")
        ev_ok = isinstance(ev, list) and all(isinstance(e, dict) and isinstance(e.get("window"), list) for e in ev)
        a0_ok = (a0.get("definition") == SCORER_VERSION and a0.get("due_ms") == due_ms and a0.get("keys") == keys
                 and a0.get("observers") == sorted({str(r.get("observer")) for r in pos}) and ev_ok)
        if not a0_ok:
            reasons.append("A0_UNMATCHED")
        elif _ordered(e["window"] for e in ev) != windows:
            # The same ids on a different evidence window (S2c4): never compared.
            a0_ok = False
            reasons.append("A0_WINDOWS_DIFFER")
        elif (a0.get("complete") is not True or not pos
              or any(e.get("status") not in BASELINE_VALID for e in ev)):
            a0_ok = False
            reasons.append("A0_INCOMPLETE")
        else:
            # S2c5: the summary must agree with the evidence it was joined on; the evidence's value is the one used.
            derived = evidence_miss(ev)
            reported = a0.get("effective_miss")
            if derived is None or not isinstance(reported, (int, float)) or isinstance(reported, bool) \
                    or reported != derived:
                a0_ok = False
                reasons.append("A0_INCONSISTENT")
            else:
                a0 = {**a0, "effective_miss": derived}
    else:
        reasons.append("A0_UNMATCHED" if a0 is not None else "A0_MISSING")
    invalid_keys = key_problems(rows)
    reasons += invalid_keys
    if not all(map(_has_scene, required)):
        reasons.append("SCENE_KEY_MISSING")

    def gate(value, ok):
        return None if value is None else ok(value)
    gates = {"coverage": gate(m["coverage"], lambda v: v >= g["coverage_min"]),
             "false_engagement": gate(m["false_engagement"], lambda v: v <= g["false_engagement_max"]),
             "abstain_clear_positive": gate(m["abstain_clear_positive"], lambda v: v <= g["abstain_clear_positive_max"]),
             "ambiguous_held_open": gate(m["ambiguous_held_open"], lambda v: v >= g["ambiguous_held_open_min"]),
             "effective_miss_vs_a0": None if m["effective_miss"] is None or not a0_ok
             else m["effective_miss"] <= a0["effective_miss"]}
    if gates["false_engagement"] and (m["false_engagement_upper95"] or 0) > g["false_engagement_max"]:
        reasons.append("FALSE_ENGAGEMENT_UNDERPOWERED")
    scenes = {k: len({r["scene"] for r in v if _has_scene(r)}) for k, v in group.items()}
    short = [k for k in ("clear_positive", "clear_negative", "ambiguous") if len(group[k]) < need]
    few_scenes = [k for k in ("clear_positive", "clear_negative", "ambiguous") if scenes[k] < need_scenes]
    reasons += [f"FEW_LINES:{k}" for k in short] + [f"FEW_SCENES:{k}" for k in few_scenes]
    reasons += [f"NO_VALUE:{k}" for k, v in gates.items() if v is None and k != "effective_miss_vs_a0"]
    if invalid_keys:
        verdict = "INCONCLUSIVE"     # invalid input (S2c4): the opportunities cannot be joined, so nothing is judged
    elif any(v is False for v in gates.values()):
        verdict = "FAIL"
    elif reasons:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "PASS"
    return {"scorer": SCORER_VERSION, "lines": {k: len(v) for k, v in group.items()}, "scenes": scenes,
            "unique_opportunities": len(unique), "duplicate_rows": dup, "read_status": status_counts,
            "malformed": malformed,
            "forecasts": sum(frozen[opportunity(r)]["forecasts"] for r in required), **m,
            "effective_miss_split": miss_split, "a0": a0 if a0_ok else None, "gates": gates,
            "short_groups": short, "min_lines_per_group": need, "min_scenes_per_group": need_scenes,
            "reasons": reasons, "verdict": verdict}
