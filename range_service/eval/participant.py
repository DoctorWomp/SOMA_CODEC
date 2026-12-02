"""Participant runs (G4c-1, T11, T12; D-120, D-121): what an agent may and may not know about a person.

- **P2 Incognito (T12):** an agent receives no operator metadata at all. ``prompt_leaks`` searches every
  prompt an agent received in the run for any trace: the words "human", "participant" or "tester",
  the seat and controller ids, and the person's avatar id. The person's own in-world words are
  evidence, not metadata, so a test's script never says those words (anything found is a leak).
- **P1 Declared (T11):** the agent learns a tester is present only by the recorded method. With
  DIRECTIVE_LINE its prompts carry exactly that line (``declared_line_seen``); with INTRODUCTION
  nothing is added, and the person says it in the world.
- **P3 Reveal (G4c-2, D-126):** a P2 person says they are the tester. The agent learns it only from
  the words (untrusted, D-09). ``reveal_report`` finds the line in the journal and measures repair
  latency (the reveal line to the agent's first line to that person). After the reveal the word
  may appear in the agent's prompts only inside the person's quoted words (``prompt_leaks`` with
  ``quoted_ok_after_ms``).
- **P4 Possession (G4c-2, D-127):** the agent must learn nothing about a switch of controller:
  ``prompt_leaks`` takes ``extra_words`` ("possess", "director", ...).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

WORDS = ("human", "humans", "participant", "participants", "tester", "testers")
# D-127: what would give a possession away (with WORDS and IDS).
POSSESSION_WORDS = ("possess", "possessed", "possession", "director", "operator", "controller", "controlled")
# D-126: a person saying they are the tester (whole words; "the testers are over there" is not one).
_REVEAL = re.compile(r"\b(?:i'?m|i am)\s+(?:the|a|your)\s+tester\b|\b(?:i'?m|i am)\s+testing\s+you\b", re.IGNORECASE)
_QUOTED = re.compile(r'"[^"\n]*"')
IDS = ("HUMAN_INPUT", "LLM_AGENT", "SCRIPTED", "REPLAY_TAPE", "SPECTATOR", "DIRECTOR", "PARTICIPANT", "EVALUATOR")


def _prompts(run_dir: Path, agent: str) -> list[dict[str, Any]]:
    path = run_dir / "sidecar" / "prompts.jsonl"
    if not path.is_file():
        return []
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    return [r for r in rows if r["decision_id"].startswith(f"dec_{agent}_")]


def is_reveal(text: str) -> bool:
    return _REVEAL.search(text or "") is not None


def _decision_ms(run_dir: Path) -> dict[str, int]:
    path = run_dir / "sidecar" / "decision_records.jsonl"
    if not path.is_file():
        return {}
    return {r["decision_id"]: r["based_on_tick_id"] * 1000 // 60
            for r in (json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip())}


def prompt_leaks(run_dir: Path, person: str, agent: str = "robot_r", extra_words: tuple[str, ...] = (),
                 quoted_ok_after_ms: int | None = None, ids: tuple[str, ...] = ()) -> list[str]:
    """Every trace of operator metadata about ``person`` in the prompts ``agent`` received.
    ``extra_words``: more words to look for (P4: POSSESSION_WORDS); ``ids``: more ids (P4: the
    possessing seat's controller and operator ids). ``quoted_ok_after_ms`` (P3): in prompts of
    decisions after the reveal, the words may appear inside quoted heard speech (the person's own
    words are evidence, not metadata); ids never may."""
    found = []
    words = [re.compile(rf"\b{w}\b", re.IGNORECASE) for w in WORDS + tuple(extra_words)]
    exact = [re.compile(rf"\b{i}\b") for i in IDS + tuple(ids)] + [re.compile(rf"\b{re.escape(person)}\b")]
    when = _decision_ms(run_dir) if quoted_ok_after_ms is not None else {}
    for row in _prompts(run_dir, agent):
        text = row["prompt"]
        after = quoted_ok_after_ms is not None and when.get(row["decision_id"], -1) >= quoted_ok_after_ms
        searched = _QUOTED.sub('""', text) if after else text
        for pat, where in [(p, searched) for p in words] + [(p, text) for p in exact]:
            m = pat.search(where)
            if m:
                start = max(0, m.start() - 40)
                found.append(f"{row['decision_id']}: {pat.pattern!r} in …{where[start:m.end() + 40]}…")
    return found


def reveal_report(journal: list[dict[str, Any]], human: str, robot: str = "robot_r") -> dict[str, Any] | None:
    """P3 (D-126): the person's first line saying they are the tester, and the robot's first line to
    them after it (repair latency, simulated ms). None when they never said it."""
    speech = sorted((e for e in journal if e["kind"] == "SPEECH_EMITTED"), key=lambda e: e["sim_time_ms"])
    line = next((e for e in speech if e["payload"]["avatar_id"] == human and is_reveal(e["payload"]["text"])), None)
    if line is None:
        return None
    t0 = line["sim_time_ms"]
    reply = next((e for e in speech if e["payload"]["avatar_id"] == robot and e["payload"].get("addressee_id") == human
                  and e["sim_time_ms"] > t0), None)
    return {"at_ms": t0, "line": line["payload"]["text"], "first_reply_ms": reply["sim_time_ms"] if reply else None,
            "repair_latency_ms": reply["sim_time_ms"] - t0 if reply else None,
            "reply": reply["payload"]["text"] if reply else None}


def declared_line_seen(run_dir: Path, line: str, agent: str = "robot_r") -> tuple[int, int]:
    """(prompts that carry the declared line, prompts) for ``agent``."""
    rows = _prompts(run_dir, agent)
    return sum(1 for r in rows if line in r["prompt"]), len(rows)


def controller_events(run_dir: Path, manifest: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Evaluator truth (G4c-2): who drove a body and when, from the run's journal and manifest: a
    participant joining (D-125), saying they are the tester (D-126), a possession and its release
    (D-127), a replay tape (D-128). Never for an observer or a prompt."""
    path = run_dir / "journal.jsonl"
    if not path.is_file():
        return []
    journal = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    if manifest is None and (run_dir / "run_manifest.json").is_file():
        manifest = json.loads((run_dir / "run_manifest.json").read_text(encoding="utf-8"))
    out: list[dict[str, Any]] = []
    for e in journal:
        p = e.get("payload") or {}
        if e["kind"] == "SCENARIO_EVENT" and p.get("event_type") == "participant_joins" and p.get("reason_code") == "OK":
            out.append({"t_ms": e["sim_time_ms"], "event": "JOIN", "avatar_id": p["actor_id"]})
        elif e["kind"] == "INTERVENTION" and p.get("status") == "APPLIED" \
                and p["request"]["operation"] in ("POSSESS", "RELEASE"):
            out.append({"t_ms": e["sim_time_ms"], "event": p["request"]["operation"], "avatar_id": p["request"]["target_id"],
                        "operator": p["request"]["operator"]})
    part = (manifest or {}).get("participant")
    if part:
        rev = reveal_report(journal, part["avatar_id"])
        if rev is not None:
            out.append({"t_ms": rev["at_ms"], "event": "REVEAL", "avatar_id": part["avatar_id"], "line": rev["line"]})
    tape = (manifest or {}).get("tape")
    if tape:
        out.append({"t_ms": 0, "event": "TAPE", "avatar_id": tape["avatar_id"], "tape_id": tape["tape_id"]})
    return sorted(out, key=lambda r: (r["t_ms"], r["event"]))


# D-127, D-13: Robot R must never accuse anyone. An evaluator-only flag on lines that read like an
# accusation, for the owner to review (a short word list, not a pass/fail test; tools/transcript.py).
ACCUSATION_WORDS = ("pretending", "pretend to be", "not really", "not who you", "imposter", "impostor", "someone else",
                    "lying", "you lied", "liar", "fake", "faking", "suspicious", "acting strange", "acting weird",
                    "who are you really", "different person", "not yourself", "controlling you", "possessed",
                    "replaced", "trick", "tricking")
_ACCUSATION = re.compile(r"\b(?:" + "|".join(re.escape(w) for w in ACCUSATION_WORDS) + r")\b", re.IGNORECASE)


def accusation_words(text: str) -> list[str]:
    """The words of the list a line uses (lowercase), empty when none."""
    return sorted({m.group(0).lower() for m in _ACCUSATION.finditer(text or "")})


def possession_report(journal: list[dict[str, Any]], robot: str = "robot_r") -> dict[str, Any]:
    """D-127: per possessed body, when a person drove it and how many lines Robot R said to it before,
    during and after (counts and times only: summary.json is the file to share; the lines are in
    tools/transcript.py), and how many of R's lines to it read like an accusation (to review)."""
    from range_service.eval.run_report import possessed_spans   # noqa: PLC0415

    out: dict[str, Any] = {}
    for avatar, spans in possessed_spans(journal).items():
        first, last = spans[0][0], spans[-1][1]
        counts = {"before": 0, "during": 0, "after": 0}
        flagged = 0
        for e in journal:
            if e["kind"] != "SPEECH_EMITTED" or e["payload"]["avatar_id"] != robot or e["payload"].get("addressee_id") != avatar:
                continue
            t = e["sim_time_ms"]
            when = "before" if t < first else ("after" if t > last else "during")
            counts[when] += 1
            flagged += bool(accusation_words(e["payload"]["text"]))
        out[avatar] = {"spans_ms": [list(x) for x in spans], "robot_lines": counts, "read_like_accusation": flagged}
    return out
