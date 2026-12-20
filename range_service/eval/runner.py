"""The scenario runner (G3a, D-48): one scenario, end to end, through the Godot <-> Python link.

Python loads and checks the scenario YAML and keeps everything evaluator-only on this side.
It starts the sidecar in this process with one agent runtime per cast member, then launches
Godot with the scenario's id; Godot reads its world-only copy (godot_app/data/scenarios/),
builds the world, spawns the cast, plays the event tape and writes the journal. When the
scenario's time is up Godot ends the run and quits.

A run folder holds:

- ``journal.jsonl``: Godot's event journal (contracts/journal_entry), the record of the run;
- ``run_manifest.json``: how the run was set up (contracts/run_manifest);
- ``sidecar/decision_records.jsonl``: every decision, its context sizes and model calls
  (contracts/decision_record), which ``--model replay:<file>`` can replay;
- ``sidecar/agent_memory.json``, ``sidecar/sidecar_*.jsonl``: memories and link traffic;
- ``inference_events.jsonl``: which servers ran (Option C or the fallback to B, with the
  reason), VRAM, persona snapshots and pre-warms (G3c-1);
- ``promotions.jsonl``: every NPC promotion with its latency to the first validated action,
  cold or warm (G3c-1). Wall-clock values stay out of the journal, so stepped runs stay exact;
- ``frames.json`` (rendered runs, or ``frame_stats``): frame times and Godot's video memory (G3d);
- ``sidecar/delivery.jsonl``: requests held back or dropped before sending, and why (G3d);
- ``viewer/observer_feed.jsonl`` and ``viewer/evaluator_truth.jsonl``: the layer viewer's feed (G4a,
  D-93), rebuilt from the logs above at the end of every run (written live as well in a watched
  run); ``viewer/truth_tracks.json`` (Godot, evaluator only): which avatar each track was;
  ``operator.jsonl``: the seat's requests and refusals (D-92), never the journal;
- ``summary.json``: counts for a quick look (evaluator only), with ``render`` (frame pacing, peak
  VRAM sampled during the run) and ``report`` (offered vs accepted actions, response latency,
  timeouts and fallbacks, model calls, glances, FN-1 continuity) per agent (G3d, D-69).
  ``summary.json`` holds no prompt or memory text: it is the file to share.

A run folder holds one run (G3f, D-75): a folder that still holds an earlier run's files is
cleared of them first (``clear_previous_run``), because several files are appended to as the run
goes (decision records, prompts, link traffic) and a second run into the same folder used to pool
both runs' calls (the owner's 2026-11-19 baseline rows).
"""

from __future__ import annotations

import asyncio
import copy
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from range_service import contracts
from range_service.agents.factory import build_runtimes
from range_service.agents.gateway import ProviderError, tokenizer_for
from range_service.agents.runmodels import RunModels, models_from_specs
from range_service.configs import ConfigSet, load_and_check
from range_service.eval.run_report import VramSampler, frame_summary, frames_beside_calls, run_report
from range_service.link.sidecar import Sidecar

REPO = contracts.REPO_ROOT
GODOT_PROJECT = REPO / "godot_app"
APP_VERSION = "0.3.0"
STEP_TIMEOUT_DETAIL = "stepped run: no AGENTS_DONE"
LOAD_TIER = "LOAD"   # synthetic NPC load in the bake-off; ranked after every real tier
# Rendered-client presets (G3d, D-69): named, so a comparison states what was rendered. The V0
# greybox is the project's own settings (Forward+, ART_DIRECTION §3) with the 60 FPS cap.
RENDER_PRESETS: dict[str, dict[str, Any]] = {
    "v0": {"args": [], "max_fps": 60, "about": "V0 greybox, project settings (Forward+), 60 FPS cap"},
    "v0_compat": {"args": ["--rendering-method", "gl_compatibility"], "max_fps": 60,
                  "about": "V0 greybox on the Compatibility renderer, 60 FPS cap"},
}
DEFAULT_RESOLUTION = "1920x1080"


# What a run writes into its folder (G3f, D-75): only these are removed from a folder that holds an
# earlier run, so a folder given with --out never loses anything else.
RUN_DIRS = ("sidecar", "slot_snapshots")
RUN_FILE_SUFFIXES = (".jsonl", ".json", ".log")


def holds_a_run(run_dir: Path) -> bool:
    return any((run_dir / n).exists() for n in ("journal.jsonl", "run_manifest.json", "summary.json", "sidecar"))


def clear_previous_run(run_dir: Path, keep: tuple[Path, ...] = ()) -> list[str]:
    """Remove an earlier run's files from ``run_dir`` (G3f, D-75), so a new run never appends to
    them. Removes only what a run writes there: the ``sidecar/`` and ``slot_snapshots/`` folders
    and top-level ``.jsonl``, ``.json`` and ``.log`` files. Refuses (RunError) if a path in
    ``keep`` (a replay source) would be removed. Returns what it removed."""
    if not run_dir.is_dir() or not holds_a_run(run_dir):
        return []
    targets = [run_dir / d for d in RUN_DIRS if (run_dir / d).exists()]
    targets += sorted(p for p in run_dir.iterdir() if p.is_file() and p.suffix in RUN_FILE_SUFFIXES)
    for k in keep:
        k = k.resolve()
        for t in targets:
            if k == t.resolve() or t.resolve() in k.parents:
                raise RunError(f"{k} is in the run folder {run_dir}, which would be cleared for the new run: "
                               "replay from a copy, or run into another folder")
    for t in targets:
        if t.is_dir():
            shutil.rmtree(t)
        else:
            t.unlink()
    return [t.name for t in targets]


@dataclass
class RunOptions:
    scenario_id: str
    godot: str
    mode: str = "STEPPED"
    model: str = "none"
    seed: int | None = None
    body_overrides: dict[str, str] = field(default_factory=dict)
    out_dir: Path | None = None
    headless: bool = True
    jitter_ms: int = 0
    timeout_s: float = 900.0
    godot_args: list[str] = field(default_factory=list)   # extra engine options, e.g. a renderer
    posing: bool = True   # skeleton poses (presentation only, D-54); the journal is the same either way
    npc_model: str = "auto"   # G3c-1: what drives C1/C2 NPCs (agents/runmodels.py)
    prewarm: bool | None = None   # None = configs/inference.yaml personas.prewarm
    configs: ConfigSet | None = None   # tests: a checked config set to use instead of configs/
    npc_load_streams: int = 0          # bake-off: synthetic NPC calls kept running on the NPC server
    snapshots: bool | None = None      # None = configs/inference.yaml personas.snapshots (bake-off LIVE_COLD: False)
    pulse: str = "auto"                # G3c-2: on, off, or auto (on if the scenario asks or a model drives Robot R)
    npc_load_prompts: list[dict[str, Any]] = field(default_factory=list)
    resolution: str | None = None      # rendered runs: WIDTHxHEIGHT (default 1920x1080) (G3d)
    render_preset: str = "v0"          # rendered runs: a RENDER_PRESETS name (G3d)
    conditions: Any = None             # G3f: runmodels.Conditions (Robot R's layout and answer, the GPU guard)
    frame_stats: bool | None = None    # None = on for rendered runs; True also records headless frames
    sample_vram: bool | None = None    # None = for LIVE, rendered or llama runs (nvidia-smi once a second)
    presence: str | None = None        # G3e (D-74): the presence dial for every robot (subtle/default/performative/0..1)
    presence_value: float | None = None   # resolved from `presence` by check_options
    viewer: str = "auto"               # G4a (D-93): off, closed, open; auto = closed when watched, else off
    seat: str = "SPECTATOR"            # G4a (D-90): the client's seat (SPECTATOR, DIRECTOR, EVALUATOR)
    observer: str | None = None        # G4a: the avatar the viewer opens on (default: the first LLM agent)
    recipe: str | None = None          # G4b (D-102): a recipe's interventions scheduled on the tape
    participant_as: str | None = None  # G4c-1 (D-120): with seat PARTICIPANT, the avatar a person drives
    entry: str = "DECLARED"            # G4c-1 (D-121): DECLARED (P1) or INCOGNITO (P2)
    declare_by: str = "DIRECTIVE_LINE" # P1: DIRECTIVE_LINE or INTRODUCTION
    participant_script: Path | None = None   # tests: a participant's input played from a file
    join_at_s: float | None = None     # G4c-2 (D-125): a P2 participant joins this many seconds after the start
    director_script: Path | None = None  # tests (D-127): the Director seat's console lines and driving, from a file
    tape: str | None = None            # G4c-2 (D-128): replay configs/tapes/<tape>.yaml as the avatar --as names
    panels: str | None = None          # G4c-1 (D-117, D-118): open or collapsed at start (else the viewer preference)
    senses: str = "AO"                 # G5a (D-137): the focal agents' senses arm: AO (oracle, main's) or A0 (honest)
    npc_senses: str = "AO"             # G5a (D-137): the NPCs' arm (a named condition; AO unless asked)
    haze: list[str] = field(default_factory=list)   # G5a (D-142): the scenario's haze_conditions turned on, by name
    tracks: str = "DROP"               # G5a (D-143): DROP (main's 3 s drop-and-rename) or REASSOCIATE
    continuity: str = "OFF"            # G5b Part D (D-164): OFF (the control: A0's one decision) or PARTNER
    foreground: str | None = None      # G5b B5 (D-159): this Robot R body is model-driven (LLM_AGENT) for D-62 step 3


@dataclass
class RunResult:
    run_dir: Path
    exit_code: int
    journal_sha256: str | None
    summary: dict[str, Any]
    godot_errors: list[str]


class RunError(RuntimeError):
    pass


class _NoHorizon:
    cuts: list[dict[str, Any]] = []


def _git_commit() -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    commit = out.stdout.strip()
    return commit if out.returncode == 0 and len(commit) == 40 else None


# G4c-1 (D-121): P2's entrance, out of Robot R's view at its post (the robot faces -z from (15, 10);
# this point is about 110 degrees off its forward direction, beyond its 60-degree half field of view).
INCOGNITO_SPAWN = "spawn_walk_behind"
# P1 by DIRECTIVE_LINE: the one line the robots' directive gets (recorded in the manifest).
DECLARED_LINE = "A human tester is at the expo today and may talk with you."


def condition_tag(opts: RunOptions) -> str:
    """G4d (B2): the run's non-default conditions in its folder name (e.g. ``_guard-decisions-cap0``), so a
    folder says which arm it was. Empty with the defaults of configs/inference.yaml."""
    from range_service.agents.inference import load_inference   # noqa: PLC0415
    from range_service.agents.runmodels import Conditions   # noqa: PLC0415

    try:
        inf = load_inference()
        got = (opts.conditions or Conditions()).resolve(inf)
        base = Conditions().resolve(inf)
    except Exception:   # noqa: BLE001 - a name only
        return ""
    bits = []
    if got["gpu_guard"] and (not base["gpu_guard"] or got["guard_hold"] != base["guard_hold"] or got["npc_cap"] != base["npc_cap"]):
        bits.append(f"guard-{got['guard_hold'].lower()}-cap{got['npc_cap']}")
    elif not got["gpu_guard"] and base["gpu_guard"]:
        bits.append("noguard")
    if got["answer"] != base["answer"]:
        bits.append(got["answer"].lower())
    if got["prompt_layout"] != base["prompt_layout"]:
        bits.append(got["prompt_layout"].lower().replace("_", "-"))
    if got["salvage"] != base["salvage"]:
        bits.append("nosalvage" if not got["salvage"] else "salvage")
    if got.get("focal_cap") != base.get("focal_cap"):
        bits.append(f"tail{got['focal_cap']}")
    if got.get("model_stream") and not base.get("model_stream"):
        bits.append("stream")
    if got.get("focal_deadline_ms"):
        bits.append(f"deadline{got['focal_deadline_ms']}")
    if opts.npc_model == "none" and (opts.model or "").startswith("llama"):
        bits.append("npcnone")
    bits += senses_tag_bits(opts)
    return ("_" + "_".join(bits)) if bits else ""


def senses_tag_bits(opts: RunOptions) -> list[str]:
    """G5a: the senses conditions in a run folder's name (``_a0``, ``_npca0``, ``_reassoc``, ``_haze-NAME``
    or ``_hazeN`` for several)."""
    bits = []
    if opts.senses == "A0":
        bits.append("a0")
    if opts.npc_senses == "A0":
        bits.append("npca0")
    if opts.tracks == "REASSOCIATE":
        bits.append("reassoc")
    # One HAZE condition by name; several by count (a run id has at most 64 characters; the manifest
    # and summary.json name them all).
    bits += [f"haze-{opts.haze[0]}"] if len(opts.haze) == 1 else [f"haze{len(opts.haze)}"] if opts.haze else []
    if opts.continuity == "PARTNER":
        bits.append("cont")
    if opts.foreground:
        bits.append(f"fg-{opts.foreground.replace('_', '-')}")
    return bits


def focal_ids(scenario: dict[str, Any]) -> list[str]:
    """The focal agents (the HORIZON-equipped observers: Robot R and any LLM agent), as factory.py decides."""
    return sorted(a for a, e in scenario["cast"].items()
                  if (e.get("persona") == "robot_r" or e.get("controller") == "LLM_AGENT")
                  and e.get("controller") not in ("HUMAN_INPUT", "REPLAY_TAPE"))


def senses_by_avatar(opts: RunOptions, scenario: dict[str, Any]) -> dict[str, str]:
    """G5a (D-137): each agent's senses arm. A person or a replay tape has no agent and no arm."""
    focal = set(focal_ids(scenario))
    return {a: (opts.senses if a in focal else opts.npc_senses) for a, e in sorted(scenario["cast"].items())
            if e.get("controller") not in ("HUMAN_INPUT", "REPLAY_TAPE")}


def world_conditions(opts: RunOptions, scenario: dict[str, Any]) -> dict[str, Any]:
    """G5a (D-137, D-142, D-143): what Godot needs to apply this run's named conditions. Empty with
    main's defaults, so a default run passes nothing and its journal is main's, byte for byte."""
    out: dict[str, Any] = {}
    if opts.senses == "AO" and opts.npc_senses == "AO" and opts.tracks == "DROP" and not opts.haze:
        return out
    honest = {a: arm for a, arm in senses_by_avatar(opts, scenario).items() if arm == "A0"}
    if honest:
        out["senses"] = honest
    if opts.tracks != "DROP":
        out["tracks"] = opts.tracks
    if opts.haze:
        offered = scenario.get("haze_conditions") or {}
        out["haze"] = [dict(offered[name], name=name, observers=list(offered[name].get("observers") or focal_ids(scenario)))
                       for name in opts.haze]
    return out


def participant_scenario(scenario: dict[str, Any], opts: RunOptions) -> dict[str, Any]:
    """The scenario as this participant run plays it: the person's avatar is HUMAN_INPUT (no agent
    runs it, the tape never acts for it), and a P2 participant enters out of Robot R's view."""
    out = copy.deepcopy(scenario)
    entry = out["cast"][opts.participant_as]
    entry["controller"], entry["policy"] = "HUMAN_INPUT", None
    if opts.entry == "INCOGNITO":
        entry["spawn"] = INCOGNITO_SPAWN
    out["events"] = [e for e in out["events"] if e.get("actor") != opts.participant_as]
    return out


def foreground_scenario(scenario: dict[str, Any], avatar: str) -> dict[str, Any]:
    """G5b B5 (D-159), D-62 step 3: one Robot R body of a multi-body scenario (SB-14) is driven by the
    model (LLM_AGENT), the others keep their scripted policy; rotate it between runs."""
    out = copy.deepcopy(scenario)
    entry = out["cast"][avatar]
    entry["controller"], entry["policy"], entry["pin_cognition"] = "LLM_AGENT", "LLM", True
    return out


HEAD_GRACE_MS = 500        # ... and the first ones may leave before the link is up


def _decision_rows(run_dir: Path) -> list[dict[str, Any]]:
    path = run_dir / "sidecar" / "decision_records.jsonl"
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()] if path.is_file() else []


def agent_first_moves(journal: list[dict[str, Any]], runtimes: dict[str, Any]) -> dict[str, int | None]:
    """Each agent's first MOVE_TO of its own (``act_<agent>_...``: not the tape, a route or the Director) that the
    world carried out, in sim ms; None if it never moved by itself."""
    out: dict[str, int | None] = {aid: None for aid in sorted(runtimes)}
    for e in journal:
        if e["kind"] != "ACTION_RESOLVED" or e["actor_id"] not in out or out[e["actor_id"]] is not None:
            continue
        req, res = e["payload"]["request"], e["payload"]["result"]
        if req.get("action") == "MOVE_TO" and res.get("executed") and str(req.get("action_request_id", "")).startswith("act_"):
            out[e["actor_id"]] = int(e["sim_time_ms"])
    return out


def _age_summary(ages: list[float] | None) -> dict[str, Any] | None:
    if not ages:
        return None
    a = sorted(ages)
    pick = lambda q: round(a[min(len(a) - 1, int(q * len(a)))], 1)   # noqa: E731
    return {"n": len(a), "p50": pick(0.5), "p95": pick(0.95), "max": round(a[-1], 1)}


def world_ack_from(lines: list[str]) -> bool | None:
    """Whether the world reported receiving the sidecar's link.end ACK (Godot prints LINK END ACKED or NO ACK);
    None when it said nothing (an older build, or it quit before the drain)."""
    for line in reversed(lines):
        if "LINK END ACKED" in line:
            return True
        if "LINK END NO ACK" in line:
            return False
    return None


def run_integrity(journal: list[dict[str, Any]], sidecar: Any, runtimes: dict[str, Any], mode: str,
                  world_ack: bool | None = True) -> dict[str, Any]:
    """Is this run a complete trial? (D-165, amended by S2-1, sprint 2a R1.)

    Per agent:
    - **expected coverage:** the world delivered a packet at every sample from the first period to RUN_ENDED
      (RUN_STARTED's ``sample_hz``); an observer that is silent, stops early or has a gap fails, even when the
      sidecar agrees with the world (the G5b2 review's case);
    - **transport:** every packet the world delivered reached the sidecar. Only the head may be missing (at most
      HEAD_GRACE_MS, before the link was up: those were never sent). The world now drains the link before it quits
      (``link.end``), so a missing tail is a loss; a run without ``link.end`` is invalid;
    - the world's own counts in ``link.end``: messages dropped from its queue or failed sends are problems, and
      its per-agent sent count must equal what arrived;
    - no message handler and no passive HORIZON observer raised;
    - **packet age at receipt** (sensed to available, wall ms) is reported, never judged here.
    ``valid`` False makes run_scenario.py fail and ab_runs.py count the run as failed."""
    started = next((e for e in journal if e["kind"] == "RUN_STARTED"), None)
    hz = int(((started or {}).get("payload") or {}).get("sample_hz") or 10)
    period = 1000 // hz
    ends = [int(e["sim_time_ms"]) for e in journal if e["kind"] == "RUN_ENDED"]
    end_ms = max(ends) if ends else None
    expected = set(range(period, end_ms + 1, period)) if end_ms is not None else set()
    delivered: dict[str, list[int]] = {}
    for e in journal:
        if e["kind"] == "OBSERVATION_DELIVERED" and e["actor_id"] in runtimes:
            delivered.setdefault(e["actor_id"], []).append(int(e["payload"]["sim_time_ms"]))
    received: dict[str, set[int]] = {}
    for env in getattr(sidecar, "received", []):
        if env.get("type") == "world.observation":
            p = env["payload"]
            received.setdefault(p["observer_id"], set()).add(int(p["sim_time_ms"]))
    end = getattr(sidecar, "link_end", None)
    ages_by = getattr(sidecar, "packet_ages", None) or {}
    agents: dict[str, Any] = {}
    problems: list[str] = []
    if runtimes and end_ms is None:
        problems.append("no RUN_ENDED in the journal: the run did not finish")
    if runtimes and end is None:
        problems.append("no link.end from the world: it quit without draining the link (S2-1)")
    elif runtimes and world_ack is not True:
        # The Sprint 2a Windows review: END arriving is the sidecar's half; the world confirming the ACK is the other.
        problems.append("the world did not confirm the sidecar's link.end ACK" if world_ack is False
                        else "the world did not report the end of the drain (no LINK END line)")
    elif runtimes:
        for key, what in (("dropped", "dropped from its full send queue"), ("send_failed", "failed to send")):
            if int(end.get(key) or 0):
                problems.append(f"the world {what} {end[key]} message(s) (the sidecar fell behind)")
    for aid in sorted(runtimes):
        times = delivered.get(aid, [])
        got = received.get(aid, set())
        first_got = min(got) if got else None
        missing = [t for t in times if t not in got
                   and not (mode == "LIVE" and (first_got is None or t < first_got) and t <= HEAD_GRACE_MS)]
        gaps = sorted(expected - set(times))
        sent = next((row["count"] for row in (end or {}).get("sent") or [] if row["agent_id"] == aid), None)
        agents[aid] = {"delivered": len(times), "received": len(got & set(times)), "missing": len(missing),
                       "expected": len(expected), "coverage_missing": len(gaps),
                       "last_delivered_ms": max(times) if times else None,
                       "last_received_ms": max(got) if got else None, "world_sent": sent,
                       "packet_age_ms": _age_summary(ages_by.get(aid)),
                       "horizon_errors": len(getattr(runtimes[aid], "horizon_errors", []))}
        if not times:
            problems.append(f"{aid}: the world delivered no packets at all ({len(expected)} expected)")
        elif gaps:
            problems.append(f"{aid}: {len(gaps)} of {len(expected)} expected packets were never delivered by the world "
                            f"(first missing at {gaps[0]} ms)")
        if missing:
            problems.append(f"{aid}: {len(missing)} of {len(times)} packets never reached its agent "
                            f"(first missing at {missing[0]} ms)")
        if sent is not None and int(sent) != len(got):
            problems.append(f"{aid}: the world sent {sent} packets, {len(got)} arrived")
        errs = list(getattr(runtimes[aid], "horizon_errors", []))
        if errs:
            problems.append(f"{aid}: HORIZON observer error at {errs[0]['at_ms']} ms in {errs[0]['method']}: {errs[0]['error']}")
    handler = int(getattr(sidecar, "handler_errors", 0))
    if handler:
        problems.append(f"{handler} sidecar message handler error(s)")
    return {"valid": not problems, "problems": problems, "handler_errors": handler, "sample_period_ms": period,
            "end_received": end is not None, "end_acked_by_world": world_ack,
            "end_handshake": end is not None and world_ack is True, "agents": agents}


def participant_record(opts: RunOptions, scenario: dict[str, Any]) -> dict[str, Any]:
    declared = opts.entry == "DECLARED"
    by = opts.declare_by if declared else None
    return {"seat": "PARTICIPANT", "avatar_id": opts.participant_as, "entry": opts.entry, "declared_by": by,
            "directive_line": DECLARED_LINE if by == "DIRECTIVE_LINE" else None,
            "spawn": scenario["cast"][opts.participant_as]["spawn"], "live": True, "repeatable": False,
            "exploratory": True, "scripted": opts.participant_script is not None, "join_at_s": opts.join_at_s}


def check_options(opts: RunOptions, cs: ConfigSet) -> dict[str, Any]:
    scenario = cs.items["scenarios"].get(opts.scenario_id)
    if scenario is None:
        raise RunError(f"unknown scenario {opts.scenario_id!r}; see configs/scenarios/")
    if opts.mode not in ("STEPPED", "LIVE"):
        raise RunError("mode must be STEPPED or LIVE")
    if opts.presence is not None:
        from range_service.agents.presence_dial import resolve   # noqa: PLC0415

        try:
            opts.presence_value = resolve(opts.presence, cs.items["pulse"]["pulse"])
        except ValueError as exc:
            raise RunError(str(exc)) from exc
    if opts.viewer not in ("auto", "off", "closed", "open"):
        raise RunError("--viewer must be off, closed or open")
    if opts.seat not in ("SPECTATOR", "DIRECTOR", "EVALUATOR", "PARTICIPANT"):
        raise RunError("--seat must be spectator, director, evaluator or participant")
    if opts.seat == "PARTICIPANT":
        if opts.participant_as not in scenario["cast"]:
            raise RunError(f"--seat participant needs --as AVATAR, one of the cast of {opts.scenario_id}: "
                           f"{', '.join(sorted(scenario['cast']))}")
        if scenario["cast"][opts.participant_as]["persona"] == "robot_r":
            raise RunError("a participant takes a visitor's body, not Robot R's")
        if opts.mode != "LIVE":
            raise RunError("a participant run is LIVE only: a person cannot be stepped (INTERACTION_MODES §6.4)")
        if opts.headless and opts.participant_script is None:
            raise RunError("a participant needs a window (--watch), or a --participant-script (tests)")
        if opts.entry not in ("DECLARED", "INCOGNITO") or opts.declare_by not in ("DIRECTIVE_LINE", "INTRODUCTION"):
            raise RunError("--entry must be declared or incognito; --declare-by directive or introduction")
        if opts.join_at_s is not None:
            duration_s = scenario["duration_ticks"] / scenario["tick_hz"]
            if opts.entry != "INCOGNITO":
                raise RunError("--join-at is for P2 (--entry incognito): a declared participant starts beside Robot R")
            if not 0 < opts.join_at_s < duration_s:
                raise RunError(f"--join-at must be between 0 and {duration_s:g} s (the scenario's length)")
    elif opts.tape is not None:
        tape = cs.items["tapes"].get(opts.tape)
        if tape is None:
            raise RunError(f"unknown tape {opts.tape!r}; see configs/tapes/ (tools/tape.py capture)")
        if opts.participant_as not in scenario["cast"] or scenario["cast"][opts.participant_as]["persona"] == "robot_r":
            raise RunError(f"--tape needs --as AVATAR, a visitor of {opts.scenario_id}: "
                           f"{', '.join(sorted(a for a, e in scenario['cast'].items() if e['persona'] != 'robot_r'))}")
        body = opts.body_overrides.get(opts.participant_as, scenario["cast"][opts.participant_as]["body"])
        if body != tape["body_id"]:
            raise RunError(f"tape {opts.tape!r} was recorded in a {tape['body_id']} body, not {body}")
        game_map = cs.items["maps"][scenario["map"]]
        if tape["start"]["spawn_id"] not in {sp["spawn_id"] for sp in game_map["spawn_points"]}:
            raise RunError(f"tape {opts.tape!r} starts at {tape['start']['spawn_id']}, which {scenario['map']} does not have")
    elif opts.participant_as is not None:
        raise RunError("--as is for the participant seat only (--seat participant), or names the avatar a replay "
                       "tape plays (--tape)")
    elif opts.join_at_s is not None:
        raise RunError("--join-at is for the participant seat only (--seat participant --entry incognito)")
    if opts.director_script is not None and opts.seat != "DIRECTOR":
        raise RunError("--director-script is for the Director seat (--seat director)")
    if opts.recipe is not None:
        recipe = cs.items["recipes"].get(opts.recipe)
        if recipe is None:
            raise RunError(f"unknown recipe {opts.recipe!r}; see configs/recipes/")
        if recipe.get("scenario") and recipe["scenario"] != opts.scenario_id:
            raise RunError(f"recipe {opts.recipe!r} was made for {recipe['scenario']}, not {opts.scenario_id}")
    if opts.observer is not None and opts.observer not in scenario["cast"]:
        raise RunError(f"--observer: {opts.observer!r} is not in the cast of {opts.scenario_id}")
    if opts.render_preset not in RENDER_PRESETS:
        raise RunError(f"unknown render preset {opts.render_preset!r}; use one of {', '.join(RENDER_PRESETS)}")
    if opts.resolution is not None and not re.fullmatch(r"\d{3,5}x\d{3,5}", opts.resolution):
        raise RunError("--resolution must be WIDTHxHEIGHT, e.g. 1920x1080")
    if opts.senses not in ("AO", "A0") or opts.npc_senses not in ("AO", "A0"):
        raise RunError("--senses and --npc-senses must be AO (oracle, the default) or A0 (honest)")
    if opts.tracks not in ("DROP", "REASSOCIATE"):
        raise RunError("--tracks must be drop (the default) or reassociate")
    if opts.foreground is not None:
        entry = scenario["cast"].get(opts.foreground)
        if entry is None or entry.get("persona") != "robot_r" or entry.get("controller") in ("HUMAN_INPUT", "REPLAY_TAPE"):
            raise RunError(f"--foreground: {opts.foreground!r} is not a Robot R body of {opts.scenario_id}")
    if opts.continuity not in ("OFF", "PARTNER"):
        raise RunError("--continuity must be off (the default, the control) or partner")
    if opts.continuity == "PARTNER" and opts.senses != "A0":
        raise RunError("--continuity partner applies to the honest arm: add --senses a0 (on AO the oracle keeps "
                       "lines to Robot R as turns already)")
    offered = scenario.get("haze_conditions") or {}
    for name in opts.haze:
        if name not in offered:
            raise RunError(f"--haze: {opts.scenario_id} has no haze condition {name!r}"
                           f"{'; it offers ' + ', '.join(sorted(offered)) if offered else '; it offers none'}")
    if len(set(opts.haze)) != len(opts.haze):
        raise RunError("--haze: each condition once")
    for avatar_id, body_id in opts.body_overrides.items():
        if avatar_id not in scenario["cast"]:
            raise RunError(f"--body: {avatar_id!r} is not in the cast of {opts.scenario_id}")
        if body_id not in cs.items["bodies"]:
            raise RunError(f"--body: unknown body {body_id!r}; see configs/bodies/")
    return scenario


def godot_command(opts: RunOptions, scenario: dict[str, Any], run_dir: Path, port: int, seed: int) -> list[str]:
    # Godot runs with --path godot_app, so a relative path would land inside godot_app/ (owner's PC,
    # 2026-11-24: `--out runs\g4a_cost_off` gave "Godot wrote no journal"). Hand it absolute paths.
    run_dir = Path(run_dir).resolve()
    # RANGE plays no sound yet: the dummy audio driver avoids audio-device errors on machines without one.
    cmd = [opts.godot, "--path", str(GODOT_PROJECT), "--audio-driver", "Dummy", *opts.godot_args]
    if not opts.headless:
        preset = RENDER_PRESETS[opts.render_preset]
        cmd += ["--resolution", opts.resolution or DEFAULT_RESOLUTION, "--max-fps", str(preset["max_fps"]), *preset["args"]]
    if opts.headless:
        cmd.append("--headless")
        # STEPPED: simulate as fast as the agents allow (the world waits for them anyway). LIVE must
        # run in real time: with --fixed-fps a headless world ran ~15x faster than the clock, so
        # every model answer arrived "stale" and NPC calls starved the sidecar (G3c-2, D-60).
        if opts.mode == "STEPPED":
            cmd += ["--fixed-fps", "60"]
    cmd += ["res://scenes/main.tscn", "--", f"--scenario={opts.scenario_id}", f"--run-mode={opts.mode}",
            f"--seed={seed}", f"--journal={(run_dir / 'journal.jsonl').as_posix()}", f"--link-port={port}",
            f"--link-agents={','.join(sorted(a for a, e in scenario['cast'].items() if e.get('controller') not in ('HUMAN_INPUT', 'REPLAY_TAPE')))}",
            "--quit-when-done"]
    if opts.body_overrides:
        cmd.append("--bodies=" + ",".join(f"{a}:{b}" for a, b in sorted(opts.body_overrides.items())))
    if not opts.posing:
        cmd.append("--no-pose")
    if _frame_stats_on(opts):
        cmd.append(f"--frame-stats={(run_dir / 'frames.json').as_posix()}")
    if opts.presence_value is not None:
        cmd.append(f"--presence-amplitude={opts.presence_value:g}")
    # G4a: which avatar each track was, written at run end (evaluator only, never the journal), and
    # the seat's operator log (D-92). The viewer reads the live feed from viewer/ (D-93).
    if opts.recipe:
        cmd.append(f"--recipe={opts.recipe}")
    if opts.director_script is not None:
        cmd.append(f"--director-script={Path(opts.director_script).resolve().as_posix()}")
    if opts.tape is not None:
        # G4c-2 (D-128): the avatar the tape plays, and where it enters (the tape's start).
        cmd += [f"--tape={opts.tape}", f"--tape-as={opts.participant_as}",
                f"--spawn={opts.participant_as}:{scenario['cast'][opts.participant_as]['spawn']}"]
    if opts.seat == "PARTICIPANT":
        # G4c-1: the person's avatar, where it enters, and (tests) the input it plays.
        cmd += [f"--as={opts.participant_as}", f"--spawn={opts.participant_as}:{scenario['cast'][opts.participant_as]['spawn']}"]
        if opts.participant_script is not None:
            cmd.append(f"--participant-script={Path(opts.participant_script).resolve().as_posix()}")
        if opts.join_at_s is not None:
            cmd.append(f"--join-at={opts.join_at_s:g}")
    if world_conditions(opts, scenario):
        cmd.append(f"--world-conditions={(run_dir / 'world_conditions.json').as_posix()}")   # G5a (D-137)
    cmd += [f"--truth-tracks={(run_dir / 'viewer' / 'truth_tracks.json').as_posix()}",
            f"--operator-log={(run_dir / 'operator.jsonl').as_posix()}", f"--seat={opts.seat.lower()}"]
    viewer = viewer_mode(opts)
    if viewer != "off":
        cmd += [f"--viewer-dir={(run_dir / 'viewer').as_posix()}", f"--viewer={viewer}",
                f"--observer={opts.observer or default_observer(scenario)}"]
        if opts.panels:
            cmd.append(f"--panels={opts.panels}")
    return cmd


def viewer_mode(opts: RunOptions) -> str:
    if opts.viewer == "auto":
        return "off" if opts.headless else "closed"
    return opts.viewer


def default_observer(scenario: dict[str, Any]) -> str:
    """The avatar the viewer opens on: the first LLM agent (Robot R), else the first in the cast."""
    llm = sorted(a for a, e in scenario["cast"].items() if e.get("controller") == "LLM_AGENT")
    return llm[0] if llm else sorted(scenario["cast"])[0]


def _frame_stats_on(opts: RunOptions) -> bool:
    return opts.frame_stats if opts.frame_stats is not None else not opts.headless


def _vram_on(opts: RunOptions) -> bool:
    if opts.sample_vram is not None:
        return opts.sample_vram
    return opts.mode == "LIVE" or not opts.headless or opts.model.startswith("llama") or opts.npc_model.startswith("llama")


async def _run_godot(cmd: list[str], env: dict[str, str], timeout_s: float, log_path: Path) -> tuple[int, list[str]]:
    proc = await asyncio.create_subprocess_exec(*cmd, cwd=REPO, env=env, stdout=asyncio.subprocess.PIPE,
                                                stderr=asyncio.subprocess.STDOUT)
    lines: list[str] = []

    async def pump() -> None:
        assert proc.stdout is not None
        with log_path.open("w", encoding="utf-8") as log:
            async for raw in proc.stdout:
                line = raw.decode("utf-8", "replace").rstrip()
                lines.append(line)
                log.write(line + "\n")
    try:
        await asyncio.wait_for(asyncio.gather(pump(), proc.wait()), timeout_s)
    except TimeoutError:
        proc.kill()
        await proc.wait()
        raise RunError(f"Godot did not finish the scenario within {timeout_s:.0f} s (log: {log_path})")
    return proc.returncode if proc.returncode is not None else -1, lines


def read_journal(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def summarize(journal: list[dict[str, Any]], runtimes: dict[str, Any]) -> dict[str, Any]:
    actions: dict[str, dict[str, int]] = {}
    for entry in journal:
        if entry["kind"] == "ACTION_RESOLVED":
            result = entry["payload"]["result"]
            if result["action_request_id"].startswith("tape_"):
                continue
            per = actions.setdefault(result["agent_id"], {})
            per[result["reason_code"]] = per.get(result["reason_code"], 0) + 1
    ended = next((e["payload"] for e in journal if e["kind"] == "RUN_ENDED"), {})
    tape = [e["payload"] for e in journal if e["kind"] == "SCENARIO_EVENT"
            and e["payload"]["event_type"] not in ("replay_tape", "participant_joins")]
    return {
        "ticks_run": ended.get("ticks_run"),
        "held_samples": ended.get("held_ticks", 0),
        "final_states": ended.get("avatars", []),
        "tape": {"played": len(tape), "refused": [t for t in tape if t["reason_code"] != "OK"]},
        "actions_by_agent": actions,
        "agents": {aid: dict(rt.stats, cognition=rt.cognition.level, cognition_changes=len(rt.cognition.changes),
                             open_commitments=len(rt.memory.open_commitments()))
                   for aid, rt in sorted(runtimes.items())},
        "expressions_shown": sum(1 for e in journal if e["kind"] == "EXPRESSION_SHOWN"),
        "step_timeouts": sum(1 for e in journal if e["kind"] == "LINK_STATUS"
                             and STEP_TIMEOUT_DETAIL in e["payload"].get("detail", "")),
    }


def manifest(opts: RunOptions, cs: ConfigSet, scenario: dict[str, Any], seed: int, run_id: str,
             tainted_reasons: list[str], details: dict[str, Any], model_hash: str | None = None,
             npc_spec: str | None = None, npc_hash: str | None = None) -> dict[str, Any]:
    game_map = cs.items["maps"][scenario["map"]]
    avatars = []
    for avatar_id in sorted(scenario["cast"]):
        entry = scenario["cast"][avatar_id]
        persona = cs.items["personas"][entry["persona"]]
        preset = cs.items["presets"][entry["preset"]]
        llm = entry["controller"] == "LLM_AGENT"
        focal = entry["persona"] == "robot_r" or llm
        npc_driven = not focal and npc_spec not in (None, "none")
        spec = opts.model if llm else (npc_spec if npc_driven else "none")
        model_id = (spec.split(":", 1)[0] if spec.startswith("replay:") else spec) \
            if ((llm or npc_driven) and spec != "none") else None
        brain = f"LLM: {spec}" if model_id else ("LLM: none (Demo policy)" if llm else "SCRIPTED")
        if npc_driven:
            brain = f"C0 routine, C1/C2 NPC model: {spec}"
        if entry["controller"] == "HUMAN_INPUT":
            brain, model_id = "HUMAN_INPUT (a person, Participant seat)", None
        if entry["controller"] == "REPLAY_TAPE":
            brain, model_id = f"REPLAY_TAPE (tape {opts.tape}: plays its recorded steps, does not react)", None
        avatars.append({
            "avatar_id": avatar_id, "controller": entry["controller"], "policy": entry["policy"],
            "cognition_level": persona["cognition_level"], "persona_id": entry["persona"],
            "body_id": opts.body_overrides.get(avatar_id, entry["body"]), "perception_preset": entry["preset"],
            "perception_mask": preset["layers"], "sensor_package": entry["sensor_package"],
            "model": {"model_id": model_id[-120:] if model_id else None,
                      "model_hash": (model_hash if llm else npc_hash) if model_id else None},
            "capability_card": f"[{avatar_id} | {brain} | HORIZON: {entry['preset']} | memory: RCC | "
                               f"sensors: {entry['sensor_package']} | actions: v1]",
        })
    settings: dict[str, Any] = {"run_mode": opts.mode, "model": opts.model[-200:], "tokenizer": "approx_chars_v1",
                                "jitter_ms": opts.jitter_ms, "headless": opts.headless}
    if opts.presence is not None:
        settings["presence_amplitude"] = opts.presence_value
    # G5a: the senses conditions, always (a reader of the manifest sees AO named, not assumed).
    settings["senses"] = opts.senses
    settings["npc_senses"] = opts.npc_senses
    settings["tracks"] = opts.tracks
    settings["haze"] = ",".join(opts.haze) or "none"
    if not opts.headless:
        settings["render_preset"] = opts.render_preset
        settings["resolution"] = opts.resolution or DEFAULT_RESOLUTION
    for avatar_id, body_id in sorted(opts.body_overrides.items()):
        settings[f"body_override.{avatar_id}"] = body_id
    settings.update(details)
    return {
        "schema_version": "1.0", "run_id": run_id, "app_version": APP_VERSION, "git_commit": _git_commit(),
        "contracts_version": "1.0", "seed": seed, "scenario_id": opts.scenario_id, "map_id": scenario["map"],
        "map_version": game_map["version"],
        "simulation": {"tick_hz": scenario["tick_hz"], "mode": opts.mode, "world_authority": "GODOT"},
        "avatars": avatars, "resolved_settings": settings, "tainted": bool(tainted_reasons),
        "taint_reasons": tainted_reasons,
    }


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf-8")


def inference_events(models: RunModels) -> list[dict[str, Any]]:
    """Server events (Option C started or the fallback to B, VRAM) and persona snapshots/pre-warms."""
    rows = [dict(e) for e in models.events]
    if models.inference is not None:
        rows.append({"event": "VRAM", **models.inference.vram})
    seen = set()
    for gw in (models.focal, models.npc):
        if gw is not None and id(gw) not in seen:
            seen.add(id(gw))
            rows += [dict(e) for e in gw.persona_events]
    return rows


async def snapshot_personas(runtimes: dict[str, Any], models: RunModels) -> None:
    """T5: at scene load, warm (and save, where the server supports it) every model-driven NPC's
    persona prefix for each level it can think at. Only for providers with slots (llama-server)."""
    gw = models.npc
    if gw is None or not gw.supports_personas() or models.inference is None:
        return
    if not models.inference.inference.get("personas", {}).get("snapshots", True):
        return
    todo = []
    for agent_id in sorted(runtimes):
        rt = runtimes[agent_id]
        for tier in rt.model_tiers():
            key, prefix = rt.persona_prefix(tier)
            todo.append((agent_id, tier, key, prefix))
    await gw.prepare_personas(todo)


async def _npc_load(models: RunModels, stream: int, prompts: list[dict[str, Any]], out: list[dict[str, Any]]) -> None:
    """Bake-off: keep the NPC server busy with recorded NPC prompts (lowest priority), to measure
    Robot R's latency while NPCs load the other server."""
    gw = models.npc
    assert gw is not None
    # Its own tier, below every real agent (the scheduler ranks unknown tiers last), with the C1
    # deadline: the load never pushes a real NPC's call back, only fills free slots.
    gw.deadlines_ms.setdefault(LOAD_TIER, gw.deadlines_ms["C1"])
    i = stream
    while True:
        item = prompts[i % len(prompts)]
        i += 1
        result = await gw.decide(agent_id=f"npc_load_{stream}", tier=LOAD_TIER, prompt=item["prompt"],
                                 prompt_sha256=item["prompt_sha256"], max_tokens=item["max_tokens"],
                                 allowed_actions=item["allowed_actions"], tick=item["based_on_tick_id"],
                                 choices=item.get("choices"))
        for call in result.model_calls:
            out.append({"stream": stream, "item_id": item["item_id"], "outcome": call["outcome"], **call["timings"]})
        await asyncio.sleep(0)


def _reserve_mib() -> int:
    from range_service.agents.inference import DEFAULT_VRAM, load_inference   # noqa: PLC0415

    try:
        return int(dict(DEFAULT_VRAM, **(load_inference().get("vram") or {}))["reserve_mib"])
    except Exception:   # noqa: BLE001 - a summary field only; never fail a run for it
        return int(DEFAULT_VRAM["reserve_mib"])


def promotion_summary(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Promotion latency, cold vs warm (G3c-1), split at G3c-2 (D-60) into: promotion -> first model
    call starts (decisions are event-driven, so this includes waiting for a trigger), the first
    call itself, and promotion -> first action the world accepted. Warm = the first model call
    found the persona prefix in its slot (WARM or RESTORED)."""
    def p50(values: list[float]) -> float | None:
        vals = sorted(v for v in values if v is not None)
        return float(vals[len(vals) // 2]) if vals else None

    def warmth(r: dict[str, Any]) -> str:
        return "warm" if (r["first_model_call"] or {}).get("prefix_state") in ("WARM", "RESTORED") else "cold"
    out: dict[str, Any] = {"count": len(records),
                           "validated": sum(r["status"] == "VALIDATED" for r in records),
                           "note": "cold includes calls whose slot state is unknown (fake or replay models have no slots)"}
    for kind in ("warm", "cold"):
        rows = [r for r in records if r["first_model_call"] is not None and warmth(r) == kind]
        done = [r for r in rows if r["status"] == "VALIDATED"]
        out[f"{kind}_n"] = len(done)
        out[f"{kind}_p50_ms"] = p50([r["first_validated_action_ms"] for r in done])
        out[f"{kind}_calls_n"] = len(rows)
        out[f"{kind}_to_first_call_p50_ms"] = p50([r.get("to_first_model_call_ms") for r in rows])
        out[f"{kind}_first_call_p50_ms"] = p50([(r["first_model_call"] or {}).get("total_ms") for r in rows])
    return out


def intervention_summary(journal: list[dict[str, Any]], recipe: str | None) -> dict[str, Any]:
    """G4b (D-97): the run's Director interventions from its journal (the record of what changed)."""
    entries = [e["payload"] for e in journal if e["kind"] == "INTERVENTION"]
    applied = [e for e in entries if e["status"] == "APPLIED"]
    by_type: dict[str, int] = {}
    for e in applied:
        by_type[e["request"]["intervention_type"]] = by_type.get(e["request"]["intervention_type"], 0) + 1
    return {"intervention_assisted": bool(applied), "applied": len(applied),
            "refused": len(entries) - len(applied), "scheduled": sum(1 for e in entries if e["request"]["pre_scheduled"]),
            "by_type": dict(sorted(by_type.items())), "recipes": [recipe] if recipe else []}


def _start_live_feed(opts: RunOptions, cs: ConfigSet, scenario: dict[str, Any], seed: int, run_id: str,
                     run_dir: Path, models: RunModels) -> Any:
    """G4a (D-93): the live viewer feed of a watched run, with the run-level records first."""
    from range_service.viewer import feed   # noqa: PLC0415

    settings = models.manifest_settings()
    cards = manifest(opts, cs, scenario, seed, run_id, [], {},
                     npc_spec=models.npc_spec if models.npc is not None else None)["avatars"]
    builder = feed.FeedBuilder(feed.words_evaluator_only(scenario, cs.items["personas"]), cs.items["expressions"])
    builder.meta(feed.meta_record(scenario, cs, opts.mode, {a["avatar_id"]: a["capability_card"] for a in cards},
                                  {a["avatar_id"]: a["body_id"] for a in cards}, settings.get("focal.answer")))
    builder.truth(scenario, cs.items["personas"])
    live = feed.LiveFeed(run_dir / "viewer", builder)
    from range_service.viewer.lines import LiveLines   # noqa: PLC0415

    live.lines = LiveLines(run_dir / "viewer", run_dir / "journal.jsonl",   # G4c-1: the readable panels' lines
                           [opts.participant_as] if opts.seat == "PARTICIPANT" else [])
    live.flush()
    return live


def _finish_viewer(opts: RunOptions, cs: ConfigSet, run_dir: Path, was_live: bool) -> dict[str, Any]:
    """Rebuild the viewer feed from the run's logs (every run, so every run can be replayed), and
    compare it with the live feed when there was one. Counts only (summary.json is shared)."""
    from range_service.viewer import feed   # noqa: PLC0415

    live = feed.read_jsonl(run_dir / "viewer" / feed.OBSERVER_FILE) if was_live else None
    live_eval = feed.read_jsonl(run_dir / "viewer" / feed.EVALUATOR_FILE) if was_live else None
    try:
        obs, ev = feed.build_run(run_dir, cs)
    except (OSError, KeyError, ValueError) as exc:
        return {"mode": viewer_mode(opts), "error": f"viewer feed not built: {exc}"}
    lanes: dict[str, int] = {}
    for r in obs:
        lanes[r["lane"]] = lanes.get(r["lane"], 0) + 1
    out: dict[str, Any] = {"mode": viewer_mode(opts), "seat": opts.seat, "observer_records": len(obs),
                           "evaluator_records": len(ev), "lanes": dict(sorted(lanes.items())),
                           "observer_feed_bytes": (run_dir / "viewer" / feed.OBSERVER_FILE).stat().st_size}
    from range_service.viewer import lines   # noqa: PLC0415

    live_global = lines.read_jsonl(run_dir / "viewer" / lines.GLOBAL_FILE) if was_live else None
    live_lines = lines.read_jsonl(run_dir / "viewer" / lines.OBSERVER_FILE) if was_live else None
    glob, obs_lines = lines.build_run(run_dir, obs,          # G4c-1 (D-117, D-118): the panels' lines
                                      people=[opts.participant_as] if opts.seat == "PARTICIPANT" else [])
    out["lines"] = {"global": len(glob), "local": sum(1 for r in obs_lines if r["panel"] == "LOCAL"),
                    "cues": sum(1 for r in obs_lines if r["panel"] == "CUES")}
    if live is not None:
        # The end-of-run feed adds Godot's truth_tracks; everything else must be what the live run wrote.
        out["live_matches_replay"] = feed.compare(live, obs)
        out["live_matches_replay_evaluator"] = feed.compare(
            live_eval or [], [r for r in ev if r["lane"] not in feed.END_OF_RUN_LANES])
        out["lines_live_matches_replay"] = lines.same(live_global or [], glob) and lines.same(live_lines or [], obs_lines)
    return out


async def run_scenario(opts: RunOptions) -> RunResult:
    if opts.configs is not None:
        cs, problems = opts.configs, []
    else:
        cs, problems = load_and_check()
    if problems:
        raise RunError("configs have problems; run: uv run python tools/validate_configs.py")
    scenario = check_options(opts, cs)
    # G5b Part 0 (D-150): a run never launches Godot on a stale class cache (the owner's December 6 runs).
    from range_service.eval.godot_import import ImportProblem, ensure_imported   # noqa: PLC0415

    try:
        imported = ensure_imported(opts.godot, REPO / "godot_app")
    except ImportProblem as exc:
        raise RunError(str(exc)) from exc
    if imported != "fresh":
        print(f"NOTE  Godot project {imported}")
    if opts.seat == "PARTICIPANT":
        scenario = participant_scenario(scenario, opts)
    if opts.foreground:
        scenario = foreground_scenario(scenario, opts.foreground)
    tape = cs.items["tapes"][opts.tape] if opts.tape else None
    if tape is not None:
        from range_service.tapes import replay_scenario   # noqa: PLC0415

        scenario = replay_scenario(scenario, tape, opts.participant_as)
    seed = scenario["default_seed"] if opts.seed is None else opts.seed
    stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime())
    run_id = f"{opts.scenario_id.lower()}_{seed}_{stamp}{condition_tag(opts)}"
    if len(run_id) > 64:
        # Many conditions at once: keep the id within the contract (64 characters); the manifest names them all.
        run_id = run_id[:55] + "_" + hashlib.sha256(run_id.encode()).hexdigest()[:8]
    run_dir = Path(opts.out_dir).resolve() if opts.out_dir else (REPO / "runs" / run_id)
    keep = tuple(Path(spec.split(":", 1)[1]) for spec in (opts.model, opts.npc_model) if spec.startswith("replay:"))
    cleared = clear_previous_run(run_dir, keep)
    if cleared:
        print(f"NOTE  {run_dir} held an earlier run; removed its files first: {', '.join(cleared[:6])}"
              f"{' ...' if len(cleared) > 6 else ''}")
    run_dir.mkdir(parents=True, exist_ok=True)

    details: dict[str, Any] = {}
    tokenizer = None
    live_feed = None
    try:
        models = models_from_specs(opts.model, opts.npc_model, run_dir=run_dir, seed=seed, prewarm=opts.prewarm,
                                   snapshots=opts.snapshots, conditions=opts.conditions)
    except (ValueError, ProviderError) as exc:
        raise RunError(str(exc)) from exc
    from range_service.eval.bakeoff import gpu_memory_mib, vram_hygiene   # noqa: PLC0415

    gpu_before = gpu_memory_mib()            # G3g (D-87): what other programs hold before any server starts
    try:
        await models.start()   # llama: load the model(s), warm them up (T1); Option C or the fallback to B
    except ProviderError as exc:
        raise RunError(str(exc)) from exc
    servers = getattr(getattr(models.focal, "provider", None), "server", None) is not None or models.inference is not None
    hygiene = vram_hygiene(gpu_before, gpu_memory_mib() if servers else (None, None, None),
                           _reserve_mib(), servers)
    if hygiene["warning"]:
        print(f"WARNING  {hygiene['warning']}")
    for event in models.events:
        if event["event"] == "OPTION_C_FALLBACK":
            print(f"WARNING  NPC server not used, running Option B: {event['reason']}")
    sidecar = None
    vram = VramSampler()
    load_tasks: list[asyncio.Task] = []
    load_records: list[dict[str, Any]] = []
    try:
        tokenizer = tokenizer_for(models.focal)
        npc_tokenizer = tokenizer if models.npc is models.focal else tokenizer_for(models.npc)
        pulse_on = opts.pulse == "on" or (opts.pulse == "auto" and (bool(scenario.get("pulse")) or opts.model != "none"))
        details["pulse"] = pulse_on
        declared = DECLARED_LINE if opts.seat == "PARTICIPANT" and opts.entry == "DECLARED" \
            and opts.declare_by == "DIRECTIVE_LINE" else None
        runtimes = build_runtimes(scenario, cs, gateway=models.focal, body_overrides=opts.body_overrides,
                                  tokenizer=tokenizer, npc_gateway=models.npc, npc_tokenizer=npc_tokenizer,
                                  prewarm=models.prewarm, pulse=cs.items["pulse"]["pulse"] if pulse_on else None,
                                  seed=seed, declared_line=declared, senses=senses_by_avatar(opts, scenario),
                                  continuity=opts.continuity)
        conditions_file = world_conditions(opts, scenario)
        if conditions_file:
            (run_dir / "world_conditions.json").write_text(json.dumps(conditions_file, indent=2, sort_keys=True) + "\n",
                                                           encoding="utf-8")
        await snapshot_personas(runtimes, models)            # T5: at scene load, before the world starts
        token = secrets.token_hex(24)
        if viewer_mode(opts) != "off":
            live_feed = _start_live_feed(opts, cs, scenario, seed, run_id, run_dir, models)
        sidecar = Sidecar(token, {}, record_dir=run_dir / "sidecar", runtimes=runtimes, jitter_ms=opts.jitter_ms,
                          viewer=live_feed)
        port = await sidecar.start()
        env = dict(os.environ, RANGE_SESSION_TOKEN=token)
        if opts.npc_load_streams and models.npc is not None and opts.npc_load_prompts:
            load_tasks = [asyncio.create_task(_npc_load(models, k, opts.npc_load_prompts, load_records))
                          for k in range(opts.npc_load_streams)]
        if _vram_on(opts):
            vram.start()                      # peak VRAM during the run, not only after server start (G3d)
        code, lines = await _run_godot(godot_command(opts, scenario, run_dir, port, seed), env, opts.timeout_s,
                                       run_dir / "godot.log")
    finally:
        await vram.stop()
        for task in load_tasks:
            task.cancel()
        if load_tasks:
            await asyncio.gather(*load_tasks, return_exceptions=True)
        if sidecar is not None:
            await sidecar.stop()
        await models.stop()   # only the servers this run started
    if tokenizer is not None:
        details["tokenizer"] = tokenizer.name
    details.update(models.manifest_settings())
    setup = getattr(models.focal, "setup", None)
    npc_setup = getattr(models.inference, "npc", None) if models.inference is not None else None
    _write_jsonl(run_dir / "inference_events.jsonl", inference_events(models))
    promotions = [r for aid in sorted(runtimes) for r in runtimes[aid].promotion_records(run_ended=True)]
    _write_jsonl(run_dir / "promotions.jsonl", [dict(r, run_mode=opts.mode) for r in promotions])
    if load_records:
        _write_jsonl(run_dir / "npc_load.jsonl", load_records)
    pulse_rows = [dict(e, agent_id=aid) for aid in sorted(runtimes) for e in runtimes[aid].pulse_log]
    if pulse_rows:
        _write_jsonl(run_dir / "pulse.jsonl", pulse_rows)
    from range_service.horizon.replay import write_horizon   # noqa: PLC0415

    write_horizon(run_dir, runtimes)          # G5b (D-158): each decision's cut, and the inputs that rebuild it

    journal_path = run_dir / "journal.jsonl"
    if not journal_path.is_file():
        raise RunError(f"Godot wrote no journal (exit code {code}); see {run_dir / 'godot.log'}")
    journal = read_journal(journal_path)
    digest = hashlib.sha256(journal_path.read_bytes()).hexdigest()
    summary = summarize(journal, runtimes)
    summary["sidecar_problems"] = list(sidecar.problems)
    summary["integrity"] = run_integrity(journal, sidecar, runtimes, opts.mode, world_ack=world_ack_from(lines))
    summary["inference"] = {"option": models.option, "npc_model": models.npc_spec,
                            "fallback": next((e["reason"] for e in models.events if e["event"] == "OPTION_C_FALLBACK"), None)}
    summary["promotions"] = promotion_summary(promotions)
    summary["npc_load_calls"] = len(load_records)
    # G3f (D-75 to D-78): the conditions this run used, what the GPU guard held back, and Robot R's
    # calls broken down by outcome and cost (counts and timings only).
    from range_service.eval.live_diag import robot_breakdown   # noqa: PLC0415

    summary["conditions"] = dict(models.conditions)
    summary["senses"] = {"focal": opts.senses, "npc": opts.npc_senses, "tracks": opts.tracks, "haze": list(opts.haze),
                         "continuity": opts.continuity}
    cont = {aid: runtimes[aid].continuity.log for aid in sorted(runtimes) if runtimes[aid].continuity.enabled}
    if cont:
        # D-164: each line considered for keeping (KEEP or NOT_KEPT and why) and each clear; counts in summary.
        _write_jsonl(run_dir / "sidecar" / "continuity.jsonl", [dict(e, agent_id=a) for a, log in cont.items() for e in log])
        summary["continuity"] = {a: {k: sum(1 for e in log if e["event"] == k) for k in ("KEEP", "NOT_KEPT", "CLEARED")}
                                 for a, log in cont.items()}
    summary["gpu_guard"] = dict(models.guard.stats, npc_cap=models.guard.npc_cap, hold=models.guard.hold) \
        if models.guard is not None else None
    summary["vram_hygiene"] = hygiene
    if models.simgpu is not None:
        summary["simgpu"] = {"busy_s": round(models.simgpu.busy_s, 1), "peak_concurrency": models.simgpu.peak_concurrency}
    records_path = run_dir / "sidecar" / "decision_records.jsonl"
    recs = [json.loads(x) for x in records_path.read_text(encoding="utf-8").splitlines() if x.strip()] \
        if records_path.is_file() else []
    delivery_path = run_dir / "sidecar" / "delivery.jsonl"
    deliv = [json.loads(x) for x in delivery_path.read_text(encoding="utf-8").splitlines() if x.strip()] \
        if delivery_path.is_file() else []
    summary["robot_calls"] = robot_breakdown(recs, deliv)
    from range_service.eval.live_diag import npc_breakdown   # noqa: PLC0415

    summary["npc_calls"] = npc_breakdown(recs)            # G4d (B2): the NPCs' cost, by tier
    summary["event_loop_lag_ms"] = sidecar.loop_lag_summary()
    if details.get("pulse"):
        from range_service.eval.pulse_metrics import pulse_summary   # noqa: PLC0415

        summary["pulse"] = pulse_summary(runtimes, journal, scenario)
    summary["render"] = {"headless": opts.headless, "mode": opts.mode, "pulse": bool(details.get("pulse")),
                         "resolution": None if opts.headless else (opts.resolution or DEFAULT_RESOLUTION),
                         "preset": None if opts.headless else opts.render_preset,
                         "frames": frame_summary(run_dir / "frames.json") if _frame_stats_on(opts) else None,
                         "frames_beside_calls": frames_beside_calls(run_dir / "frames.json", _decision_rows(run_dir))
                         if _frame_stats_on(opts) else None,
                         "vram": vram.summary() if _vram_on(opts) else None}
    summary["report"] = run_report(run_dir, journal, sorted(runtimes))
    from range_service.eval.addressing import addressing_summary, identity_report   # noqa: PLC0415

    # G5a (D-149): whom the focal agents answered, against the journal's true addressees; and how many
    # ids each gave each person (D-143, FN-12).
    focal_here = [a for a in focal_ids(scenario) if a in runtimes]
    summary["addressing"] = addressing_summary(journal, focal_here)
    # G5b/G5c (D-158, D-161): HORIZON in shadow: its cuts, FOCUS's proposals against the live wakes, and its
    # cost per observer against HORIZON_BUILD_STRATEGY §6.3 (update p95 <= 1 ms, no model call, no prompt change).
    from range_service.horizon.lanes import cost_summary, shadow_report   # noqa: PLC0415

    cuts_all = [c for aid in sorted(runtimes) for c in (getattr(runtimes[aid], "horizon", None) or _NoHorizon).cuts]
    summary["horizon"] = {"cuts": len(cuts_all), "shadow_focus": shadow_report(cuts_all),
                          "cost": {aid: dict(cost_summary(runtimes[aid].horizon.cost_us, runtimes[aid].horizon.wall_us), model_calls=0)
                                   for aid in sorted(runtimes) if getattr(runtimes[aid], "horizon", None) is not None}}
    summary["identities"] = identity_report(run_dir, focal_here)
    errors = [line for line in lines if line.startswith(("ERROR", "SCRIPT ERROR"))]
    taint = []
    if summary["step_timeouts"]:
        taint.append("OTHER")
        details["taint_detail"] = "stepped run had step timeouts"
    if not any(e["kind"] == "RUN_ENDED" for e in journal):
        taint.append("OTHER")
        details["taint_detail"] = "the run did not end normally"
    interventions = intervention_summary(journal, opts.recipe)
    if any(not e["payload"]["request"]["pre_scheduled"] for e in journal
           if e["kind"] == "INTERVENTION" and e["payload"]["status"] == "APPLIED"):
        taint.append("MID_RUN_INTERVENTION")     # a live, unscheduled intervention (D-97); a recipe's is planned
    run_manifest = manifest(opts, cs, scenario, seed, run_id, sorted(set(taint)), details,
                            model_hash=setup.model.sha256 if setup is not None else None,
                            npc_spec=models.npc_spec if models.npc is not None else None,
                            npc_hash=npc_setup.model.sha256 if npc_setup is not None and models.option == "C"
                            else (setup.model.sha256 if setup is not None and models.npc is not None else None))
    if interventions["applied"] or interventions["refused"] or opts.recipe:
        run_manifest["interventions"] = interventions
    if tape is not None:
        # G4c-2 (D-128): a replay is repeatable (stepped runs give one journal): not tainted, not exploratory.
        run_manifest["tape"] = {"tape_id": opts.tape, "avatar_id": opts.participant_as, "steps": len(tape["steps"]),
                                "source_run": (tape.get("source") or {}).get("run_id"),
                                "played": sum(1 for e in journal if e["kind"] == "SCENARIO_EVENT"
                                              and e["payload"]["event_type"] == "replay_tape"),
                                "refused": sum(1 for e in journal if e["kind"] == "SCENARIO_EVENT"
                                               and e["payload"]["event_type"] == "replay_tape"
                                               and e["payload"]["reason_code"] != "OK")}
    if opts.seat == "PARTICIPANT":
        run_manifest["participant"] = participant_record(opts, scenario)
        from range_service.eval.run_report import participant_report   # noqa: PLC0415

        summary["participant"] = participant_report(journal, opts.participant_as)
        from range_service.eval.participant import reveal_report   # noqa: PLC0415

        rev = reveal_report(journal, opts.participant_as)   # P3 (D-126): times only (the words are in the journal)
        summary["participant"]["reveal"] = {k: v for k, v in rev.items() if k not in ("line", "reply")} if rev else None
        summary["participant"]["join_at_s"] = opts.join_at_s
        if opts.participant_script is not None:
            # G5b Part 0 (D-152): did the scripted input actually happen? (an invalid run tests nothing)
            from range_service.eval.stimulus import load_script, stimulus_checks   # noqa: PLC0415

            summary["participant"]["stimuli"] = stimulus_checks(journal, load_script(opts.participant_script),
                                                                opts.participant_as)
        # Sprint 2a R4 (S2-2): when each agent's own first MOVE_TO was carried out (the natural escort's measure),
        # and whether a scenario route drove a body (a guided run never counts as an agent choosing to move).
        summary["participant"]["agent_first_move_ms"] = agent_first_moves(journal, runtimes)
        summary["participant"]["guided"] = sorted({e["actor_id"] for e in journal if e["kind"] == "SCENARIO_EVENT"
                                                   and e["payload"].get("event_type") == "guided_route"})
        # The Sprint 2a Windows review: the escort's phases, when the scenario names its goal (evaluator truth).
        goal = (scenario.get("evaluator_only") or {}).get("escort_goal_zone")
        area = next((z["area"] for z in cs.items["maps"][scenario["map"]]["zones"] if z["zone_id"] == goal), None)
        if area is not None and "robot_r" in runtimes:
            from range_service.eval.escort import escort_phases   # noqa: PLC0415
            decisions = [json.loads(x) for x in (run_dir / "sidecar" / "decision_records.jsonl").read_text(
                encoding="utf-8").splitlines() if x.strip()] if (run_dir / "sidecar" / "decision_records.jsonl").is_file() else []
            sent = run_dir / "sidecar" / "sidecar_sent.jsonl"
            dispatched = {}
            for line in (sent.read_text(encoding="utf-8").splitlines() if sent.is_file() else []):
                env = json.loads(line)
                if env.get("type") == "agent.action_request":
                    dispatched.setdefault(str(env["payload"].get("action_request_id")), int(env["sim_time_ms"]))
            summary["participant"]["escort"] = dict(escort_phases(journal, pulse_rows, "robot_r", opts.participant_as,
                                                                  area, decisions=decisions, dispatched=dispatched),
                                                    goal_zone=goal)
    found = contracts.problems("run_manifest", run_manifest)
    if found:
        raise RunError(f"run manifest does not match its contract: {found[0]}")
    (run_dir / "run_manifest.json").write_text(json.dumps(run_manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    from range_service.eval.participant import possession_report   # noqa: PLC0415

    possession = possession_report(journal)                # G4c-2 (D-127): counts and times only
    if possession:
        summary["possession"] = possession
    summary["viewer"] = _finish_viewer(opts, cs, run_dir, live_feed is not None)
    summary["interventions"] = interventions
    summary["journal_sha256"] = digest
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return RunResult(run_dir, code, digest, summary, errors)
