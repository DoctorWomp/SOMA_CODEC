"""Robot R on time with two model-driven NPCs: the default against each condition, N runs each (G4d, B3).

    uv run python tools/ab_runs.py                       # the owner's PC: SB-04 rendered, F3 + N3, 3 runs per arm
    uv run python tools/ab_runs.py --runs 5
    uv run python tools/ab_runs.py --arms default guard tail   # the arms (default: default and tail, G5a C4)
    uv run python tools/ab_runs.py --arms default --runs 3 --batch base1   # Part E: standalone default runs
    uv run python tools/ab_runs.py --model fake-gpu --headless --runs 2   # the cloud: the simulated GPU (D-83, a model)

Each arm is a set of run conditions (``ARMS``); no default changes here: a default changes only if the
owner approves it on measured runs. The runs are interleaved (default, guard, default, guard, ...) so a
slow drift of the PC (other programs, heat) falls on both arms.

G5b Part 0 (D-151): **a comparison is complete or it fails.** Before running it prints the planned run
ids (``<batch>_<NN>_<arm>``, each the run folder under ``runs/``); a failed run is recorded and the batch
goes on. At the end it prints planned, completed and failed run ids by arm, keeps the partial
diagnostics, and **exits 1 when any arm lost a run** (an arm with no run is listed, never left out). It
diagnoses exactly its own runs and prints the ``bakeoff.py diagnose`` command naming them (``--last N``
can mix unrelated runs). Godot is imported first when its class cache is stale (D-150). Per arm, from
the runs' own records:

- Robot R's calls, timeouts (and their share) and total p95; D-87 in normal LIVE with NPCs: p95 below
  4000 ms and fallback decisions at most 10% (BORDERLINE within 10% of a limit: repeat it);
- its generated tokens, the answers cut at the output cap, how many salvage kept, and what each lost
  (the field salvage dropped, or the whole answer), and its fallbacks (G5a C4, D-147);
- the NPCs' calls by tier: timeouts and p95 against their deadlines (C2 6000 ms, C1 3000 ms);
- the VRAM hygiene: GPU memory other programs held before the servers started, free after, and how
  many runs warned (below the reserve).

The table is counts and timings only, safe to paste; it is also written to ``results/ab/``.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from range_service.agents.runmodels import Conditions  # noqa: E402
from range_service.eval import bakeoff as bk  # noqa: E402
from range_service.eval.runner import RunError, RunOptions, run_scenario  # noqa: E402
from tools.godot_check import find_godot  # noqa: E402

# The arms (G4d, B2). "guard": the focal-first GPU guard (D-78), holding the NPC server only while Robot R
# makes a real decision (D-89), no NPC call let through meanwhile. "tail" (G5a C4, D-147): Robot R's answers
# capped at 120 tokens instead of 200, salvage on (D-86), the guard off: the owner's G4d runs generated
# p50 65-111 tokens, up to 175, so the cap cuts only the long tail; the table counts what it cut. The
# default arms run default and tail (the guard was slower in the owner's A/B; --arms default guard tail
# runs all three).
ARMS: dict[str, Conditions] = {
    "default": Conditions(),
    "guard": Conditions(gpu_guard=True, npc_cap=0, guard_hold="DECISIONS"),
    "tail": Conditions(focal_cap=120, salvage=True, gpu_guard=False),
    # Sprint 2b (measurement only): the default with answers streamed (time to first token, tokens before a
    # timeout); and the default with the NPCs on templates (no NPC inference: how much the NPCs cost Robot R).
    "stream": Conditions(model_stream=True),
    "npc_none": Conditions(model_stream=True),
    # X4: Robot R's deadline lifted to 12 s, so its latency curve is seen whole (measurement only: never a default).
    "deadline_probe": Conditions(model_stream=True, focal_deadline_ms=12000),
    # S2c (proposed test, not a default): the matched scheduling comparison the S2b Windows review asked for, run
    # against "stream". It is D-78/D-89's guard (no new NPC generation starts while Robot R makes a real decision)
    # with streaming on, so its timeouts are read the same way; the owner's 3-run A/B (11 vs 14 of 52) was below
    # S2-5's sample rule, so it is still open. The NPCs' own cost is in the table (their calls, timeouts, p95).
    "stream_guard": Conditions(model_stream=True, gpu_guard=True, npc_cap=0, guard_hold="DECISIONS"),
    # S2c (the Sprint 2c Windows review; proposed, measurement only): the answer budget alone. Both arms pin every
    # other condition (streaming on, the guard off, salvage on: the same whatever configs/inference.yaml says, which
    # "tail" against "default" did not guarantee), so only Robot R's output cap differs. Read the useful replies by
    # 4 s beside the latency: a faster answer that lost its speech is not a success.
    "budget_200": Conditions(model_stream=True, gpu_guard=False, salvage=True, focal_cap=200),
    "budget_120": Conditions(model_stream=True, gpu_guard=False, salvage=True, focal_cap=120),
    # Under the review's load Robot R streamed about 33 chunks/s after its first content (~650 ms): 120 tokens end near
    # 4.3 s, past the deadline; 90 end near 3.4 s. The recommended pair is budget_200 against budget_90.
    "budget_90": Conditions(model_stream=True, gpu_guard=False, salvage=True, focal_cap=90),
}
ARM_NPC_MODEL = {"npc_none": "none"}      # every other arm: the NPC model as configured ("auto")
DEFAULT_ARMS = ["default", "tail"]
D87_P95_MS = 4000          # D-87 in normal LIVE with NPCs: Robot R p95 below this
D87_FALLBACK_SHARE = 0.10  # and at most this share of fallback decisions (with an NPC model) ...
D87_FALLBACK_ALONE = 0.05  # ... or this share for Robot R alone, no NPC model (D-87 as approved)
CENSORED_TIMEOUT_SHARE = 0.05   # S2-5: above this share of timeouts a p95 only shows the deadline
MIN_RUNS = 5               # S2-5: fewer runs give no interval (INCONCLUSIVE)
MIN_DECISIONS = 150        # S2-5: fewer eligible decisions per arm cannot support a default change
BOOTSTRAP = 2000


def plan(arms: list[str], runs: int, counterbalance: bool = False) -> list[str]:
    """The run order: the arms interleaved, ``runs`` times. S2c (the Sprint 2c Windows review: the control ran first in
    all ten pairs): with ``counterbalance`` every other round runs the arms in reverse (A B, B A, A B ...)."""
    return [arm for i in range(runs) for arm in (arms[::-1] if counterbalance and i % 2 else arms)]


def arm_rows(folders: dict[str, list[Path]]) -> list[dict]:
    rows = []
    for arm, dirs in folders.items():
        found = []
        for d in dirs:
            man = json.loads((d / "run_manifest.json").read_text(encoding="utf-8"))
            summ = json.loads((d / "summary.json").read_text(encoding="utf-8"))
            found.append({"_folder": str(d), "scenario_id": man["scenario_id"], "arm": arm,
                          "rendered": not man["resolved_settings"].get("headless", True),
                          "vram_warning": bool((summ.get("vram_hygiene") or {}).get("warning")), "_summary": summ})
        if not found:
            continue                      # an empty arm: report() lists it as INCOMPLETE (never silently left out)
        row = bk.scenario_summary(found)[0]
        # S2-5: the counts per run, so intervals resample whole runs (decisions in one run are not independent).
        row["per_run"] = [(one["decisions"], one["fallbacks"]) for one in (bk.scenario_summary([f])[0] for f in found)]
        hyg = [r["_summary"].get("vram_hygiene") or {} for r in found]
        others = [h.get("other_programs_mib") for h in hyg if h.get("other_programs_mib") is not None]
        free = [h.get("free_after_servers_mib") for h in hyg if h.get("free_after_servers_mib") is not None]
        row["vram"] = {"other_programs_mib_max": max(others) if others else None,
                       "free_after_start_mib_min": min(free) if free else None}
        row["render"] = render_summary([r["_summary"] for r in found])
        rows.append(row)
    return rows


def render_summary(summaries: list[dict]) -> dict:
    """Sprint 2b: the frames and the render settings beside the timings (the Sprint 2a Windows review: frame p95
    near 32 ms where earlier Windows runs had about 18 ms), and Robot R's packet age (is the sidecar behind?)."""
    p95s = [((s.get("render") or {}).get("frames") or {}).get("p95_ms") for s in summaries]
    frames = sorted(p for p in p95s if isinstance(p, (int, float)))
    ages = [((s.get("integrity") or {}).get("agents") or {}).get("robot_r", {}).get("packet_age_ms") for s in summaries]
    ages = [a["p95"] for a in ages if isinstance(a, dict) and a.get("p95") is not None]

    def setting(s: dict) -> dict:
        r = s.get("render") or {}
        f = r.get("frames") or {}
        return {"resolution": r.get("resolution"), "preset": r.get("preset"), "vsync_mode": f.get("vsync_mode"),
                "max_fps": f.get("max_fps"), "rendering_method": f.get("rendering_method"), "window_size": f.get("window_size")}
    settings = sorted({json.dumps(setting(s), sort_keys=True) for s in summaries})
    unfocused = [((s.get("render") or {}).get("frames") or {}).get("unfocused_share") for s in summaries]
    # S2c: only comparable runs (an overlapping call, enough frames in both bins, a focused window) enter the medians.
    whole = [(s.get("render") or {}).get("frames_beside_calls") or {} for s in summaries]
    beside = [w.get("robot_r") or {} for w in whole if w.get("comparable")]
    in_calls = sorted(b["in_calls"]["p95_ms"] for b in beside if (b.get("in_calls") or {}).get("p95_ms") is not None)
    between = sorted(b["between"]["p95_ms"] for b in beside if (b.get("between") or {}).get("p95_ms") is not None)
    return {"frame_p95_ms_median": frames[len(frames) // 2] if frames else None,
            "frame_p95_ms_max": frames[-1] if frames else None,
            "packet_age_p95_ms_max": max(ages) if ages else None,
            "render_settings": [json.loads(x) for x in settings],
            "unfocused_share_max": max((u for u in unfocused if u is not None), default=None),
            "frame_p95_in_robot_calls_median": in_calls[len(in_calls) // 2] if in_calls else None,
            "frame_p95_between_robot_calls_median": between[len(between) // 2] if between else None,
            "frames_beside_calls_comparable_runs": len(beside), "frames_beside_calls_runs": len(whole)}


def lines(rows: list[dict]) -> list[str]:
    def f(v):
        return "–" if v is None else str(v)

    def pct(v):
        return "–" if v is None else f"{round(100 * v)}%"
    out = ["| Arm | Runs | Robot R calls | Robot R timeouts (share; target <= 10%) | Robot R total p95 ms | "
           "Gen tokens p50 / max | Cut at the cap (salvaged) | Cut outcomes: intact / salvaged / invalid / other | "
           "What the cut answers lost | Fallbacks | "
           "NPC: timeouts (share), p95 ms vs deadline | Other programs MiB (max) | Free after start MiB (min) | "
           "Runs with a VRAM warning |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        npc = "; ".join(f"{t}: {v['timeouts']} of {v['calls']} ({pct(v['timeout_share'])}), p95 "
                        f"{'censored' if p95_censored(v) else f(v['total_ms_p95'])} vs "
                        f"{f(v['deadline_ms'])}" for t, v in r["npc"].items()) or "–"
        lost = ", ".join(f"{k} {v}" for k, v in (r.get("cut_lost") or {}).items()) or "–"
        co = r.get("cut_outcomes") or {}
        outs = " / ".join(f(co.get(k)) for k in ("VALID_INTACT", "VALID_SALVAGED", "INVALID", "OTHER")) if co else "–"
        p95 = f"censored ({pct(r['timeout_share'])} timed out)" if p95_censored(r) else f(r['total_ms_p95'])
        out.append(f"| {r['arm']} | {r['runs']} | {r['calls']} | {r['timeouts']} ({pct(r['timeout_share'])}) | "
                   f"{p95} | {f(r.get('generated_tokens_p50'))} / {f(r.get('generated_tokens_max'))} | "
                   f"{f(r.get('cut_at_cap'))} ({f(r.get('cut_salvaged'))}) | {outs} | {lost} | {f(r.get('fallbacks'))} | "
                   f"{npc} | {f(r['vram']['other_programs_mib_max'])} | "
                   f"{f(r['vram']['free_after_start_mib_min'])} | {r['vram_warnings']} |")
    return out


def useful(u: dict | None) -> str:
    if not u or not u.get("addressed_decisions"):
        return "–"
    return (f"{u['useful']} of {u['addressed_decisions']} ({u['cut_at_cap']} / {u['salvaged']} / {u['repaired']})")


def diagnosis_lines(rows: list[dict]) -> list[str]:
    """Sprint 2b (measurement only): where Robot R's time went, per arm, and the frames beside it."""
    out = ["", "Where Robot R's time went (sprint 2b; timeouts by kind need --model-stream on, else UNKNOWN):", "",
           "| Arm | Timeouts: no content yet / content started / unknown | First content p50 / p95 ms (completed) | "
           "Content chunks before a timeout p50 / max | Completed by 2 / 3 / 4 / 6 s with repairs, addressed speech | Frame p95 ms (median of runs) | "
           "Frame p95 in / between Robot R's calls | Unfocused frames (max) | Robot R packet age p95 ms (max of runs) | "
           "Useful replies by 4 s (addressed; cut / salvaged / repaired) |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        d = r.get("diagnosis") or {}
        k = d.get("timeouts_by_kind") or {}
        ft = d.get("first_content_ms") or {}
        tb = d.get("content_chunks_before_timeout") or {}
        add = ((d.get("by_trigger") or {}).get("addressed") or {}).get("completed_by_ms") or {}
        rd = r.get("render") or {}
        curve = " / ".join(f"{round(100 * add[k2])}%" if k2 in add else "–" for k2 in ("2000", "3000", "4000", "6000"))
        out.append(f"| {r['arm']} | {k.get('NO_CONTENT_YET', '–')} / {k.get('CONTENT_STARTED', '–')} / {k.get('UNKNOWN', '–')} | "
                   f"{ft.get('completed_p50', '–')} / {ft.get('completed_p95', '–')} | {tb.get('p50', '–')} / {tb.get('max', '–')} | "
                   f"{curve} | {rd.get('frame_p95_ms_median', '–')} | {rd.get('frame_p95_in_robot_calls_median', '–')} / "
                   f"{rd.get('frame_p95_between_robot_calls_median', '–')} | {rd.get('unfocused_share_max', '–')} | "
                   f"{rd.get('packet_age_p95_ms_max', '–')} | {useful(d.get('useful_replies'))} |")
    return out


def fallback_share(row: dict) -> float | None:
    """Fallback decisions over eligible decisions (D-169: a repair call never dilutes it; FN1_HELD is no fallback)."""
    n = row.get("decisions") if row.get("decisions") is not None else row.get("calls")
    # The Sprint 2a Windows review: never round before comparing (21/209 is above 10%); round only for display.
    return row["fallbacks"] / n if n and row.get("fallbacks") is not None else None


def d87_limit(row: dict) -> float:
    """D-87 as approved: 10% with an NPC model, 5% for Robot R alone."""
    return D87_FALLBACK_SHARE if row.get("npc") else D87_FALLBACK_ALONE


def p95_censored(row: dict) -> bool:
    """S2-5: with more than 5% of calls timed out, the 95th percentile is the deadline, not a latency. Judged on
    the raw counts when the row has them (the S2b Windows review: 6/119 is 5.04%, which a share rounded to three
    places reads as exactly 5%); the share only when the counts are missing."""
    timeouts, calls = row.get("timeouts"), row.get("calls")
    if isinstance(timeouts, int) and isinstance(calls, int) and calls > 0:
        return timeouts * 100 > calls * round(CENSORED_TIMEOUT_SHARE * 100)
    share = row.get("timeout_share")
    return share is not None and share > CENSORED_TIMEOUT_SHARE


def cluster_interval(per_run: list[tuple[int, int]], seed: int = 87) -> dict | None:
    """S2-5: a 95% interval on the fallback share by resampling whole runs (a cluster bootstrap), with the
    design effect (how much wider than if every decision were independent). None with fewer than MIN_RUNS runs."""
    import random   # noqa: PLC0415
    runs = [(d, f) for d, f in per_run if d]
    if len(runs) < MIN_RUNS:
        return None
    rng = random.Random(seed)
    stats = []
    for _ in range(BOOTSTRAP):
        pick = [runs[rng.randrange(len(runs))] for _ in runs]
        d = sum(x for x, _ in pick)
        stats.append(sum(y for _, y in pick) / d if d else 0.0)
    stats.sort()
    n = sum(d for d, _ in runs)
    p = sum(f for _, f in runs) / n
    mean = sum(stats) / len(stats)
    var = sum((x - mean) ** 2 for x in stats) / (len(stats) - 1)
    srs = p * (1 - p) / n
    return {"low": round(stats[int(0.025 * BOOTSTRAP)], 3), "high": round(stats[int(0.975 * BOOTSTRAP) - 1], 3),
            "runs": len(runs), "decisions": n, "design_effect": round(var / srs, 2) if srs > 0 else None}


def difference_interval(a: list[tuple[int, int]], b: list[tuple[int, int]], seed: int = 87) -> dict | None:
    """S2-5: the difference in fallback share (b - a), each arm resampled by run; None when either is short."""
    import random   # noqa: PLC0415
    ra, rb = [x for x in a if x[0]], [x for x in b if x[0]]
    if len(ra) < MIN_RUNS or len(rb) < MIN_RUNS:
        return None
    rng = random.Random(seed)

    def share(rs):
        pick = [rs[rng.randrange(len(rs))] for _ in rs]
        d = sum(x for x, _ in pick)
        return sum(y for _, y in pick) / d if d else 0.0
    diffs = sorted(share(rb) - share(ra) for _ in range(BOOTSTRAP))
    lo, hi = diffs[int(0.025 * BOOTSTRAP)], diffs[int(0.975 * BOOTSTRAP) - 1]
    na, nb = sum(d for d, _ in ra), sum(d for d, _ in rb)
    enough = na >= MIN_DECISIONS and nb >= MIN_DECISIONS
    return {"low": round(lo, 3), "high": round(hi, 3), "excludes_zero": lo > 0 or hi < 0,
            "decisions": [na, nb], "supports_a_change": enough and (lo > 0 or hi < 0)}


def d87_verdict(row: dict, complete: bool) -> str:
    """D-87 in normal LIVE (Part E): p95 below 4000 ms and fallback decisions at most 10% with an NPC model (5%
    alone). INCOMPLETE when the arm lost runs; BORDERLINE (repeat before proposing anything) within 10% of a
    limit. S2-5: a p95 censored by timeouts is the deadline itself, so the arm has NOT MET the latency limit."""
    if not complete:
        return "INCOMPLETE"
    p95, share = row.get("total_ms_p95"), fallback_share(row)
    if share is None or (p95 is None and not p95_censored(row)):
        return "INCONCLUSIVE"
    limit = d87_limit(row)
    if p95_censored(row):
        return "NOT MET (more than 5% timed out: p95 censored at the deadline)"
    met = p95 < D87_P95_MS and share <= limit
    near = abs(p95 - D87_P95_MS) <= 0.1 * D87_P95_MS or abs(share - limit) <= 0.1 * limit
    if near:
        return "BORDERLINE (MET, repeat)" if met else "BORDERLINE (NOT MET, repeat)"
    return "MET" if met else "NOT MET"


BASELINE_MIB = 1024           # the checklists' clean-baseline limit: other programs' GPU memory before the servers


def verdict_code(verdict: str) -> str:
    """The verdict as one code (for typed exports): MET, NOT_MET, NOT_MET_CENSORED, BORDERLINE_MET,
    BORDERLINE_NOT_MET, INCOMPLETE or INCONCLUSIVE."""
    if verdict.startswith("BORDERLINE"):
        return "BORDERLINE_MET" if "(MET" in verdict else "BORDERLINE_NOT_MET"
    if verdict.startswith("NOT MET"):
        return "NOT_MET_CENSORED" if "censored" in verdict else "NOT_MET"
    return verdict.split(" ")[0]


def default_change_evidence(complete: bool, under_load: bool | None, size_met: bool,
                            comparison: dict | None, performance_met: bool | None = None,
                            npc_cost_ok: bool | None = None) -> dict:
    """Whether an arm could support promoting it to a default (the S2b and S2c Windows reviews). Needed: every
    planned run completed, the machine measured and not under load, a large enough sample (S2-5), a run-resampled
    comparison against the batch's first arm whose interval excludes no change **in the favourable direction**
    (fewer fallbacks: a clear regression is evidence to reject an arm, never to promote it), D-87 met by this arm,
    and the NPCs' cost acceptable (no NPC tier newly censored). Each missing condition is named; ``direction`` says
    which way the comparison went."""
    missing = []
    if not complete:
        missing.append("INCOMPLETE")
    if under_load is None:
        missing.append("LOAD_UNKNOWN")
    elif under_load:
        missing.append("UNDER_LOAD")
    if not size_met:
        missing.append("SAMPLE_TOO_SMALL")
    direction = None
    if comparison is None:
        missing.append("NO_COMPARISON")
    else:
        lo, hi = comparison.get("low"), comparison.get("high")
        direction = ("BETTER" if hi is not None and hi < 0 else "WORSE" if lo is not None and lo > 0 else "UNCLEAR")
        if not comparison.get("supports_a_change") or direction == "UNCLEAR":
            missing.append("COMPARISON_INCONCLUSIVE")
        elif direction == "WORSE":
            missing.append("WORSE_THAN_CONTROL")
    if performance_met is not True:
        missing.append("D87_NOT_MET" if performance_met is False else "D87_UNKNOWN")
    if npc_cost_ok is False:
        missing.append("NPC_COST")
    return {"eligible": not missing, "missing": missing, "direction": direction}


def verdict_record(row: dict, complete: bool, planned: int, comparison: dict | None = None) -> dict:
    """One arm as typed fields (the Sprint 2a Windows review): did the batch run (execution), did it meet D-87
    (performance), on what machine state (load), and can it support a decision (sample). A checklist PASS means
    execution only; the D-87 verdict is reported beside it, never folded into it."""
    share = fallback_share(row)
    ci = cluster_interval(row.get("per_run") or [])
    others = (row.get("vram") or {}).get("other_programs_mib_max")
    runs = len(row.get("per_run") or [])
    under_load = None if others is None else others > BASELINE_MIB
    size_met = bool(ci) and (row.get("decisions") or 0) >= MIN_DECISIONS
    verdict = verdict_code(d87_verdict(row, complete))
    met = True if verdict in ("MET", "BORDERLINE_MET") else False if verdict.startswith(("NOT_MET", "BORDERLINE_NOT")) else None
    npc = row.get("npc") or {}
    npc_ok = None if not npc else not any(v.get("p95_censored") for v in npc.values())
    change = default_change_evidence(complete, under_load, size_met, comparison, met, npc_ok)
    return {
        "execution": {"complete": complete, "runs_planned": planned, "runs_completed": row.get("runs", runs)},
        "performance": {"verdict": d87_verdict(row, complete), "verdict_code": verdict_code(d87_verdict(row, complete)),
                        "fallback_decisions": row.get("fallbacks"),
                        "eligible_decisions": row.get("decisions"), "share": share, "limit": d87_limit(row),
                        "p95_ms": None if p95_censored(row) else row.get("total_ms_p95"),
                        "p95_censored": p95_censored(row), "timeouts": row.get("timeouts"), "calls": row.get("calls")},
        "load": {"other_programs_mib_max": others, "free_after_start_mib_min": (row.get("vram") or {}).get("free_after_start_mib_min"),
                 "baseline_mib_limit": BASELINE_MIB, "under_load": under_load},
        # size_met describes the sample alone; sufficient_for_a_default_change (kept by name for the S2A checklist)
        # now means every condition in default_change held, never the sample size by itself.
        "sample": {"runs": runs, "decisions": row.get("decisions"), "interval": ci, "size_met": size_met,
                   "sufficient_for_a_default_change": change["eligible"]},
        "default_change": dict(change, comparison=comparison),
        "diagnosis": row.get("diagnosis"),
        "render": row.get("render"),
    }


def ledger_lines(batch: str, planned: list[tuple[str, str]], done: dict[str, Path], failed: dict[str, str]) -> list[str]:
    """Planned, completed and failed run ids by arm (G5b Part 0, D-151)."""
    out = [f"## Runs of batch {batch}", "", "| Arm | Planned | Completed | Failed |", "|---|---|---|---|"]
    for arm in dict.fromkeys(a for a, _ in planned):
        ids = [rid for a, rid in planned if a == arm]
        comp = [rid for rid in ids if rid in done]
        fail = [f"{rid} ({failed[rid]})" for rid in ids if rid in failed]
        out.append(f"| {arm} | {len(ids)}: {', '.join(ids)} | {len(comp)}: {', '.join(comp) or '–'} | "
                   f"{len(fail)}: {'; '.join(fail) or '–'} |")
    return out


def check_run(result) -> None:
    """Raise RunError unless the run is a complete trial: Godot ended cleanly, it wrote a summary, and
    (D-165) no agent lost traffic, no handler or HORIZON observer raised and the sidecar had no problem."""
    if result.exit_code != 0 or result.godot_errors or not (result.run_dir / "summary.json").is_file():
        raise RunError(f"Godot exit {result.exit_code}; errors {result.godot_errors[:1]}")
    integ = result.summary.get("integrity") or {}
    if not integ.get("valid", False) or result.summary.get("sidecar_problems"):
        why = (integ.get("problems") or result.summary.get("sidecar_problems") or ["no integrity record"])[0]
        raise RunError(f"invalid run (D-165): {why}")


def run_batch(planned: list[tuple[str, str]], run_one) -> tuple[dict[str, Path], dict[str, str]]:
    """Run every planned (arm, run id); ``run_one(arm, run_id)`` returns the run folder or raises RunError.
    A failure is recorded and the batch carries on, so the partial diagnostics are kept."""
    done: dict[str, Path] = {}
    failed: dict[str, str] = {}
    for n, (arm, rid) in enumerate(planned, start=1):
        print(f"[{n}/{len(planned)}] {rid} ...", flush=True)
        try:
            done[rid] = run_one(arm, rid)
        except RunError as exc:
            failed[rid] = str(exc).splitlines()[0][:160]
            print(f"  FAIL  {rid}: {failed[rid]}")
    return done, failed


def report(batch: str, header: str, planned: list[tuple[str, str]], done: dict[str, Path],
           failed: dict[str, str]) -> tuple[list[str], int]:
    """The report text and the exit code: 0 only when every planned run of every arm completed."""
    folders = {arm: [done[rid] for a, rid in planned if a == arm and rid in done] for arm in dict.fromkeys(a for a, _ in planned)}
    complete = {arm: all(rid in done for a, rid in planned if a == arm) for arm in folders}
    rows = arm_rows(folders)
    text = [header, ""] + ledger_lines(batch, planned, done, failed) + [""] + lines(rows)
    text += ["", "| Arm | Robot R p95 ms (< 4000) | Fallback share (D-87: <= 10% with an NPC model, 5% alone) | "
                 "95% interval by run (S2-5) | Runs, decisions, design effect | D-87 |", "|---|---|---|---|---|---|"]
    for arm in folders:
        row = next((r for r in rows if r["arm"] == arm), None)
        if row is None:
            text.append(f"| {arm} | – | – | – | – | INCOMPLETE (no run completed) |")
            continue
        share = fallback_share(row)
        ci = cluster_interval(row.get("per_run") or [])
        p95 = ("censored: " + f"{round(100 * row['timeout_share'])}% timed out" if p95_censored(row)
               else (row["total_ms_p95"] if row["total_ms_p95"] is not None else "–"))
        interval = (f"{round(100 * ci['low'])}% to {round(100 * ci['high'])}%" if ci
                    else f"INCONCLUSIVE (fewer than {MIN_RUNS} runs)")
        size = (f"{ci['runs']}, {ci['decisions']}, {ci['design_effect']}" if ci else f"{len(row.get('per_run') or [])}, "
                f"{row.get('decisions')}, –")
        text.append(f"| {arm} | {p95} | {'–' if share is None else f'{round(100 * share)}% (limit {round(100 * d87_limit(row))}%)'} | "
                    f"{interval} | {size} | {d87_verdict(row, complete[arm])} |")
    arms = [r for r in rows if r.get("per_run")]
    if len(arms) > 1:
        base = arms[0]
        text += ["", f"Differences in fallback share against `{base['arm']}` (S2-5: a default change needs "
                     f">= {MIN_DECISIONS} eligible decisions per arm and an interval that excludes zero):", ""]
        for other in arms[1:]:
            d = difference_interval(base["per_run"], other["per_run"])
            if d is None:
                text.append(f"- `{other['arm']}`: INCONCLUSIVE (fewer than {MIN_RUNS} runs in an arm)")
            else:
                text.append(f"- `{other['arm']}`: {round(100 * d['low'], 1)} to {round(100 * d['high'], 1)} points "
                            f"({d['decisions'][0]} and {d['decisions'][1]} decisions); "
                            + ("supports a change" if d["supports_a_change"] else "does not support a change"))
    text += diagnosis_lines(rows)
    incomplete = [a for a, ok in complete.items() if not ok]
    if incomplete:
        text += ["", f"INCOMPLETE: arm(s) {', '.join(incomplete)} lost runs. This comparison is not valid; "
                     "the partial diagnostics above are kept for diagnosis only."]
    paths = " ".join(str(done[rid]) for _, rid in planned if rid in done)
    if paths:
        text += ["", f"Diagnose exactly these runs: uv run python tools/bakeoff.py diagnose {paths}"]
    return text, (1 if incomplete else 0)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tools/ab_runs.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scenario", default="SB04_POLITE_BID")
    parser.add_argument("--model", default="llama", help="llama (F3 + N3, Option C) on the PC; fake-gpu in the cloud")
    parser.add_argument("--runs", type=int, default=3, help="runs per arm")
    parser.add_argument("--counterbalance", action="store_true",
                        help="reverse the arm order every other round (S2c), so no arm always runs first")
    parser.add_argument("--arms", nargs="+", default=DEFAULT_ARMS, choices=list(ARMS))
    parser.add_argument("--batch", default=None, help="the batch id (default ab_<UTC time>); run ids are <batch>_<NN>_<arm>")
    parser.add_argument("--headless", action="store_true", help="no window (default: rendered, as the owner's runs)")
    parser.add_argument("--resolution", default="1920x1080")
    parser.add_argument("--render-preset", default="v0")
    parser.add_argument("--dry-run", action="store_true", help="print the run order and stop")
    args = parser.parse_args(argv)
    order = plan(args.arms, args.runs, args.counterbalance)
    batch = args.batch or f"ab_{time.strftime('%Y%m%d-%H%M%S', time.gmtime())}"
    planned = [(arm, f"{batch}_{n:02d}_{arm}") for n, arm in enumerate(order, start=1)]
    print(f"{args.scenario}, {args.model}, {'headless' if args.headless else 'rendered ' + args.resolution}, LIVE: "
          f"{len(order)} runs ({args.runs} per arm: {', '.join(args.arms)}), about {len(order) * 1.7:.0f} minutes")
    print("planned run ids: " + " ".join(rid for _, rid in planned))
    if args.dry_run:
        print("order: " + " ".join(order))
        return 0
    godot = find_godot()
    if godot is None:
        print("Godot not found. Run: uv run python tools/install_godot.py")
        return 2

    def run_one(arm: str, rid: str) -> Path:
        opts = RunOptions(args.scenario, godot, mode="LIVE", model=args.model, headless=args.headless,
                          resolution=None if args.headless else args.resolution, render_preset=args.render_preset,
                          conditions=ARMS[arm], timeout_s=900, out_dir=REPO / "runs" / rid,
                          npc_model=ARM_NPC_MODEL.get(arm, "auto"))
        result = asyncio.run(run_scenario(opts))
        check_run(result)
        rc = result.summary.get("robot_calls") or {}
        o = rc.get("outcomes") or {}
        print(f"  {rid}: Robot R {rc.get('calls')} calls, "
              f"{(o.get('TIMEOUT_AT_MODEL') or 0) + (o.get('TIMEOUT_IN_QUEUE') or 0)} timeouts, p95 "
              f"{'censored' if p95_censored({'calls': rc.get('calls'), 'timeouts': (o.get('TIMEOUT_AT_MODEL') or 0) + (o.get('TIMEOUT_IN_QUEUE') or 0)}) else str(rc.get('total_ms_p95')) + ' ms'}")
        return result.run_dir

    done, failed = run_batch(planned, run_one)
    header = (f"# A/B: {args.scenario}, {args.model}, {'headless' if args.headless else 'rendered'}, "
              f"{args.runs} run(s) per arm ({time.strftime('%Y-%m-%d %H:%M')})")
    text, code = report(batch, header, planned, done, failed)
    out = REPO / "results" / "ab" / f"{batch}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(text) + "\n", encoding="utf-8")
    rec = batch_record(batch, planned, done, failed)
    out.with_suffix(".json").write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print("\n" + "\n".join(text))
    print(f"\nWritten: {out} and {out.with_suffix('.json').name} (the verdicts as typed fields).")
    return code


def batch_record(batch: str, planned: list[tuple[str, str]], done: dict[str, Path], failed: dict[str, str]) -> dict:
    """The batch's verdicts as typed fields per arm (verdict_record), for tools/review_run.py and reviewers."""
    folders = {arm: [done[rid] for a, rid in planned if a == arm and rid in done] for arm in dict.fromkeys(a for a, _ in planned)}
    rows = {r["arm"]: r for r in arm_rows(folders)}
    arms = {}
    control = next(iter(folders), None)
    for arm in folders:
        n = sum(1 for a, _ in planned if a == arm)
        complete = all(rid in done for a, rid in planned if a == arm)
        # The comparison is against the batch's first arm (the control), run-resampled (S2-5); none for the control.
        comparison = None
        if arm != control and arm in rows and control in rows:
            comparison = difference_interval(rows[control].get("per_run") or [], rows[arm].get("per_run") or [])
            if comparison is not None:
                comparison = dict(comparison, against=control)
        arms[arm] = (verdict_record(rows[arm], complete, n, comparison) if arm in rows
                     else {"execution": {"complete": False, "runs_planned": n, "runs_completed": 0}})
    # The S2c2 recheck: a candidate measured against a loaded or incomplete control was still eligible. Promotion
    # needs both sides valid: the control complete, measured and unloaded, large enough, and run the same way.
    if control in arms and "default_change" in arms[control]:
        ctl = arms[control]
        for arm, rec in arms.items():
            if arm == control or "default_change" not in rec:
                continue
            extra = control_problems(ctl, rows.get(control) or {}, rows.get(arm) or {})
            if extra:
                change = rec["default_change"]
                change["missing"] = change["missing"] + extra
                change["eligible"] = False
                rec["sample"]["sufficient_for_a_default_change"] = False
    return {"batch": batch, "failed_runs": len(failed), "arms": arms}


def control_problems(ctl: dict, ctl_row: dict, row: dict) -> list[str]:
    """Why the control cannot carry a promotion (the S2c2 recheck), as codes: CONTROL_INCOMPLETE,
    CONTROL_UNDER_LOAD, CONTROL_LOAD_UNKNOWN, CONTROL_SAMPLE_TOO_SMALL, SETTINGS_DIFFER (scenario, rendered or
    render settings)."""
    out = []
    if not ctl["execution"]["complete"]:
        out.append("CONTROL_INCOMPLETE")
    load = ctl["load"]["under_load"]
    out += ["CONTROL_LOAD_UNKNOWN"] if load is None else ["CONTROL_UNDER_LOAD"] if load else []
    if not ctl["sample"]["size_met"]:
        out.append("CONTROL_SAMPLE_TOO_SMALL")

    def setting(r: dict) -> tuple:
        return (r.get("scenario"), r.get("rendered"), json.dumps((r.get("render") or {}).get("render_settings"),
                                                                sort_keys=True))
    if setting(ctl_row) != setting(row):
        out.append("SETTINGS_DIFFER")
    return out


if __name__ == "__main__":
    sys.exit(main())
