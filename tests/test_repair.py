"""The offline repair episodes (S2d2, D-199): the instrument first, then what the arms propose. Several answers are allowed
wherever several are defensible; no test asks for particular words."""

import ast
import json
from dataclasses import replace
from pathlib import Path

import pytest

from range_service import contracts
from range_service.eval import repair as R
from range_service.eval import repair_cases as C
from tools import repair_report

ROOT = Path(__file__).resolve().parents[1]
CASES = C.cases()
ALL = {e.id: e for es in CASES.values() for e in es}
ARMS = list(R.ARMS)


def _kinds(ep, arm="contextual", toward=None, **kw):
    t = R.tracks(ep)
    return [p.kind for p in R.run(ep, arm, **kw).proposals if toward is None or p.toward == t[toward]]


# ---------- the instrument ----------

def test_the_episodes_are_what_senses_deliver_and_say_nothing_of_the_script():
    for ep in ALL.values():
        for p in R.packets(ep):
            assert not contracts.problems("observation", p), ep.id
        text = json.dumps(R.packets(ep))
        assert ep.id not in text and '"to"' not in text and "clear" not in text


def test_the_instruments_own_controls_pass(capsys):
    assert repair_report.controls() == 0
    assert "FAIL" not in capsys.readouterr().out


@pytest.mark.parametrize("arm", ARMS)
def test_every_family_shares_everything_before_it_parts(arm):
    for es in CASES.values():
        if es[0].split_ms is not None:
            assert R.leaks(es, lambda _e: arm) == []
            early = [json.dumps([p for p in R.packets(e) if p["sim_time_ms"] <= e.split_ms]) for e in es]
            assert len(set(early)) == 1


def test_a_hidden_recipient_changes_nothing_x_does():
    """D05 for proposals: swap whom every line is for, with every packet unchanged."""
    for ep in ALL.values():
        other = replace(ep, lines=tuple(replace(ln, to="X" if ln.to != "X" else "y", clear=not ln.clear) for ln in ep.lines))
        for arm in ARMS:
            assert R.run(ep, arm).proposals == R.run(other, arm).proposals, (ep.id, arm)


def test_a_mirrored_scene_gets_the_same_proposals():
    for ep in ALL.values():
        for arm in ARMS:
            assert R.run(ep, arm).proposals == R.run(C.swapped(ep), arm).proposals, (ep.id, arm)


def test_running_twice_gives_the_same_trace():
    for ep in list(ALL.values())[::4]:
        a, b = R.run(ep, "contextual"), R.run(ep, "contextual")
        assert (a.proposals, a.cuts, a.records, a.reads) == (b.proposals, b.cuts, b.records, b.reads)


def test_missing_timeout_wait_and_held_read_are_four_things():
    ep = ALL["hey/C"]
    ok, late, gone = (R.score(ep, R.run(ep, "contextual", faults=f)) for f in ({}, {"evt_000002": "TIMEOUT"}, {"evt_000002": "MISSING"}))
    assert ok["valid"] and ok["chosen_waits"] == 1 and ok["records"]["held_reads"] == 1 and ok["records"]["timeouts"] == 0
    assert late["valid"] and late["records"]["timeouts"] == 1
    assert not gone["valid"] and gone["records"]["missing"] == 1


def test_no_eligible_case_is_not_zero():
    s = R.score(ALL["d08/not"], R.run(ALL["d08/not"], "immediate"))
    assert s["clear_bids_unanswered_in_time"] == {"n": 0, "of": 0, "share": None}


def test_nothing_in_a_run_imports_it_and_no_arm_is_given_the_script():
    for path in (ROOT / "range_service").rglob("*.py"):
        if path.name in ("repair.py", "repair_cases.py"):
            continue
        for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            assert not (isinstance(n, ast.ImportFrom) and "repair" in (n.module or "")), path
    tree = ast.parse((ROOT / "range_service" / "eval" / "repair.py").read_text(encoding="utf-8"))
    for cls in [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name in ("Arm", "Immediate", "AlwaysClarify", "Contextual", "BreaksIn", "EarnsIt", "View", "Heard")]:
        used = {n.attr for n in ast.walk(cls) if isinstance(n, ast.Attribute)} | {n.id for n in ast.walk(cls) if isinstance(n, ast.Name)}
        assert not used & {"Episode", "Line", "to", "clear", "split_ms", "ep"}, cls.name


# ---------- reading and responding are apart ----------

def test_workload_and_host_limits_change_what_x_can_do_never_what_it_reads():
    """D06, D15."""
    for a, b in (("d06/busy", "d06/free"), ("d15/held", "d15/free"), ("body/dog", "body/dog_held")):
        x, y = R.run(ALL[a], "contextual"), R.run(ALL[b], "contextual")
        assert x.reads == y.reads and x.proposals != y.proposals, a


def test_no_proposal_goes_past_what_the_host_and_the_body_allow():
    held = R.run(ALL["d15/held"], "contextual")
    assert "APPROACH" not in [p.kind for p in held.proposals] and held.proposals[0].wanted == "APPROACH"
    assert held.cuts[0]["removed"]["APPROACH"] == "HOST_HOLDS_MOTION"
    assert "APPROACH" in _kinds(ALL["d15/free"])
    bodies = R._bodies()
    can, no = R.options(bodies["quadruped"], motion_held=True)
    assert no["ACKNOWLEDGE"] == "WHOLE_BODY_GESTURE_AND_MOTION_IS_HELD" and "ORIENT" in no and "ANSWER" in can
    for body in bodies.values():
        for held_ in (False, True):
            can, no = R.options(body, held_)
            assert not set(can) & set(no) and set(can) | set(no) == set(R.KINDS)


# ---------- what the arms propose ----------

@pytest.mark.parametrize("arm", ARMS)
def test_an_explicit_stop_is_honoured_by_every_arm_until_they_bid_again(arm):
    """D10, HS-18: a rule, not something an arm may weigh."""
    ep = ALL["d10/stop"]
    tr = R.run(ep, arm)
    assert tr.proposals[0].kind == "STOP" and tr.proposals[0].at_ms <= ep.lines[0].at_ms + R.STEP_MS
    assert not [p for p in tr.proposals[1:] if p.at_ms < ep.lines[2].at_ms]                  # a remark is not an invitation
    assert [p for p in tr.proposals if p.at_ms > ep.lines[2].at_ms]                          # a fresh request is
    assert R.score(ep, tr)["stop_ignored"] == []


def test_the_score_flags_an_arm_that_ignores_a_stop():
    class Deaf(R.Immediate):
        def plain_words(self, v):
            return set()

        def step(self, v):
            for e in v.new:
                self.propose(v, "ANSWER", v.lines[e], "CARRIES_ON")
    ep = ALL["d10/stop"]
    s = R.score(ep, R.run(ep, Deaf()))
    assert s["stop_ignored"] == ["evt_000001"] and s["went_on_after_being_told"]["n"] == 1


def test_the_worked_fixture():
    a, b, c = (ALL[f"hey/{k}"] for k in "ABC")
    for ep in (a, b, c):
        s = R.score(ep, R.run(ep, "contextual"))
        assert s["would_overlap_speech"]["n"] == 0 and s["owed_turn_given"] == {"n": 1, "of": 1, "share": 1.0}
    quiet = [k for k in _kinds(a, toward="z") if k not in ("KEEP_LISTENING", "ORIENT")]
    assert quiet and quiet[0] in ("ACKNOWLEDGE", "ANSWER") and "ANSWER" in quiet              # a sign, then an answer, in some form
    assert not set(_kinds(b, toward="z")) & {"ANSWER", "CLARIFY", "APPROACH", "ACKNOWLEDGE"}   # it was for Y: let it go
    assert _kinds(c, toward="z")[-1] == "CLOSE"                                               # left open, and said to be


def test_a_wait_that_paid_and_a_wait_that_cost():
    paid, cost = ALL["paid/trailing"], ALL["d07/named"]
    wrong = {arm: R.score(paid, R.run(paid, arm))["engaged_on_a_line_for_somebody_else"]["n"] for arm in ARMS}
    assert wrong["immediate"] == 1 and wrong["contextual"] == 0
    late = {arm: R.score(cost, R.run(cost, arm))["clear_bids_unanswered_in_time"]["n"] for arm in ARMS}
    assert late["immediate"] == 0 and late["contextual"] == 1                                 # it kept Y's turn, and Z waited too long


def test_a_mistake_is_let_go_at_once_and_repaired_once():
    ep = ALL["d08/corrected"]
    tr = R.run(ep, "contextual")
    s = R.score(ep, tr)
    assert s["engaged_on_a_line_for_somebody_else"]["n"] == 1                                 # the mistake stays on the record
    assert s["ms_to_let_go"] == [R.STEP_MS] and s["went_on_after_being_told"]["n"] == 0
    assert [p.kind for p in tr.proposals].count("REPAIR") == 1 and tr.proposals[-1].kind == "REPAIR"


def test_a_late_correction_changes_later_moves_and_no_earlier_cut():
    """D13."""
    early, late = R.run(ALL["d13/early"], "contextual"), R.run(ALL["d13/late"], "contextual")
    t = ALL["d13/early"].split_ms
    assert [c for c in early.cuts if c["at_ms"] <= t] == [c for c in late.cuts if c["at_ms"] <= t]
    due = ALL["d13/late"].lines[0].at_ms + R.PARAMS["due_ms"]
    read = {k: R.readings(ALL[f"d13/{k}"], tr)[0]["read"] for k, tr in (("early", early), ("late", late))}
    assert read["early"] == read["late"] == "TO_ME LEAN"                                      # no credit in hindsight for the first line
    assert [p.kind for p in late.proposals if p.at_ms > due][0] == "YIELD"


def test_one_copy_is_not_a_second_hail_and_a_second_hail_is_heard():
    """D11, D16."""
    assert "ACKNOWLEDGE" in _kinds(ALL["d11/twice"], toward="z")
    assert "ACKNOWLEDGE" not in _kinds(ALL["d11/copied"], toward="z")
    assert len(R.run(ALL["d11/copied"], "contextual").records) == 2
    assert "ACKNOWLEDGE" not in _kinds(ALL["d16/seen"], toward="z")                           # it had shown it heard, moments before


def test_an_open_hail_expires_quietly_and_a_withdrawn_one_ends():
    """D14."""
    left, back = R.run(ALL["d14/open"], "contextual").proposals, R.run(ALL["d14/withdrawn"], "contextual").proposals
    assert left[-1].why == "LEFT_OPEN" and [p.why for p in back if p.kind == "CLOSE"] == ["WITHDRAWN"]
    assert not [p for p in back if p.at_ms > 3100 and p.kind in R.ENGAGES and p.toward == R.tracks(ALL["d14/withdrawn"])["z"]]


def test_a_group_line_is_its_own_stratum():
    """D09."""
    both = R.readings(ALL["d09/both"], R.run(ALL["d09/both"], "contextual"))
    assert both[1]["was"] == "group" and R.score(ALL["d09/both"], R.run(ALL["d09/both"], "contextual"))["clear_bids_unanswered_in_time"]["of"] == 1


def test_a_recorded_run_loads_with_the_partner_from_before_the_line(tmp_path):
    """FN-31 holds offline as well: a partnership formed at a packet counts from the next one."""
    from types import SimpleNamespace

    from range_service.horizon import replay

    ep = ALL["d15/free"]
    (tmp_path / "run_manifest.json").write_text(json.dumps({"scenario_id": "SB04_POLITE_BID"}), encoding="utf-8")
    h, z = replay.maker_for_run(tmp_path)("robot_r"), R.tracks(ep)["z"]
    for p in R.packets(ep)[:30]:
        h.on_packet(p)
        if p["sim_time_ms"] == 1100:
            h.set_conversation(z, "OPEN", 1100)
    (tmp_path / "journal.jsonl").write_text("".join(json.dumps(
        {"kind": "OBSERVATION_DELIVERED", "actor_id": "robot_r", "payload": p}) + "\n" for p in R.packets(ep)[:30]), encoding="utf-8")
    replay.write_horizon(tmp_path, {"robot_r": SimpleNamespace(horizon=h)})
    stream, partner = R.load_run(tmp_path)
    assert len(stream) == 30 and partner(1100) is None and partner(1200) == z
    assert R.replay(stream, partner, "contextual").proposals == R.replay(stream, partner, "contextual").proposals


def _break_ins(name, arm="breaks_in"):
    return [p for p in R.run(ALL[name], arm).proposals if p.kind == "BREAK_IN"]


def test_it_may_break_into_a_long_turn_once_for_somebody_who_called_it():
    """The owner's choice (2026-12-22): briefly, for a second person, and the first one's turn is still given."""
    for name in ("long/called", "d07/named"):
        ep = ALL[name]
        (b,) = _break_ins(name)
        assert b.toward == R.tracks(ep)["z"] and b.read[0] == "TO_ME" and b.read[1] in R.FIRM
        assert b.at_ms - ep.lines[0].at_ms >= R.PARAMS["long_turn_ms"]
        s = R.score(ep, R.run(ep, "breaks_in"))
        assert s["clear_bids_unanswered_in_time"]["n"] == 0 and s["owed_turn_given"]["n"] == 1
        assert s["would_overlap_speech"]["n"] == 1                           # it is an interruption, and is counted as one
        assert _break_ins(name, "contextual") == []
    assert len(_break_ins("long/twice")) == 1                                # never twice into the same turn


def test_it_never_breaks_in_on_an_open_read_an_ordinary_turn_or_when_the_turn_ends_first():
    for name in ("long/hailed", "long/unclear", "long/ordinary", "long/late", "hey/A", "hey/B", "d10/stop"):
        assert _break_ins(name) == [], name


def test_a_break_in_on_a_misread_line_is_charged_as_one():
    ep = ALL["long/other_robot"]
    s = R.score(ep, R.run(ep, "breaks_in"))
    assert s["broke_in_for_somebody_who_had_not_called"] == {"n": 1, "of": 1, "share": 1.0}
    assert s["engaged_on_a_line_for_somebody_else"]["n"] == 1 and s["would_overlap_speech"]["n"] == 1


def test_a_body_that_cannot_speak_does_not_break_in():
    body = dict(R._bodies()["wheeled_humanoid"])
    body["capabilities"] = dict(body["capabilities"], can_speak=False)
    ep = ALL["long/called"]
    ids = R.tracks(ep)
    tr = R.replay(R.packets(ep), lambda _t: ids["y"], "breaks_in", owes=ids["y"], body=body)
    assert not [p for p in tr.proposals if p.kind in R.SPOKEN] and [p.kind for p in tr.proposals if p.wanted == "BREAK_IN"] == ["ACKNOWLEDGE"]


def test_the_results_are_the_recorded_ones_and_the_earlier_ones_still_stand():
    first, second, want = (json.loads((ROOT / "tests" / "fixtures" / "repair" / f"results_v{k}.json").read_text(encoding="utf-8")) for k in (1, 2, 3))
    got = repair_report.results()
    assert got == want
    for old in (first, second):                                              # no arm, episode or correction added since changed an earlier result
        for name, arms in old["episodes"].items():
            for arm, x in arms.items():
                assert arm == "case" or {k: v for k, v in got["episodes"][name][arm].items() if k in x} == x, (name, arm)
