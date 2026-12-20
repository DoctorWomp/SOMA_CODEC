"""The positive continuity control (S2c, from the S2b Windows review): the guided trials logged NOT_KEPT and never KEEP,
so continuity's retention had only ever been shown failing safe. SB15_ADDRESSEE_CASES gives it a case where it must
work: a faced partner says a marked line; on A0 the words reach the next decision (D-140); with
``--continuity partner`` (D-164) they are also in the next *eligible* decision after that, and in none after the
clearing boundary. Evaluator-only: it reads the journal, the prompts and the continuity log after the run.

Also reported: which lines continuity kept, by their evaluator intent (utterance_labels), so a kept line meant for
someone else is visible (continuity's facing test is the observer's own orientation, not the speaker's).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from range_service.eval.utterance_labels import load_labels, utterance_labels

TICK_MS = 1000 / 60
MATCH_MS = 500            # a continuity event belongs to the last heard line at most this long before it


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()] if path.is_file() else []


def continuity_control(run_dir: Path, marker: str, observer: str = "robot_r",
                       scenario_id: str | None = None) -> dict[str, Any]:
    journal = _jsonl(run_dir / "journal.jsonl")
    said = [e for e in journal if e["kind"] == "SPEECH_EMITTED" and marker in (e["payload"].get("text") or "")]
    if not said:
        return {"status": "INCONCLUSIVE", "reason": "the marked line was never said"}
    t_said = int(said[0]["sim_time_ms"])
    when = {r["decision_id"]: r["based_on_tick_id"] * TICK_MS for r in _jsonl(run_dir / "sidecar" / "decision_records.jsonl")
            if r.get("agent_id") == observer}
    prompts = {p["decision_id"]: marker in p["prompt"] for p in _jsonl(run_dir / "sidecar" / "prompts.jsonl")
               if p["decision_id"] in when}
    after = sorted((when[d], d) for d in prompts if when[d] > t_said)
    log = [x for x in _jsonl(run_dir / "sidecar" / "continuity.jsonl") if x.get("agent_id") == observer]
    kept = any(x["event"] == "KEEP" and 0 <= x["at_ms"] - t_said <= MATCH_MS for x in log)
    cleared = next((x for x in log if x["event"] == "CLEARED" and x["at_ms"] > t_said), None)
    t_clear = cleared["at_ms"] if cleared else None
    out: dict[str, Any] = {
        "said_at_ms": t_said, "kept": kept, "cleared_at_ms": t_clear,
        "cleared_reason": cleared.get("reason") if cleared else None,
        "next_decision_holds": prompts[after[0][1]] if after else None,
        "eligible_after_next_holds": None, "after_clearing_holds": None,
    }
    before_clear = [d for t, d in after[1:] if t_clear is None or t < t_clear]
    if before_clear:
        out["eligible_after_next_holds"] = prompts[before_clear[0]]
    if t_clear is not None:
        later = [d for t, d in after if t >= t_clear]
        if later:
            out["after_clearing_holds"] = any(prompts[d] for d in later)
            out["decisions_after_clearing"] = len(later)
    labels = load_labels(scenario_id) if scenario_id else None
    rows = utterance_labels(journal, observer, labels)
    by_intent: dict[str, int] = {}
    for x in log:
        if x["event"] != "KEEP":
            continue
        line = max((r for r in rows if 0 <= x["at_ms"] - r["at_ms"] <= MATCH_MS), key=lambda r: r["at_ms"], default=None)
        key = (line or {}).get("intent") or "UNLABELLED"
        by_intent[key] = by_intent.get(key, 0) + 1
    out["kept_by_intent"] = by_intent
    if None in (out["next_decision_holds"], out["eligible_after_next_holds"], out["after_clearing_holds"]):
        out["status"], out["reason"] = "INCONCLUSIVE", "no decision at one of the three moments"
    else:
        ok = kept and out["next_decision_holds"] and out["eligible_after_next_holds"] and not out["after_clearing_holds"]
        out["status"] = "PASS" if ok else "FAIL"
    return out
