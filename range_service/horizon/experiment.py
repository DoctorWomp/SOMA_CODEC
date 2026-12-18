"""D-62's first experiment, steps 1 and 2, on a recorded run (G5b B5, D-159).

- ``fixture_checks``: each observer's packets against the evaluator fixture (sensor geometry from the
  body configs; for each event, heard, placed or not and why; when it first saw the speaker). Evaluator
  truth (``viewer/truth_tracks.json``) maps each observer's own anonymous track ids to avatars here only.
- ``parity``: step 1, each observer's stream replayed **alone**; step 2, the three **together**. Discrete
  outcomes must be identical (every cut, every field: there are no continuous outputs to compare with a
  tolerance in G5b). Then one observer's stream is **perturbed** (its packets emptied for a time span)
  and every other observer's outputs must stay identical, while the perturbed one's change.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from range_service.horizon.replay import compare, load_streams, maker_for_run, perturb, replay_concurrent, replay_observer


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def fixture_checks(run_dir: Path, fixture_path: Path, bodies: dict[str, dict[str, Any]]) -> tuple[list[str], dict[str, Any]]:
    fx = yaml.safe_load(fixture_path.read_text(encoding="utf-8"))
    journal = _jsonl(run_dir / "journal.jsonl")
    truth = json.loads((run_dir / "viewer" / "truth_tracks.json").read_text(encoding="utf-8"))
    speaker = fx["speaker"]
    problems: list[str] = []
    seen: dict[str, Any] = {}
    start = next(e for e in journal if e["kind"] == "RUN_STARTED")["payload"]["avatars"]
    for obs, decl in fx["observers"].items():
        body = bodies[decl["body"]]
        for k, v in decl["sensors"].items():
            if abs(float(body["sensors"][k]) - float(v)) > 1e-6:
                problems.append(f"{obs}: the fixture says {k} {v}, its body config {body['sensors'][k]}")
        pose = next(a for a in start if a["avatar_id"] == obs)
        if abs(pose["x"] - decl["pose"]["x"]) > 0.05 or abs(pose["z"] - decl["pose"]["z"]) > 0.05:
            problems.append(f"{obs}: started at ({pose['x']}, {pose['z']}), the fixture says {decl['pose']}")
        mine = truth.get(obs, {})
        first_seen = None
        lines: dict[str, dict[str, Any]] = {}
        for e in journal:
            if e["kind"] != "OBSERVATION_DELIVERED" or e["actor_id"] != obs:
                continue
            for it in e["payload"]["observations"]:
                if it["kind"] == "VISUAL_PRESENCE" and mine.get(it.get("track_id")) == speaker \
                        and it["validity"] == "OBSERVED" and first_seen is None:
                    first_seen = e["sim_time_ms"]
                if it["kind"] == "AUDIO_SPEECH":
                    for name, ev in fx["events"].items():
                        if "at_ms" in ev and ev["at_ms"] <= e["sim_time_ms"] <= ev["at_ms"] + 300 and name not in lines:
                            lines[name] = {"placed": mine.get(it.get("track_id")) == speaker,
                                           "reason": it.get("validity_reason"), "bearing_rad": it.get("bearing_rad")}
        exp = fx["expected"][obs]
        for name, want in exp.items():
            if name == "sees_by_ms":
                if want is None and first_seen is not None:
                    problems.append(f"{obs}: saw the speaker at {first_seen} ms; the fixture expects never")
                if want is not None and (first_seen is None or first_seen > want):
                    problems.append(f"{obs}: first saw the speaker at {first_seen} ms; expected by {want} ms")
                continue
            got = lines.get(name)
            if bool(want["heard"]) != (got is not None):
                problems.append(f"{obs}: {name} heard {got is not None}, expected {want['heard']}")
                continue
            if got is not None and bool(want["placed"]) != got["placed"]:
                problems.append(f"{obs}: {name} placed {got['placed']}, expected {want['placed']}")
            if got is not None and "reason" in want and want["reason"] != got["reason"]:
                problems.append(f"{obs}: {name} reason {got['reason']}, expected {want['reason']}")
        seen[obs] = {"first_seen_ms": first_seen, "lines": lines}
    return problems, seen


def parity(run_dir: Path, perturb_agent: str | None = None, span_ms: tuple[int, int] = (2000, 9000)) -> dict[str, Any]:
    """Steps 1 and 2: each observer alone vs all together, every decision cut (also against the record)
    and a snapshot of its outputs after every packet; then one stream perturbed."""
    streams = load_streams(run_dir)
    make = maker_for_run(run_dir)
    recorded: dict[str, list[dict[str, Any]]] = {}
    for c in _jsonl(run_dir / "horizon" / "cuts.jsonl"):
        recorded.setdefault(c["agent_id"], []).append(c)
    solo_obs = {aid: replay_observer(aid, s, make, probe=True) for aid, s in streams.items()}
    together_obs = replay_concurrent(streams, make, probe=True)
    problems = []
    for aid in streams:
        solo_cuts = json.loads(json.dumps(solo_obs[aid].cuts))
        problems += [f"{aid} alone vs recorded: {p}" for p in compare(recorded.get(aid, []), solo_cuts)]
        problems += [f"{aid} alone vs together: {p}" for p in compare(solo_cuts, json.loads(json.dumps(together_obs[aid].cuts)))]
        if solo_obs[aid].probes != together_obs[aid].probes:
            problems.append(f"{aid}: its outputs after some packet differ alone and together")
    out: dict[str, Any] = {"observers": sorted(streams), "cuts": {a: len(h.cuts) for a, h in together_obs.items()},
                           "snapshots": {a: len(h.probes) for a, h in together_obs.items()}}
    if perturb_agent is not None:
        bent = dict(streams, **{perturb_agent: perturb(streams[perturb_agent], *span_ms)})
        moved = replay_concurrent(bent, make, probe=True)
        changed = sum(1 for a, b in zip(together_obs[perturb_agent].probes, moved[perturb_agent].probes) if a != b)
        if not changed:
            problems.append(f"perturbing {perturb_agent}'s stream changed none of its own outputs (the perturbation did nothing)")
        for aid in streams:
            if aid != perturb_agent and (moved[aid].probes != together_obs[aid].probes
                                         or compare(together_obs[aid].cuts, moved[aid].cuts)):
                problems.append(f"{aid}'s outputs moved when {perturb_agent}'s stream was perturbed")
        out["perturbed"] = {"agent": perturb_agent, "span_ms": list(span_ms), "own_snapshots_changed": changed}
    out["problems"] = problems
    out["match"] = not problems
    return out
