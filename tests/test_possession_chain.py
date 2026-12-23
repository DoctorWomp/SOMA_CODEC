"""D-200: did Robot R answer the person in the possessed body, and did the body's own agent keep the line? Codex's R2 review
gave three controls (a late C1 decision alone, no later decision at all, a line from before the question); each is a test."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from range_service.eval import possession as P
from tests.agent_helpers import CONFIGS, Scene
from tests.test_possession import R, _npc

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

ASK, ANSWER = "Sorry, one more thing: where is the cafe?", "I don't know of a cafe in this sandbox."
BODY = "visitor_x"


class Run:
    """A run folder in miniature: only what the chain reads, times as in the owner's Windows run."""

    def __init__(self) -> None:
        self.j: list[dict] = []
        self.records: list[dict] = []
        self.prompts: dict[str, str] = {}
        self.memory = [{"source_class": "SELF", "observed_at_ms": 28566, "content": {"text": f'You said "{ASK}" to anon_r.'}}]
        self.n = 0

    def add(self, t, kind, actor, payload):
        self.j.append({"seq": len(self.j), "tick_id": round(t * 60 / 1000), "sim_time_ms": t, "kind": kind, "actor_id": actor, "payload": payload})

    def possess(self, t, op, before=None):
        self.add(t, "INTERVENTION", None, {"status": "APPLIED", "request": {"operation": op, "target_id": BODY, "intervention_type": "POSSESS"},
                                           "intervention": {"before": before}})

    def say(self, t, who, text, to, based=None, ok=True, reason="OK", event=None):
        self.n += 1
        ev = event or f"evt_{self.n:06d}"
        if ok:
            self.add(t, "SPEECH_EMITTED", who, {"avatar_id": who, "event_id": ev, "text": text, "addressee_id": to})
        self.add(t, "ACTION_RESOLVED", who, {
            "request": {"action": "SPEAK", "action_request_id": f"act_{self.n}", "based_on_tick_id": based if based is not None else round(t * 60 / 1000)},
            "result": {"accepted": ok, "reason_code": reason, "resulting_event_ids": [ev] if ok else []}})
        return ev

    def deliver(self, t, observer, *events):
        self.add(t, "OBSERVATION_DELIVERED", observer, {"based_on_tick_id": round(t * 60 / 1000), "observations": [
            {"kind": "AUDIO_SPEECH", "event_id": e} for e in events]})

    def decide(self, t, tier="C2", prompt=None, cut=0, agent=BODY):
        did = f"dec_{agent}_{len(self.records) + 1:06d}"
        self.records.append({"decision_id": did, "agent_id": agent, "based_on_tick_id": round(t * 60 / 1000), "tier": tier, "model_calls": [
            {"outcome": "VALID", "timings": {"queue_ms": 0, "total_ms": 0}}], "context": {"sections": [{"section": "CONVERSATION", "cut_items": cut}]}})
        if prompt is not None:
            self.prompts[did] = prompt

    def write(self, d: Path) -> Path:
        (d / "sidecar").mkdir(parents=True)
        (d / "journal.jsonl").write_text("".join(json.dumps(e) + "\n" for e in self.j), encoding="utf-8")
        (d / "sidecar" / "decision_records.jsonl").write_text("".join(json.dumps(e) + "\n" for e in self.records), encoding="utf-8")
        (d / "sidecar" / "prompts.jsonl").write_text("".join(
            json.dumps({"decision_id": k, "prompt": v}) + "\n" for k, v in self.prompts.items()), encoding="utf-8")
        (d / "sidecar" / "agent_memory.json").write_text(json.dumps({BODY: self.memory}), encoding="utf-8")
        (d / "summary.json").write_text(json.dumps({"integrity": {"valid": True, "agents": {}}}), encoding="utf-8")
        return d


def run_with(answer=(28633, 1716), release=34066, later=((38200, "C2", 0),), **say) -> Run:
    r = Run()
    r.possess(27066, "POSSESS")
    q = r.say(28566, BODY, ASK, "robot_r")
    r.deliver(28600, "robot_r", q)
    steps = [(31066, lambda: r.add(31066, "ACTION_RESOLVED", BODY, {"request": {"action": "GESTURE"}, "result": {"accepted": True}})),
             (release, lambda: r.possess(release, "RELEASE", json.dumps({"accepted": [{"t_ms": 28566, "action": "SPEAK", "args": {"text": ASK}}]})))]
    if answer:
        steps.append((answer[0], lambda: r.say(answer[0], "robot_r", say.pop("text", ANSWER), say.pop("to", BODY), based=answer[1], **say)))
    for _, step in sorted(steps, key=lambda x: x[0]):
        step()
    r.say(38066, BODY, "Great, thanks. Bye!", "robot_r")
    for t, tier, cut in later:
        r.decide(t, tier, f"## CONVERSATION\n- you -> P1: \"{ASK}\"" if tier == "C2" and not cut else "## CONVERSATION\n- something later", cut)
    return r


def judged(r: Run, tmp_path: Path, loaded=False):
    import godot_check   # noqa: PLC0415
    godot_check.NOT_TESTED.clear()
    chain = P.read_run(r.write(tmp_path / f"run{len(list(tmp_path.iterdir()))}"), BODY, expected="cafe")
    problems, note = godot_check.possession_chain(chain, loaded)
    return chain, problems, note, list(godot_check.NOT_TESTED)


def test_an_answer_decided_on_the_delivered_question_passes(tmp_path):
    chain, problems, note, untested = judged(run_with(), tmp_path)
    assert problems == [] and untested == [] and chain["reply"]["verdict"] == "ANSWERED" and "PRESENT (1 eligible)" in note


@pytest.mark.parametrize("why,kw", [
    ("DECIDED_BEFORE_IT_WAS_HEARD", {"answer": (28633, 1698)}),
    ("NOT_THE_EXPECTED_ANSWER", {"text": "Yes, anyone can go up."}),
    ("TO_SOMEBODY_ELSE", {"to": "visitor_y"}),
    ("STALE_OBSERVATION", {"ok": False, "reason": "STALE_OBSERVATION"}),
    ("AFTER_THE_RELEASE", {"answer": (34200, 1716)})])          # CI's failure of 2026-12-22, to the millisecond
def test_a_line_that_is_not_an_answer_to_the_question_is_not_counted(tmp_path, why, kw):
    for loaded in (False, True):
        chain, problems, _, _ = judged(run_with(**kw), tmp_path, loaded)
        assert chain["reply"]["verdict"] == "NOT_ANSWERED" and chain["reply"]["candidates"][0]["why"] == why
        assert any("did not answer" in p for p in problems)


def test_no_line_at_all_fails_at_the_hard_limit_under_load_as_well(tmp_path):
    for loaded in (False, True):
        _, problems, _, _ = judged(run_with(answer=None, release=37066), tmp_path, loaded)
        assert any("no line at all" in p for p in problems)


def test_a_line_from_before_the_question_is_in_the_span_and_is_no_answer(tmp_path):
    """Codex's third control: the summary's plain count still says one line "during", and the check no longer reads it."""
    from range_service.eval.participant import possession_report   # noqa: PLC0415
    r = Run()
    r.possess(27066, "POSSESS")
    r.say(27166, "robot_r", ANSWER, BODY, based=1620)
    q = r.say(28566, BODY, ASK, "robot_r")
    r.deliver(28600, "robot_r", q)
    r.possess(34066, "RELEASE")
    assert possession_report(r.j)[BODY]["robot_lines"]["during"] == 1
    assert P.reply(r.j, BODY, (27066, 34066))["verdict"] == "NOT_ANSWERED"


def test_a_late_answer_is_late_against_the_original_release(tmp_path):
    """The release now waits, so the fixed boundary has to be kept in the result: an unloaded machine fails on it."""
    r = run_with(answer=(35000, 1716), release=35016)
    chain, problems, _, _ = judged(r, tmp_path)
    assert chain["reply"]["verdict"] == "ANSWERED_LATE" and any("latency regression" in p for p in problems)
    _, problems, _, said = judged(r, tmp_path, loaded=True)
    assert problems == [] and any("LATE under load" in x for x in said)


def test_a_late_c1_decision_alone_is_not_a_lost_memory(tmp_path):
    """Codex's first control. It failed as "does not remember"; the agent did, and C1 shows only the latest turn."""
    chain, problems, _, untested = judged(run_with(later=((67000, "C1", 0),)), tmp_path, loaded=True)
    assert problems == [] and chain["acquired"] == {"handed_over": True, "remembered": True}
    assert chain["inclusion"]["decisions"][0]["why"] == "C1_SHOWS_ONLY_THE_LATEST_TURN" and "no eligible decision" in untested[0]


def test_no_later_decision_is_not_tested_and_never_a_pass(tmp_path):
    """Codex's second control passed in silence. Loaded: said. Not loaded: lost coverage is a failure."""
    chain, problems, note, untested = judged(run_with(later=()), tmp_path, loaded=True)
    assert chain["inclusion"]["status"] == "NOT_TESTED" and problems == [] and len(untested) == 1 and "NOT_TESTED" in note
    assert any("no eligible decision" in p for p in judged(run_with(later=()), tmp_path)[1])


def test_a_line_missing_from_a_prompt_that_should_show_it_fails(tmp_path):
    r = run_with(later=((38200, "C2", 0), (53100, "C2", 0)))
    r.prompts["dec_visitor_x_000002"] = "## CONVERSATION\n- you -> P1: \"Sorry, one more thing\""       # not word for word
    for loaded in (False, True):
        chain, problems, _, _ = judged(r, tmp_path, loaded)
        assert chain["inclusion"]["status"] == "MISSING" and problems
    cut = judged(run_with(later=((38200, "C2", 3),)), tmp_path, loaded=True)[0]["inclusion"]
    assert cut["status"] == "NOT_TESTED" and cut["decisions"][0]["why"] == "CUT_TO_FIT_THE_BUDGET"


def test_a_missing_record_is_an_integrity_failure(tmp_path):
    r = run_with()
    r.prompts.clear()
    chain, problems, _, _ = judged(r, tmp_path, loaded=True)
    assert chain["inclusion"]["status"] == "INTEGRITY" and any("INTEGRITY" in p for p in problems)


def test_a_line_lost_at_the_handover_fails_whatever_the_prompts_say(tmp_path):
    r = run_with()
    r.memory = []
    _, problems, _, _ = judged(r, tmp_path, loaded=True)
    assert any("lost at the handover" in p for p in problems)


def test_the_diagnostic_and_the_timeline_hold_no_words(tmp_path):
    import godot_check   # noqa: PLC0415
    r = run_with(answer=(34200, 1716))
    r.decide(28600, "FOCAL", "secret prompt", agent="robot_r")
    chain, _, _, _ = judged(r, tmp_path)
    text = json.dumps(chain) + "\n".join(godot_check.possession_timeline(chain))
    for word in ("cafe", "Sorry", "secret", "Bye", "sandbox"):
        assert word not in text
    lines = godot_check.possession_timeline(chain)
    assert [x.split("  ")[1] for x in lines if " ms  " in x][:3] == ["taken over", "the question is said", "delivered to Robot R"]


def test_the_two_scripts_are_the_same_until_the_original_release():
    d = ROOT / "godot_app" / "tests" / "fixtures" / "director"
    fixed, waits = ([json.loads(x) for x in (d / f).read_text(encoding="utf-8").splitlines() if x.startswith("{")]
                    for f in ("sb04_possess.jsonl", "sb04_possess_reply.jsonl"))
    assert waits[:-1] == fixed[:-1] and waits[-1] == {**fixed[-1], "after_reply": "robot_r", "no_later_than_s": 37.0}
    (goodbye,) = [e["at_tick"] for e in CONFIGS.items["scenarios"]["SB04_POLITE_BID"]["events"] if "Bye" in json.dumps(e)]
    assert goodbye * 100 > 37000                        # handed back before the tape says goodbye in that body


def test_the_line_is_in_a_c2_prompt_after_a_later_turn_and_a_c1_prompt_shows_only_the_later_one():
    """Prompt inclusion without a run: the deterministic cover for a loaded run that had no eligible decision."""
    from range_service.agents import guardrails   # noqa: PLC0415
    from range_service.agents.context import ContextAssembler   # noqa: PLC0415
    from range_service.comms import disclosure   # noqa: PLC0415
    npc, s = _npc()
    npc.observe(s.see(R, 15, 10).hear(R, "Hello! How can I help?", x=15, z=10).packet())
    npc.possess(s.ms)
    asked = s.ms + 500
    span = json.dumps({"accepted": [{"t_ms": asked, "action": "SPEAK", "args": {"text": ASK, "addressee_id": R}}]})
    npc.release_possession(span, s.ms + 2000)
    release = {"kind": "INTERVENTION", "payload": {"status": "APPLIED", "intervention": {"before": span},
                                                   "request": {"operation": "RELEASE", "target_id": BODY}}}
    assert P.acquired([release], npc.memory.items, BODY, ASK) == {"handed_over": True, "remembered": True}

    def prompt(tier):
        packet = s.see(R, 15, 10).packet()
        return ContextAssembler(npc.tokenizer, tier).assemble(
            guardrails=guardrails.GUARDRAILS_SHORT, identity=npc.identity, memory=npc.memory, ws=npc.ws, setting=[], goal="g",
            triggers=[], participants={R}, topics=set(), audience=disclosure.audience_from_packet(packet)).prompt
    assert ASK in prompt("C1") and ASK in prompt("C2")                          # still the latest turn: both show it
    s.tick += 120
    npc.observe(s.see(R, 15, 10).hear(R, "I don't know of a cafe here.", x=15, z=10).packet())
    assert ASK in prompt("C2") and ASK not in prompt("C1")
