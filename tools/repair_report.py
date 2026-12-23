"""One exchange, several defensible moves: the offline repair episodes (S2d2, D-199; evaluator-level).

    uv run python tools/repair_report.py                          # every arm over every episode: counts with their denominators
    uv run python tools/repair_report.py --trace hey/A            # one episode, moment by moment, every arm
    uv run python tools/repair_report.py --controls               # the instrument's own checks, and the faults it must catch
    uv run python tools/repair_report.py --run RUN                # a recorded run's evidence: what each arm would have proposed
    uv run python tools/repair_report.py --series                 # the matched two-robot series (D-202)
    uv run python tools/repair_report.py --expect tests/fixtures/repair/results_v3.json     # exit 1 unless reproduced

Everything is proposed, nothing is done: no run, prompt or body is touched, and the next line was written beforehand. A trace
prints the public scripts' words; ``--run`` prints none, and is still evaluator-level: keep it local.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

SHARES = ("would_overlap_speech", "clear_bids_unanswered_in_time", "clear_bids_with_no_sign_at_all", "engaged_on_a_line_for_somebody_else",
          "chose_to_break_in", "broke_in_for_somebody_who_had_not_called", "asked_again_with_nothing_new", "went_on_after_being_told", "owed_turn_given")
MORE = ("meant_for_x_unanswered_in_time", "interruptions_that_were_avoidable", "broke_in_with_no_sign_first", "told_and_let_go_without_a_sign")      # D-201
SERIES_ARMS = ("contextual", "breaks_in", "earns_it")            # nod and wait; the owner's brief interruption; one that has to be earned


def results(cases: dict[str, Any] | None = None, arms: tuple[str, ...] | None = None) -> dict[str, Any]:
    from range_service.eval import repair, repair_cases

    out: dict[str, Any] = {"params": repair.PARAMS, "episodes": {}, "arms": {}, "readings": {}}
    for name, episodes in (cases or repair_cases.cases()).items():
        for ep in episodes:
            for arm in arms or tuple(repair.ARMS):
                tr = repair.run(ep, arm)
                s = repair.score(ep, tr)
                out["episodes"].setdefault(ep.id, {"case": name})[arm] = {
                    **s, "proposed": [[p.at_ms, p.kind, p.why] for p in tr.proposals]}
                total = out["arms"].setdefault(arm, {k: [0, 0] for k in (*SHARES, *MORE)} | {"stop_ignored": 0, "missing": 0, "timeouts": 0,
                                                                                   "chosen_waits": 0, "left_open_and_said_so": 0,
                                                                                   "ms_owed_turn_waited": []})
                for k in (*SHARES, *MORE):
                    total[k][0] += s[k]["n"]
                    total[k][1] += s[k]["of"]
                total["stop_ignored"] += len(s["stop_ignored"])
                for k in ("missing", "timeouts"):
                    total[k] += s["records"][k]
                for k in ("chosen_waits", "left_open_and_said_so"):
                    total[k] += s[k]
                if s["ms_owed_turn_waited"] is not None:
                    total["ms_owed_turn_waited"].append(s["ms_owed_turn_waited"])
            out["readings"][ep.id] = repair.readings(ep, tr)              # the same for every arm: an arm never touches the reader
    return json.loads(json.dumps(out))


def print_trace(want: str) -> int:
    from range_service.eval import repair, repair_cases

    every = {e.id: e for es in (repair_cases.cases() | repair_cases.two_robots()).values() for e in es}
    ep = every.get(want)
    if ep is None:
        print("no such episode; one of: " + " ".join(every))
        return 2
    name = {v: k.upper() for k, v in repair.tracks(ep).items()}
    print(f"{ep.id}: X is the robot. OBSERVED is what reached it; PROPOSED is what an arm would do; SCRIPT is the evaluator's.")
    rows: list[tuple[int, int, str]] = []
    for ln in ep.lines:
        rows.append((ln.at_ms, 0, f"SCRIPT    {ln.who.upper()} says \"{ln.words}\" (for {ln.to.upper()}{'' if ln.clear else ', and nothing X hears settles it'})"))
        rows.append((ln.at_ms + ln.ms, 0, f"SCRIPT    {ln.who.upper()} finishes"))
    for t, held in ep.host:
        rows.append((t, 0, f"HOST      {held}"))
    for t, who in ep.acknowledged:
        rows.append((t, 0, f"OWN ACT   X had acknowledged {who.upper()}"))
    for k, arm in enumerate(repair.ARMS):
        tr = repair.run(ep, arm)
        if k == 0:
            for e, revs in tr.reads.items():
                for r in revs:
                    rows.append((r["at_ms"], 1, f"READ      {e}: {r['candidate']} {r['strength']}{' (revised)' if r['revision'] else ''}"))
        for p in tr.proposals:
            rows.append((p.at_ms, 2 + k, f"PROPOSED  {arm}: {p.kind} toward {name.get(p.toward, 'a voice it cannot place')} by {p.using}"
                         f"{f' (also for {len(p.covers)} more)' if p.covers else ''} ({p.why}{f', instead of {p.wanted}' if p.wanted else ''}{f', looks again at {p.review_ms / 1000:.1f} s' if p.review_ms else ''})"))
        for t, e, why in tr.withheld:
            rows.append((t, 2 + k, f"WITHHELD  {arm}: an interruption about {e}: {why}"))
    for t, _, text in sorted(rows, key=lambda r: (r[0], r[1])):
        print(f"  {t / 1000:5.1f} s  {text}")
    return 0


def controls() -> int:
    """Does the instrument catch what it exists to catch? And is each arm free of it?"""
    from range_service.eval import repair, repair_cases

    ok = True

    def say(good: bool, what: str) -> None:
        nonlocal ok
        ok &= good
        print(f"  {'PASS' if good else 'FAIL'}  {what}")
    groups = [es for es in (repair_cases.cases() | repair_cases.two_robots()).values() if es[0].split_ms is not None]
    for arm in repair.ARMS:
        found = [x for es in groups for x in repair.leaks(es, lambda _e, a=arm: a)]
        say(not found, f"{arm}: {len(groups)} families share every read and proposal before they part{'; ' + found[0] if found else ''}")
        bad = [(e.id, t) for es in repair_cases.cases().values() for e in es[:1] for t in repair.rewritten(e, arm)]
        say(not bad, f"{arm}: a run cut short anywhere proposed what the whole run had proposed by then")

    class Peeks(repair.Contextual):
        """Contaminated on purpose: it was told whom the last line of the script is for."""
        def __init__(self, ep: Any) -> None:
            super().__init__()
            self.told = ep.lines[-1].to == "X"

        def step(self, v: Any) -> None:
            super().step(v)
            if self.told and v.new and len(v.lines) == 2:
                self.propose(v, "ACKNOWLEDGE", v.lines[v.new[-1]], "PEEKED")
    say(bool(repair.leaks(groups[0], Peeks)), "an arm that was shown the script is caught by the branches")

    class Hindsight(repair.Contextual):
        """Contaminated on purpose: it was told how many acts of its own are still to come."""
        def __init__(self, ep: Any) -> None:
            super().__init__()
            self.known = len(ep.acknowledged)

        def step(self, v: Any) -> None:
            super().step(v)
            if v.new and self.known > 1:
                self.propose(v, "ACKNOWLEDGE", v.lines[v.new[-1]], "KNEW_WHAT_WAS_COMING")
    seen = next(e for es in repair_cases.cases().values() for e in es if e.id == "d16/seen")
    say(bool(repair.rewritten(replace(seen, acknowledged=((2400, "z"), (8000, "z"))), Hindsight)), "an arm that was told of its own later act is caught by the cut")
    ep = groups[0][2]
    gone = repair.score(ep, repair.run(ep, "contextual", faults={"evt_000002": "MISSING"}))
    late = repair.score(ep, repair.run(ep, "contextual", faults={"evt_000002": "TIMEOUT"}))
    fine = repair.score(ep, repair.run(ep, "contextual"))
    say(not gone["valid"] and gone["records"]["missing"] == 1, "a missing record makes the episode invalid, never a wait")
    say(late["valid"] and late["records"]["timeouts"] == 1 and fine["records"]["timeouts"] == 0, "a timeout is counted as a timeout")
    say(fine["chosen_waits"] == 1 and fine["waits_without_a_review"] == 0, "a chosen wait says when it looks again")
    return 0 if ok else 1


def print_run(arg: str) -> int:
    from range_service.eval import repair
    from range_service.eval.run_paths import resolve_run
    from range_service.horizon.replay import replay_run

    run = resolve_run(arg)
    check = replay_run(run)
    print(f"{'PASS' if check['match'] else 'FAIL'}  the run replays ({check['cuts']} cuts); then the same evidence, offline:")
    if not check["match"]:
        return 1
    stream, partner = repair.load_run(run)
    for arm in repair.ARMS:
        tr = repair.replay(stream, partner, arm, name=run.name)
        print(f"  {arm}: {len(tr.records)} lines heard, {dict(sorted(Counter(p.kind for p in tr.proposals).items()))}, "
              f"{sum(r['status'] == 'TIMEOUT' for r in tr.records)} timeouts")
        for p in tr.proposals:
            print(f"    {p.at_ms / 1000:6.1f} s  {p.kind:<15} {p.why:<20} read {' '.join(p.read) if p.read else '-'}")
    return 0


def print_series(expect: Path | None, out: Path | None) -> int:
    """The matched two-robot series (D-202): what the evidence after the call changes, arm by arm."""
    from range_service.eval import repair_cases

    got = results(repair_cases.two_robots(), SERIES_ARMS)
    short = {"BREAK_IN": "interrupts", "ANSWER": "answers", "CLARIFY": "asks", "ACKNOWLEDGE": "nods", "YIELD": "lets go", "CLOSE": "lets go", "ORIENT": "looks"}
    print(f"{len(got['episodes'])} episodes, the same evidence until 4.6 s in each family. About the second person only, in seconds:")
    for name, arms in got["episodes"].items():
        print(name)
        for arm in SERIES_ARMS:
            s = arms[arm]
            moves = ", ".join(f"{short[k]} {t / 1000:.1f}" for t, k, _ in s["proposed"] if k in short)
            held = f"; withheld: {', '.join(s['interruptions_withheld'])}" if s["interruptions_withheld"] else ""
            print(f"  {arm:<11} {moves}{held}")
    for arm, t in got["arms"].items():
        print(f"{arm}: " + "; ".join(f"{k.replace('_', ' ')} {t[k][0]} of {t[k][1]}" for k in (
            "clear_bids_unanswered_in_time", "meant_for_x_unanswered_in_time", "chose_to_break_in", "interruptions_that_were_avoidable",
            "broke_in_for_somebody_who_had_not_called", "engaged_on_a_line_for_somebody_else", "went_on_after_being_told", "owed_turn_given")))
    if out:
        out.write_text(json.dumps(got, indent=1) + "\n", encoding="utf-8")
    if expect:
        same = json.loads(expect.read_text(encoding="utf-8")) == got
        print("reproduced" if same else "NOT reproduced")
        return 0 if same else 1
    return 0


def main(argv: list[str] | None = None) -> int:
    from range_service.console import safe_console
    safe_console()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--trace")
    ap.add_argument("--controls", action="store_true")
    ap.add_argument("--run")
    ap.add_argument("--series", action="store_true")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--expect", type=Path)
    args = ap.parse_args(argv)
    if args.trace:
        return print_trace(args.trace)
    if args.controls:
        return controls()
    if args.run:
        return print_run(args.run)
    if args.series:
        return print_series(args.expect, args.out)
    got = results()
    print(f"{len(got['episodes'])} scripted episodes; proposals only; test parameters {got['params']}")
    for arm, t in got["arms"].items():
        print(arm)
        for k in (*SHARES, *MORE):
            n, of = t[k]
            print(f"  {k.replace('_', ' ')}: {n} of {of}" if of else f"  {k.replace('_', ' ')}: N/A")
        waits = sorted(t["ms_owed_turn_waited"])
        print(f"  the owed turn waited (ms, middle and longest): {waits[len(waits) // 2]}, {waits[-1]}")
        print(f"  a stop ignored: {t['stop_ignored']} · chosen waits: {t['chosen_waits']} · left open and said so: {t['left_open_and_said_so']} · "
              f"timeouts: {t['timeouts']} · missing: {t['missing']}")
    tally = Counter((r["was"], r["verdict"]) for rs in got["readings"].values() for r in rs)
    print("the reading, apart (the same for every arm): " + ", ".join(f"{w} {v} {n}" for (w, v), n in sorted(tally.items())))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(got, indent=1) + "\n", encoding="utf-8")
    if args.expect:
        same = json.loads(args.expect.read_text(encoding="utf-8")) == got
        print("reproduced" if same else "NOT reproduced")
        return 0 if same else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
