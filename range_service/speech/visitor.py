"""The visitor's side: type in private, press Enter, be heard at speaking pace, cut it short (SPEECH-0, D-206).

The owner's choice (2026-12-23): after Enter a typed line is spoken at a natural pace, and a key cuts it short. Nobody else learns
that anything was typed. The listeners' packets are made from sound alone, exactly as for a scripted speaker.
"""

from __future__ import annotations

from typing import Any

from .mouth import Mouth
from .source import Pace, log_line, plan


class Visitor:
    def __init__(self, mouth: Mouth, pace: Pace | None = None, seed: int = 0) -> None:
        self.mouth, self.pace, self.seed = mouth, pace, seed
        self.draft = ""
        self.record: list[dict[str, Any]] = []                 # evaluator only: how the line was made

    def type(self, text: str) -> None:
        self.draft = text

    def enter(self, now_ms: int) -> str:
        """SPEAKING, BUSY (the draft is kept, nothing is replaced) or EMPTY. The answer is shown to the visitor alone."""
        if self.mouth.live is not None:
            return "BUSY"
        p = plan(self.draft, self.pace, self.seed + self.mouth.generation)
        if self.mouth.say(p, now_ms) is None:
            return "EMPTY"
        self.record.append({"at_ms": now_ms, "generation": self.mouth.generation, "modality": "TEXT_TYPED"})
        self.draft = ""
        return "SPEAKING"

    def stop_speaking(self, now_ms: int) -> str:
        """STOPPED, or NOT_SPEAKING. It cuts the line that is being said now and no other."""
        u = self.mouth.live
        if u is None or not self.mouth.cut(now_ms, u.generation):
            return "NOT_SPEAKING"
        self.record.append({"at_ms": now_ms, "generation": u.generation, "stop_key": True})
        return "STOPPED"

    def screen(self) -> dict[str, Any]:
        """What the visitor sees: the words said so far, the rest (private), and whether Stop is on offer."""
        u = self.mouth.live
        if u is None:
            return {"said": "", "to_come": "", "can_stop": False, "draft": self.draft}
        words = [w.text for w in u.plan.words]
        return {"said": " ".join(words[:u.next_word]), "to_come": " ".join(words[u.next_word:]), "can_stop": True, "draft": self.draft}

    def history(self) -> list[dict[str, Any]]:
        return [log_line(u) for u in self.mouth.done]
