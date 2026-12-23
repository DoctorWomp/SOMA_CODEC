"""Did Robot R answer the person in the possessed body, and did the body's own agent keep the line? (D-200)

EVALUATOR-LEVEL. Read from a finished run's files; no agent, prompt or body sees any of it. Three questions, apart:

1. **The reply** (``reply``): question said -> delivered to Robot R -> a line *decided on that delivery or a later one* ->
   accepted by the world -> begun while the body is still possessed. A line that only happened to fall in the span, a request
   still pending, and one refused as stale are listed with the reason they do not count.
2. **Acquisition** (``acquired``): at the handover the world's release record holds the line, and the agent took it into its own
   memory. It needs no later decision, so it is always tested.
3. **Prompt inclusion** (``inclusion``): in a later decision that *should* show the line, is it there word for word? Whether a
   decision should is settled from its inputs before the prompt is opened. None eligible: ``NOT_TESTED``, never a pass.

``timeline`` puts it together as typed values: ids, times, ticks and codes, never words.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from range_service.agents.working_set import CONVERSATION_KEEP

FIXED_RELEASE_MS = 7000          # the original script handed the body back 7 s after taking it (27 s to 34 s)
QUALIFIES = "QUALIFIES"


def _ms(tick: float) -> int:
    return int(tick) * 1000 // 60


def _rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()] if path.is_file() else []


def reply(journal: list[dict[str, Any]], body: str, span: tuple[int, int], robot: str = "robot_r",
          expected: str | None = None) -> dict[str, Any]:
    """The causal chain from the person's line to Robot R's answer. ``expected``: a word the answer must hold (a scripted
    responder's answer is known, so an unrelated line cannot pass). ``verdict``: ANSWERED, ANSWERED_LATE (after the original
    fixed release, still possessed), or NOT_ANSWERED with every candidate line's reason."""
    start, end = span
    out: dict[str, Any] = {"takeover_ms": start, "release_ms": end, "fixed_release_ms": start + FIXED_RELEASE_MS, "question": None,
                           "delivered": None, "candidates": [], "verdict": "NOT_ANSWERED", "reply_ms": None}
    resolved = [e for e in journal if e["kind"] == "ACTION_RESOLVED"]
    said = {e["payload"].get("event_id"): e for e in journal if e["kind"] == "SPEECH_EMITTED"}
    asked = next((e for e in reversed(resolved) if e["actor_id"] == body and e["payload"]["request"].get("action") == "SPEAK"
                  and e["payload"]["result"].get("accepted") and start <= e["sim_time_ms"] <= end), None)
    if asked is None:
        return out
    question = (asked["payload"]["result"].get("resulting_event_ids") or [None])[0]
    out["question"] = {"event_id": question, "at_ms": asked["sim_time_ms"], "tick": asked["tick_id"]}
    heard = next((e for e in journal if e["kind"] == "OBSERVATION_DELIVERED" and e["actor_id"] == robot and question is not None
                  and any(o.get("event_id") == question and o.get("kind") == "AUDIO_SPEECH" for o in e["payload"].get("observations", []))), None)
    if heard is None:
        return out
    basis = int(heard["payload"]["based_on_tick_id"])
    out["delivered"] = {"at_ms": heard["sim_time_ms"], "tick": basis}
    for e in resolved:
        req, res = e["payload"]["request"], e["payload"]["result"]
        if e["actor_id"] != robot or req.get("action") != "SPEAK" or e["sim_time_ms"] < asked["sim_time_ms"]:
            continue
        line = said.get((res.get("resulting_event_ids") or [None])[0])
        based = int(req.get("based_on_tick_id") or 0)
        why = (str(res.get("reason_code")) if not res.get("accepted") else
               "DECIDED_BEFORE_IT_WAS_HEARD" if based < basis else
               "NO_SPEECH_BEGAN" if line is None or line["actor_id"] != robot else
               "TO_SOMEBODY_ELSE" if line["payload"].get("addressee_id") != body else
               "OUT_OF_ORDER" if line["seq"] <= heard["seq"] else
               "AFTER_THE_RELEASE" if line["sim_time_ms"] > end else
               "NOT_THE_EXPECTED_ANSWER" if expected is not None and expected.lower() not in line["payload"].get("text", "").lower() else
               QUALIFIES)
        out["candidates"].append({"request_id": req.get("action_request_id"), "based_on_tick": based, "resolved_tick": e["tick_id"],
                                  "evidence_age_ticks": e["tick_id"] - based, "onset_ms": line["sim_time_ms"] if line else None, "why": why})
        if why == QUALIFIES and out["reply_ms"] is None:
            out["reply_ms"] = line["sim_time_ms"]
            out["verdict"] = "ANSWERED" if line["sim_time_ms"] <= out["fixed_release_ms"] else "ANSWERED_LATE"
    return out


def acquired(journal: list[dict[str, Any]], memory: list[dict[str, Any]], body: str, text: str) -> dict[str, Any]:
    """At the handover: does the world's record hold the line, and did the agent take it into its own memory?"""
    release = next((e for e in reversed(journal) if e["kind"] == "INTERVENTION" and e["payload"]["status"] == "APPLIED"
                    and e["payload"]["request"]["operation"] == "RELEASE" and e["payload"]["request"]["target_id"] == body), None)
    try:
        span = json.loads((release or {})["payload"]["intervention"]["before"])
    except (KeyError, TypeError, ValueError):
        span = {}
    handed = [a for a in span.get("accepted", []) if a.get("action") == "SPEAK" and (a.get("args") or {}).get("text") == text]
    kept = [m for m in memory if m.get("source_class") == "SELF" and handed and m.get("observed_at_ms") == int(handed[0]["t_ms"])
            and text[:80] in m["content"]["text"]]
    return {"handed_over": bool(handed), "remembered": bool(kept)}


def _turns_seen(journal: list[dict[str, Any]], body: str, asked_ms: int, release_ms: int, by_ms: int) -> int:
    """Turns the body's agent may have added after the line: what it was delivered once it had the body back, and what the body
    said. An upper bound (a line may be to nobody, or not kept), so it can only make a decision ineligible, never eligible."""
    heard = {o.get("event_id") for e in journal if e["kind"] == "OBSERVATION_DELIVERED" and e["actor_id"] == body
             and release_ms <= e["sim_time_ms"] <= by_ms for o in e["payload"].get("observations", []) if o.get("kind") == "AUDIO_SPEECH"}
    own = {e["payload"].get("event_id") for e in journal if e["kind"] == "SPEECH_EMITTED" and e["actor_id"] == body
           and asked_ms < e["sim_time_ms"] <= by_ms}
    return len(heard | own)


def inclusion(journal: list[dict[str, Any]], records: list[dict[str, Any]], prompts: dict[str, str], body: str, text: str,
              asked_ms: int, release_ms: int) -> dict[str, Any]:
    """PRESENT, MISSING, NOT_TESTED or INTEGRITY. A C1 prompt shows only the latest turn; a C2 one the turns that fit, at most
    ``CONVERSATION_KEEP``. Every later decision is listed with why it was or was not eligible."""
    rows, status = [], "NOT_TESTED"
    for r in records:
        at = _ms(r["based_on_tick_id"])
        if r["agent_id"] != body or not r.get("model_calls") or at <= release_ms:
            continue
        since = _turns_seen(journal, body, asked_ms, release_ms, at)
        cut = next((s.get("cut_items") for s in (r.get("context") or {}).get("sections", []) if s.get("section") == "CONVERSATION"), None)
        tier = r.get("tier")
        why = ("NO_CONTEXT_RECORD" if cut is None else
               "C1_SHOWS_ONLY_THE_LATEST_TURN" if tier == "C1" and since else
               "TOO_MANY_TURNS_SINCE" if since >= CONVERSATION_KEEP else
               "CUT_TO_FIT_THE_BUDGET" if tier != "C1" and cut else
               "ELIGIBLE")
        row = {"decision_id": r["decision_id"], "at_ms": at, "tier": tier, "turns_since": since, "why": why, "line": None}
        prompt = prompts.get(r["decision_id"])
        if prompt is None or why == "NO_CONTEXT_RECORD":
            row["line"] = "NO_PROMPT_RECORD" if prompt is None else None
            status = "INTEGRITY"
        elif why == "ELIGIBLE":
            row["line"] = "PRESENT" if text in prompt else "MISSING"
            if status != "INTEGRITY":
                status = "MISSING" if "MISSING" in (status, row["line"]) else "PRESENT"
        rows.append(row)
    return {"status": status, "eligible": sum(x["why"] == "ELIGIBLE" for x in rows), "decisions": rows}


def read_run(run_dir: Path, body: str, robot: str = "robot_r", expected: str | None = None) -> dict[str, Any]:
    """All three, from a run folder. Typed values only: this is what a failed check keeps and CI uploads."""
    from range_service.eval.run_report import possessed_spans   # noqa: PLC0415
    from range_service.eval.runner import read_journal   # noqa: PLC0415

    journal = read_journal(run_dir / "journal.jsonl")
    spans = possessed_spans(journal).get(body)
    if not spans:
        return {"error": "NOT_POSSESSED"}
    chain = reply(journal, body, spans[0], robot, expected)
    out: dict[str, Any] = {"reply": chain, "wave_ms": next(
        (e["sim_time_ms"] for e in journal if e["kind"] == "ACTION_RESOLVED" and e["actor_id"] == body and e["payload"]["result"].get("accepted")
         and e["payload"]["request"].get("action") == "GESTURE" and spans[0][0] <= e["sim_time_ms"] <= spans[0][1]), None),
        "next_own_line_ms": next((e["sim_time_ms"] for e in journal if e["kind"] == "SPEECH_EMITTED" and e["actor_id"] == body
                                  and e["sim_time_ms"] > spans[0][1]), None)}
    records = _rows(run_dir / "sidecar" / "decision_records.jsonl")
    if chain["question"] is not None:
        text = next(e["payload"]["text"] for e in journal if e["kind"] == "SPEECH_EMITTED"
                    and e["payload"].get("event_id") == chain["question"]["event_id"])
        path = run_dir / "sidecar" / "agent_memory.json"
        memory = json.loads(path.read_text(encoding="utf-8")).get(body, []) if path.is_file() else []
        prompts = {p["decision_id"]: p["prompt"] for p in _rows(run_dir / "sidecar" / "prompts.jsonl")}
        out["acquired"] = acquired(journal, memory, body, text)
        out["inclusion"] = inclusion(journal, records, prompts, body, text, chain["question"]["at_ms"], spans[0][1])
    out["robot_decisions"] = [
        {"decision_id": r["decision_id"], "at_ms": _ms(r["based_on_tick_id"]), "fallback": (r.get("fallback") or {}).get("reason")
         if isinstance(r.get("fallback"), dict) else r.get("fallback"),
         "calls": [{"outcome": c.get("outcome"), "queue_ms": (c.get("timings") or {}).get("queue_ms"),
                    "total_ms": (c.get("timings") or {}).get("total_ms")} for c in r.get("model_calls") or []]}
        for r in records if r["agent_id"] == robot and spans[0][0] - 3000 <= _ms(r["based_on_tick_id"]) <= spans[0][1] + 4000]
    path = run_dir / "summary.json"
    integrity = (json.loads(path.read_text(encoding="utf-8")).get("integrity") or {}) if path.is_file() else {}
    out["integrity_valid"] = integrity.get("valid")
    # How far behind the sidecar was, per packet as it arrived: not the same as a call's own time in a queue.
    out["packet_age_ms"] = {a: x.get("packet_age_ms") for a, x in (integrity.get("agents") or {}).items()}
    return out
