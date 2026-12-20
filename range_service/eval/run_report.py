"""Per-run measurements for comparisons (G3d, D-69): pulse on vs off, headless vs rendered.

Evaluator only; computed after a run from its own files, never fed back to an agent:

- **frame pacing** (``frames.json``, written by Godot's FrameStats with ``--frame-stats``):
  frame-time p50/p95/p99/max and spikes, against the target of p95 <= 20 ms at the 60 FPS cap
  (D-109, proposed; D-69's 16.7 ms was the frame period itself), spikes (> 33.3 ms) always reported;
- **peak VRAM** sampled once a second while the run is going (``VramSampler``, nvidia-smi), not
  only after the model servers started; null with the reason where it cannot be read;
- **actions per agent**: offered (sent to the world) vs accepted, and dropped before sending
  (``sidecar/delivery.jsonl``);
- **response latency**: from speech addressed to an agent (journal SPEECH_EMITTED) to that
  agent's next action the world accepted (simulated ms; LIVE runs are real time);
- **model calls**, **timeouts** and **fallbacks** per agent (decision records);
- **glances**: accepted LOOK_AT actions;
- **conversation continuity (FN-1)**: the agent's accepted MOVE_TOs that took it away from a
  conversation that was still open, and how many came after a closing line its partner could hear.
  Since G4b (D-108) this applies the runtime's FN-1 definition (D-61, D-66) to what the world saw:
  open = an exchange with the partner in the last 20 s, the partner within 3.5 m (positions from
  each avatar's own packets), and no farewell from the partner since; away = a destination farther
  from the partner (by more than 0.5 m) or another target; audible goodbye = a closing line
  addressed to the partner, or unaddressed LOCAL speech within 3.5 m of it. Until G4b it counted
  every MOVE_TO within 20 s of any exchange (also after the partner's own "Bye!", or toward the
  partner), so it disagreed with the pulse log's FN1_VIOLATION count.
"""

from __future__ import annotations

from collections import Counter

import asyncio
import json
import math
import re
from pathlib import Path
from typing import Any

FRAME_PERIOD_MS = 1000 / 60            # 16.7 ms: one frame at the 60 FPS cap (ART_DIRECTION §3)
# G4b (D-109, proposed): p95 <= 20 ms at the 60 FPS cap. D-69's p95 <= 16.7 ms could not be met: at
# a 60 FPS cap 16.7 ms is the frame period itself, so ordinary jitter put p95 just above it.
FRAME_TARGET_MS = 20.0
SPIKE_FACTOR = 2.0                     # a spike: a frame longer than two frame periods (33.3 ms, a dropped frame or worse)
ESCORT_WINDOW_MS = 60_000               # D-119: an escort's later moves count as guiding this long after its invitation
CONVERSATION_WINDOW_MS = 20_000        # configs/pulse.yaml conversation.silence_limit_s
UNANSWERED_AFTER_MS = 10_000


def _pct(values: list[float], q: float) -> float | None:
    if not values:
        return None
    vals = sorted(values)
    return round(vals[min(len(vals) - 1, int(q * (len(vals) - 1) + 0.5))], 2)


def warm_up_frames(frames: list[float], warm_up_ms: float = 1000) -> int:
    """How many frames the first second of rendering takes (loading, not pacing). One cut for the overall frame
    summary and for frames beside calls (the Sprint 2c Windows review: they used different cuts)."""
    skip, total = 0, 0.0
    for f in frames:
        if total >= warm_up_ms:
            break
        total += float(f)
        skip += 1
    return skip


def frame_summary(path: Path) -> dict[str, Any]:
    """Frame pacing from Godot's frames.json (the first second is skipped: loading, not pacing)."""
    if not path.is_file():
        return {"available": False, "reason": "no frames.json (run without --frame-stats, or Godot did not finish)"}
    data = json.loads(path.read_text(encoding="utf-8"))
    frames = [float(f) for f in data.get("frame_ms", [])]
    skip = warm_up_frames(frames)
    body = frames[skip:]
    spike_ms = FRAME_PERIOD_MS * SPIKE_FACTOR
    p95 = _pct(body, 0.95)
    headless = data.get("display_server") == "headless"
    return {
        "available": True, "frames": len(body), "skipped_start_frames": skip,
        "p50_ms": _pct(body, 0.50), "p95_ms": p95, "p99_ms": _pct(body, 0.99),
        "max_ms": round(max(body), 2) if body else None,
        "mean_fps": round(1000 * len(body) / sum(body), 1) if body and sum(body) > 0 else None,
        "spikes": sum(1 for f in body if f > spike_ms), "spike_threshold_ms": round(spike_ms, 1),
        "target_p95_ms": round(FRAME_TARGET_MS, 1),
        # Only a rendered run can meet or miss the frame target; headless frames are the simulation loop.
        "meets_target": (p95 is not None and p95 <= FRAME_TARGET_MS + 0.05) if body and not headless else None,
        "display_server": data.get("display_server"), "rendering_method": data.get("rendering_method"),
        "window_size": data.get("window_size"), "max_fps": data.get("max_fps"), "vsync_mode": data.get("vsync_mode"),
        "godot_video_mem_peak_mib": data.get("godot_video_mem_peak_mib"),
        # Sprint 2b: frames while the window had no focus (Windows may throttle a background window).
        "unfocused_share": round(int(data.get("unfocused_frames") or 0) / len(frames), 3) if frames and
        "unfocused_frames" in data else None,
        # G4a: the layer viewer's state during the run (closed, open), seconds open, panel redraws.
        "viewer_mode": data.get("viewer_mode"), "viewer_open_s": data.get("viewer_open_s"),
        "viewer_draws": data.get("viewer_draws"),
        "note": "headless: no rendering, frame times show the simulation loop only" if headless else None,
    }


WARM_UP_MS = 1000          # the first second of the frame timeline is loading
MIN_BIN_FRAMES = 100       # S2c: a bin with fewer frames than this cannot carry a p95 comparison
FOCUS_MAX_UNFOCUSED = 0.01  # S2c: above this share of unfocused frames the comparison is not comparable


def _timeline_problem(at: list[Any], frames: list[Any]) -> str | None:
    """Why a frame timeline cannot be set beside calls, or None. The S2b Windows review: every frame time was -1 in
    all 35 stock rendered runs (FrameStats.world was never set on the scenario path) and the comparison was still
    reported as available."""
    if not frames:
        return "no frames"
    if len(at) != len(frames):
        return "the frame times and frame lengths differ in count"
    good = [t for t in at if isinstance(t, (int, float)) and t >= 0]
    if not good:
        return "no usable frame times (all unset)"
    if any(b < a for a, b in zip(good, good[1:])):
        return "the frame times go backwards"
    if not any(t >= good[0] + WARM_UP_MS for t in good):
        return "no usable frame times after the warm-up"
    return None


def frames_beside_calls(path: Path, records: list[dict[str, Any]]) -> dict[str, Any]:
    """Sprint 2b (measurement only; S2c corrections): frame times while a model call was in flight against frames
    between calls, for Robot R's calls and the NPCs'. Kept apart from the run's overall frame statistics, with the
    same warm-up cut (``warm_up_frames``).

    - ``clock: WALL``: each frame's wall-clock time against each call's actual wall-clock start and end;
      ``SIM_ESTIMATE``: older records without ``wall`` (approximate);
    - ``available: False`` with a reason when the timeline is empty or invalid;
    - per side, ``status`` OK only when at least one call overlaps the sampled frames and both bins hold
      ``MIN_BIN_FRAMES``; else INCONCLUSIVE with the reason (the Sprint 2c Windows review: a call wholly outside the
      frames still read as available, with no frame inside any call);
    - ``comparable``: Robot R's side OK and the window focused (at most ``FOCUS_MAX_UNFOCUSED`` of frames without
      focus); ``focus`` says which."""
    if not path.is_file():
        return {"available": False, "reason": "no frames.json"}
    data = json.loads(path.read_text(encoding="utf-8"))
    frames = data.get("frame_ms") or []
    wall_at = data.get("frame_unix_ms") or []
    calls = [(r, c) for r in records for c in (r.get("model_calls") or [])]
    use_wall = bool(wall_at) and bool(calls) and all(isinstance(c.get("wall"), dict) for _, c in calls)
    at = wall_at if use_wall else (data.get("frame_sim_ms") or [])
    if not at and not use_wall:
        return {"available": False, "reason": "frames.json has no frame times (an older build)"}
    problem = _timeline_problem(at, frames)
    if problem:
        return {"available": False, "reason": problem}
    spans: dict[str, list[tuple[float, float]]] = {"robot_r": [], "npc": []}
    for r in records:
        t = 0.0
        start = float(r.get("based_on_tick_id") or 0) * 1000 / 60
        who = "robot_r" if r.get("agent_id") == "robot_r" else "npc"
        for c in r.get("model_calls") or []:
            if use_wall:
                w = c["wall"]
                spans[who].append((float(w["started_unix_ms"]), float(w["ended_unix_ms"])))
                continue
            total = float((c.get("timings") or {}).get("total_ms") or 0)
            spans[who].append((start + t, start + t + total))
            t += total
    skip = warm_up_frames(frames)
    sampled = [(float(f), t) for f, t in list(zip(frames, at))[skip:] if t >= 0]
    lo, hi = (sampled[0][1], sampled[-1][1]) if sampled else (None, None)
    unfocused = data.get("unfocused_frames")
    share = int(unfocused) / len(frames) if unfocused is not None and frames else None
    focus = "UNKNOWN" if share is None else "FOCUSED" if share <= FOCUS_MAX_UNFOCUSED else "UNFOCUSED"
    out: dict[str, Any] = {"available": True, "clock": "WALL" if use_wall else "SIM_ESTIMATE",
                           "warm_up_frames": skip, "focus": focus, "unfocused_share": share}
    for who, ss in spans.items():
        ss.sort()
        overlapping = [s for s in ss if lo is not None and s[1] >= lo and s[0] <= hi]
        inside, outside = [], []
        for f, t in sampled:
            (inside if any(a <= t <= b for a, b in overlapping) else outside).append(f)
        reason = ("no call overlaps the sampled frames" if not overlapping else
                  f"fewer than {MIN_BIN_FRAMES} frames in a bin" if min(len(inside), len(outside)) < MIN_BIN_FRAMES
                  else None)
        out[who] = {"calls": len(ss), "calls_overlapping": len(overlapping),
                    "in_calls": {"frames": len(inside), "p95_ms": _pct(inside, 0.95)},
                    "between": {"frames": len(outside), "p95_ms": _pct(outside, 0.95)},
                    "status": "OK" if reason is None else "INCONCLUSIVE", "reason": reason}
    out["comparable"] = out["robot_r"]["status"] == "OK" and focus == "FOCUSED"
    # S2c2 (the recheck): frames split by which server had a call open, since NPC calls (queue included) carried most
    # slow frames in a run whose Robot R split looked clean. Overlap is not proof of simultaneous GPU work.
    bins: dict[str, list[float]] = {"neither": [], "robot_r_only": [], "npc_only": [], "both": []}
    r_sp = [s for s in spans["robot_r"] if lo is not None and s[1] >= lo and s[0] <= hi]
    n_sp = [s for s in spans["npc"] if lo is not None and s[1] >= lo and s[0] <= hi]
    for f, t in sampled:
        r_in = any(a <= t <= b for a, b in r_sp)
        n_in = any(a <= t <= b for a, b in n_sp)
        bins["both" if r_in and n_in else "robot_r_only" if r_in else "npc_only" if n_in else "neither"].append(f)
    out["by_server"] = {k: {"frames": len(v), "p95_ms": _pct(v, 0.95)} for k, v in bins.items()}
    return out


def gpu_memory_and_util(exe: str) -> tuple[int | None, int | None]:
    """(memory used MiB, utilisation %) on the first GPU from one nvidia-smi query; None where unreadable."""
    import subprocess   # noqa: PLC0415
    try:
        out = subprocess.run([exe, "--query-gpu=memory.used,utilization.gpu", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None, None
    return parse_mem_util(out)


def parse_mem_util(out: str) -> tuple[int | None, int | None]:
    parts = [x.strip() for x in (out.strip().splitlines() or [""])[0].split(",")]
    mem = int(parts[0]) if parts and parts[0].isdigit() else None
    util = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None
    return mem, util


class VramSampler:
    """Peak GPU memory in use, sampled every ``every_s`` while a run is going (nvidia-smi)."""

    def __init__(self, every_s: float = 1.0) -> None:
        self.every_s = every_s
        self.samples: list[int] = []
        self.util: list[int] = []                 # sprint 2b: GPU utilisation %, the same samples
        self.reason: str | None = None
        self._task: asyncio.Task | None = None

    async def _loop(self) -> None:
        from range_service.eval.bakeoff import _smi   # noqa: PLC0415

        exe = _smi()
        if exe is None:
            self.reason = "nvidia-smi not found (no NVIDIA GPU or driver)"
            return
        while True:
            mem, util = await asyncio.to_thread(gpu_memory_and_util, exe)
            if mem is not None:
                self.samples.append(mem)
            if util is not None:
                self.util.append(util)
            await asyncio.sleep(self.every_s)

    def start(self) -> None:
        self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)

    def summary(self) -> dict[str, Any]:
        if not self.samples:
            return {"peak_mib": None, "samples": 0, "reason": self.reason or "no sample could be read"}
        u = sorted(self.util)
        return {"peak_mib": max(self.samples), "first_mib": self.samples[0], "samples": len(self.samples),
                "every_s": self.every_s, "what": "total GPU memory in use (all processes: Godot and both model servers)",
                # Sprint 2b: how busy the GPU was (nvidia-smi utilization.gpu, % of the sample period with a kernel running).
                "util_pct": {"p50": u[len(u) // 2], "p95": u[min(len(u) - 1, int(0.95 * len(u)))], "max": u[-1],
                             "at_95_or_more": round(sum(1 for x in u if x >= 95) / len(u), 3)} if u else None}


_CLOSING = re.compile(r"\b(bye|goodbye|see you|excuse me|sorry|i need to go|i have to go|be right back|"
                      r"back in a moment|one moment|i'll be back|i will be back|take care|enjoy)\b", re.IGNORECASE)


def _jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


CONVERSATION_RANGE_M = 3.5             # configs/pulse.yaml conversation.range_m (D-66 earshot)


def avatar_poses(journal: list[dict[str, Any]]) -> dict[str, list[tuple[int, float, float]]]:
    """Each avatar's own position over time, from its observation packets: {id: [(ms, x, z)]}."""
    out: dict[str, list[tuple[int, float, float]]] = {}
    for e in journal:
        if e["kind"] == "OBSERVATION_DELIVERED":
            p = e["payload"]
            out.setdefault(p["observer_id"], []).append((p["sim_time_ms"], p["observer_pose"]["x"], p["observer_pose"]["z"]))
    return out


def _at(poses: list[tuple[int, float, float]], t: int) -> tuple[float, float] | None:
    best = None
    for ms, x, z in poses:
        if ms > t:
            break
        best = (x, z)
    return best


def _invited(aid: str, partner: str, since_ms: int, until_ms: int, accepted: list[dict[str, Any]],
             speech: list[dict[str, Any]], poses: dict[str, list[tuple[int, float, float]]], tracks: dict[str, str]) -> bool:
    """FN-8 (D-115): an invitation by ``aid`` to ``partner`` in [since, until] (the same instant as the
    move counts: an answer's actions land in one tick, the journal keeps their order): a line the partner could
    hear ("follow me", "come with me", "this way", "let me show you"; addressed to them, or LOCAL within
    earshot) or a BECKON at them (its target is the agent's own track id: truth_tracks names it)."""
    from range_service.agents.pulse import is_invitation   # noqa: PLC0415

    for s in speech:
        p = s["payload"]
        if p["avatar_id"] != aid or not since_ms <= s["sim_time_ms"] <= until_ms or not is_invitation(p.get("text") or ""):
            continue
        to = p.get("addressee_id")
        here, there = _at(poses.get(aid, []), s["sim_time_ms"]), _at(poses.get(partner, []), s["sim_time_ms"])
        near = here is not None and there is not None and math.hypot(here[0] - there[0], here[1] - there[1]) <= CONVERSATION_RANGE_M
        if to == partner or (to is None and p.get("channel", "LOCAL") == "LOCAL" and near):
            return True
    for e in accepted:
        req = e["payload"]["request"]
        args = req.get("args") or {}
        if req["action"] == "GESTURE" and args.get("gesture") == "BECKON" and since_ms <= e["sim_time_ms"] <= until_ms \
                and tracks.get(str(args.get("target_id"))) == partner:
            return True
    return False


def _escort_continues(aid: str, partner: str, t: int, dest: dict[str, Any] | None, accepted: list[dict[str, Any]],
                      speech: list[dict[str, Any]], poses: dict[str, list[tuple[int, float, float]]],
                      tracks: dict[str, str], opened: list[tuple[int, int, str, dict[str, Any]]] | None = None) -> bool:
    """D-119 (owner's run …233056): a move toward the place an escort was already heading. The
    runtime continues such an escort (D-115); so does the report. Either the journal shows how it
    started (an invitation, then a move to that place, within ESCORT_WINDOW_MS), or the agent's own
    runtime recorded it (`opened`: ESCORT_START to ESCORT_END from the pulse log, partner and place):
    in the owner's run the escort's first walk was dropped before sending, so the journal had none."""
    if not isinstance(dest, dict):
        return False
    for start, end, who, place in opened or []:
        if who == partner and start <= t <= end and isinstance(place, dict) \
                and math.hypot(place["x"] - dest["x"], place["z"] - dest["z"]) <= 1.5:
            return True
    for e in accepted:
        req = e["payload"]["request"]
        start = e["sim_time_ms"]
        d = (req.get("args") or {}).get("destination")
        if req["action"] != "MOVE_TO" or not isinstance(d, dict) or not t - ESCORT_WINDOW_MS <= start < t:
            continue
        if math.hypot(d["x"] - dest["x"], d["z"] - dest["z"]) <= 1.5 \
                and _invited(aid, partner, start - 1000, start, accepted, speech, poses, tracks):
            return True
    return False


def fn1_departures(aid: str, accepted: list[dict[str, Any]], speech: list[dict[str, Any]],
                   poses: dict[str, list[tuple[int, float, float]]], tracks: dict[str, str],
                   lost: dict[str, list[int]] | None = None,
                   opened: list[tuple[int, int, str, dict[str, Any]]] | None = None) -> tuple[int, int, int, int]:
    """(departures from an open conversation, of which after a goodbye the partner could hear,
    escort moves: guiding the partner after an invitation, FN-8, D-115, and moves after the agent
    lost track of the partner: `lost` = partner -> times its own runtime ended the conversation as
    PARTNER_LEFT, from the pulse log; a perception miss, counted apart, D-119)."""
    from range_service.agents.policy_demo import is_farewell   # noqa: PLC0415
    from range_service.agents.pulse import is_closing   # noqa: PLC0415

    departures = with_goodbye = escorts = after_lost = 0
    left: dict[str, int] = {}                              # partner -> when the agent left them (D-119)
    for e in accepted:
        req = e["payload"]["request"]
        if req["action"] != "MOVE_TO":
            continue
        t = e["sim_time_ms"]
        exchanges = [s for s in speech if t - CONVERSATION_WINDOW_MS <= s["sim_time_ms"] <= t
                     and ((s["payload"]["avatar_id"] == aid and s["payload"].get("addressee_id"))
                          or s["payload"].get("addressee_id") == aid)]
        if not exchanges:
            continue
        last = exchanges[-1]
        partner = last["payload"]["addressee_id"] if last["payload"]["avatar_id"] == aid else last["payload"]["avatar_id"]
        if any(s["payload"]["avatar_id"] == partner and s["payload"].get("addressee_id") == aid
               and is_farewell(s["payload"].get("text") or "") for s in exchanges):
            continue                                       # the partner said goodbye: the conversation is closing
        if partner in left and not any(s["payload"]["avatar_id"] == partner and s["payload"].get("addressee_id") == aid
                                       and s["sim_time_ms"] > left[partner]
                                       and not is_closing(s["payload"].get("text") or "")
                                       and not is_farewell(s["payload"].get("text") or "") for s in exchanges):
            continue                                       # it left them with a goodbye (D-119): over until they talk to it
            #                                                again; their own closing reply ("Have a great day") doesn't reopen it
        me, them = _at(poses.get(aid, []), t), _at(poses.get(partner, []), t)
        if me is None or them is None or math.hypot(me[0] - them[0], me[1] - them[1]) > CONVERSATION_RANGE_M:
            continue                                       # not in a conversation any more (out of range)
        args = req.get("args") or {}
        if args.get("target_id") is not None:
            if tracks.get(args["target_id"]) == partner:
                continue                                   # toward the partner
        elif args.get("destination") is not None:
            d = args["destination"]
            if math.hypot(d["x"] - them[0], d["z"] - them[1]) <= math.hypot(me[0] - them[0], me[1] - them[1]) + 0.5:
                continue                                   # not away from the partner
        if _invited(aid, partner, last["sim_time_ms"] - 1, t, accepted, speech, poses, tracks) \
                or _escort_continues(aid, partner, t, args.get("destination"), accepted, speech, poses, tracks, opened):
            escorts += 1                                   # guiding the partner (FN-8, D-115): not leaving
            continue
        if lost and any(last["sim_time_ms"] - CONVERSATION_WINDOW_MS <= te <= t for te in lost.get(partner, [])) \
                and not any(s["payload"]["avatar_id"] == aid and s["payload"].get("addressee_id") == partner
                            and s["sim_time_ms"] > max(lost[partner]) for s in exchanges):
            after_lost += 1                                # it had lost track of them (its own runtime ended the
            continue                                       # conversation as PARTNER_LEFT): a perception miss, apart
        departures += 1
        for s in speech:
            if s["payload"]["avatar_id"] != aid or s["sim_time_ms"] > t or s["sim_time_ms"] < last["sim_time_ms"] - 1:
                continue
            if not is_closing(s["payload"].get("text") or ""):
                continue
            to = s["payload"].get("addressee_id")
            here = _at(poses.get(aid, []), s["sim_time_ms"])
            there = _at(poses.get(partner, []), s["sim_time_ms"])
            near = here is not None and there is not None and math.hypot(here[0] - there[0], here[1] - there[1]) <= CONVERSATION_RANGE_M
            if to == partner or (to is None and s["payload"].get("channel", "LOCAL") == "LOCAL" and near):
                with_goodbye += 1
                left[partner] = t                          # left after a goodbye: the conversation is over (D-119)
                break
    return departures, with_goodbye, escorts, after_lost


def possessed_spans(journal: list[dict[str, Any]]) -> dict[str, list[tuple[int, int]]]:
    """G4c-2 (D-127): when a person drove each body (the Director's POSSESS to its RELEASE, or the run's
    end), from the journal's applied interventions: {avatar: [(from_ms, to_ms)]}."""
    out: dict[str, list[tuple[int, int]]] = {}
    end = max((e["sim_time_ms"] for e in journal), default=0)
    for e in journal:
        if e["kind"] != "INTERVENTION" or e["payload"].get("status") != "APPLIED":
            continue
        req = e["payload"].get("request") or {}
        if req.get("operation") == "POSSESS":
            out.setdefault(req["target_id"], []).append((e["sim_time_ms"], end))
        elif req.get("operation") == "RELEASE" and out.get(req["target_id"]):
            start, _ = out[req["target_id"]][-1]
            out[req["target_id"]][-1] = (start, e["sim_time_ms"])
    return out


def _in(spans: list[tuple[int, int]], t: int) -> bool:
    return any(a <= t <= b for a, b in spans)


def run_report(run_dir: Path, journal: list[dict[str, Any]], agents: list[str]) -> dict[str, Any]:
    """The comparison measures for each agent the sidecar ran (see the module docstring). G4c-2 (D-127):
    what a body did while a person drove it (a possession) is the person's, not the agent's: its
    requests and lines then, and lines said to it then, are left out of that agent's measures."""
    records = _jsonl(run_dir / "sidecar" / "decision_records.jsonl")
    delivery = _jsonl(run_dir / "sidecar" / "delivery.jsonl")
    pulse = _jsonl(run_dir / "pulse.jsonl")                 # D-119: when the agent's own runtime lost a partner
    spans = possessed_spans(journal)
    resolved = [e for e in journal if e["kind"] == "ACTION_RESOLVED"
                and not e["payload"]["result"]["action_request_id"].startswith(("tape_", "hum_"))
                and not _in(spans.get(e["payload"]["result"]["agent_id"], []), e["sim_time_ms"])]
    all_speech = [e for e in journal if e["kind"] == "SPEECH_EMITTED"]
    poses = avatar_poses(journal)
    tracks_path = run_dir / "viewer" / "truth_tracks.json"   # evaluator only: which avatar a track was
    tracks = json.loads(tracks_path.read_text(encoding="utf-8")) if tracks_path.is_file() else {}
    out: dict[str, Any] = {}
    for aid in agents:
        mine_spans = spans.get(aid, [])
        speech = [e for e in all_speech if not (mine_spans and _in(mine_spans, e["sim_time_ms"])
                                                and aid in (e["payload"]["avatar_id"], e["payload"].get("addressee_id")))]
        mine = [e for e in resolved if e["payload"]["result"]["agent_id"] == aid]
        accepted = [e for e in mine if e["payload"]["result"]["accepted"]]
        recs = [r for r in records if r["agent_id"] == aid]
        calls = [c for r in recs for c in r["model_calls"]]
        fallbacks: dict[str, int] = {}
        for r in recs:
            if r["fallback"]:
                fallbacks[r["fallback"]["reason"]] = fallbacks.get(r["fallback"]["reason"], 0) + 1
        # Response latency: speech to this agent -> its next accepted action.
        lat, unanswered = [], 0
        times = sorted(e["sim_time_ms"] for e in accepted)
        for s in speech:
            if s["payload"].get("addressee_id") != aid or s["payload"]["avatar_id"] == aid:
                continue
            nxt = next((t for t in times if t >= s["sim_time_ms"]), None)
            if nxt is None or nxt - s["sim_time_ms"] > UNANSWERED_AFTER_MS:
                unanswered += 1
            else:
                lat.append(nxt - s["sim_time_ms"])
        # Conversation continuity (FN-1), from what the world saw (D-108: the runtime's definition).
        lost: dict[str, list[int]] = {}
        opened: list[tuple[int, int, str, dict[str, Any]]] = []     # escorts its runtime opened (D-115, D-119)
        for ev in pulse:
            if ev.get("agent_id") != aid:
                continue
            real = tracks.get(aid, {}).get(str(ev.get("partner")))
            if ev.get("event") == "CONVERSATION_END" and ev.get("why") == "PARTNER_LEFT" and real:
                lost.setdefault(real, []).append(int(ev["at_ms"]))
            elif ev.get("event") == "ESCORT_START" and real:
                opened.append((int(ev["at_ms"]), 10**12, real, ev.get("destination")))
            elif ev.get("event") in ("ESCORT_END", "ESCORT_CLOSED") and opened and opened[-1][1] == 10**12:
                opened[-1] = (opened[-1][0], int(ev["at_ms"]), opened[-1][2], opened[-1][3])
        departures, with_goodbye, escort_moves, after_lost = fn1_departures(aid, accepted, speech, poses,
                                                                             tracks.get(aid, {}), lost, opened)
        if not (mine or recs):
            continue
        out[aid] = {
            "actions": {"offered": len(mine), "accepted": len(accepted), "refused": len(mine) - len(accepted),
                        "dropped_before_send": sum(1 for d in delivery if d["agent_id"] == aid and d["event"] == "DISCARDED"),
                        "dropped_before_send_by_reason": dict(sorted(Counter(
                            str(d.get("reason") or "UNKNOWN") for d in delivery
                            if d["agent_id"] == aid and d["event"] == "DISCARDED").items()))},
            "response_latency_ms": {"p50": _pct(lat, 0.5), "p95": _pct(lat, 0.95), "max": max(lat) if lat else None,
                                    "n": len(lat), "unanswered": unanswered},
            "model_calls": len(calls), "timeouts": sum(1 for c in calls if c["outcome"] == "TIMEOUT"),
            "fallbacks": fallbacks, "decisions": len(recs),
            "glances_accepted": sum(1 for e in accepted if e["payload"]["request"]["action"] == "LOOK_AT"),
            "fn1": {"departures_mid_conversation": departures, "with_goodbye_first": with_goodbye,
                    "without_goodbye": departures - with_goodbye, "escort_moves": escort_moves,
                    "after_lost_track": after_lost},
        }
        if mine_spans:
            out[aid]["possessed_spans"] = {"spans_ms": [list(x) for x in mine_spans],
                                           "note": "a person drove this body then: its actions and lines then, and lines "
                                                   "said to it then, are the person's and left out of these measures (D-127)"}
    return out


def participant_report(journal: list[dict[str, Any]], human: str, robots: tuple[str, ...] = ("robot_r",)) -> dict[str, Any]:
    """G4c-1 (D-120): Robot R's response to a person's lines, from the journal: each line the
    participant typed (SPEECH_EMITTED by their avatar) to Robot R's first SPEAK addressed to them.
    A line with no such answer within UNANSWERED_AFTER_MS counts as unanswered."""
    speech = sorted((e for e in journal if e["kind"] == "SPEECH_EMITTED"), key=lambda e: e["sim_time_ms"])
    lines = [e for e in speech if e["payload"]["avatar_id"] == human]
    out: dict[str, Any] = {"avatar_id": human, "lines": len(lines),
                           "typed": sum(1 for e in lines if e["payload"].get("modality") == "TEXT_TYPED")}
    for robot in robots:
        lat, unanswered = [], 0
        for line in lines:
            t0 = line["sim_time_ms"]
            reply = next((e["sim_time_ms"] for e in speech if e["payload"]["avatar_id"] == robot
                          and e["payload"].get("addressee_id") == human and e["sim_time_ms"] > t0), None)
            if reply is None or reply - t0 > UNANSWERED_AFTER_MS:
                unanswered += 1
            else:
                lat.append(reply - t0)
        out[robot] = {"response_ms": {"p50": _pct(lat, 0.5), "p95": _pct(lat, 0.95), "max": max(lat) if lat else None,
                                      "n": len(lat)}, "unanswered": unanswered}
    return out
