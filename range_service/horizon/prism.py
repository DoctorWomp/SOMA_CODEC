"""L6 PRISM v0, one question in shadow: Q-A, "who is this line for?" (S2-4, D-196; strategy §6).

The reader is fed what its own observer receives: its packets, and the conversation partner its agent keeps. Every
line it hears opens a question. Rules (``configs/horizon.yaml`` ``prism``) turn evidence into **items** that support one
candidate: ``TO_ME``, ``TO_OTHER`` (which track, or null when nobody it can see fits), ``NOT_A_BID`` (a cheer, self-talk,
a line to everyone), with ``UNKNOWN`` always possible. It publishes a read, ``COMMIT``, ``LEAN``, ``HELD_OPEN`` or
``UNKNOWN`` (D-10: never a number), and a new revision only when the read changes.

What counts as evidence, and how often:
- four families: DIALOGUE (the words, and whether the speaker is its conversation partner), BODY_SPACE (who stands by
  the speaker), VOICE_TIMING (who has just been taking turns with the speaker), TASK_CONTEXT (the channel);
- **within a family only the strongest item per candidate counts**, and an item whose observations are the same as one
  already counted for that candidate is skipped: several layers' copies of one observation are one vote;
- a family with nothing to go on is **unavailable**: it lowers coverage and is listed, and never counts against a
  candidate;
- FOCUS's proposals and PRISM's own earlier reads are never inputs, nor is a partnership its agent formed after the
  line (perhaps because of it: FN-31), so the partner is the one from before the line arrived;
- voice level is not a feature (S2c §10.3), and ids only tell whether two things are the same.

An unplaced voice (outside the view cone) cannot say who spoke, so its read stays open at most, and the record says
what would settle it. Nothing here reaches a prompt, a decision, an action or the world. No model is called.
"""

from __future__ import annotations

import math
import re
from typing import Any

FAMILIES = ("DIALOGUE", "BODY_SPACE", "VOICE_TIMING", "TASK_CONTEXT")
QUESTION = "QA_RECIPIENT"
DEFAULTS: dict[str, Any] = {
    "rules_version": "prism_rules_v0", "mode": "SHADOW",
    "limits": {"open_questions": 4, "other_candidates": 2, "tracks": 8},
    "question_ttl_ms": 4000, "turn_memory_ms": 10000, "near_m": 3.5, "company_m": 2.0,
    "publish": {"commit_support": 4, "commit_margin": 2, "lean_support": 2, "lean_margin": 1, "credible": 2},
    "weights": {"partner": 3, "named_robot": 3, "to_everyone": 3, "calls_a_name": 3, "summons": 2, "asks_you": 1,
                "exclaims": 2, "to_self": 2, "alone_near": 2, "alone_in_view": 1, "company": 2, "turns_with": 2,
                "announcement_channel": 3},
    "words": {
        "named_robot": r"\brobot\b",
        "to_everyone": r"\b(everyone|everybody|anyone|anybody|attention|ladies and gentlemen|folks)\b",
        "summons": r"\b(over here|come here|you!|hey you)",
        "asks_you": r"(\b(you|me)\b.*\?|^(excuse me|pardon me|sorry to bother)\b)",
        "to_self": r"^(h+m+|ugh+|oh no|oops|oh)\b",
        "exclaims": r"^[^?]{1,30}!$",
        "calls_a_name": r"^([A-Z][a-z]+)[!,]",
        "not_a_name": ["Hey", "Hi", "Hello", "Sorry", "Thanks", "Okay", "Ok", "Yes", "No", "Yeah", "Wow", "Whoa",
                       "Bravo", "Please", "Excuse", "Pardon", "Wait", "Well", "Look", "Right", "Cool", "Great", "Oh",
                       "Hmm", "Ugh", "Robot", "You", "Attention", "Everyone", "Everybody"]},
}


def _gap(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Distance between two (range, bearing) points, both from the observer: no world frame needed."""
    return math.sqrt(max(0.0, a[0] ** 2 + b[0] ** 2 - 2 * a[0] * b[0] * math.cos(a[1] - b[1])))


def one_per_event(heard: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One observation per speech event, whatever order a packet lists copies in (FN-33). Copies keep what they agree
    on; a copy that only says less (no track) takes nothing away. Where they contradict each other, that part is
    unknown: whose voice it was, the words, or the channel. Never the first one, or the last."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for o in heard:
        groups.setdefault(o["event_id"], []).append(o)
    out = []
    for copies in groups.values():
        if len(copies) == 1:
            out.append(copies[0])
            continue
        said = [o.get("value") or {} for o in copies]
        placed = {(o.get("track_id"), o.get("range_m"), o.get("bearing_rad")) for o in copies if o.get("track_id")}
        onsets = [v["onset_ms"] for v in said if v.get("onset_ms") is not None]
        track, rng, bearing = placed.pop() if len(placed) == 1 else (None, None, None)
        texts, channels = {v.get("text") for v in said}, {v.get("channel") for v in said}
        first = min(copies, key=lambda o: str(o["observation_id"]))      # a reference only
        out.append(dict(first, track_id=track, range_m=rng, bearing_rad=bearing,
                        position_estimate=next((o.get("position_estimate") for o in copies if track is not None
                                                and o.get("track_id") == track), None),
                        value={"text": texts.pop() if len(texts) == 1 else "",
                               "channel": channels.pop() if len(channels) == 1 else None,
                               "onset_ms": min(onsets, default=None)}))
    return out


class Prism:
    def __init__(self, agent_id: str, config: dict[str, Any] | None = None) -> None:
        self.agent_id = agent_id
        self.cfg = config or DEFAULTS
        w = self.cfg["words"]
        self._re = {k: re.compile(v, re.I if k != "calls_a_name" else 0) for k, v in w.items() if isinstance(v, str)}
        self._not_name = {x.lower() for x in w["not_a_name"]}
        self.open: list[dict[str, Any]] = []
        self.records: list[dict[str, Any]] = []       # every published revision, in order (horizon/prism.jsonl)
        self.stats = {"questions": 0, "revisions": 0, "closed_ttl": 0, "closed_capacity": 0}
        self._turns: list[tuple[int, str, tuple[float, float], str]] = []    # (heard at, track, place, observation id)
        self._asked: set[str] = set()

    # ---------- input ----------

    def on_packet(self, packet: dict[str, Any], situation: dict[str, Any]) -> None:
        now = int(packet["sim_time_ms"])
        people = {o["track_id"]: {"at": (float(o["range_m"]), float(o["bearing_rad"])), "obs": o["observation_id"]}
                  for o in packet.get("observations") or []
                  if o.get("kind") == "VISUAL_PRESENCE" and o.get("track_id") and o.get("range_m") is not None
                  and o.get("bearing_rad") is not None}
        self._close(now)
        heard = one_per_event([o for o in packet.get("observations") or []
                               if o.get("kind") == "AUDIO_SPEECH" and o.get("event_id") and o["event_id"] not in self._asked])
        heard.sort(key=lambda o: ((o.get("value") or {}).get("onset_ms") or now, o.get("range_m") or 99.0,
                                  o.get("bearing_rad") or 0.0, (o.get("value") or {}).get("text") or ""))
        turns_before = [t for t in self._turns if now - t[0] <= self.cfg["turn_memory_ms"]]
        for o in heard:
            self._ask(o, now, situation, turns_before)
        for q in self.open:
            self._update(q, people, now)
        self._turns = turns_before + [
            (now, o["track_id"], (float(o["range_m"]), float(o["bearing_rad"])), o["observation_id"]) for o in heard
            if o.get("track_id") and o.get("range_m") is not None and o.get("bearing_rad") is not None]

    def _ask(self, o: dict[str, Any], now: int, situation: dict[str, Any], turns: list[Any]) -> None:
        self._asked.add(o["event_id"])
        while len(self.open) >= self.cfg["limits"]["open_questions"]:
            self.open.pop(0)
            self.stats["closed_capacity"] += 1
        self.stats["questions"] += 1
        value = o.get("value") or {}
        placed = o.get("track_id") is not None and o.get("range_m") is not None and o.get("bearing_rad") is not None
        self.open.append({"n": self.stats["questions"], "event_id": o["event_id"], "obs": o["observation_id"],
                          "speaker": o.get("track_id"), "text": str(value.get("text") or ""),
                          "channel": value.get("channel"), "placed": placed, "asked_ms": now,
                          "at": (float(o["range_m"]), float(o["bearing_rad"])) if placed else None,
                          "turns": turns, "partner": situation.get("partner"), "body": None, "revision": -1, "last": None, "last_id": None})

    def _close(self, now: int) -> None:
        keep = [q for q in self.open if now - q["asked_ms"] <= self.cfg["question_ttl_ms"]]
        self.stats["closed_ttl"] += len(self.open) - len(keep)
        self.open = keep

    # ---------- evidence ----------

    def _dialogue(self, q: dict[str, Any]) -> list[dict[str, Any]]:
        w, text = self.cfg["weights"], q["text"].strip()
        out = []

        def item(rule: str, cand: str) -> None:
            out.append({"rule": rule, "family": "DIALOGUE", "cand": (cand, None), "w": w[rule], "obs": (q["obs"],)})
        # The partner from before the line: engaging because of a line is no evidence about that line (FN-31).
        if q["speaker"] is not None and q["speaker"] == q["partner"]:
            item("partner", "TO_ME")
        if not text:
            return out
        if self._re["named_robot"].search(text):
            item("named_robot", "TO_ME")
        if self._re["to_everyone"].search(text):
            item("to_everyone", "NOT_A_BID")
            return out
        name = self._re["calls_a_name"].match(text)
        if name and name.group(1).lower() not in self._not_name:
            item("calls_a_name", "TO_OTHER")
            return out
        if self._re["to_self"].search(text) and not self._re["asks_you"].search(text):
            item("to_self", "NOT_A_BID")
        elif self._re["summons"].search(text):
            item("summons", "TO_ME")
        elif self._re["asks_you"].search(text):
            item("asks_you", "TO_ME")
        elif self._re["exclaims"].search(text):
            item("exclaims", "NOT_A_BID")
        return out

    def _body(self, q: dict[str, Any], people: dict[str, Any]) -> list[dict[str, Any]] | None:
        """Who stands by the speaker, as last seen; None (unavailable) for a voice it could not place."""
        if not q["placed"]:
            return None
        w, c = self.cfg["weights"], self.cfg
        if q["speaker"] in people or q["body"] is None:
            at = people[q["speaker"]]["at"] if q["speaker"] in people else q["at"]
            others = sorted(((_gap(at, p["at"]), p["at"], t, p["obs"]) for t, p in people.items() if t != q["speaker"]),
                            key=lambda x: (x[0], x[1]))[:c["limits"]["tracks"]]
            company = [x for x in others if x[0] <= c["company_m"]][:c["limits"]["other_candidates"]]
            seen = (people[q["speaker"]]["obs"],) if q["speaker"] in people else (q["obs"],)
            if company:
                q["body"] = [{"rule": "company", "family": "BODY_SPACE", "cand": ("TO_OTHER", t), "w": w["company"],
                              "obs": seen + (obs,)} for _d, _a, t, obs in company]
            else:
                rule = "alone_near" if at[0] <= c["near_m"] else "alone_in_view"
                q["body"] = [{"rule": rule, "family": "BODY_SPACE", "cand": ("TO_ME", None), "w": w[rule], "obs": seen}]
        return q["body"]

    def _timing(self, q: dict[str, Any]) -> list[dict[str, Any]] | None:
        """Someone by the speaker spoke just before it: they are taking turns with each other."""
        if not q["placed"]:
            return None
        near = [t for t in q["turns"] if t[1] != q["speaker"] and _gap(q["at"], t[2]) <= self.cfg["company_m"]]
        if not near:
            return None
        t = max(near, key=lambda x: (x[0], -_gap(q["at"], x[2])))
        return [{"rule": "turns_with", "family": "VOICE_TIMING", "cand": ("TO_OTHER", t[1]),
                 "w": self.cfg["weights"]["turns_with"], "obs": (t[3],)}]

    def _context(self, q: dict[str, Any]) -> list[dict[str, Any]] | None:
        if q["channel"] != "PA":
            return None
        return [{"rule": "announcement_channel", "family": "TASK_CONTEXT", "cand": ("NOT_A_BID", None),
                 "w": self.cfg["weights"]["announcement_channel"], "obs": (q["obs"],)}]

    # ---------- the read ----------

    @staticmethod
    def tally(found: dict[str, list[dict[str, Any]] | None]) -> dict[tuple[str, Any], list[dict[str, Any]]]:
        """The items that count: per candidate, the strongest of each family, and never two resting on the same
        observations (the stronger one stays)."""
        best: dict[tuple[str, Any], dict[str, dict[str, Any]]] = {}
        for fam in FAMILIES:
            for it in found.get(fam) or []:
                slot = best.setdefault(it["cand"], {})
                if fam not in slot or it["w"] > slot[fam]["w"]:
                    slot[fam] = it
        out: dict[tuple[str, Any], list[dict[str, Any]]] = {}
        for cand, slot in best.items():
            counted: list[dict[str, Any]] = []
            for it in sorted(slot.values(), key=lambda x: (-x["w"], FAMILIES.index(x["family"]))):
                if all(set(it["obs"]) != set(c["obs"]) for c in counted):
                    counted.append(it)
            out[cand] = counted
        # A call to a name, or to someone it cannot see, supports whichever person stands there too: one TO_OTHER.
        anyone = out.pop(("TO_OTHER", None), None)
        if anyone is not None:
            named = [c for c in out if c[0] == "TO_OTHER"]
            for c in named:
                out[c] = out[c] + [it for it in anyone if it["family"] not in {x["family"] for x in out[c]}]
            if not named:
                out[("TO_OTHER", None)] = anyone
        return out

    def _publish(self, q: dict[str, Any], counted: dict[tuple[str, Any], list[dict[str, Any]]]) -> dict[str, Any]:
        p = self.cfg["publish"]
        order = {"TO_ME": 0, "TO_OTHER": 1, "NOT_A_BID": 2}
        rank = sorted(((sum(it["w"] for it in items), cand) for cand, items in counted.items()),
                      key=lambda x: (-x[0], order[x[1][0]]))
        if not rank:
            return {"cand": ("UNKNOWN", None), "strength": "UNKNOWN", "rank": rank}
        lead, cand = rank[0]
        # Two people by the speaker are one reading, "to someone else", whichever of them it was.
        second = max((s for s, c in rank[1:] if c[0] != cand[0]), default=0)
        margin = lead - second
        if q["placed"] and lead >= p["commit_support"] and margin >= p["commit_margin"]:
            strength = "COMMIT"
        elif q["placed"] and lead >= p["lean_support"] and margin >= p["lean_margin"] and not (
                second >= p["credible"] and margin < p["commit_margin"]):
            strength = "LEAN"
        else:
            strength = "HELD_OPEN"
        if strength == "HELD_OPEN" and margin == 0:
            cand = ("UNKNOWN", None)
        return {"cand": cand, "strength": strength, "rank": rank}

    def _update(self, q: dict[str, Any], people: dict[str, Any], now: int) -> None:
        found = {"DIALOGUE": self._dialogue(q), "BODY_SPACE": self._body(q, people),
                 "VOICE_TIMING": self._timing(q), "TASK_CONTEXT": self._context(q)}
        counted = self.tally(found)
        read = self._publish(q, counted)
        state = (read["cand"], read["strength"])
        if q["last"] == state:
            return
        cause = "OPENED" if q["last"] is None else "NEW_EVIDENCE"
        q["revision"] += 1
        q["last"] = state
        self.stats["revisions"] += 1
        self._record(q, found, counted, read, cause, now)

    def _record(self, q: dict[str, Any], found: dict[str, Any], counted: dict[Any, Any], read: dict[str, Any],
                cause: str, now: int) -> None:
        cand, track = read["cand"]
        mine = [it for c, items in counted.items() if c[0] == cand for it in items]
        against = [it for c, items in counted.items() if c[0] != cand for it in items]
        unavailable = [f for f in FAMILIES if not found.get(f)]
        settle = []
        if read["strength"] in ("HELD_OPEN", "UNKNOWN"):
            settle = ["SEE_THE_SPEAKER"] if not q["placed"] else ["SEE_WHOM_THEY_FACE", "HEAR_WHO_ANSWERS"]
        hid = f"hyp_{self.agent_id}_{q['n']:05d}_r{q['revision']}"
        rec = {
            "agent_id": self.agent_id, "event_id": q["event_id"], "at_ms": now, "revision": q["revision"],
            "candidate": cand, "other": track, "strength": read["strength"],
            "hypothesis": {
                "schema_version": "1.0", "hypothesis_id": hid, "label": "LINE_RECIPIENT", "subject_track_id": q["speaker"],
                "read": read["strength"], "supporting_evidence": sorted({o for it in mine for o in it["obs"]}),
                "alternatives": [], "calibrated": False, "probability": None, "calibration_ref": None,
                "formed_at_ms": now, "expires_at_ms": q["asked_ms"] + self.cfg["question_ttl_ms"],
                "question_id": QUESTION, "candidate": cand, "candidate_track_id": track,
                "competing_candidates": sorted({c[0] for c in counted if c[0] != cand}),
                "contradicting_evidence": sorted({o for it in against for o in it["obs"]}),
                "evidence_time_ms": q["asked_ms"], "revises_hypothesis_id": q["last_id"], "revision_cause": cause,
                "basis": sorted({it["rule"] for it in mine + against}), "coverage": self._coverage(q),
                "unavailable_evidence": unavailable, "would_resolve": settle,
                "rules_version": self.cfg["rules_version"]}}
        self.records.append(rec)
        q["last_id"], q["hyp"] = hid, rec["hypothesis"]

    @staticmethod
    def _coverage(q: dict[str, Any]) -> str:
        return "PLACED_SPEAKER" if q["placed"] else "VOICE_ONLY"

    # ---------- output ----------

    def reads(self) -> dict[str, list[dict[str, Any]]]:
        """Per heard line, its revisions as the scorer takes them."""
        out: dict[str, list[dict[str, Any]]] = {}
        for r in self.records:
            out.setdefault(r["event_id"], []).append({k: r[k] for k in ("candidate", "strength", "at_ms", "revision", "other")})
        return out

    def layer(self) -> dict[str, Any]:
        """L6 in a cut: the open questions' current hypotheses (ids are the observer's own)."""
        return {"mode": self.cfg["mode"], "rules_version": self.cfg["rules_version"],
                "open": [dict(q["hyp"]) for q in self.open if q.get("hyp")]}
