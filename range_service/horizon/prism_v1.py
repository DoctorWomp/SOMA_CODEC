"""L6 PRISM, the next shadow candidate for "who is this line for?": ``prism_rules_v1`` (D-197, PROPOSED).

It answers v0's question from the same inputs, with the same bookkeeping (``prism.Prism``: one question per line, one
vote per observation, revisions, expiry), and is chosen by ``rules_version``. v0 stays as it was, the baseline. What the
S2d review found, and what changes here:

- **The observer moves.** v0 compared a place from an earlier packet with one from now, both relative to a body that may
  have turned or walked. Here two places are compared only in one frame: within a packet as sensed, across packets by
  their position estimates (or the pose at each observation). Without those the cue is unavailable.
- **Last seen is not seen.** Someone hidden or out of view (``OCCLUDED``, ``MISSING``) may still be there: they weaken a
  read and prevent "alone", and never count like a person in view. Expired evidence counts for nothing.
- **"Someone else" is not "that person".** ``TO_OTHER`` is one reading with its own strength. Which person it was is a
  second, separate read (``recipient_tracks``), each person with their own evidence; a tie names nobody, and a called
  name nobody can be matched to names nobody.
- **Company is a matter of degree.** Someone counts as the speaker's company by whether they are nearer to the speaker
  than this observer is, in steps, so no small move flips the read from one person to another: it passes through open.
- **Words that address somebody do not say whom.** "Can you ...?" beside a friend fits the friend as well. Only words
  that fit this observer (its own name in the vocative, a stranger's opener, a request it exists to answer) favour it.
  Talk *about* a robot is not talk *to* one.
- **A line is read in the scene it was said in.** Who walks past later changes nothing (``scene_ms``).

Standing near is never enough for a lean, either way: a lean needs words, turn-taking or a partnership as well. Still not
inputs: voice level, ids as values, FOCUS, earlier reads, the oracle's addressee, a partnership formed after the line,
which way a gesture was made (measured apart: S2d_PRISM_V1.md §5). Shadow only.
"""

from __future__ import annotations

import math
from typing import Any

from range_service.horizon.prism import QUESTION, Prism, _gap

RULES_VERSION = "prism_rules_v1"
DEFAULTS: dict[str, Any] = {
    "rules_version": RULES_VERSION, "mode": "SHADOW",
    "limits": {"open_questions": 4, "other_candidates": 2, "tracks": 8},
    "question_ttl_ms": 4000, "turn_memory_ms": 10000, "scene_ms": 1000, "fresh_ms": 500,
    "near_m": 3.5,
    "geometry": "graded",                       # or "hard" / "relative": the forms compared on development scenes only
    "company_m": 2.0, "social_m": 3.6,          # personal to social distance (Hall): beyond it nobody is company
    "publish": {"commit_support": 4, "commit_item": 3, "lean_support": 3, "lean_margin": 2, "name_support": 2, "name_margin": 2},
    "weights": {"partner": 3, "partner_calls": 1, "calls_robot": 3, "asks_for_help": 2, "opener": 2,
                "addresses_someone": 1, "mentions_robot": 1, "calls_a_name": 3, "to_everyone": 3, "to_self": 2, "exclaims": 2,
                "alone_near": 2, "alone_in_view": 1, "nearest": 1, "turns_with": 2, "turns_with_far": 1,
                "announcement_channel": 3},
    "words": {
        # Its own kind as the one spoken to: "Robot, ...", "Hey robot, ...", "Robot can you ...", "..., robot?"
        "calls_robot": r"^(?:(?:hey|hi|hello|ok|okay|excuse me|pardon me|sorry|please|so|and)[ ,]+)*robot\b(?:\s*[,!?.:]|\s*$|"
                       r"\s+(?:can|could|would|will|do|did|are|what|where|when|which|how|who|please|come|stop|wait|help)\b)"
                       r"|,\s*robot\s*[?!.]*$",
        "mentions_robot": r"\brobots?\b",
        "to_everyone": r"\b(everyone|everybody|anyone|anybody|attention|ladies and gentlemen|folks)\b",
        "summons": r"\b(over here|come here|you!|hey you)",
        "opener": r"^(?:(?:hi|hello|hey)[ ,]+)?(excuse me|pardon me|sorry to bother)\b",
        "asks_for_help": r"\b(?:can|could|would|will) you (?:please |maybe )?(?:help|show|tell|point|take|guide|direct|explain)\b"
                         r"|\bwhere(?:'s| is| are| can| do)\b|\bwhich way\b|\bhow (?:do|can) i\b"
                         r"|\bdo you know (?:where|when|how|if|what)\b|\bcan i ask\b",
        "addresses_someone": r"\b(?:you|your|me)\b.*\?|^(?:hi|hello|hey|thanks|thank you|bye|goodbye)\b",
        "to_self": r"^(h+m+|ugh+|oh no|oops|oh)\b",
        "exclaims": r"^[^?]{1,30}!$",
        "calls_a_name": r"^(?:(?:[Hh]ey|[Hh]i|[Hh]ello|[Oo]k|[Oo]kay|[Tt]hanks|[Ss]orry),? )?([A-Z][a-z]+)[!,]",
        "not_a_name": ["Hey", "Hi", "Hello", "Sorry", "Thanks", "Okay", "Ok", "Yes", "No", "Yeah", "Wow", "Whoa",
                       "Bravo", "Please", "Excuse", "Pardon", "Wait", "Well", "Look", "Right", "Cool", "Great", "Oh",
                       "Hmm", "Ugh", "Robot", "You", "Attention", "Everyone", "Everybody", "So", "And", "Now", "Then",
                       "Actually", "Anyway", "Alright", "Sure", "Good", "Nice", "Bye", "Woohoo", "There"]},
}


def world_place(o: dict[str, Any], pose: dict[str, Any] | None) -> tuple[float, float] | None:
    """Where an observation was, in the world frame: its own estimate, else its range and bearing from the pose at that
    moment (yaw 0 looks along -z, positive to the left, D-29). None when neither is there: no cue across packets."""
    p = o.get("position_estimate")
    if p is not None:
        return (float(p["x"]), float(p["z"]))
    if pose is None or any(pose.get(k) is None for k in ("x", "z", "yaw_rad")) or o.get("range_m") is None \
            or o.get("bearing_rad") is None:
        return None
    a = float(pose["yaw_rad"]) + float(o["bearing_rad"])
    return (float(pose["x"]) - float(o["range_m"]) * math.sin(a), float(pose["z"]) - float(o["range_m"]) * math.cos(a))


def gap(a: dict[str, Any], b: dict[str, Any]) -> float | None:
    """Distance between two places: as sensed within one packet, else in the world frame, else unknown."""
    if a["t"] == b["t"]:
        return _gap(a["polar"], b["polar"])
    return None if a["world"] is None or b["world"] is None else math.dist(a["world"], b["world"])


class PrismV1(Prism):
    def __init__(self, agent_id: str, config: dict[str, Any] | None = None) -> None:
        super().__init__(agent_id, {**DEFAULTS, **(config or {})})
        self._turns_v1: list[dict[str, Any]] = []

    # ---------- input ----------

    def on_packet(self, packet: dict[str, Any], situation: dict[str, Any]) -> None:
        now, pose = int(packet["sim_time_ms"]), packet.get("observer_pose")
        people = {}
        for o in packet.get("observations") or []:
            if o.get("kind") != "VISUAL_PRESENCE" or not o.get("track_id") or o.get("range_m") is None \
                    or o.get("bearing_rad") is None:
                continue
            seen = o.get("observed_at_ms")
            seen = now if seen is None else int(seen)
            if o.get("expires_at_ms") is not None and int(o["expires_at_ms"]) < now:
                continue                                                     # expired: says nothing any more
            current = o.get("validity") in (None, "OBSERVED", "DEGRADED") and now - seen <= self.cfg["fresh_ms"]
            place = {"t": now, "polar": (float(o["range_m"]), float(o["bearing_rad"])), "world": world_place(o, pose),
                     "obs": o["observation_id"], "current": current}
            had = people.get(o["track_id"])                                  # one place per person, whatever the order
            if had is None or (not current, place["polar"]) < (not had["current"], had["polar"]):
                people[o["track_id"]] = place
        self._people = people
        self._pose = pose
        self._turns_v1 = [t for t in self._turns_v1 if now - t["t"] <= self.cfg["turn_memory_ms"]]
        super().on_packet(packet, situation)

    def _ask(self, o: dict[str, Any], now: int, situation: dict[str, Any], turns: list[Any]) -> None:
        super()._ask(o, now, situation, [])
        q = self.open[-1]
        q["place"] = None if not q["placed"] else {"t": now, "polar": q["at"], "world": world_place(o, self._pose),
                                                   "obs": o["observation_id"], "current": True}
        q["near"], q["alone"] = {}, None                                     # listeners so far: track -> (weight, rule, obs)
        q["turns"] = [t for t in self._turns_v1 if t["t"] < now]             # what was said before this line, not with it
        if q["placed"]:
            self._turns_v1.append(dict(q["place"], track=q["speaker"]))

    # ---------- evidence ----------

    def _dialogue(self, q: dict[str, Any]) -> list[dict[str, Any]]:
        w, text, hit = self.cfg["weights"], q["text"].strip(), self._re
        out: list[dict[str, Any]] = []
        q["explicit"] = None

        def item(rule: str, cand: str, weight: int | None = None) -> None:
            out.append({"rule": rule, "family": "DIALOGUE", "cand": (cand, None), "w": weight or w[rule], "obs": (q["obs"],)})
        partner = q["speaker"] is not None and q["speaker"] == q["partner"]
        summons = bool(text and hit["summons"].search(text))
        if partner:                               # calling out opens an exchange; one's own partner needs no calling
            item("partner_calls" if summons else "partner", "TO_ME")
        if not text:
            return out
        if hit["calls_robot"].search(text):
            q["explicit"] = "TO_ME"
            item("calls_robot", "TO_ME")
            return out
        if hit["to_everyone"].search(text):
            item("to_everyone", "NOT_A_BID")
            return out
        name = hit["calls_a_name"].match(text)
        if name and name.group(1).lower() not in self._not_name:
            q["explicit"] = "TO_OTHER"
            item("calls_a_name", "TO_OTHER")
            return out
        if hit["mentions_robot"].search(text):
            item("mentions_robot", "TO_OTHER")
            return out
        help_, opener = hit["asks_for_help"].search(text), hit["opener"].search(text)
        directed = help_ or opener or summons or hit["addresses_someone"].search(text)
        if hit["to_self"].search(text) and not (help_ and "you" in text.lower() or opener):
            item("to_self", "NOT_A_BID")
        elif directed:
            item("asks_for_help" if help_ else "opener" if opener else "addresses_someone", "TO_ME")
        elif hit["exclaims"].search(text):
            item("exclaims", "NOT_A_BID")
        return out

    def _company(self, d_me: float, d_other: float, current: bool) -> int:
        """How much someone looks like the speaker's company: 2, 1 or 0. ``d_me``: from the speaker to this observer."""
        c = self.cfg
        if c["geometry"] == "hard":
            grade = 2 if d_other <= c["company_m"] else 0
        elif c["geometry"] == "relative":
            grade = 2 if d_other < d_me else 0
        elif d_other <= c["company_m"]:
            grade = 2 if d_other < d_me else 1
        else:
            grade = 1 if d_other <= c["social_m"] and d_other < d_me else 0
        return grade if current else min(grade, 1)

    def _scene(self, q: dict[str, Any], now: int) -> None:
        """Who was around the speaker when the line was said: gathered for ``scene_ms``, then settled. A person seen
        there stays seen there; being lost from view a moment later takes nothing away."""
        if not q["placed"] or now - q["asked_ms"] > self.cfg["scene_ms"]:
            return
        speaker = self._people.get(q["speaker"])
        at = speaker if speaker is not None and speaker["current"] else q["place"]
        d_me = at["polar"][0]
        if at["t"] == now or q["alone"] is None:
            q["seen"] = (at["obs"],)
            q["d_me"] = d_me
        ranked = sorted(((d, p["polar"], t, p) for t, p in self._people.items() if t != q["speaker"]
                         and (d := gap(at, p)) is not None), key=lambda x: (x[0], x[1]))[:self.cfg["limits"]["tracks"]]
        for d, _, track, p in ranked:
            grade = self._company(d_me, d, p["current"])
            if grade > q["near"].get(track, {"w": 0})["w"]:
                q["near"][track] = {"w": grade, "obs": p["obs"], "gap": d, "polar": p["polar"],
                                    "rule": "company_last_seen" if not p["current"] else
                                    "company" if grade == 2 else "company_possible"}
        q["alone"] = not q["near"]

    def _listeners(self, q: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
        """Per person who may have been spoken to: the items that rest on that person alone."""
        out: dict[str, list[dict[str, Any]]] = {}
        for track, n in q["near"].items():
            w = 1 if q["explicit"] == "TO_ME" else n["w"]         # it was called by name: who stands near says little
            out.setdefault(track, []).append({"rule": n["rule"], "family": "BODY_SPACE", "w": w, "obs": (n["obs"],)})
        for t in self._timing_items(q):
            out.setdefault(t["track"], []).append(t)
        return out

    def _timing_items(self, q: dict[str, Any]) -> list[dict[str, Any]]:
        """The last person near the speaker to speak before this line: they may be taking turns with each other."""
        if not q["placed"]:
            return []
        c, found = self.cfg, []
        for t in q["turns"]:
            if t["track"] == q["speaker"]:
                continue
            d = gap(q["place"], t)
            if d is None:
                continue
            d_me = q["place"]["polar"][0]
            grade = 2 if d <= c["company_m"] else 1 if d <= c["social_m"] and d < d_me else 0
            if grade:
                found.append((t["t"], -d, grade, t))
        if not found:
            return []
        _, _, grade, t = max(found, key=lambda x: x[:2])
        rule = "turns_with" if grade == 2 else "turns_with_far"
        return [{"rule": rule, "family": "VOICE_TIMING", "w": c["weights"][rule], "obs": (t["obs"],), "track": t["track"]}]

    # ---------- the read ----------

    def _update(self, q: dict[str, Any], people: dict[str, Any], now: int) -> None:
        self._scene(q, now)
        w = self.cfg["weights"]
        words = self._dialogue(q)
        listeners = self._listeners(q)
        body: list[dict[str, Any]] = []
        if q["placed"]:
            if q["alone"]:
                rule = "alone_near" if q["d_me"] <= self.cfg["near_m"] else "alone_in_view"
                weight = min(w[rule], 1) if q["explicit"] == "TO_OTHER" else w[rule]
                body.append({"rule": rule, "family": "BODY_SPACE", "cand": ("TO_ME", None), "w": weight, "obs": q["seen"]})
            elif q["d_me"] <= self.cfg["near_m"] and all(q["d_me"] < n["gap"] for n in q["near"].values()):
                body.append({"rule": "nearest", "family": "BODY_SPACE", "cand": ("TO_ME", None), "w": w["nearest"], "obs": q["seen"]})
        # "To someone else" rests on the strongest person in each family: two bystanders are not twice the evidence.
        timing = []
        for items in listeners.values():
            for it in items:
                (body if it["family"] == "BODY_SPACE" else timing).append(dict(it, cand=("TO_OTHER", None)))
        found = {"DIALOGUE": words, "BODY_SPACE": body if q["placed"] else None, "VOICE_TIMING": timing or None,
                 "TASK_CONTEXT": self._context(q)}
        counted = self.tally(found)
        read = self._publish(q, counted)
        tracks = self._name(q, listeners)
        firm = read["cand"][0] == "TO_OTHER" and read["strength"] in ("LEAN", "COMMIT")        # no name for an open reading
        other = tracks[0]["track_id"] if firm and tracks and tracks[0]["read"] in ("LEAN", "COMMIT") else None
        read["cand"], read["tracks"] = (read["cand"][0], other), tracks
        state = (read["cand"], read["strength"])
        if q["last"] == state:
            return
        cause = "OPENED" if q["last"] is None else "NEW_EVIDENCE"
        q["revision"] += 1
        q["last"] = state
        self.stats["revisions"] += 1
        self._record(q, found, counted, read, cause, now)

    def _publish(self, q: dict[str, Any], counted: dict[tuple[str, Any], list[dict[str, Any]]]) -> dict[str, Any]:
        p, order = self.cfg["publish"], {"TO_ME": 0, "TO_OTHER": 1, "NOT_A_BID": 2}
        rank = sorted(((sum(it["w"] for it in items), cand) for cand, items in counted.items()),
                      key=lambda x: (-x[0], order[x[1][0]]))
        if not rank:
            return {"cand": ("UNKNOWN", None), "strength": "UNKNOWN", "rank": rank}
        lead, cand = rank[0]
        second = rank[1][0] if len(rank) > 1 else 0
        # A commitment needs one item that settles it (its partner, its name, another's name, everyone) and nothing for any
        # other reading. Seeing nobody else is not such an item: they may be out of view.
        if q["placed"] and lead >= p["commit_support"] and second == 0 and max(it["w"] for it in counted[cand]) >= p["commit_item"]:
            strength = "COMMIT"
        elif q["placed"] and lead >= p["lean_support"] and lead - second >= p["lean_margin"]:
            strength = "LEAN"
        else:
            strength = "HELD_OPEN"
            if lead == second:
                cand = ("UNKNOWN", None)
        return {"cand": cand, "strength": strength, "rank": rank}

    def _name(self, q: dict[str, Any], listeners: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
        """Whom, if someone else: each person's own support, strongest first, and a read of its own. Two alike, or a name
        it cannot match to anybody, stay open."""
        p = self.cfg["publish"]
        rows = [(sum(it["w"] for it in items), any(it["family"] == "VOICE_TIMING" for it in items),
                 q["near"].get(t, {}).get("gap", 99.0), q["near"].get(t, {}).get("polar", (99.0, 0.0)), t, items)
                for t, items in listeners.items()]
        rows.sort(key=lambda r: (-r[0], r[2], r[3]))
        out = []
        for k, (support, spoke, _, _, track, items) in enumerate(rows[:self.cfg["limits"]["other_candidates"]]):
            rival = max((r[0] for j, r in enumerate(rows) if j != k), default=0)
            read = "HELD_OPEN"
            if (q["explicit"] != "TO_OTHER" or spoke) and support >= p["name_support"] and support - rival >= p["name_margin"]:
                read = "COMMIT" if support >= p["commit_support"] and rival == 0 else "LEAN"
            out.append({"track_id": track, "read": read, "supporting_evidence": sorted({o for it in items for o in it["obs"]}),
                        "basis": sorted({it["rule"] for it in items})})
        return out

    def _record(self, q: dict[str, Any], found: dict[str, Any], counted: dict[Any, Any], read: dict[str, Any],
                cause: str, now: int) -> None:
        super()._record(q, found, {(c[0], None): v for c, v in counted.items()}, read, cause, now)
        hyp = self.records[-1]["hypothesis"]
        # Evidence about one possible listener is that listener's (recipient_tracks), never the shared reading's.
        theirs = {o for r in read["tracks"] for o in r["supporting_evidence"]}
        if read["cand"][0] == "TO_OTHER":
            named = {o for r in read["tracks"] if r["track_id"] == read["cand"][1] for o in r["supporting_evidence"]}
            hyp["supporting_evidence"] = sorted((set(hyp["supporting_evidence"]) - theirs) | named)
        if read["tracks"]:
            hyp["recipient_tracks"] = read["tracks"]
        assert hyp["question_id"] == QUESTION


def make_prism(agent_id: str, config: dict[str, Any]) -> Prism:
    """The reader a configuration names. v0 is the default everywhere; v1 only where its rules are asked for."""
    return PrismV1(agent_id, config) if config["rules_version"] == RULES_VERSION else Prism(agent_id, config)
