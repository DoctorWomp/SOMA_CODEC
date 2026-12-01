"""Participant runs (G4c-1, T11, T12; D-120, D-121): what an agent may and may not know about a person.

- **P2 Incognito (T12):** an agent receives no operator metadata at all. ``prompt_leaks`` searches every
  prompt an agent received in the run for any trace: the words "human", "participant" or "tester",
  the seat and controller ids, and the person's avatar id. The person's own in-world words are
  evidence, not metadata, so a test's script never says those words (anything found is a leak).
- **P1 Declared (T11):** the agent learns a tester is present only by the recorded method. With
  DIRECTIVE_LINE its prompts carry exactly that line (``declared_line_seen``); with INTRODUCTION
  nothing is added, and the person says it in the world.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

WORDS = ("human", "humans", "participant", "participants", "tester", "testers")
IDS = ("HUMAN_INPUT", "LLM_AGENT", "SCRIPTED", "REPLAY_TAPE", "SPECTATOR", "DIRECTOR", "PARTICIPANT", "EVALUATOR")


def _prompts(run_dir: Path, agent: str) -> list[dict[str, Any]]:
    path = run_dir / "sidecar" / "prompts.jsonl"
    if not path.is_file():
        return []
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    return [r for r in rows if r["decision_id"].startswith(f"dec_{agent}_")]


def prompt_leaks(run_dir: Path, person: str, agent: str = "robot_r") -> list[str]:
    """Every trace of operator metadata about ``person`` in the prompts ``agent`` received."""
    found = []
    patterns = [re.compile(rf"\b{w}\b", re.IGNORECASE) for w in WORDS] + [re.compile(rf"\b{i}\b") for i in IDS] \
        + [re.compile(rf"\b{re.escape(person)}\b")]
    for row in _prompts(run_dir, agent):
        for pat in patterns:
            m = pat.search(row["prompt"])
            if m:
                start = max(0, m.start() - 40)
                found.append(f"{row['decision_id']}: {pat.pattern!r} in …{row['prompt'][start:m.end() + 40]}…")
    return found


def declared_line_seen(run_dir: Path, line: str, agent: str = "robot_r") -> tuple[int, int]:
    """(prompts that carry the declared line, prompts) for ``agent``."""
    rows = _prompts(run_dir, agent)
    return sum(1 for r in rows if line in r["prompt"]), len(rows)
