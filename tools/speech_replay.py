"""SPEECH-0: a robot that listens while it speaks, offline (D-206).

    uv run python tools/speech_replay.py                       # the scripted cases: what was expected, what happened, how fast
    uv run python tools/speech_replay.py --replay [--html FILE]  # the short conversation, as a log or as a page that plays
    uv run python tools/speech_replay.py --two-voices --html FILE   # Codex's case, the first rule beside the corrected one
    uv run python tools/speech_replay.py --corrected           # what the robot did on the way, 29 cases, against the first rule
    uv run python tools/speech_replay.py --case stop_by_the_desk [--html FILE]
    uv run python tools/speech_replay.py --expect tests/fixtures/speech/results_v1.json

Times are simulated, except the CPU line. No real loudspeaker or microphone has been measured.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from range_service.eval import score_page, speech_cases   # noqa: E402


FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "speech"


def steady(r: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in r.items() if k != "cpu_us"}


def corrected() -> int:
    """Both rules by the corrected account; exit 1 unless the corrected rule's rows are the recorded ones."""
    kept = json.loads((FIXTURES / "results_v2.json").read_text(encoding="utf-8"))
    now = json.loads(json.dumps(speech_cases.corrected()))
    for name, k in (("first rule", kept["first_rule"]), ("corrected", now)):
        print(f"{name}: ended as expected {k['ended_as_expected'][0]} of {k['ended_as_expected'][1]}; runs with a wrong restart "
              f"{k['runs_with_a_wrong_restart'][0]} of {k['runs_with_a_wrong_restart'][1]}, {k['sound_after_wrong_restarts_ms']} ms of sound after them")
    for a, b in zip(kept["first_rule"]["rows"], now["rows"]):
        same = all(a[x] == b[x] for x in ("ended", "reason", "wrong_restarts"))
        if not same and a["seed"] == 1:
            print(f"  {a['case']:<16} {a['ended'].lower()} ({a['reason'].lower()}), {a['wrong_restarts']} wrong restart(s)  ->  "
                  f"{b['ended'].lower()} ({b['reason'].lower()}), {b['wrong_restarts']}")
    same = now == kept["corrected_rule"]
    print("the recorded results reproduce exactly" if same else "DIFFERENT from the recorded results")
    return 0 if same else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--replay", action="store_true")
    ap.add_argument("--case")
    ap.add_argument("--two-voices", action="store_true")
    ap.add_argument("--corrected", action="store_true")
    ap.add_argument("--html", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--expect", type=Path)
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.two_voices:
        first = json.loads((FIXTURES / "second_voice_v1.json").read_text(encoding="utf-8"))
        r = speech_cases.run(speech_cases.SECOND_VOICE, pace=speech_cases.SECOND_VOICE_PACE)
        print("first rule: " + ", ".join(f"{t / 1000:.1f} s {k}" for t, k, _ in first["orders"]))
        print("corrected:  " + ", ".join(f"{o.at_ms / 1000:.1f} s {o.kind}" for o in r.orders)
              + f"; a restart held back at {len(r.controller.notes)} packets")
        if a.html:
            print(f"wrote {score_page.write(speech_cases.two_voices_page(first), a.html)}")
        return 0
    if a.corrected:
        return corrected()
    if a.replay or a.case:
        found = [c for c in (*speech_cases.CASES, *speech_cases.REVIEW, speech_cases.REPLAY) if c.id == (a.case or "replay")]
        if not found:
            print(f"no case {a.case!r}; there are: {', '.join(c.id for c in speech_cases.CASES)}", file=sys.stderr)
            return 2
        r = speech_cases.run(found[0])
        print(f"{found[0].what}: {r.outcome}")
        for ln in r.log():
            broken = f"; broke off {ln['unfinished_word_ms']} ms into a word" if ln["unfinished_word_ms"] else ""
            print(f"  {ln['began_ms'] / 1000:5.1f} to {ln['stopped_ms'] / 1000:4.1f} s  {ln['voice']}: {ln['text']}{broken}")
        for o in r.orders:
            print(f"  {o.at_ms / 1000:5.1f} s  the robot's rule: {o.kind} ({o.why})")
        if a.html:
            print(f"wrote {score_page.write(speech_cases.page(r), a.html)}")
        return 0
    r = speech_cases.report()
    for c in r["cases"]:
        print(f"  {'ok ' if c['right'] else 'NOT'} {c['case']:<18} {c['what']}: {', '.join(sorted(set(c['got'])))}" + ("" if c["right"] else f" (expected {c['expected']})"))
    print()
    for k in ("missed_stops", "false_stops", "unwanted_resumptions", "needless_holds"):
        print(f"  {k.replace('_', ' ')}: {r[k][0]} of {r[k][1]}")
    for k, v in r["sim_ms"].items():
        print(f"  {k.replace('_ms', '').replace('_', ' ')}: p50 {v['p50']}, p95 {v['p95']}, worst {v['worst']} ms (simulated, n={v['n']})")
    print(f"  the rule itself: p50 {r['cpu_us']['p50']:.0f}, p95 {r['cpu_us']['p95']:.0f} us of real time a packet, on this machine")
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(steady(r), indent=1) + "\n", encoding="utf-8", newline="\n")
    if a.expect:
        same = json.loads(a.expect.read_text(encoding="utf-8")) == json.loads(json.dumps(steady(r)))
        print("the recorded results reproduce exactly" if same else "DIFFERENT from the recorded results")
        return 0 if same else 1
    return 0 if all(c["right"] for c in r["cases"]) else 1


if __name__ == "__main__":
    sys.exit(main())
