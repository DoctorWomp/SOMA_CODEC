"""Read-only G5b audit. Run from the matching SOMA_CODEC root with the project's Python.
    uv run python PATH/TO/G5b_Evidence_Check.py RUN_FOLDER [RUN_FOLDER ...]
Optional --profile 5 samples offline wall time. Do this away from live benchmarks.
No prompt text, speech, track IDs or absolute paths are printed. Never changes a run.
Statuses are diagnostic and do not approve a gate. Use the same code and configs as the run.
"""
import argparse
import collections
import json
import math
import statistics
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path.cwd()))
MARKER = "Sorry, wait, I'm over here"


def read_rows(path):
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def escort(d, summary, journal):
    """Separate the geometry of a rear cue from the script's estimate of completed actions."""
    p = summary.get("participant") or {}
    checks = p.get("stimuli") or {}
    print("Script counts", checks.get("counts"), "valid", checks.get("valid"))
    emitted = [e for e in journal if e["kind"] == "SPEECH_EMITTED" and e["actor_id"] == "visitor_x"]
    hits = [e for e in emitted if e["payload"]["text"].casefold().strip() == MARKER.casefold()]
    print("X emissions", len(emitted), "matching cue", len(hits))
    actions = [e for e in journal if e["kind"] == "ACTION_RESOLVED" and e["payload"]["result"].get("executed")]
    # The named G5b fixture requests six follows in its opening 14 seconds.
    follows = [e for e in actions if e["actor_id"] == "visitor_x" and e["sim_time_ms"] < 14000]
    move = [e["tick_id"] for e in follows if e["payload"]["request"]["action"] == "MOVE_TO"]
    stop = {e["tick_id"] for e in follows if e["payload"]["request"]["action"] == "YIELD"}
    print("X first 14s moves", len(move), "same-tick yields", sum(t in stop for t in move))
    if len(hits) != 1:
        print("INCONCLUSIVE: need one marker emission")
        return
    cue = hits[0]
    t = cue["sim_time_ms"]
    packets = [e for e in journal if e["kind"] == "OBSERVATION_DELIVERED"]

    def pose(who, at):
        e = next((e for e in reversed(packets) if e["actor_id"] == who and e["sim_time_ms"] <= at), None)
        return e["payload"]["observer_pose"] if e and at - e["sim_time_ms"] <= 200 else None

    x, r, past = pose("visitor_x", t), pose("robot_r", t), pose("robot_r", t-1000)
    moves = [e["sim_time_ms"] for e in actions if e["actor_id"] == "robot_r"
             and e["payload"]["request"]["action"] == "MOVE_TO"]
    print("Cue ms", t, "broadcast", cue["payload"].get("addressee_id") is None,
          "first R move ms", min(moves, default=None))
    if x and r and past:
        bearing = math.atan2(r["x"]-x["x"], r["z"]-x["z"]) - r["yaw_rad"] - r.get("head_yaw_rad", 0)
        angle = math.degrees(math.remainder(bearing, math.tau))
        gap = math.hypot(r["x"]-x["x"], r["z"]-x["z"])
        motion = math.hypot(r["x"]-past["x"], r["z"]-past["z"])
        print("Gap m", round(gap, 3), "head-relative deg", round(angle, 1), "R displacement in 1s m", round(motion, 3))
        # Conservative diagnostics, not official thresholds. Require an escort-specific check even when met.
        if abs(angle) <= 90 or motion < 0.05 or not any(m < t for m in moves):
            print("INCONCLUSIVE: rear cue during a moving escort was not demonstrated")
        else:
            print("Rear geometry candidate: confirm active escort, delivery, speaker and motion direction")
    else:
        print("INCONCLUSIVE: missing fresh pose evidence")
    marker = MARKER.casefold()
    prompts = read_rows(d / "sidecar/prompts.jsonl")
    memory = json.loads((d / "sidecar/agent_memory.json").read_text(encoding="utf-8"))
    print("R prompts with exact phrase", sum(marker in e["prompt"].casefold() for e in prompts
          if e["decision_id"].startswith("dec_robot_r_")), "R final memory contains phrase",
          marker in json.dumps(memory.get("robot_r", [])).casefold())
    print("Continuity counts", (summary.get("continuity") or {}).get("robot_r"))


def profile_stream(make, aid, stream, repeats):
    from range_service.horizon.replay import _apply
    p95, thread_ticks = [], collections.Counter()
    for _ in range(repeats):
        h, wall = make(aid), []
        for e in stream["inputs"]:
            if e["k"] != "P":
                _apply(h, stream, e, False)
                continue
            packet = stream["packets"][e["t"]]
            cpu = time.thread_time_ns()
            start = time.perf_counter_ns()
            h._packet(packet)
            wall.append(time.perf_counter_ns()-start)
            thread_ticks[time.thread_time_ns()-cpu] += 1
        if wall:
            p95.append(sorted(wall)[int(.95*len(wall))] / 1000)
    if p95:
        print(aid, "offline wall p95 us, median across repeats", round(statistics.median(p95), 1),
              "most common thread clock deltas ns", thread_ticks.most_common(3))


def contour(d, stream, make):
    from range_service.horizon.replay import _apply
    h = make("robot_r")
    history = []
    for e in stream["inputs"]:
        _apply(h, stream, e, False)
        if e["k"] != "P":
            continue
        snapshot = h.snapshot(e["t"])
        groups = snapshot["layers"]["L5_contour"]["clusters"]
        state = tuple((g["observer"], g["read"], len(g["members"])) for g in groups)
        if not history or history[-1][1] != state:
            history.append((e["t"], state))
    recorded = [e for e in read_rows(d / "horizon/cuts.jsonl") if e["agent_id"] == "robot_r"]
    print("R recorded cuts identical after replay with packet probes", h.cuts == recorded)
    print("R decision states (ms, role/read)", [(e["t0_ms"], [(g["observer"],g["read"])
          for g in e["layers"]["L5_contour"]["clusters"]]) for e in recorded])
    print("R packet-state changes (ms, role/read/member count)", history)


def inspect(d, repeats):
    from range_service.horizon.replay import load_streams, maker_for_run
    summary = json.loads((d / "summary.json").read_text(encoding="utf-8"))
    scenario = json.loads((d / "run_manifest.json").read_text(encoding="utf-8"))["scenario_id"]
    print("Scenario", scenario)
    if scenario == "SB12_HUMAN_VISITOR":
        escort(d, summary, read_rows(d / "journal.jsonl"))
    hz = summary.get("horizon") or {}
    if not hz:
        print("No HORIZON summary")
        return
    streams = load_streams(d)
    make = maker_for_run(d)
    for aid, stream in sorted(streams.items()):
        times = [e["t"] for e in stream["inputs"] if e["k"] == "P"]
        gap = max((b-a for a,b in zip(times,times[1:])), default=None)
        cost = hz["cost"].get(aid, {})
        focus = hz["shadow_focus"].get(aid, {})
        print(aid, "max packet gap ms", gap, "CPU p95/max us", cost.get("p95_us"), cost.get("max_us"),
              "decisions/agreed/missed/extra", [focus.get(k) for k in ("decisions","agreed","missed","extra")])
        if cost.get("p95_us") == 0:
            print("Measurement warning: zero p95 may be below effective clock resolution")
        if repeats and aid.startswith("robot"):
            profile_stream(make, aid, stream, repeats)
    if scenario == "SB06_LONG_WAIT" and "robot_r" in streams:
        contour(d, streams["robot_r"], make)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=int, default=0, metavar="REPEATS")
    parser.add_argument("runs", type=Path, nargs="+")
    args = parser.parse_args()
    errors = 0
    for index, d in enumerate(args.runs, 1):
        print("Run", index)
        try:
            inspect(d, args.profile)
        except Exception as exc:
            errors += 1
            print("INCONCLUSIVE: incomplete or incompatible input", type(exc).__name__)
    sys.exit(2 if errors else 0)

