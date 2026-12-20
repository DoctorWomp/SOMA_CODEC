"""Where Robot R's time goes in a live run (G3f, D-75).

Reads a run's ``sidecar/decision_records.jsonl`` (and ``sidecar/delivery.jsonl``) and breaks
Robot R's model calls down by outcome and by cost, so the live bake-off can say *why* a call
missed its deadline instead of only that it did:

- **outcomes**, per call: VALID on the first try, VALID after a repair, TIMEOUT (dropped in the
  scheduler's queue vs at the model), INVALID_OUTPUT by kind (cut off at the output cap, not
  JSON / wrong shape, bad arguments, the FN-1 conversation rule, the activity rules, not repaired
  for lack of time), PROVIDER_ERROR; per decision: how many ended in a fallback and why; answers
  dropped before sending (D-63);
- **cost**, per call: queue, prefill and generation time; prompt tokens (from the server, and the
  assembled context size, which is known even when the call timed out); cached tokens and the
  share of prompt tokens served from the cache; generated tokens and how many hit the output cap;
  how much of the call's time the other model server was also busy (one GPU, Option C).

``split_runs`` separates records that several runs appended to one file (the run-folder bug fixed
in G3f): each agent's decision numbers restart with every run. Only counts, times and token
numbers leave this module: never prompt or answer text.
"""

from __future__ import annotations

from collections import Counter

import json
from pathlib import Path
from typing import Any

ROBOT = "robot_r"


def _jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _num(decision_id: str) -> int:
    tail = decision_id.rsplit("_", 1)[-1]
    return int(tail) if tail.isdigit() else -1


def split_runs(records: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Records of one file, split wherever an agent's decision number does not increase: a later
    run appended to the same file. One run gives one segment."""
    segments: list[list[dict[str, Any]]] = [[]]
    last: dict[str, int] = {}
    for rec in records:
        n = _num(rec.get("decision_id", ""))
        agent = rec.get("agent_id", "?")
        if agent in last and n <= last[agent]:
            segments.append([])
            last = {}
        last[agent] = n
        segments[-1].append(rec)
    return [s for s in segments if s]


def pooled(records: list[dict[str, Any]]) -> bool:
    """True when the file holds more than one run's records."""
    return len(split_runs(records)) > 1


def classify_error(error: str | None) -> str:
    """The kind of an INVALID_OUTPUT call, from the gateway's or the runtime's error text."""
    e = (error or "").lower()
    if "cut off at the" in e:
        return "TRUNCATED"
    if "you are in a conversation with" in e:
        return "FN1_RULE"
    if e.startswith(("activity", '"activity"', '"review_after_s"', '"wake_if"', "each wake condition", "wake condition",
                     "unknown wake condition", '"target_within_m"')) or " needs a target_id" in e:
        return "ACTIVITY_RULE"
    if "not valid json" in e or "must be an object" in e or '"actions" must be' in e or '"reason_summary" must' in e:
        return "FORMAT"
    if e.startswith("action "):
        return "ARGS"
    return "OTHER"


def activity_rule(error: str | None) -> str | None:
    """G3h (D-110): which activity rule an ACTIVITY_RULE error broke (the kind only), else None."""
    if classify_error(error) != "ACTIVITY_RULE":
        return None
    from range_service.agents.activity import rule_of   # noqa: PLC0415

    return rule_of(error)


def _pct(values: list[float], q: float) -> float | None:
    vals = sorted(v for v in values if v is not None)
    return float(vals[min(len(vals) - 1, int(round(q * (len(vals) - 1))))]) if vals else None


def robot_breakdown(records: list[dict[str, Any]], delivery: list[dict[str, Any]] | None = None,
                    agent_id: str = ROBOT, output_cap: int | None = None) -> dict[str, Any]:
    """The breakdown of one agent's model calls over ``records`` (one or several runs)."""
    from range_service.agents.context import OUTPUT_CAPS   # noqa: PLC0415

    cap = output_cap if output_cap is not None else OUTPUT_CAPS["FOCAL"]
    recs = [r for r in records if r.get("agent_id") == agent_id and r.get("model_calls")]
    calls = [c for r in recs for c in r["model_calls"]]
    outcomes = {"VALID_FIRST_TRY": 0, "VALID_AFTER_REPAIR": 0, "TIMEOUT_IN_QUEUE": 0, "TIMEOUT_AT_MODEL": 0,
                "INVALID_OUTPUT": 0, "PROVIDER_ERROR": 0, "OTHER": 0}
    invalid_kinds: dict[str, int] = {}
    not_repaired = 0
    salvaged = 0
    cut = 0                                 # G5a C4 (D-147): answers the engine stopped at the cap ...
    cut_salvaged = 0                        # ... of them, kept by salvage ...
    cut_lost: dict[str, int] = {}           # ... and what each lost: the field salvage dropped, or the whole answer
    # The Windows review (D-169): a cap hit is known before validity, so split it: VALID_INTACT (complete JSON
    # that ended at the cap), VALID_SALVAGED, INVALID, OTHER; WHOLE_ANSWER is lost only when an invalid cut
    # answer's decision then fell back (a failed call followed by a valid repair is one successful decision).
    cut_outcomes = {"VALID_INTACT": 0, "VALID_SALVAGED": 0, "INVALID": 0, "OTHER": 0}
    fell_back = {id(c) for r in recs if r.get("fallback") and r["fallback"].get("reason") != "FN1_HELD"
                 for c in r["model_calls"]}
    activity_rules: dict[str, int] = {}     # G3h (D-110): rule kinds of rejected activities (old runs)
    activity_dropped: dict[str, int] = {}   # ... and of activities dropped with the actions kept
    for c in calls:
        o = c.get("outcome")
        if c.get("salvaged"):
            salvaged += 1                  # G3g (D-86): cut off, its complete actions used (also VALID)
        if c.get("cut_at_cap"):
            cut += 1
            if c.get("salvaged"):
                cut_salvaged += 1
                cut_outcomes["VALID_SALVAGED"] += 1
                for name in c["salvaged"].get("dropped") or ["(between fields)"]:
                    cut_lost[name] = cut_lost.get(name, 0) + 1
            elif o == "VALID":
                cut_outcomes["VALID_INTACT"] += 1          # complete and valid at the cap: nothing lost
            elif o == "INVALID_OUTPUT":
                cut_outcomes["INVALID"] += 1
                if id(c) in fell_back:
                    cut_lost["WHOLE_ANSWER"] = cut_lost.get("WHOLE_ANSWER", 0) + 1
            else:
                cut_outcomes["OTHER"] += 1
        if c.get("activity_dropped"):
            rule = c["activity_dropped"].get("rule", "OTHER")
            activity_dropped[rule] = activity_dropped.get(rule, 0) + 1
        if o == "INVALID_OUTPUT" and activity_rule(c.get("error")):
            rule = activity_rule(c.get("error")) or "OTHER"
            activity_rules[rule] = activity_rules.get(rule, 0) + 1
        if o == "VALID":
            outcomes["VALID_AFTER_REPAIR" if c.get("attempt") == 1 else "VALID_FIRST_TRY"] += 1
        elif o == "TIMEOUT":
            dropped = "dropped before reaching the model" in (c.get("error") or "")
            outcomes["TIMEOUT_IN_QUEUE" if dropped else "TIMEOUT_AT_MODEL"] += 1
        elif o == "INVALID_OUTPUT":
            outcomes["INVALID_OUTPUT"] += 1
            kind = classify_error(c.get("error"))
            invalid_kinds[kind] = invalid_kinds.get(kind, 0) + 1
            if "not repaired:" in (c.get("error") or ""):
                not_repaired += 1
        elif o == "PROVIDER_ERROR":
            outcomes["PROVIDER_ERROR"] += 1
        else:
            outcomes["OTHER"] += 1
    fallbacks: dict[str, int] = {}
    for r in recs:
        if r.get("fallback"):
            reason = r["fallback"].get("reason", "?")
            fallbacks[reason] = fallbacks.get(reason, 0) + 1
    pulse_recs = [r for r in recs if r.get("triggers") == ["PULSE_REVIEW"]]
    t = lambda k: [c["timings"].get(k) for c in calls]   # noqa: E731
    answered = [c for c in calls if c.get("response_text") is not None or c.get("generated_tokens") is not None]
    prompt_tok = [c.get("prompt_tokens") for c in answered if c.get("prompt_tokens") is not None]
    cached_tok = [c.get("cached_tokens") for c in answered if c.get("cached_tokens") is not None]
    gen_tok = [c.get("generated_tokens") for c in answered if c.get("generated_tokens") is not None]
    sum_prompt = sum(c["prompt_tokens"] for c in answered if c.get("prompt_tokens") is not None and c.get("cached_tokens") is not None)
    sum_cached = sum(c["cached_tokens"] for c in answered if c.get("prompt_tokens") is not None and c.get("cached_tokens") is not None)
    ctx = [(r.get("context") or {}).get("total_tokens") for r in recs]
    busy = [c.get("other_server_busy_ms") for c in calls if c.get("other_server_busy_ms") is not None]
    busy_total = [c["timings"]["total_ms"] or 0 for c in calls if c.get("other_server_busy_ms") is not None]
    timeouts = [c for c in calls if c.get("outcome") == "TIMEOUT"]
    t_busy = [c.get("other_server_busy_ms") for c in timeouts if c.get("other_server_busy_ms") is not None]
    t_total = [c["timings"]["total_ms"] or 0 for c in timeouts if c.get("other_server_busy_ms") is not None]
    dropped = [d for d in (delivery or []) if d.get("agent_id") == agent_id and d.get("event") in ("DISCARDED", "DROPPED")]
    dropped_before_send = len(dropped)
    # G3 close-out (owner, 2026-11-23): why each answer was dropped before sending (D-63's relevance
    # check: TARGET_NOT_PERCEIVED, SOMEONE_ELSE_ADDRESSING; or DECISION_DEADLINE_PASSED).
    dropped_by_reason = Counter(str(d.get("reason") or "UNKNOWN") for d in dropped)
    return {
        "calls": len(calls), "decisions": len(recs), "decisions_pulse_review": len(pulse_recs),
        "outcomes": outcomes, "invalid_kinds": dict(sorted(invalid_kinds.items())), "invalid_not_repaired": not_repaired,
        "salvaged": salvaged,
        "cut_at_cap": cut, "cut_salvaged": cut_salvaged, "cut_lost": dict(sorted(cut_lost.items())),
        "cut_outcomes": cut_outcomes,
        # G3h (D-110): held by FN-1 (stayed with the partner) is the right outcome, counted apart.
        "fallbacks": sum(v for k, v in fallbacks.items() if k != "FN1_HELD"),
        "held_by_fn1": fallbacks.get("FN1_HELD", 0),
        "activity_rules_rejected": dict(sorted(activity_rules.items())),
        "activity_dropped": dict(sorted(activity_dropped.items())),
        "fallbacks_by_reason": dict(sorted(fallbacks.items())),
        "timeouts_on_pulse_reviews": sum(1 for r in pulse_recs for c in r["model_calls"] if c.get("outcome") == "TIMEOUT"),
        "dropped_before_send": dropped_before_send,
        "dropped_before_send_by_reason": dict(sorted(dropped_by_reason.items())),
        "queue_ms_p50": _pct(t("queue_ms"), 0.5), "queue_ms_p95": _pct(t("queue_ms"), 0.95),
        "prefill_ms_p50": _pct(t("prefill_ms"), 0.5), "prefill_ms_p95": _pct(t("prefill_ms"), 0.95),
        "generation_ms_p50": _pct(t("generation_ms"), 0.5), "generation_ms_p95": _pct(t("generation_ms"), 0.95),
        "total_ms_p50": _pct(t("total_ms"), 0.5), "total_ms_p95": _pct(t("total_ms"), 0.95),
        "prompt_tokens_p50": _pct(prompt_tok, 0.5), "prompt_tokens_p95": _pct(prompt_tok, 0.95),
        "context_tokens_p50": _pct(ctx, 0.5), "context_tokens_p95": _pct(ctx, 0.95),
        "cached_tokens_p50": _pct(cached_tok, 0.5),
        "cache_share": round(sum_cached / sum_prompt, 2) if sum_prompt else None,
        "generated_tokens_p50": _pct(gen_tok, 0.5), "generated_tokens_p95": _pct(gen_tok, 0.95),
        "generated_tokens_max": max(gen_tok) if gen_tok else None,
        "at_output_cap": sum(1 for g in gen_tok if g >= cap), "output_cap": cap,
        "other_server_busy_share": round(sum(busy) / sum(busy_total), 2) if busy and sum(busy_total) else None,
        "other_server_busy_share_timeouts": round(sum(t_busy) / sum(t_total), 2) if t_busy and sum(t_total) else None,
    }


TRIGGER_CLASSES = (("ADDRESSED_SPEECH", "addressed"), ("SPEECH", "speech"), ("PARTNER", "partner"),
                   ("PULSE_REVIEW", "pulse_review"), ("WAKE", "wake"), ("RESULT", "result"))
DEADLINE_STEPS_MS = (2000, 3000, 4000, 6000)


def trigger_class(triggers: list[str] | None) -> str:
    """One category per decision, from its first trigger: addressed speech, other speech, the partner (left,
    arrived), a pulse review, a wake, an action result, or other."""
    first = (triggers or ["OTHER"])[0]
    return next((name for key, name in TRIGGER_CLASSES if key in first), "other")


def _stream_fields(s: dict[str, Any]) -> tuple[int | None, int]:
    """(first content ms, content chunks) from a call's stream block; older 2b records named them first_token_ms
    and tokens."""
    first = s.get("first_content_ms", s.get("first_token_ms"))
    return first, int(s.get("content_chunks", s.get("tokens")) or 0)


def inference_diagnosis(records: list[dict[str, Any]], agent_id: str = ROBOT) -> dict[str, Any]:
    """Sprint 2b (measurement only; S2c corrections from the S2b Windows review): where the time went in an
    agent's model calls.

    - **timeouts by what was seen**: a timed-out streamed call with no content yet (NO_CONTENT_YET: prompt
      processing, waiting in the server and buffered output cannot be told apart from this alone), one whose
      content had started (CONTENT_STARTED); without streaming the kind is UNKNOWN. Queue drops are apart;
    - **first content**: time to the first non-empty content delta (from the provider's start, after the queue),
      for completed and timed-out calls; content chunks before a timeout. Chunks are not tokens: where the server
      reported its own count on completed calls, ``server_tokens_minus_chunks`` gives the difference;
    - **by trigger**: per decision category, the decisions, the fallbacks, and the share completed within 2, 3, 4
      and 6 s counting the repair (the time is every call up to and including the valid one; the review found the
      first-attempt curve missed repaired answers), with the first-attempt curve beside it. Decisions held on
      purpose (FN1_HELD) are counted apart, outside both curves."""
    recs = [r for r in records if r.get("agent_id") == agent_id and r.get("model_calls")]
    kinds = {"NO_CONTENT_YET": 0, "CONTENT_STARTED": 0, "UNKNOWN": 0}
    first_done, first_cut, chunks_cut, extra_tokens = [], [], [], []
    streamed = 0
    by: dict[str, dict[str, Any]] = {}
    for r in recs:
        calls = r["model_calls"]
        cls = trigger_class(r.get("triggers"))
        row = by.setdefault(cls, {"decisions": 0, "fallbacks": 0, "held": 0, "_done_ms": [], "_first_ms": []})
        held = bool(r.get("fallback")) and r["fallback"].get("reason") == "FN1_HELD"
        if held:
            row["held"] += 1
        else:
            row["decisions"] += 1
            if r.get("fallback"):
                row["fallbacks"] += 1
            if calls[0].get("outcome") == "VALID":
                row["_first_ms"].append((calls[0].get("timings") or {}).get("total_ms"))
            spent = 0
            for c in calls:
                spent += (c.get("timings") or {}).get("total_ms") or 0
                if c.get("outcome") == "VALID":
                    row["_done_ms"].append(spent)
                    break
        for c in calls:
            s = c.get("stream")
            if s is None:
                if c.get("outcome") == "TIMEOUT" and "dropped before reaching the model" not in str(c.get("error")):
                    kinds["UNKNOWN"] += 1
                continue
            streamed += 1
            first, chunks = _stream_fields(s)
            if c.get("outcome") == "TIMEOUT" and "dropped before reaching the model" not in str(c.get("error")):
                if chunks:
                    kinds["CONTENT_STARTED"] += 1
                    chunks_cut.append(chunks)
                    if first is not None:
                        first_cut.append(first)
                else:
                    kinds["NO_CONTENT_YET"] += 1
            elif first is not None:
                first_done.append(first)
                server = s.get("server_tokens", c.get("generated_tokens") if c.get("outcome") == "VALID" else None)
                if isinstance(server, int) and chunks:
                    extra_tokens.append(server - chunks)
    for row in by.values():
        n = row["decisions"]
        for key, name in (("_done_ms", "completed_by_ms"), ("_first_ms", "first_attempt_by_ms")):
            done = [t for t in row.pop(key) if t is not None]
            row[name] = {str(d): sum(1 for t in done if t <= d) / n for d in DEADLINE_STEPS_MS} if n else {}
    return {"calls_streamed": streamed, "timeouts_by_kind": kinds,
            "first_content_ms": {"completed_p50": _pct(first_done, 0.5), "completed_p95": _pct(first_done, 0.95),
                                 "timed_out_p50": _pct(first_cut, 0.5)},
            "content_chunks_before_timeout": {"n": len(chunks_cut), "p50": _pct(chunks_cut, 0.5),
                                              "max": max(chunks_cut) if chunks_cut else None},
            "server_tokens_minus_chunks": {"n": len(extra_tokens), "p50": _pct(extra_tokens, 0.5),
                                           "min": min(extra_tokens) if extra_tokens else None,
                                           "max": max(extra_tokens) if extra_tokens else None},
            "by_trigger": dict(sorted(by.items()))}


USEFUL_BY_MS = 4000


def useful_replies(records: list[dict[str, Any]], actions: dict[str, str], agent_id: str = ROBOT,
                   by_ms: int = USEFUL_BY_MS) -> dict[str, Any]:
    """S2c (the Sprint 2c Windows review: a faster, incomplete answer must not pass as success): of the agent's
    decisions on addressed speech (FN1 holds apart), how many produced a useful reply: no fallback, a SPEAK among
    its executed requests (``actions``: action_request_id to action, from sidecar_sent.jsonl), and done within
    ``by_ms`` counting the repair. Beside it, what the budget cost: answers cut at the cap, salvaged (their actions
    used, something lost), repaired, and fallbacks."""
    rows = [r for r in records if r.get("agent_id") == agent_id and r.get("model_calls")
            and trigger_class(r.get("triggers")) == "addressed"
            and not (r.get("fallback") and r["fallback"].get("reason") == "FN1_HELD")]
    useful = 0
    counts = {"cut_at_cap": 0, "salvaged": 0, "repaired": 0, "fallback": 0, "no_speech": 0, "late": 0}
    for r in rows:
        calls = r["model_calls"]
        spent, done = 0, None
        for c in calls:
            spent += (c.get("timings") or {}).get("total_ms") or 0
            if c.get("outcome") == "VALID":
                done = spent
                break
        counts["cut_at_cap"] += any(c.get("cut_at_cap") for c in calls)
        counts["salvaged"] += any(c.get("salvaged") for c in calls)
        counts["repaired"] += len(calls) > 1
        speaks = any(actions.get(rid) == "SPEAK" for rid in r.get("action_request_ids") or [])
        if r.get("fallback"):
            counts["fallback"] += 1
        elif not speaks:
            counts["no_speech"] += 1
        elif done is None or done > by_ms:
            counts["late"] += 1
        else:
            useful += 1
    return {"addressed_decisions": len(rows), "useful_by_ms": by_ms, "useful": useful,
            "useful_share": useful / len(rows) if rows else None, **counts}


def sent_actions(folder: Any) -> dict[str, str]:
    """action_request_id to action, from a run folder's sidecar_sent.jsonl."""
    from pathlib import Path   # noqa: PLC0415
    out = {}
    for env in _jsonl(Path(folder) / "sidecar" / "sidecar_sent.jsonl"):
        p = env.get("payload") or {}
        if env.get("type") == "agent.action_request" and p.get("action_request_id"):
            out[p["action_request_id"]] = p.get("action")
    return out


CENSOR_TIMEOUT_PERCENT = 5   # S2-5: above this share of timeouts a p95 is the deadline, not a latency


def timeouts_censor(timeouts: int | None, calls: int | None) -> bool:
    """S2-5 on the raw counts (never a rounded share): more than 5% of calls timed out."""
    return bool(calls) and (timeouts or 0) * 100 > calls * CENSOR_TIMEOUT_PERCENT


def npc_breakdown(records: list[dict[str, Any]], deadlines_ms: dict[str, int] | None = None,
                  agent_id: str = ROBOT) -> dict[str, Any]:
    """G4d (B2): the NPCs' model calls by tier (everyone but ``agent_id``): calls, timeouts and their
    share, total p50/p95 ms, against each tier's deadline (C2 6000 ms, C1 3000 ms by default). Counts only."""
    from range_service.agents.inference import load_inference   # noqa: PLC0415

    if deadlines_ms is None:
        try:
            deadlines_ms = {t: s["deadline_ms"] for t, s in load_inference()["tiers"].items()}
        except Exception:   # noqa: BLE001 - a report only
            deadlines_ms = {}
    out: dict[str, Any] = {}
    for r in records:
        if r.get("agent_id") == agent_id or not r.get("model_calls"):
            continue
        tier = str(r.get("tier", "?"))
        row = out.setdefault(tier, {"calls": 0, "timeouts": 0, "_t": []})
        for c in r["model_calls"]:
            row["calls"] += 1
            row["timeouts"] += c.get("outcome") == "TIMEOUT"
            row["_t"].append((c.get("timings") or {}).get("total_ms"))
    for tier, row in out.items():
        t = row.pop("_t")
        # S2c (the Sprint 2c Windows review: C1's p95 printed as 2,996 ms with 40% of its calls timed out): a tier
        # with more than 5% timeouts, on the raw counts, has no p95; it is censored at its deadline (S2-5).
        censored = timeouts_censor(row["timeouts"], row["calls"])
        row.update(timeout_share=row["timeouts"] / row["calls"] if row["calls"] else None, p95_censored=censored,
                   total_ms_p50=_pct(t, 0.5), total_ms_p95=None if censored else _pct(t, 0.95),
                   deadline_ms=deadlines_ms.get(tier))
    return dict(sorted(out.items()))


def diagnose_folder(run_dir: Path, agent_id: str = ROBOT) -> list[dict[str, Any]]:
    """One breakdown per run found in a run folder (several if runs were appended to it)."""
    records = _jsonl(run_dir / "sidecar" / "decision_records.jsonl")
    delivery = _jsonl(run_dir / "sidecar" / "delivery.jsonl")
    segments = split_runs(records)
    out = []
    for k, seg in enumerate(segments, start=1):
        row = robot_breakdown(seg, delivery if len(segments) == 1 else None, agent_id)
        row.update({"run_dir": run_dir.name, "segment": k, "segments": len(segments),
                    "npc_calls": sum(len(r["model_calls"]) for r in seg if r.get("agent_id") != agent_id),
                    "npc_timeouts": sum(1 for r in seg if r.get("agent_id") != agent_id
                                        for c in r["model_calls"] if c.get("outcome") == "TIMEOUT")})
        out.append(row)
    return out
