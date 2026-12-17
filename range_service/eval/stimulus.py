"""Scripted input is checked before behaviour is scored (G5b Part 0, D-152).

The G5a review found two saved model runs where the scripted phrase never appeared in the input journal
and no Visitor X wave was recorded: a behaviour count of zero in those runs could not test anything.
A participant-script run now first confirms, from the journal (evaluator-level), that each scripted
input actually happened:

- ``say``: the participant emitted that exact line (``SPEECH_EMITTED``) within 3 s of its time;
- ``gesture``: it performed that gesture (``GESTURE_PERFORMED``) within 2 s;
- ``walk_to``: it reached the point (within 0.75 m, from its own packets' pose) before its next walk
  started, or within 12 s (for a return, "the person returned");
- ``walk_toward``: it got nearer the avatar it walked toward, or was already within its stop distance.

Each check is PASS, FAIL, INCONCLUSIVE or NOT RUN (the run ended before the step's time). Gaze steps
(``look_at_avatar``, ``look``) are not checked. A run whose input did not happen is **invalid**: a
behaviour check on it reports INCONCLUSIVE, never FAIL (``gate``).
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

PASS, FAIL, INCONCLUSIVE, NOT_RUN = "PASS", "FAIL", "INCONCLUSIVE", "NOT RUN"
SAY_WINDOW_MS = 3000
GESTURE_WINDOW_MS = 2000
WALK_REACH_M = 0.75
WALK_WINDOW_MS = 12000
TOWARD_CHECK_MS = 1500


def load_script(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines()
            if x.strip() and not x.lstrip().startswith("#")]


def _poses(journal: list[dict[str, Any]], avatar: str) -> list[tuple[int, float, float]]:
    return [(e["payload"]["sim_time_ms"], e["payload"]["observer_pose"]["x"], e["payload"]["observer_pose"]["z"])
            for e in journal if e["kind"] == "OBSERVATION_DELIVERED" and e["actor_id"] == avatar]


def _pose_at(poses: list[tuple[int, float, float]], t_ms: int) -> tuple[float, float] | None:
    best = None
    for t, x, z in poses:
        if t <= t_ms:
            best = (x, z)
        else:
            break
    return best


def stimulus_checks(journal: list[dict[str, Any]], script: list[dict[str, Any]], avatar: str) -> dict[str, Any]:
    """The per-step input checks and whether the run is a valid test of anything."""
    end_ms = max((e["sim_time_ms"] for e in journal), default=0)
    mine = _poses(journal, avatar)
    speech = [e for e in journal if e["kind"] == "SPEECH_EMITTED" and e["payload"]["avatar_id"] == avatar]
    gestures = [e for e in journal if e["kind"] == "GESTURE_PERFORMED" and e["payload"]["avatar_id"] == avatar]
    others: dict[str, list] = {}
    walks = [s for s in script if s.get("op") in ("walk_to", "walk_toward")]
    checks = []
    for step in script:
        op = step.get("op")
        if op not in ("say", "gesture", "walk_to", "walk_toward"):
            continue
        at = int(round(float(step["at_s"]) * 1000))
        row = {"at_s": step["at_s"], "op": op}
        if at > end_ms:
            row.update(status=NOT_RUN, detail=f"the run ended at {end_ms / 1000:.1f} s")
            checks.append(row)
            continue
        if op == "say":
            row["what"] = step["text"]
            hit = [e for e in speech if e["payload"]["text"] == step["text"] and at <= e["sim_time_ms"] <= at + SAY_WINDOW_MS]
            row.update(status=PASS if hit else FAIL, detail="line emitted" if hit else "the line never reached the world")
        elif op == "gesture":
            g = step.get("gesture", "WAVE")
            row["what"] = g
            hit = [e for e in gestures if e["payload"]["gesture"] == g and at <= e["sim_time_ms"] <= at + GESTURE_WINDOW_MS]
            row.update(status=PASS if hit else FAIL, detail="gesture performed" if hit else "no gesture in the journal")
        elif op == "walk_to":
            row["what"] = f"({step['x']}, {step['z']})"
            nxt = [int(round(float(s["at_s"]) * 1000)) for s in walks if float(s["at_s"]) > float(step["at_s"])]
            until = min([at + WALK_WINDOW_MS] + nxt)
            near = [t for t, x, z in mine if at <= t <= until and math.hypot(x - step["x"], z - step["z"]) <= WALK_REACH_M]
            if near:
                row.update(status=PASS, detail=f"reached after {(near[0] - at) / 1000:.1f} s")
            elif until > end_ms:
                row.update(status=INCONCLUSIVE, detail="the run ended before the walk could finish")
            else:
                row.update(status=FAIL, detail=f"not within {WALK_REACH_M} m by {until / 1000:.1f} s")
        else:
            target = step["avatar"]
            row["what"] = target
            tp = others.setdefault(target, _poses(journal, target))
            a0, a1 = _pose_at(mine, at), _pose_at(mine, at + TOWARD_CHECK_MS)
            b0, b1 = _pose_at(tp, at), _pose_at(tp, at + TOWARD_CHECK_MS)
            if None in (a0, a1, b0, b1):
                row.update(status=INCONCLUSIVE, detail="no pose for one of them (the target is no observer?)")
            else:
                d0 = math.hypot(a0[0] - b0[0], a0[1] - b0[1])
                d1 = math.hypot(a1[0] - b1[0], a1[1] - b1[1])
                ok = d1 < d0 - 0.05 or d0 <= float(step.get("stop_m", 1.0)) + 0.3 or \
                    math.hypot(a1[0] - a0[0], a1[1] - a0[1]) > 0.3
                row.update(status=PASS if ok else FAIL, detail=f"{d0:.2f} m -> {d1:.2f} m")
        checks.append(row)
    counts = {s: sum(1 for c in checks if c["status"] == s) for s in (PASS, FAIL, INCONCLUSIVE, NOT_RUN)}
    bad = [c for c in checks if c["status"] != PASS]
    return {"avatar": avatar, "checks": checks, "counts": counts, "valid": not bad and bool(checks),
            "reason": None if not bad and checks else
            ("no checkable step" if not checks else f"{bad[0]['op']} at {bad[0]['at_s']} s: {bad[0]['status']} ({bad[0]['detail']})")}


def gate(stimuli: dict[str, Any] | None, behaviour_ok: bool | None) -> str:
    """A behaviour verdict on a scripted run: INCONCLUSIVE when its input did not happen (or nothing was
    measured), else PASS or FAIL. A missing stimulus is never a behaviour failure."""
    if stimuli is not None and not stimuli.get("valid"):
        return INCONCLUSIVE
    if behaviour_ok is None:
        return INCONCLUSIVE
    return PASS if behaviour_ok else FAIL
