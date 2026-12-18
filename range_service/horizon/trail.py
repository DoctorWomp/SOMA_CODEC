"""L8 TRAIL: per-lane buffers over [t0 - W, t0], the state cut at each deadline, revisions kept, and
situation boundaries (G5b B2, B4; HS-12, HS-30; D-156, D-157).

**Lanes.** Each observation item goes to one lane by kind: ``halo`` (VISUAL_PRESENCE), ``echo``
(AUDIO_SPEECH, AUDIO_SPEECH_END, AUDIO_SOUND), ``wake`` (VISUAL_GESTURE, VISUAL_EXPRESSION), ``text``
(SIGN_TEXT). The ``dialogue`` lane holds the lines of the observer's interaction: words it heard and its
own accepted lines, each with ``formed_in`` (the subject, the situation and the time, HS-30).

**Keys and revisions.** An item updates an earlier one with the same key: a track (``track:<id>``) for
presence, the event (``event:<id>``) for speech, its end, gestures and signs. Each update is a numbered
revision (``NEW``, ``UPDATE``, ``END``), and the order revisions arrived in is kept. A dialogue item
that depended on a situation that ended expires with cause ``CONTEXT``.

**The cut (Temporal §2.3).** ``cut(t0)`` holds only evidence that had *arrived* by t0 (the deadline: the
packet the decision is based on is in it) and was observed within the window W. Per lane it records the
evidence (per key: the first and last observation id, its revisions, the last validity), the coverage
(how many packets the observer received in the window, and what that lets the lane say), and the ages of
the newest and oldest evidence. With no packet in the window a lane's state is ``UNKNOWN`` with a reason,
never "nothing there" (CLAUDE.md); with packets and no items it is ``NONE_OBSERVED``.

**Situation boundaries (HS-30).** The situation is the conversation partner and its state (from the
agent) and the map zone (from its own pose). When it changes, TRAIL records a boundary, and every dialogue
item formed in the old situation expires with cause ``CONTEXT``: it is not in any later cut.
"""

from __future__ import annotations

from typing import Any

LANE_OF = {"VISUAL_PRESENCE": "halo", "AUDIO_SPEECH": "echo", "AUDIO_SPEECH_END": "echo", "AUDIO_SOUND": "echo",
           "VISUAL_GESTURE": "wake", "VISUAL_EXPRESSION": "wake", "SIGN_TEXT": "text"}
LANES = ("halo", "echo", "wake", "text", "dialogue")
KEEP_FACTOR = 2           # buffers keep 2 W of history (a later cut never needs more)


def _detail(item: dict[str, Any]) -> dict[str, Any]:
    """What the G5c lanes read from a buffered item (never kept in a cut's evidence): where, how far, which
    way, and for sounds and gestures their own features. Never the words, never whom a line was for."""
    pos = item.get("position_estimate")
    value = item.get("value") or {}
    d: dict[str, Any] = {"kind": item["kind"], "track": item.get("track_id"),
                         "pos": None if pos is None else (pos["x"], pos["z"]),
                         "range_m": item.get("range_m"), "bearing_rad": item.get("bearing_rad"),
                         "reason": item.get("validity_reason")}
    if item["kind"] in ("AUDIO_SPEECH", "AUDIO_SPEECH_END", "AUDIO_SOUND"):
        d.update(onset_ms=value.get("onset_ms"), voice=value.get("voice"), voice_reason=value.get("voice_reason"),
                 chars=len(value.get("text") or ""))
    elif item["kind"] in ("VISUAL_GESTURE", "VISUAL_EXPRESSION"):
        d.update(gesture=value.get("gesture"), direction=value.get("direction"))
    return d


def key_of(item: dict[str, Any]) -> str:
    if item["kind"] == "VISUAL_PRESENCE" and item.get("track_id"):
        return f"track:{item['track_id']}"
    if item.get("event_id"):
        return f"event:{item['event_id']}"
    return f"obs:{item['observation_id']}"


class Trail:
    def __init__(self, window_ms: int = 5000, keep_revisions: int = 8) -> None:
        if window_ms <= 0:
            raise ValueError("TRAIL's window W must be positive")
        self.window_ms = int(window_ms)
        self.keep_revisions = int(keep_revisions)
        self.items: dict[str, list[dict[str, Any]]] = {lane: [] for lane in LANES}
        self.revs: dict[str, int] = {}
        self.revision_log: list[tuple[str, int, str, int]] = []   # (key, revision, cause, arrived_ms)
        self.packet_times: list[int] = []
        self.situation: dict[str, Any] = {"partner": None, "conversation": "NONE", "zone": None}
        self.boundaries: list[dict[str, Any]] = []
        self._dialogue_seq = 0

    # ---------- input ----------

    def on_packet(self, packet: dict[str, Any]) -> None:
        arrived = int(packet["sim_time_ms"])
        self.packet_times.append(arrived)
        for item in packet["observations"]:
            lane = LANE_OF.get(item["kind"])
            if lane is None:
                continue
            key = key_of(item)
            rev = self.revs.get(key, 0) + 1
            self.revs[key] = rev
            cause = "NEW" if rev == 1 else ("END" if item["kind"] == "AUDIO_SPEECH_END" else "UPDATE")
            self.items[lane].append({"id": item["observation_id"], "key": key, "observed_ms": int(item["observed_at_ms"]),
                                     "arrived_ms": arrived, "rev": rev, "validity": item.get("validity"),
                                     "detail": _detail(item)})
            self.revision_log.append((key, rev, cause, arrived))
        self._prune(arrived)

    def add_dialogue(self, text_id: str, who: str, at_ms: int, formed_in: dict[str, Any]) -> None:
        """A line in the observer's interaction: words it heard (who = their track) or its own (who = 'self')."""
        self._dialogue_seq += 1
        key = f"line:{self._dialogue_seq}"
        self.revs[key] = 1
        self.items["dialogue"].append({"id": text_id, "key": key, "observed_ms": at_ms, "arrived_ms": at_ms, "rev": 1,
                                       "validity": "OBSERVED", "who": who, "formed_in": formed_in, "expired": None})
        self.revision_log.append((key, 1, "NEW", at_ms))

    def set_situation(self, now_ms: int, **changes: Any) -> dict[str, Any] | None:
        """Change part of the situation; returns the boundary record when it changed."""
        new = dict(self.situation, **changes)
        if new == self.situation:
            return None
        old, self.situation = self.situation, new
        expired = []
        for item in self.items["dialogue"]:
            if item["expired"] is None and item["formed_in"]["situation"] != new:
                item["expired"] = {"cause": "CONTEXT", "at_ms": now_ms}
                rev = self.revs[item["key"]] + 1
                self.revs[item["key"]] = rev
                self.revision_log.append((item["key"], rev, "CONTEXT", now_ms))
                expired.append(item["id"])
        boundary = {"at_ms": now_ms, "from": old, "to": new, "expired": expired,
                    "kind": sorted(k for k in new if new[k] != old.get(k))}
        self.boundaries.append(boundary)
        return boundary

    def _prune(self, now: int) -> None:
        horizon = now - KEEP_FACTOR * self.window_ms
        for lane in LANES:
            self.items[lane] = [i for i in self.items[lane] if i["arrived_ms"] >= horizon or
                                (lane == "dialogue" and i["expired"] is None and i["observed_ms"] >= horizon)]
        self.revision_log = [r for r in self.revision_log if r[3] >= horizon]
        self.packet_times = [t for t in self.packet_times if t >= horizon]

    # ---------- the cut ----------

    def cut(self, t0: int) -> dict[str, Any]:
        lo = t0 - self.window_ms
        packets = sum(1 for t in self.packet_times if lo <= t <= t0)
        lanes: dict[str, Any] = {}
        for lane in LANES:
            seen: dict[str, dict[str, Any]] = {}
            for i in self.items[lane]:
                if i["arrived_ms"] > t0 or i["observed_ms"] < lo or i["observed_ms"] > t0:
                    continue
                if lane == "dialogue" and i["expired"] is not None and i["expired"]["at_ms"] <= t0:
                    continue
                e = seen.get(i["key"])
                if e is None:
                    seen[i["key"]] = e = {"first": i["id"], "last": i["id"], "revisions": [], "last_ms": i["observed_ms"],
                                          "first_ms": i["observed_ms"], "validity": i["validity"]}
                e["last"], e["last_ms"], e["validity"] = i["id"], i["observed_ms"], i["validity"]
                e["revisions"] = (e["revisions"] + [i["rev"]])[-self.keep_revisions:]
                if lane == "dialogue":
                    e["who"] = i["who"]
                    e["formed_in"] = i["formed_in"]
            if packets == 0 and lane != "dialogue":
                state, reason = "UNKNOWN", "NO_PACKET_IN_WINDOW"
            elif not seen:
                state, reason = "NONE_OBSERVED", None
            else:
                state, reason = "OBSERVED", None
            newest = max((e["last_ms"] for e in seen.values()), default=None)
            oldest = min((e["first_ms"] for e in seen.values()), default=None)
            lanes[lane] = {"evidence": {k: {kk: vv for kk, vv in v.items() if kk not in ("first_ms", "last_ms")}
                                        for k, v in sorted(seen.items())},
                           "coverage": {"state": state, "reason": reason, "packets_in_window": packets},
                           "newest_age_ms": None if newest is None else t0 - newest,
                           "oldest_age_ms": None if oldest is None else t0 - oldest}
        order = [[k, r, c] for k, r, c, at in self.revision_log if lo <= at <= t0]
        return {"t0_ms": t0, "window_ms": self.window_ms, "lanes": lanes, "revision_order": order,
                "situation": dict(self.situation),
                "boundaries": [b for b in self.boundaries if lo <= b["at_ms"] <= t0]}
