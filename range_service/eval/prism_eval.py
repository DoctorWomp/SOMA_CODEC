"""PRISM Q-A's evaluation, frozen before any rule is tuned (S2-4; D-196). EVALUATOR-LEVEL.

Policy (``POLICY``; any change is a new version, recorded in DECISIONS.md):
- **Scenes:** the synthetic corpus (``prism_corpus``), split by scene into ``dev`` (rules may be tuned on it),
  ``heldout`` (scored, first results reported before any further tuning) and ``sealed`` (untouched: scoring it needs
  ``allow_sealed=True`` and is reported in the docs when it is used). Seeds are fixed per split.
- **Truth:** ``utterance_labels`` on each scene's journal and labels, unchanged (the latest scorer, ``reads_v6``).
- **Reader:** fed exactly what an A0 observer receives: its packets, its conversation partner, its own lines. Labels,
  event and observation ids, world names and evaluator truth never reach it (``feed`` takes no labels).
- **A0 baseline:** A0's interim rule (D-139): a line is Robot R's when it comes from its established partner while its
  head faces them (``a0_read``); anything else is a verified non-response through the deadline. ``matched_baseline``
  joins it on the same evidence windows.
- **Gates:** ``PROPOSED_GATES`` as they stand; nothing here loosens one. Too little evidence is INCONCLUSIVE.
- **Equivalence** (``equivalence_problems``): the reads must not move when only hidden or meaningless things change:
  labels, ids, the order of items in a packet, voice level alone, the start time, or packets after the read.
"""

from __future__ import annotations

import copy
import json
import math
from pathlib import Path
from typing import Any, Callable, Iterable

from range_service.eval.prism_corpus import OBSERVER, build_scene, corpus_fingerprint, scene_ids
from range_service.eval.utterance_labels import REPLY_DUE_MS, matched_baseline, score_reads, utterance_labels

POLICY = {"version": "prism_eval_v1", "per_template": 6,
          "seeds": {"dev": [0, 1], "heldout": [100, 101], "sealed": [900, 901]}}

Reader = Any     # has .on_packet(packet, situation) -> None and .reads() -> {event_id: [revision, ...]}


class SealedSplit(RuntimeError):
    """The sealed split was asked for without ``allow_sealed``."""


def frozen_fingerprint(split: str) -> str:
    return corpus_fingerprint(split, POLICY["seeds"][split], POLICY["per_template"])


# ---------- what the reader sees ----------

def feed(reader: Reader, packets: Iterable[dict[str, Any]], situation: dict[str, Any]) -> dict[str, Any]:
    """Run a reader over an observer's packets, in order, with its own conversation state; its reads per line."""
    for p in packets:
        reader.on_packet(copy.deepcopy(p), dict(situation))
    return reader.reads()


def a0_read(item: dict[str, Any], partner: str | None, head_yaw_rad: float, at_ms: int) -> Any:
    """A0's interim rule for one heard line (D-139; ``runtime._honest_lines``): from the partner, while facing them,
    it is Robot R's; else A0 publishes nothing (a verified absence through the reply deadline)."""
    from range_service.agents.runtime import FACING_RAD   # noqa: PLC0415

    track, bearing = item.get("track_id"), item.get("bearing_rad")
    facing = bearing is not None and abs(math.remainder(bearing - head_yaw_rad, math.tau)) <= FACING_RAD
    if track is not None and track == partner and facing:
        return [{"candidate": "TO_ME", "strength": "COMMIT", "at_ms": at_ms, "revision": 0}]
    return None


def a0_reads(packets: Iterable[dict[str, Any]], partner_at: Callable[[int], str | None]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for p in packets:
        t = int(p["sim_time_ms"])
        for item in p.get("observations") or []:
            if item.get("kind") != "AUDIO_SPEECH" or item.get("event_id") in out:
                continue
            out[item["event_id"]] = a0_read(item, partner_at(t), (p.get("observer_pose") or {}).get("head_yaw_rad") or 0.0, t)
    return out


# ---------- scoring ----------

def _score(rows: list[dict[str, Any]], reads: dict[Any, Any], base: dict[Any, Any]) -> dict[str, Any]:
    due = {(r["run"], r["observer"], r["event_id"]): r["at_ms"] + REPLY_DUE_MS for r in rows}
    a0 = matched_baseline(rows, {k: (v if v is not None else {"absent_through_ms": due[k]}) for k, v in base.items()
                                 if k in due})
    out = score_reads(rows, reads, a0)
    out["a0_effective_miss"] = a0["effective_miss"]
    return out


def scene_rows(split: str, make_reader: Callable[[], Reader], allow_sealed: bool = False,
               seeds: list[int] | None = None) -> tuple[list[dict[str, Any]], dict[Any, Any], dict[Any, Any]]:
    """(rows, the reader's reads, A0's reads) over a split of the corpus."""
    if split == "sealed" and not allow_sealed:
        raise SealedSplit("the sealed split stays untouched until verification (POLICY)")
    rows: list[dict[str, Any]] = []
    reads: dict[Any, Any] = {}
    base: dict[Any, Any] = {}
    for sid in scene_ids(split, POLICY["per_template"]):
        for seed in (POLICY["seeds"][split] if seeds is None else seeds):
            s = build_scene(sid, seed)
            rows += utterance_labels(s["journal"], OBSERVER, s["labels"], run=s["run"], scene=s["scene"])
            got = feed(make_reader(), s["packets"], s["situation"])
            partner = s["situation"]["partner"]
            for eid, read in a0_reads(s["packets"], lambda _t, partner=partner: partner).items():
                base[(s["run"], OBSERVER, eid)] = read
            for eid, revs in got.items():
                reads[(s["run"], OBSERVER, eid)] = revs
    return rows, reads, base


def score_split(split: str, make_reader: Callable[[], Reader], allow_sealed: bool = False) -> dict[str, Any]:
    rows, reads, base = scene_rows(split, make_reader, allow_sealed)
    out = _score(rows, reads, base)
    out["split"], out["policy"] = split, POLICY["version"]
    out["failures"] = failures(rows, reads)
    return out


def failures(rows: list[dict[str, Any]], reads: dict[Any, Any]) -> list[dict[str, Any]]:
    """Every scored line whose read at the deadline was wrong for its class, for the report (no words)."""
    from range_service.eval.utterance_labels import OPEN, freeze_read   # noqa: PLC0415
    out = []
    for r in rows:
        if r["intent"] == "TO_GROUP" or r["ambiguity"] not in ("CLEAR", "AMBIGUOUS"):
            continue
        f = freeze_read(r, reads.get((r["run"], r["observer"], r["event_id"])))
        committed = f["status"] == "READ" and f["strength"] not in OPEN
        if r["ambiguity"] == "AMBIGUOUS":
            kind = None if f["status"] == "READ" and f["strength"] in OPEN else "AMBIGUOUS_NOT_HELD"
        elif r["intent"] == "TO_ME":
            kind = None if committed and f["candidate"] == "TO_ME" else ("MISS_WRONG" if committed else "MISS_OPEN")
        else:
            kind = "FALSE_ENGAGEMENT" if committed and f["candidate"] == "TO_ME" else None
        if kind:
            out.append({"scene": r["scene"], "run": r["run"], "event_id": r["event_id"], "kind": kind,
                        "intent": r["intent"], "candidate": f["candidate"], "strength": f["strength"],
                        "status": f["status"]})
    return out


# ---------- real runs ----------

def run_rows(run_dir: Path, observer: str = OBSERVER) -> dict[str, Any]:
    """The same rows and reads for a real run on A0: its journal and labels; PRISM's recorded revisions
    (``horizon/prism.jsonl``); A0's reads as the runtime took them (its ``heard`` inputs)."""
    from range_service.eval.utterance_labels import load_labels   # noqa: PLC0415
    from range_service.horizon.replay import _jsonl   # noqa: PLC0415

    scenario = json.loads((run_dir / "run_manifest.json").read_text(encoding="utf-8"))["scenario_id"]
    journal = _jsonl(run_dir / "journal.jsonl")
    rows = utterance_labels(journal, observer, load_labels(scenario), run=run_dir.name, scene=scenario)
    reads: dict[Any, Any] = {}
    for rec in _jsonl(run_dir / "horizon" / "prism.jsonl"):
        if rec.get("agent_id") == observer:
            reads.setdefault((run_dir.name, observer, rec["event_id"]), []).append(
                {k: rec[k] for k in ("candidate", "strength", "at_ms", "revision")})
    base: dict[Any, Any] = {(run_dir.name, observer, r["event_id"]): None for r in rows}
    for e in _jsonl(run_dir / "horizon" / "inputs.jsonl"):
        if e.get("agent_id") == observer and e["k"] == "H" and e.get("event"):
            base[(run_dir.name, observer, e["event"])] = [{"candidate": "TO_ME", "strength": "COMMIT", "at_ms": e["t"],
                                                           "revision": 0}]
    return {"rows": rows, "reads": reads, "a0": base}


# ---------- equivalence (S2c §10.3), frozen with the policy ----------

def _strip(reads: dict[str, Any], rename: dict[str, str], shift_ms: int = 0, until: int | None = None) -> Any:
    """Reads as comparable values: event keys and times normalised, and each revision's evidence ids dropped."""
    out = {}
    for eid, revs in reads.items():
        kept = [(r["candidate"], r["strength"], r["at_ms"] - shift_ms, r["revision"], rename.get(r.get("other"), r.get("other")))
                for r in revs if until is None or r["at_ms"] - shift_ms <= until]
        if kept:
            out[rename.get(eid, eid)] = kept
    return out


def _renamed(packets: list[dict[str, Any]], situation: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, str]]:
    ids: dict[str, str] = {}

    def new(v: str | None, prefix: str) -> str | None:
        if v is None:
            return None
        return ids.setdefault(v, f"{prefix}{len(ids):04d}zz")
    pk = copy.deepcopy(packets)
    for p in pk:
        for o in p["observations"]:
            o["observation_id"] = new(o["observation_id"], "obs_x")
            o["track_id"] = new(o["track_id"], "anon_q")
            o["event_id"] = new(o["event_id"], "evt_y")
    sit = {k: new(v, "anon_q") for k, v in situation.items()}
    return pk, sit, {v: k for k, v in ids.items()}


def _shifted(packets: list[dict[str, Any]], by_ms: int) -> list[dict[str, Any]]:
    pk = copy.deepcopy(packets)
    for p in pk:
        p["sim_time_ms"] += by_ms
        p["based_on_tick_id"] = p["sim_time_ms"] * 60 // 1000
        for o in p["observations"]:
            for k in ("observed_at_ms", "expires_at_ms"):
                o[k] += by_ms
            if "onset_ms" in (o.get("value") or {}):
                o["value"]["onset_ms"] += by_ms
    return pk


def _levels(packets: list[dict[str, Any]], add_db: float) -> list[dict[str, Any]]:
    pk = copy.deepcopy(packets)
    for p in pk:
        for o in p["observations"]:
            if o["kind"] == "AUDIO_SPEECH":
                o["value"]["voice"]["level_db"] += add_db
                o["quality"] = round(min(1.0, max(0.0, (o["value"]["voice"]["level_db"] - 40) / 30)), 3)
    return pk


def equivalence_problems(make_reader: Callable[[], Reader], scenes: list[str], seed: int = 0) -> list[str]:
    """Every way a reader's output moved when it must not. Empty = equivalent evidence, equivalent reads."""
    out: list[str] = []
    for sid in scenes:
        s = build_scene(sid, seed)
        packets, sit = s["packets"], s["situation"]
        plain = _strip(feed(make_reader(), packets, sit), {})
        # Hidden truth: the reader is fed no label, so a scene relabelled any way gives the same reads by construction;
        # checked here by feeding a second reader the same packets after every label was changed.
        relabelled = copy.deepcopy(s)
        for ln in relabelled["labels"]["lines"]:
            ln["intent"]["to"], ln["ambiguity"][OBSERVER] = "NONE", "CLEAR"
        if _strip(feed(make_reader(), relabelled["packets"], sit), {}) != plain:
            out.append(f"{sid}: the reads changed with the labels")
        pk, rsit, back = _renamed(packets, sit)
        if _strip(feed(make_reader(), pk, rsit), back) != plain:
            out.append(f"{sid}: the reads depend on ids")
        rev = [dict(p, observations=list(reversed(p["observations"]))) for p in copy.deepcopy(packets)]
        if _strip(feed(make_reader(), rev, sit), {}) != plain:
            out.append(f"{sid}: the reads depend on the order of items in a packet")
        for db in (-9.0, 9.0):
            if _strip(feed(make_reader(), _levels(packets, db), sit), {}) != plain:
                out.append(f"{sid}: the reads changed with voice level alone ({db:+.0f} dB)")
        if _strip(feed(make_reader(), _shifted(packets, 7300), sit), {}, shift_ms=7300) != plain:
            out.append(f"{sid}: the reads depend on the clock's origin")
        for cut in (len(packets) // 3, 2 * len(packets) // 3):
            until = packets[cut - 1]["sim_time_ms"]
            if _strip(feed(make_reader(), packets[:cut], sit), {}) != _strip(feed(make_reader(), packets, sit), {}, until=until):
                out.append(f"{sid}: later packets changed an earlier read (at {until} ms)")
    return out


class HeldOpen:
    """The control reader: UNKNOWN / HELD_OPEN for every line, on its first packet. It must never PASS: an always
    abstaining reader fails abstention on clear positives (D-188)."""

    def __init__(self) -> None:
        self._r: dict[str, list[dict[str, Any]]] = {}

    def on_packet(self, packet: dict[str, Any], situation: dict[str, Any]) -> None:
        for o in packet.get("observations") or []:
            if o.get("kind") == "AUDIO_SPEECH" and o["event_id"] not in self._r:
                self._r[o["event_id"]] = [{"candidate": "UNKNOWN", "strength": "HELD_OPEN",
                                           "at_ms": int(packet["sim_time_ms"]), "revision": 0}]

    def reads(self) -> dict[str, list[dict[str, Any]]]:
        return self._r
