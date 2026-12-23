"""Record and replay HORIZON's cuts (G5b B3 and B5, D-158, D-159).

**Recorded** in the run folder, by ``write_horizon`` at the end of a run (evaluator-level, like
``sidecar/``: anonymous track ids and the agent's own words; keep it local):
- ``horizon/cuts.jsonl``: one line per decision of every agent: ANCHOR's self-state, and TRAIL's
  evidence, coverage, ages and revision order at the cut (and from G5c the lanes and FOCUS's shadow wake);
- ``horizon/inputs.jsonl``: every input each observer took, in the order it took them, by reference: a
  packet by its time, a result by its request id; situation changes, dialogue lines and cuts by value;
- ``horizon/prism.jsonl`` (S2-4): every revision PRISM published, with its hypothesis (no words; replay rebuilds it);
- ``horizon/recorded.json`` (FN-32): what this run recorded: per agent, whether PRISM ran and with which rules, and how
  many lines each file holds. What a run could record is read from here, or for older runs from the cuts themselves,
  **never from a file being absent**: a missing log is a failed replay.

**Replay** (``replay_run``) rebuilds each observer from its inputs and the run's journal (its packets in
``OBSERVATION_DELIVERED``, its requests and results in ``ACTION_RESOLVED``) and recomputes every cut. A run
replays exactly when every recomputed cut equals the recorded one (evidence, coverage flags, ages and
revision order). Observers can be replayed **alone** (one at a time, ``solo``) or **together** (their
inputs interleaved by time in one process, ``concurrent``): D-62's first experiment, steps 1 and 2.
``perturb`` changes one observer's packets (drops its items in a time span) to check that the others'
outputs do not move.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Callable

from range_service.horizon.observer import HorizonObserver

RECORDED = "recorded.json"


def write_horizon(run_dir: Path, runtimes: dict[str, Any]) -> None:
    cuts, inputs, prism = [], [], []
    for aid in sorted(runtimes):
        h = getattr(runtimes[aid], "horizon", None)
        if h is None:
            continue
        cuts += h.cuts
        prism += h.prism.records if getattr(h, "prism", None) is not None else []
        inputs += [dict(e, agent_id=aid, seq=n) for n, e in enumerate(h.inputs)]
    if not cuts and not inputs:
        return
    out = run_dir / "horizon"
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("cuts.jsonl", cuts), ("inputs.jsonl", inputs), ("prism.jsonl", prism)):
        with (out / name).open("w", encoding="utf-8") as fh:
            for row in rows:
                fh.write(json.dumps(row, sort_keys=True) + "\n")
    agents = {}
    for aid in sorted(runtimes):
        h = getattr(runtimes[aid], "horizon", None)
        if h is not None:
            agents[aid] = {"prism": _prism_of(h)}
    (out / RECORDED).write_text(json.dumps(
        {"format": 1, "agents": agents,
         "lines": {"cuts.jsonl": len(cuts), "inputs.jsonl": len(inputs), "prism.jsonl": len(prism)}},
        indent=1, sort_keys=True) + "\n", encoding="utf-8")


def _prism_of(h: Any) -> dict[str, str] | None:
    p = getattr(h, "prism", None)
    return None if p is None else {"mode": p.cfg["mode"], "rules_version": p.cfg["rules_version"]}


def _has_l6(cut: dict[str, Any]) -> bool:
    return "L6_prism" in (cut.get("layers") or {})


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()] if path.is_file() else []


def load_streams(run_dir: Path) -> dict[str, dict[str, Any]]:
    """Per observer: its inputs, its packets by time and its requests/results by request id, from the journal."""
    journal = _jsonl(run_dir / "journal.jsonl")
    streams: dict[str, dict[str, Any]] = {}
    for e in _jsonl(run_dir / "horizon" / "inputs.jsonl"):
        streams.setdefault(e["agent_id"], {"inputs": [], "packets": {}, "results": {}})["inputs"].append(e)
    for e in journal:
        s = streams.get(e["actor_id"])
        if s is None:
            continue
        if e["kind"] == "OBSERVATION_DELIVERED":
            s["packets"][e["payload"]["sim_time_ms"]] = e["payload"]
        elif e["kind"] == "ACTION_RESOLVED":
            req = e["payload"]["request"]
            s["results"][req["action_request_id"]] = (req, e["payload"]["result"])
    for s in streams.values():
        s["inputs"].sort(key=lambda e: e["seq"])
    return streams


def _apply(h: HorizonObserver, stream: dict[str, Any], entry: dict[str, Any], probe: bool) -> None:
    packet = stream["packets"].get(entry["t"]) if entry["k"] == "P" else None
    req, res = stream["results"].get(entry.get("id"), (None, None)) if entry["k"] == "R" else (None, None)
    h.replay_input(entry, packet, req, res)
    if probe and entry["k"] == "P":
        h.probes.append(json.loads(json.dumps(h.snapshot(entry["t"]))))


def replay_observer(agent_id: str, stream: dict[str, Any], make: Callable[[str], HorizonObserver],
                    probe: bool = False) -> HorizonObserver:
    """One observer alone. ``probe``: also take a snapshot of its outputs after every packet (``probes``)."""
    h = make(agent_id)
    h.probes = []
    for entry in stream["inputs"]:
        _apply(h, stream, entry, probe)
    return h


def replay_concurrent(streams: dict[str, dict[str, Any]], make: Callable[[str], HorizonObserver],
                      probe: bool = False) -> dict[str, HorizonObserver]:
    """Every observer in one process, their inputs interleaved by time (then agent id, then order)."""
    obs = {aid: make(aid) for aid in sorted(streams)}
    for h in obs.values():
        h.probes = []
    merged = sorted(((e["t"], aid, e["seq"], e) for aid, s in streams.items() for e in s["inputs"]),
                    key=lambda x: (x[0], x[1], x[2]))
    for _, aid, _, entry in merged:
        _apply(obs[aid], streams[aid], entry, probe)
    return obs


def perturb(stream: dict[str, Any], from_ms: int, to_ms: int) -> dict[str, Any]:
    """A copy of one observer's stream with every observation item in [from_ms, to_ms] dropped."""
    out = copy.deepcopy(stream)
    for t, packet in out["packets"].items():
        if from_ms <= t <= to_ms:
            packet["observations"] = []
    return out


def maker_for_run(run_dir: Path, rules: str | None = None) -> Callable[[str], HorizonObserver]:
    """Observers set up as the run set them up: each avatar's body, the map's zones, configs/horizon.yaml.
    ``rules``: read the same recorded evidence with another PRISM (offline comparison; the run is not touched)."""
    from range_service.agents.factory import horizon_config   # noqa: PLC0415
    from range_service.configs import load_and_check   # noqa: PLC0415

    cs, _ = load_and_check()
    manifest = json.loads((run_dir / "run_manifest.json").read_text(encoding="utf-8"))
    scenario = cs.items["scenarios"][manifest["scenario_id"]]
    body_of = {a["avatar_id"]: a["body_id"] for a in manifest.get("avatars", [])}
    bodies = {a: cs.items["bodies"][body_of.get(a, e["body"])] for a, e in scenario["cast"].items()}
    zones = cs.items["maps"][scenario["map"]].get("zones", [])
    cfg = horizon_config(cs)
    if rules is not None and rules != cfg["prism"]["rules_version"]:
        cfg = {**cfg, "prism": {"rules_version": rules, "mode": "SHADOW"}}

    def make(agent_id: str) -> HorizonObserver:
        return HorizonObserver(agent_id, bodies[agent_id], zones, cfg, cs.items.get("expressions"))
    return make


def gestures_against_the_world(run_dir: Path) -> tuple[int, list[str]]:
    """D-203: every gesture an agent's ANCHOR takes as its own, against what the world recorded that body performing: the same
    gestures, begun at the same tick, for as long. ANCHOR is given the requests and results only; the record is the evaluator's.
    A body a person drives, or the scenario's tape, performs gestures its agent never asked for: those are not compared."""
    from range_service.eval.runner import read_journal   # noqa: PLC0415

    journal, make = read_journal(run_dir / "journal.jsonl"), maker_for_run(run_dir)
    performed = {e["payload"]["event_id"]: (e["payload"]["gesture"], e["sim_time_ms"], e["payload"]["duration_ms"])
                 for e in journal if e["kind"] == "GESTURE_PERFORMED"}
    n, bad, anchors = 0, [], {}
    for e in journal:
        if e["kind"] != "ACTION_RESOLVED" or not str(e["payload"]["request"].get("action_request_id", "")).startswith("act_"):
            continue
        req, res, who = e["payload"]["request"], e["payload"]["result"], e["actor_id"]
        if req.get("action") not in ("GESTURE", "EXPRESS"):
            continue
        a = anchors.setdefault(who, make(who).anchor)
        a.gesture = None
        a.on_result(req, res, e["sim_time_ms"] + 700)                      # told late on purpose: when it ran is in the result
        world = next((performed[x] for x in res.get("resulting_event_ids") or [] if x in performed), None)
        mine = None if a.gesture is None else (a.gesture["gesture"], a.gesture["since_ms"], a.gesture["until_ms"] - a.gesture["since_ms"])
        if world is None and mine is None:
            continue
        n += 1
        if world is None or mine is None or mine[:2] != world[:2] or abs(mine[2] - world[2]) > 1:      # each side rounds a tick down to 1 ms
            bad.append(f"{who} {req['action']} {req.get('action_request_id')}: ANCHOR {mine}, the world {world}")
    return n, bad


def compare(recorded: list[dict[str, Any]], rebuilt: list[dict[str, Any]], legacy: bool | None = None) -> list[str]:
    """Differences between recorded and recomputed cuts (empty: identical). ``legacy``: the run is from before S2-4
    (None: read it from these cuts)."""
    problems = []
    if legacy if legacy is not None else (recorded and not any(_has_l6(c) for c in recorded)):
        # A run from before S2-4 has no L6: everything it did record must still match exactly.
        rebuilt = [dict(c, layers={k: v for k, v in c["layers"].items() if k != "L6_prism"}) if "layers" in c else c
                   for c in rebuilt]
    if len(recorded) != len(rebuilt):
        problems.append(f"{len(recorded)} cuts recorded, {len(rebuilt)} rebuilt")
    for a, b in zip(recorded, rebuilt):
        if a != b:
            keys = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
            problems.append(f"{a.get('decision_id')}: differs in {', '.join(keys)}")
    return problems


def replay_run(run_dir: Path, mode: str = "solo") -> dict[str, Any]:
    """Rebuild every cut of a run and compare it with the record. mode: solo or concurrent."""
    streams = load_streams(run_dir)
    make = maker_for_run(run_dir)
    if mode == "concurrent":
        obs = replay_concurrent(streams, make)
    else:
        obs = {aid: replay_observer(aid, s, make) for aid, s in sorted(streams.items())}
    recorded = _jsonl(run_dir / "horizon" / "cuts.jsonl")
    by_agent: dict[str, list[dict[str, Any]]] = {}
    for c in recorded:
        by_agent.setdefault(c["agent_id"], []).append(c)
    problems, legacy = _what_was_recorded(run_dir, recorded, obs)
    for aid, h in obs.items():
        problems += [f"{aid}: {p}" for p in compare(by_agent.get(aid, []), json.loads(json.dumps(h.cuts)), legacy)]
    path = run_dir / "horizon" / "prism.jsonl"
    if not legacy and path.is_file():                         # S2-4: every published revision, record for record
        reads = _jsonl(path)
        rebuilt = [json.loads(json.dumps(r)) for aid in sorted(obs) if obs[aid].prism for r in obs[aid].prism.records]
        if reads != rebuilt:
            problems.append(f"PRISM: {len(reads)} revisions recorded, {len(rebuilt)} rebuilt, not identical")
    return {"observers": len(obs), "cuts": len(recorded), "legacy": legacy, "problems": problems, "match": not problems}


def _what_was_recorded(run_dir: Path, cuts: list[dict[str, Any]], obs: dict[str, HorizonObserver]) -> tuple[list[str], bool]:
    """(what is missing, whether this run is from before S2-4). FN-32: a missing file never makes a run older."""
    folder, problems = run_dir / "horizon", []
    if not obs:
        problems.append("no HORIZON inputs were recorded: nothing was replayed")
    log = (folder / "prism.jsonl").is_file()
    if (folder / RECORDED).is_file():
        meta = json.loads((folder / RECORDED).read_text(encoding="utf-8"))
        for name, n in sorted(meta["lines"].items()):
            have = len(_jsonl(folder / name)) if (folder / name).is_file() else None
            if have != n:
                problems.append(f"{name}: {n} lines recorded, " + ("the file is missing" if have is None else f"{have} found"))
        for aid, h in sorted(obs.items()):
            was = (meta["agents"].get(aid) or {}).get("prism")
            if was != _prism_of(h):
                problems.append(f"{aid}: recorded with PRISM {was}, rebuilt with {_prism_of(h)}")
        return problems, False
    if any(_has_l6(c) for c in cuts):                         # the first S2-4 builds wrote no recorded.json
        if not log:
            problems.append("PRISM ran (its reads are in the cuts) and prism.jsonl is missing")
        return problems, False
    if not cuts and not log:
        problems.append("no cuts, no prism.jsonl and no recorded.json: whether PRISM ran cannot be told")
        return problems, False
    return problems, not log
