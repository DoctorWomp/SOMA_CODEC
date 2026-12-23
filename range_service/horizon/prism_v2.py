"""L6 PRISM, the candidate after v1 for "who is this line for?": ``prism_rules_v2`` (D-198, PROPOSED).

v1 was judged on private cases and failed: it claimed 7 of 72 lines meant for others, six of them spoken by its existing
partner. This reader keeps v1's rules for places, degrees and naming (``prism_v1.PrismV1``) and changes five things:

- **Copies of one observation are reconciled before anything uses them** (FN-36). Each part (who, the place as sensed, the
  place in the world, words, channel, onset) is taken from the copies that have it. Missing is not contradiction. Where copies
  contradict each other that part is unknown, and is rebuilt only from another part they agree on, in the frame of that packet.
  No order, no id decides. All copies are cited, and count once.
- **Voices heard together stay together** (FN-37). If the last people to speak near the speaker began within ``together_ms``
  of each other, each of them may be who they were talking to: that supports "somebody else", and names nobody. A recent speaker says nothing against
  a line that calls this observer by its kind.
- **"Alone" means nobody in reach.** v1 called a speaker alone when nobody counted as company, with somebody in plain view
  2.7 m from them. Whoever is seen within conversational distance (``social_m``) ends "alone", company or not.
- **A partner is context for a line, not the answer to it.** With nobody else in reach, what a partner says is taken as said
  to this observer, unless they are thinking aloud. With others there, the partnership claims a line only when its words suit
  this observer or carry their exchange on (and nobody has spoken in between). It always counts in full **against** reading
  the line as somebody else's, short of a name: a reason to stay open is not a reason to answer.

- **Called by its own kind, it was called.** "Robot, when you're free?" is for it whoever happened to speak just before.

``partner``, ``reach`` and ``called`` in the configuration select these for the development comparison only: ``context`` (this candidate),
``flag`` (as v1) or ``none``; ``reach`` and ``called`` false are v1's "alone" and v1's called robot. A run's configuration
cannot choose them.

The observer's own replies are not evidence here, before or after the line: a reply says what it believed, not whom the
line was for. Shadow only; every "never" of v0 and v1 holds.
"""

from __future__ import annotations

import math
from typing import Any

from range_service.horizon.prism import Prism
from range_service.horizon.prism_v1 import DEFAULTS as V1
from range_service.horizon.prism_v1 import PrismV1, gap, world_place
from range_service.horizon.prism_v1 import make_prism as make_v1

RULES_VERSION = "prism_rules_v2"
DEFAULTS: dict[str, Any] = {
    **V1, "rules_version": RULES_VERSION, "partner": "context", "reach": True, "called": True,
    "together_ms": 300,                        # voices that began this close together were heard together
    "exchange_ms": 10000,                      # an exchange is recent this long (as D-164's recent_ms)
    "weights": {**V1["weights"], "partner_flag": 1, "partner_context": 2, "partner_exchange": 3},
    "words": {**V1["words"],
              # Carrying an exchange on or closing it: "And ...?", "Okay, so ...?", "Great, thanks."
              "continues": r"^(?:(?:ok|okay|right|alright|great|perfect|got it|thanks|thank you)[ ,.!]+)*"
                           r"(?:(?:and|so|then|but)\b.*\?|(?:thanks|thank you|bye|goodbye)\b)"},
}
MISSING = object()


def _agreed(values: list[Any]) -> Any:
    """What the copies that say something agree on: the value; ``MISSING`` when none says; None when they contradict."""
    said: list[Any] = []
    for v in values:
        if v is not None and v not in said:
            said.append(v)
    return MISSING if not said else said[0] if len(said) == 1 else None


def _polar(world: tuple[float, float], pose: dict[str, Any] | None) -> tuple[float, float] | None:
    """A world place as range and bearing from the pose of the packet it came in (``world_place`` the other way round)."""
    if pose is None or any(pose.get(k) is None for k in ("x", "z", "yaw_rad")):
        return None
    dx, dz = world[0] - float(pose["x"]), world[1] - float(pose["z"])
    return (math.hypot(dx, dz), math.remainder(math.atan2(-dx, -dz) - float(pose["yaw_rad"]), math.tau))


def reconcile(copies: list[dict[str, Any]], pose: dict[str, Any] | None) -> dict[str, Any]:
    """One observation from its copies in one packet, the same whatever their order or ids."""
    def part(get: Any) -> Any:
        return _agreed([get(o) for o in copies])

    def known(v: Any) -> Any:
        return None if v is MISSING else v
    first = min(copies, key=lambda o: str(o["observation_id"]))                       # a reference; every id is kept beside it
    track = known(part(lambda o: o.get("track_id")))
    polar = part(lambda o: None if o.get("range_m") is None or o.get("bearing_rad") is None
                 else (float(o["range_m"]), float(o["bearing_rad"])))
    world = part(lambda o: None if o.get("position_estimate") is None
                 else (float(o["position_estimate"]["x"]), float(o["position_estimate"]["z"])))
    if track is None:                                                                  # whose voice is unknown: so is the place
        polar = world = None
    polar, world = known(polar), known(world)
    if polar is None and world is not None:
        polar = _polar(world, pose)
    if world is None and polar is not None:
        world = world_place({"range_m": polar[0], "bearing_rad": polar[1]}, pose)
    values = [o.get("value") or {} for o in copies]
    value = {k: known(_agreed([v.get(k) or None for v in values])) for k in ("text", "channel", "onset_ms")}
    value["text"] = value["text"] or ""
    return dict(first, track_id=track, value=value, range_m=None if polar is None else polar[0],
                bearing_rad=None if polar is None else polar[1],
                position_estimate=None if world is None else {"x": world[0], "y": 0.0, "z": world[1]},
                copies=sorted({str(o["observation_id"]) for o in copies}))


class PrismV2(PrismV1):
    def __init__(self, agent_id: str, config: dict[str, Any] | None = None) -> None:
        super().__init__(agent_id, {**DEFAULTS, **(config or {})})
        self._copies: dict[str, tuple[int, list[str]]] = {}                             # a cited id: when, and all its copies

    # ---------- input ----------

    def on_packet(self, packet: dict[str, Any], situation: dict[str, Any]) -> None:
        now, pose = int(packet["sim_time_ms"]), packet.get("observer_pose")
        self._copies = {k: v for k, v in self._copies.items()
                        if now - v[0] <= self.cfg["turn_memory_ms"] + self.cfg["question_ttl_ms"]}
        rest, lines, people = [], {}, {}
        for o in packet.get("observations") or []:
            if o.get("kind") == "AUDIO_SPEECH" and o.get("event_id"):
                lines.setdefault(o["event_id"], []).append(o)
            elif o.get("kind") == "VISUAL_PRESENCE" and o.get("track_id"):
                people.setdefault(o["track_id"], []).append(o)
            else:
                rest.append(o)
        self._unplaced = False
        for copies in people.values():
            places = {(o.get("range_m"), o.get("bearing_rad")) for o in copies if o.get("range_m") is not None}
            if len(places) > 1 and len({o.get("validity") for o in copies}) == 1:
                self._unplaced = True                                                  # somebody is there; where, it cannot say
                continue
            rest += copies
        for copies in lines.values():
            merged = reconcile(copies, pose) if len(copies) > 1 else copies[0]
            if len(copies) > 1:
                self._copies[merged["observation_id"]] = (now, merged.pop("copies"))
            rest.append(merged)
        super().on_packet(dict(packet, observations=rest), situation)

    def _ask(self, o: dict[str, Any], now: int, situation: dict[str, Any], turns: list[Any]) -> None:
        held = len(self._turns_v1)
        super()._ask(o, now, situation, turns)
        onset = (o.get("value") or {}).get("onset_ms")
        for t in self._turns_v1[held:]:
            t["began"] = now if onset is None else int(onset)
        q = self.open[-1]
        # What was heard before this line, of the speaker and since: fixed when the line is heard.
        began = [t["began"] for t in q["turns"] if t["track"] == q["speaker"] and now - t["t"] <= self.cfg["exchange_ms"]]
        q["exchange"] = bool(began) and not any(t["track"] != q["speaker"] and t["began"] >= max(began) for t in q["turns"])

    # ---------- evidence ----------

    def _dialogue(self, q: dict[str, Any]) -> list[dict[str, Any]]:
        mode = self.cfg["partner"]
        items = super()._dialogue(q)
        if mode == "flag" or not any(it["rule"] == "partner" for it in items):
            return items if mode != "none" else [it for it in items if it["rule"] != "partner_calls"]
        rest = [it for it in items if it["rule"] != "partner"]
        if mode == "none":
            return rest
        onward = bool(self._re["continues"].search(q["text"].strip()))
        if onward:                                                                     # "Great, thanks. Bye!" is no cheer
            rest = [it for it in rest if it["rule"] != "exclaims"]
        fits = any(it["rule"] in ("asks_for_help", "opener", "calls_robot") for it in rest)
        aloud = any(it["cand"][0] == "NOT_A_BID" for it in rest)
        carries = onward and not self._timing_items(q)
        points = 1 if aloud or not (q["alone"] or fits or carries) else 1 + (fits or carries) + bool(q["exchange"])
        # What it does not claim it still holds open: against "for somebody else" a partnership counts in full, short of a name.
        q["holds"] = 0 if q["explicit"] == "TO_OTHER" else self.cfg["weights"]["partner"] - points
        rule = {1: "partner_flag", 2: "partner_context", 3: "partner_exchange"}[points]
        was = next(it for it in items if it["rule"] == "partner")
        return [dict(was, rule=rule, w=self.cfg["weights"][rule]), *rest]

    def _scene(self, q: dict[str, Any], now: int) -> None:
        super()._scene(q, now)
        if self._unplaced and q["placed"] and now - q["asked_ms"] <= self.cfg["scene_ms"]:
            q["unplaced"] = True
        if self.cfg["reach"] and q["placed"] and not q.get("beside") and now - q["asked_ms"] <= self.cfg["scene_ms"]:
            at = self._people.get(q["speaker"]) or q["place"]
            q["beside"] = any(d is not None and d <= self.cfg["social_m"]
                              for t, p in self._people.items() if t != q["speaker"] for d in (gap(at, p),))
        if q.get("beside"):
            q["alone"] = False
        if q.get("unplaced"):
            q["alone"], q["d_me"] = False, math.inf                                    # nor can it say that it is the nearest

    def _listeners(self, q: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
        """Called by its own kind ("Robot, when you're free?"), who happened to speak just before says nothing about whom."""
        out = super()._listeners(q)
        if self.cfg["called"] and q["explicit"] == "TO_ME":
            out = {t: kept for t, items in out.items() if (kept := [it for it in items if it["family"] != "VOICE_TIMING"])}
        return out

    def _timing_items(self, q: dict[str, Any]) -> list[dict[str, Any]]:
        """Who near the speaker spoke last before this line. Voices heard together are all kept, in no order."""
        if not q["placed"]:
            return []
        c, found = self.cfg, []
        for t in q["turns"]:
            d = None if t["track"] == q["speaker"] else gap(q["place"], t)
            if d is None:
                continue
            grade = 2 if d <= c["company_m"] else 1 if d <= c["social_m"] and d < q["place"]["polar"][0] else 0
            if grade:
                found.append((t["began"], grade, t))
        if not found:
            return []
        last = max(b for b, _, _ in found)
        best: dict[str, tuple[int, set[str]]] = {}
        for b, grade, t in found:
            if last - b <= c["together_ms"]:
                had, obs = best.get(t["track"], (0, set()))
                best[t["track"]] = (max(had, grade), obs | {t["obs"]})
        q["together"] = len(best) > 1
        rule = {2: "turns_with", 1: "turns_with_far"}
        return [{"rule": rule[g], "family": "VOICE_TIMING", "w": c["weights"][rule[g]], "obs": tuple(sorted(obs)), "track": track}
                for track, (g, obs) in best.items()]

    # ---------- the read ----------

    def _publish(self, q: dict[str, Any], counted: dict[tuple[str, Any], list[dict[str, Any]]]) -> dict[str, Any]:
        read = super()._publish(q, counted)
        if q.get("holds") and read["strength"] in ("LEAN", "COMMIT") and read["cand"][0] != "TO_ME":
            mine = sum(it["w"] for it in counted.get(("TO_ME", None), [])) + q["holds"]
            lead = read["rank"][0][0]
            if lead - mine < self.cfg["publish"]["lean_margin"]:
                read["strength"] = "HELD_OPEN"
                if mine >= lead:
                    read["cand"] = ("UNKNOWN", None)
        return read

    def _name(self, q: dict[str, Any], listeners: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
        rows = super()._name(q, listeners)
        if q.get("together"):                   # several answered at once: whom of them it was for, nothing says
            rows = [dict(r, read="HELD_OPEN") for r in rows]
        return rows

    def _record(self, q: dict[str, Any], found: dict[str, Any], counted: dict[Any, Any], read: dict[str, Any],
                cause: str, now: int) -> None:
        super()._record(q, found, counted, read, cause, now)
        hyp = self.records[-1]["hypothesis"]

        def all_copies(ids: list[str]) -> list[str]:
            return sorted({c for i in ids for c in self._copies.get(i, (0, [i]))[1]})[:32]
        for k in ("supporting_evidence", "contradicting_evidence"):
            hyp[k] = all_copies(hyp[k])
        if hyp.get("recipient_tracks"):
            hyp["recipient_tracks"] = [dict(r, supporting_evidence=all_copies(r["supporting_evidence"])) for r in hyp["recipient_tracks"]]


def make_prism(agent_id: str, config: dict[str, Any]) -> Prism:
    """The reader a configuration names, whole: v0 (the default everywhere), v1 as judged, or v2."""
    return PrismV2(agent_id) if config["rules_version"] == RULES_VERSION else make_v1(agent_id, config)
