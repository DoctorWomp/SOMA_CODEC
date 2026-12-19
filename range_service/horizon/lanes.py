"""G5c: the lanes L1 to L5, derived from G5b's records, in shadow mode (D-160 to D-163; HS-6, HS-17).

Everything here is read from the observer's own TRAIL buffers (its packets' items) and ANCHOR's
self-state. Nothing goes to an agent, a prompt or the world: the pulse still drives behaviour, the host's
navigation still decides routes. At each decision the cut gains ``layers``:

- **L1 HALO** (occupancy and coverage): eight 45-degree sectors round the body, each ``OCCUPIED`` (someone
  seen within ``near_m``), ``CLEAR`` (inside the current view cone, nobody seen) or ``UNKNOWN`` with reason
  ``NOT_COVERED`` (outside it: not seen is not clear); the nearest person's distance, or null with a reason.
- **L2 ECHO** (speech and sound events): per event in the window, its bearing, level and voice features (A0
  only: AO packets carry none, ``null`` with ``NOT_IN_PACKET``), start and end (the end ``null`` with
  ``NOT_ENDED_YET`` until AUDIO_SPEECH_END), and source candidates: the track it was placed on, else the
  people in view within ``source_bearing_rad`` of its bearing, else ``UNPLACED``. Never whom a line was for.
- **L3 WAKE** (per track): speed from successive positions, ``APPROACHING`` / ``DEPARTING`` / ``STEADY``
  (or ``UNKNOWN`` with too few samples), gestures in the window with their direction, and orientation:
  the heading of its motion when it moves, else ``UNKNOWN`` (reason ``NO_FACING_IN_PACKETS``: the senses do
  not say which way a standing person faces, D-162).
- **L4 FOCUS, in shadow** (D-161): evaluated after every packet; proposes a wake with a reason and its
  source (``SPEECH_ONSET``, ``NEW_TRACK_NEAR``, ``APPROACH``, ``GESTURE_TOWARD``, ``PARTNER_LOST``,
  ``SELF_STALLED``), with a per reason-and-source cooldown. Each cut logs the proposals made since the
  previous cut beside the live decision's own triggers; ``shadow_report`` compares them over a run.
- **L5 CONTOUR v0** (HS-17, D-162; rule-based, CPU only): conversation clusters (people standing within
  ``cluster_m`` of each other; read ``COMMIT`` with turn-taking between them in the window, ``LEAN`` on
  proximity and stillness alone), earshot (``earshot_m`` round each cluster), the observer's place
  (``PARTICIPANT`` with its partner in the cluster, ``BYSTANDER`` within earshot, else ``OUTSIDE``), the
  audience (people within earshot who are not members), lines of people (three or more standing in a
  line, ``LEAN``), and soft route preferences when its commanded route passes a cluster or a line
  ("pass round, do not cut through"). Logged only.

Cost limits (§6.3): full history for at most ``max_full_tracks`` tracks (the nearest; the rest coverage
only), no model call, no prompt change. The observer keeps each packet's update time (``cost_us``, never in a cut).
"""

from __future__ import annotations

import math
import time
from typing import Any

DEFAULTS = {"halo": {"sectors": 8, "near_m": 3.5},
            "echo": {"source_bearing_rad": 0.35},
            "wake": {"approach_m": 0.3, "trend_ms": 1000, "moving_m_s": 0.3},
            "focus": {"near_m": 3.5, "speech_m": 6.0, "approach_within_m": 2.5, "cooldown_ms": 5000, "partner_lost_ms": 3000},
            "contour": {"cluster_m": 2.0, "earshot_m": 3.5, "still_m_s": 0.3, "line_gap_m": [0.5, 1.5],
                        "line_angle_rad": 0.45, "route_margin_m": 0.6, "talk_ms": 20000},
            "max_full_tracks": 8}
FOCUS_OF_TRIGGER = {"ADDRESSED_SPEECH": "SPEECH_ONSET", "SPEECH_NEARBY": "SPEECH_ONSET", "PERSON_NEAR": "NEW_TRACK_NEAR",
                    "DIRECTED_GESTURE": "GESTURE_TOWARD", "PARTNER_LEFT": "PARTNER_LOST", "MOVE_BLOCKED": "SELF_STALLED"}


def _wrap(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi


class Lanes:
    def __init__(self, body: dict[str, Any], config: dict[str, Any] | None = None) -> None:
        self.cfg = config or DEFAULTS
        self.half_fov = math.radians(float(body.get("sensors", {}).get("fov_deg", 120))) / 2
        self.seen_tracks: set[str] = set()
        self.last_fired: dict[tuple[str, str], int] = {}
        self.pending: list[dict[str, Any]] = []
        self.partner_seen_ms: int | None = None
        self.stalled = False
        self.last_cut_ms: int | None = None
        self.last_speaker: tuple[str, int] | None = None     # CONTOUR: the last placed speaker and when
        self.turns: dict[tuple[str, str], list[int]] = {}    # CONTOUR: (a, b) sorted -> times the speaker changed a<->b

    # ---------- per packet: L4 FOCUS in shadow ----------

    def on_packet(self, packet: dict[str, Any], h: Any) -> None:
        t = int(packet["sim_time_ms"])
        f = self.cfg["focus"]
        partner = h.trail.situation["partner"]
        for item in packet["observations"]:
            kind, track = item["kind"], item.get("track_id")
            if kind == "VISUAL_PRESENCE" and track:
                rng = item.get("range_m")
                if track == partner:
                    self.partner_seen_ms = t
                if track not in self.seen_tracks:
                    self.seen_tracks.add(track)
                    if rng is not None and rng <= f["near_m"]:
                        self._propose(t, "NEW_TRACK_NEAR", track, f"in view at {rng:.1f} m")
                elif rng is not None and rng <= f["approach_within_m"]:
                    trend = self._trend(h, f"track:{track}", t)
                    if trend == "APPROACHING":
                        self._propose(t, "APPROACH", track, f"approaching, {rng:.1f} m")
            elif kind == "AUDIO_SPEECH" and h.trail.revs.get(f"event:{item.get('event_id')}", 0) == 1:
                if track is not None:                   # CONTOUR's turn-taking: a placed speaker after another
                    if self.last_speaker is not None and self.last_speaker[0] != track \
                            and t - self.last_speaker[1] <= self.cfg["contour"]["talk_ms"]:
                        pair = tuple(sorted((self.last_speaker[0], track)))
                        self.turns.setdefault(pair, []).append(t)
                        self.turns[pair] = self.turns[pair][-8:]
                    self.last_speaker = (track, t)
                rng = item.get("range_m")
                placed = track is not None
                if (placed and rng is not None and rng <= f["speech_m"]) or not placed:
                    src = track or f"voice@{round(item.get('bearing_rad') or 0.0, 1)}"
                    self._propose(t, "SPEECH_ONSET", src, "speech onset, placed" if placed else "speech onset, unplaced")
            elif kind == "VISUAL_GESTURE" and (item.get("value") or {}).get("direction") == "TOWARD_OBSERVER":
                self._propose(t, "GESTURE_TOWARD", track or "unplaced", f"{item['value'].get('gesture')} toward it")
        if partner is not None and self.partner_seen_ms is not None and t - self.partner_seen_ms > f["partner_lost_ms"]:
            self._propose(t, "PARTNER_LOST", partner, f"not seen for {t - self.partner_seen_ms} ms")
        if partner is None:
            self.partner_seen_ms = None
        motion = h.anchor.state(t)["motion"]["state"]
        stalled = motion in ("NO_PROGRESS", "BLOCKED")
        if stalled and not self.stalled:
            self._propose(t, "SELF_STALLED", "self", motion.lower())
        self.stalled = stalled

    def _propose(self, t: int, reason: str, source: str, why: str) -> None:
        key = (reason, source)
        if t - self.last_fired.get(key, -10**9) < self.cfg["focus"]["cooldown_ms"]:
            return
        self.last_fired[key] = t
        self.pending.append({"t_ms": t, "reason": reason, "source": source, "why": why})

    def _trend(self, h: Any, key: str, t: int) -> str:
        w = self.cfg["wake"]
        pts = [i for i in h.trail.items["halo"] if i["key"] == key and t - w["trend_ms"] <= i["observed_ms"] <= t
               and i["detail"]["range_m"] is not None]
        if len(pts) < 2:
            return "UNKNOWN"
        d = pts[-1]["detail"]["range_m"] - pts[0]["detail"]["range_m"]
        if d <= -w["approach_m"]:
            return "APPROACHING"
        if d >= w["approach_m"]:
            return "DEPARTING"
        return "STEADY"

    # ---------- at a cut ----------

    def cut(self, t0: int, h: Any, rec: dict[str, Any], consume: bool = True, triggers: list[str] | None = None) -> dict[str, Any]:
        anchor = rec["anchor"]
        lo = t0 - h.trail.window_ms
        halo_items = [i for i in h.trail.items["halo"] if lo <= i["observed_ms"] <= t0 and i["arrived_ms"] <= t0]
        latest: dict[str, dict[str, Any]] = {}
        for i in halo_items:
            latest[i["detail"]["track"] or i["key"]] = i
        current = {k: v for k, v in latest.items() if t0 - v["observed_ms"] <= 1000 and v["validity"] != "UNKNOWN_SOURCE"}
        full = sorted(current, key=lambda k: (current[k]["detail"]["range_m"] or 99.0, k))[: self.cfg["max_full_tracks"]]
        layers = {"L1_halo": self._halo(anchor, current),
                  "L2_echo": self._echo(h, lo, t0, current),
                  "L3_wake": self._wake(h, lo, t0, full),
                  "L5_contour": self._contour(h, anchor, t0, current, full)}
        shadow = [w for w in self.pending if w["t_ms"] <= t0]
        layers["L4_focus_shadow"] = {"since_ms": self.last_cut_ms, "proposed": shadow,
                                     "live_triggers": list(triggers) if triggers is not None else None}
        layers["coverage_tracks"] = {"seen": len(current), "full_history": len(full),
                                     "coverage_only": max(0, len(current) - len(full))}
        if consume:
            self.pending = [w for w in self.pending if w["t_ms"] > t0]
            self.last_cut_ms = t0
        return {"layers": layers}

    def _halo(self, anchor: dict[str, Any], current: dict[str, dict[str, Any]]) -> dict[str, Any]:
        n = self.cfg["halo"]["sectors"]
        near = self.cfg["halo"]["near_m"]
        head = anchor.get("head") or {}
        look = float(head.get("yaw_rad", 0.0)) if not head.get("fixed") else 0.0
        width = 2 * math.pi / n
        sectors = []
        for k in range(n):
            centre = _wrap(k * width)            # sector 0 straight ahead, counter-clockwise (left), like bearings
            covered = abs(_wrap(centre - look)) <= self.half_fov
            occ = [t for t, i in current.items() if i["detail"]["bearing_rad"] is not None and i["detail"]["range_m"] is not None
                   and i["detail"]["range_m"] <= near and abs(_wrap(i["detail"]["bearing_rad"] - centre)) <= width / 2]
            state = "OCCUPIED" if occ else ("CLEAR" if covered else "UNKNOWN")
            sectors.append({"sector": k, "state": state, "reason": None if state != "UNKNOWN" else "NOT_COVERED",
                            "tracks": sorted(occ)})
        ranges = [i["detail"]["range_m"] for i in current.values() if i["detail"]["range_m"] is not None]
        return {"sectors": sectors, "nearest_m": round(min(ranges), 2) if ranges else None,
                "nearest_reason": None if ranges else "NOBODY_IN_VIEW",
                "covered_sectors": sum(1 for s in sectors if s["state"] != "UNKNOWN")}

    def _echo(self, h: Any, lo: int, t0: int, current: dict[str, dict[str, Any]]) -> dict[str, Any]:
        events: dict[str, dict[str, Any]] = {}
        tol = self.cfg["echo"]["source_bearing_rad"]
        for i in h.trail.items["echo"]:
            if not (lo <= i["observed_ms"] <= t0 and i["arrived_ms"] <= t0):
                continue
            d = i["detail"]
            e = events.setdefault(i["key"], {"event": i["key"], "kind": "SPEECH" if d["kind"] != "AUDIO_SOUND" else "SOUND",
                                             "start_ms": None, "end_ms": None, "end_reason": "NOT_ENDED_YET",
                                             "bearing_rad": None, "level_db": None, "voice": None,
                                             "voice_reason": "NOT_IN_PACKET", "sources": [], "placed": False})
            if d["kind"] == "AUDIO_SPEECH_END":
                e["end_ms"], e["end_reason"] = i["observed_ms"], None
                continue
            e["start_ms"] = d.get("onset_ms") if d.get("onset_ms") is not None else i["observed_ms"]
            e["bearing_rad"] = None if d["bearing_rad"] is None else round(d["bearing_rad"], 3)
            if d.get("voice") is not None:
                e["voice"] = d["voice"]
                e["level_db"] = d["voice"].get("level_db")
                e["voice_reason"] = None
            elif d.get("voice_reason"):
                e["voice_reason"] = d["voice_reason"]
            if d["track"] is not None:
                e["sources"], e["placed"] = [d["track"]], True
            elif d["bearing_rad"] is not None:
                e["sources"] = sorted(t for t, c in current.items() if c["detail"]["bearing_rad"] is not None
                                      and abs(_wrap(c["detail"]["bearing_rad"] - d["bearing_rad"])) <= tol) or ["UNPLACED"]
            else:
                e["sources"] = ["UNPLACED"]
            e["source_reason"] = d.get("reason")
        return {"events": [events[k] for k in sorted(events)]}

    def _wake(self, h: Any, lo: int, t0: int, full: list[str]) -> dict[str, Any]:
        w = self.cfg["wake"]
        out = {}
        for track in full:
            pts = [i for i in h.trail.items["halo"] if i["key"] == f"track:{track}" and lo <= i["observed_ms"] <= t0
                   and i["arrived_ms"] <= t0 and i["detail"]["pos"] is not None]
            speed, heading = None, None
            recent = [p for p in pts if t0 - p["observed_ms"] <= w["trend_ms"]]
            if len(recent) >= 2 and recent[-1]["observed_ms"] > recent[0]["observed_ms"]:
                (x0, z0), (x1, z1) = recent[0]["detail"]["pos"], recent[-1]["detail"]["pos"]
                dt = (recent[-1]["observed_ms"] - recent[0]["observed_ms"]) / 1000
                speed = round(math.hypot(x1 - x0, z1 - z0) / dt, 2)
                if speed >= w["moving_m_s"]:
                    heading = round(math.atan2(-(x1 - x0), -(z1 - z0)), 2)     # Godot yaw of its motion (D-29)
            gestures = [{"t_ms": i["observed_ms"], "gesture": i["detail"]["gesture"], "direction": i["detail"]["direction"]}
                        for i in h.trail.items["wake"] if i["detail"]["track"] == track and lo <= i["observed_ms"] <= t0
                        and i["arrived_ms"] <= t0 and i["rev"] == 1]
            out[track] = {"speed_m_s": speed, "speed_reason": None if speed is not None else "TOO_FEW_SAMPLES",
                          "trend": self._trend(h, f"track:{track}", t0), "gestures": gestures,
                          "orientation_yaw": heading,
                          "orientation_reason": None if heading is not None else "NO_FACING_IN_PACKETS"}
        return {"tracks": out}

    def _contour(self, h: Any, anchor: dict[str, Any], t0: int, current: dict[str, dict[str, Any]],
                 full: list[str]) -> dict[str, Any]:
        c = self.cfg["contour"]
        wake = self._wake(h, t0 - h.trail.window_ms, t0, full)["tracks"]
        still = [t for t in full if current[t]["detail"]["pos"] is not None
                 and wake[t]["speed_m_s"] is not None and wake[t]["speed_m_s"] < c["still_m_s"]]
        pos = {t: current[t]["detail"]["pos"] for t in still}
        # Conversation clusters (D-162): people who took turns talking within talk_ms and stand near each
        # other; the observer joins only its own partner. Then people standing close with no talk between
        # them (proximity and stillness only, LEAN). Facing would sharpen both: the packets do not carry it.
        me = anchor.get("pose")
        partner = h.trail.situation["partner"]
        seen_pos = {t: current[t]["detail"]["pos"] for t in current if current[t]["detail"]["pos"] is not None}
        if me is not None:
            seen_pos["self"] = (me["x"], me["z"])
        parent = {t: t for t in seen_pos}

        def root(t: str) -> str:
            while parent[t] != t:
                t = parent[t]
            return t
        talked: dict[tuple[str, str], int] = {}
        for (a, b), times in self.turns.items():
            recent = [x for x in times if t0 - c["talk_ms"] <= x <= t0]
            if recent and a in seen_pos and b in seen_pos and math.dist(seen_pos[a], seen_pos[b]) <= 1.5 * c["cluster_m"]:
                talked[(a, b)] = len(recent)
                parent[root(a)] = root(b)
        if partner in seen_pos and "self" in seen_pos and math.dist(seen_pos[partner], seen_pos["self"]) <= c["cluster_m"]:
            parent[root("self")] = root(partner)
        conv = {}
        for t in seen_pos:
            conv.setdefault(root(t), []).append(t)
        in_conv = {t for g in conv.values() if len(g) >= 2 for t in g}
        rest = [t for t in still if t not in in_conv]
        pparent = {t: t for t in rest}

        def proot(t: str) -> str:
            while pparent[t] != t:
                t = pparent[t]
            return t
        for i, a in enumerate(rest):
            for b in rest[i + 1:]:
                if math.dist(pos[a], pos[b]) <= c["cluster_m"]:
                    pparent[proot(a)] = proot(b)
        near_groups: dict[str, list[str]] = {}
        for t in rest:
            near_groups.setdefault(proot(t), []).append(t)
        lines = self._lines([sorted(g) for g in near_groups.values() if len(g) >= 3], pos)
        in_lines = {t for ln in lines for t in ln["members"]}
        found = [(sorted(g), "TALK") for g in conv.values() if len(g) >= 2] + \
                [(sorted(g), "NEAR") for g in near_groups.values() if len(g) >= 2 and not set(g) <= in_lines]
        clusters = []
        for g, how in sorted(found, key=lambda x: x[0]):
            cx = sum(seen_pos[t][0] for t in g) / len(g)
            cz = sum(seen_pos[t][1] for t in g) / len(g)
            radius = max(math.dist((cx, cz), seen_pos[t]) for t in g)
            turns = sum(n for (a, b), n in talked.items() if a in g and b in g)
            place = "OUTSIDE"
            if "self" in g:
                place = "PARTICIPANT"
            elif me is not None and math.dist((me["x"], me["z"]), (cx, cz)) <= c["earshot_m"] + radius:
                place = "BYSTANDER"
            audience = sorted(t for t in seen_pos if t not in g and t != "self"
                              and math.dist(seen_pos[t], (cx, cz)) <= c["earshot_m"] + radius)
            clusters.append({"members": [t for t in g if t != "self"], "with_self": "self" in g,
                             "centre": [round(cx, 2), round(cz, 2)], "radius_m": round(radius, 2),
                             "earshot_m": round(c["earshot_m"] + radius, 2), "turns": turns,
                             "read": "COMMIT" if how == "TALK" and turns >= 2 else "LEAN",
                             "evidence": (["turn_taking"] if turns else []) + (["partner"] if "self" in g and partner in g else [])
                             + (["proximity", "stillness"] if how == "NEAR" else ["proximity"]),
                             "facing": "UNKNOWN", "facing_reason": "NO_FACING_IN_PACKETS",
                             "observer": place, "audience": audience})
        prefs = self._route_prefs(anchor, clusters, lines)
        return {"clusters": clusters, "lines": lines, "route_preferences": prefs, "applied": False}

    def _lines(self, groups: list[list[str]], pos: dict[str, tuple[float, float]]) -> list[dict[str, Any]]:
        c = self.cfg["contour"]
        out = []
        for g in groups:
            # Order along the group's longest span; a line has gaps in range and keeps its direction.
            a, b = max(((p, q) for p in g for q in g if p < q), key=lambda pq: math.dist(pos[pq[0]], pos[pq[1]]))
            ax, az = pos[a]
            dx, dz = pos[b][0] - ax, pos[b][1] - az
            order = sorted(g, key=lambda t: (pos[t][0] - ax) * dx + (pos[t][1] - az) * dz)
            gaps = [math.dist(pos[p], pos[q]) for p, q in zip(order, order[1:])]
            dirs = [math.atan2(pos[q][1] - pos[p][1], pos[q][0] - pos[p][0]) for p, q in zip(order, order[1:])]
            straight = all(abs(_wrap(d - dirs[0])) <= c["line_angle_rad"] for d in dirs)
            if straight and all(c["line_gap_m"][0] <= x <= c["line_gap_m"][1] for x in gaps):
                out.append({"members": order, "read": "LEAN", "evidence": ["standing in a line"],
                            "ends": [list(pos[order[0]]), list(pos[order[-1]])]})
        return out

    def _route_prefs(self, anchor: dict[str, Any], clusters: list[dict[str, Any]], lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
        m = anchor.get("motion") or {}
        me = anchor.get("pose")
        goal = m.get("goal")
        if me is None or not goal or m.get("state") not in ("MOVING", "NO_PROGRESS"):
            return []
        margin = self.cfg["contour"]["route_margin_m"]
        a, b = (me["x"], me["z"]), (goal["x"], goal["z"])
        out = []
        for n, cl in enumerate(clusters):
            if cl["observer"] == "PARTICIPANT":
                continue
            d, side = _seg_dist(cl["centre"], a, b)
            if d <= cl["radius_m"] + margin:
                out.append({"avoid": f"cluster:{n}", "pass": "RIGHT" if side > 0 else "LEFT",
                            "why": "CONVERSATION_CLUSTER", "soft": True})
        for n, ln in enumerate(lines):
            for p, q in zip(ln["ends"], ln["ends"][1:]):
                if _segments_cross(a, b, tuple(p), tuple(q)):
                    out.append({"avoid": f"line:{n}", "pass": "ROUND_THE_END", "why": "LINE_OF_PEOPLE", "soft": True})
        return out


def _seg_dist(c: list[float], a: tuple[float, float], b: tuple[float, float]) -> tuple[float, float]:
    ax, az = a
    bx, bz = b
    dx, dz = bx - ax, bz - az
    L2 = dx * dx + dz * dz or 1e-9
    u = max(0.0, min(1.0, ((c[0] - ax) * dx + (c[1] - az) * dz) / L2))
    px, pz = ax + u * dx, az + u * dz
    side = dx * (c[1] - az) - dz * (c[0] - ax)
    return math.dist((px, pz), (c[0], c[1])), side


def _segments_cross(a, b, c, d) -> bool:
    def orient(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return orient(a, b, c) * orient(a, b, d) < 0 and orient(c, d, a) * orient(c, d, b) < 0


def shadow_report(cuts: list[dict[str, Any]], match_ms: int = 1500) -> dict[str, Any]:
    """L4 FOCUS's shadow wakes against the live decisions' triggers, per agent (counts only).
    - agreed: a live decision woken by an event whose FOCUS reason was proposed within match_ms before it;
    - missed: a live event decision with no such proposal; extra: a proposal no live decision followed."""
    out: dict[str, Any] = {}
    for c in cuts:
        f = (c.get("layers") or {}).get("L4_focus_shadow")
        if f is None:
            continue
        a = out.setdefault(c["agent_id"], {"decisions": 0, "event_decisions": 0, "agreed": 0, "missed": 0,
                                           "proposals": 0, "followed": 0, "by_reason": {}})
        a["decisions"] += 1
        a["proposals"] += len(f["proposed"])
        for w in f["proposed"]:
            a["by_reason"][w["reason"]] = a["by_reason"].get(w["reason"], 0) + 1
        live = [FOCUS_OF_TRIGGER[t] for t in (f["live_triggers"] or []) if t in FOCUS_OF_TRIGGER]
        recent = {w["reason"] for w in f["proposed"] if c["t0_ms"] - w["t_ms"] <= match_ms}
        if live:
            a["event_decisions"] += 1
            if set(live) & recent:
                a["agreed"] += 1
            else:
                a["missed"] += 1
        a["followed"] += sum(1 for w in f["proposed"] if c["t0_ms"] - w["t_ms"] <= match_ms)
    for a in out.values():
        a["extra"] = a["proposals"] - a["followed"]
    return out


COARSE_CLOCK_US = 100        # D-170: a CPU clock coarser than this cannot judge a 1 ms budget
QUANTUM_US = 10_000          # ... and samples that are mostly 0 with the rest >= 10 ms are a tick-quantised clock


def _p95(s: list[int]) -> int:
    return s[min(len(s) - 1, int(0.95 * len(s)))]


_EFFECTIVE_US: list[float | None] = []


def _effective_granularity_us(trials: int = 5, budget_s: float = 0.25) -> float | None:
    """Sprint 2a R3: the thread clock's real step, measured: spin until thread_time_ns changes, a few times, and
    keep the smallest step. Python reports Windows' thread clock as 0.1 us, but it moves in ~15.6 ms ticks; the
    nominal unit cannot establish the precision (the G5b2 review). None when it never moved within the budget."""
    steps = []
    per = budget_s / trials
    for _ in range(trials):
        t0 = time.thread_time_ns()
        t1 = t0
        start = time.perf_counter()
        while t1 == t0 and time.perf_counter() - start < per:
            t1 = time.thread_time_ns()
        if t1 != t0:
            steps.append(t1 - t0)
    return round(min(steps) / 1000, 3) if steps else None


def cpu_clock() -> dict[str, Any]:
    info = time.get_clock_info("thread_time")
    if not _EFFECTIVE_US:
        _EFFECTIVE_US.append(_effective_granularity_us())   # once per process
    return {"name": "thread_time", "implementation": info.implementation, "resolution_us": info.resolution * 1e6,
            "effective_us": _EFFECTIVE_US[0]}


def cost_summary(us: list[int], wall_us: list[int] | None = None,
                 clock: dict[str, Any] | None = None) -> dict[str, Any]:
    """HORIZON's cost per update (§6.3). The G5b review (D-170): the thread CPU clock and the high-resolution
    elapsed time are reported separately, with the CPU clock used; a CPU distribution the clock cannot resolve
    (Windows' 15.625 ms thread clock: mostly 0, the rest a whole tick) is INCONCLUSIVE, never a pass or a fail."""
    clock = clock or cpu_clock()
    out: dict[str, Any] = {"updates": len(us), "p95_us": None, "max_us": None, "cpu_clock": clock,
                           "cpu_status": "NOT RUN", "wall_p95_us": None, "wall_max_us": None}
    if wall_us:
        w = sorted(wall_us)
        out.update(wall_p95_us=_p95(w), wall_max_us=w[-1])
    if not us:
        return out
    s = sorted(us)
    out.update(p95_us=_p95(s), max_us=s[-1])
    zeros = sum(1 for v in s if v == 0)
    quantised = zeros * 2 >= len(s) and all(v == 0 or v >= QUANTUM_US for v in s) and s[-1] > 0
    effective = clock.get("effective_us", "not measured")
    # Sprint 2a R3: the measured step decides, not the nominal unit; a clock never seen to move is unresolved.
    coarse = clock["resolution_us"] > COARSE_CLOCK_US or effective is None or (
        isinstance(effective, (int, float)) and effective > COARSE_CLOCK_US)
    reason = None
    if s[-1] == 0:
        reason = f"every one of {len(s)} CPU samples read 0: the clock never resolved an update"
    elif quantised:
        reason = "the CPU samples are 0 or a whole tick: the clock moves in ticks"
    elif coarse:
        reason = (f"the CPU clock's step is {effective if isinstance(effective, (int, float)) else 'unknown'} us "
                  f"(nominal {clock['resolution_us']} us), coarser than {COARSE_CLOCK_US} us")
    if reason is not None:
        out["cpu_status"] = "INCONCLUSIVE"
        out["cpu_reason"] = f"{reason} ({clock['implementation']}): read the elapsed p95 instead"
    else:
        out["cpu_status"] = "RESOLVED"
    return out
