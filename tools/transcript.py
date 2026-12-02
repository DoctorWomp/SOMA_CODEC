"""A readable account of one run: who said what to whom, gestures, Director interventions, refused
actions, and every decision that timed out or was held (with what the agent wanted to do).

    uv run python tools/transcript.py latest
    uv run python tools/transcript.py runs/<run> [--all] [--agent robot_r]

Live runs go by too fast to read (owner, 2026-11-27); this reads the run folder afterwards.
Writes ``transcript.md`` in the run folder and prints it.

**Evaluator-level (D-90):** it names avatars by their real ids (from viewer/truth_tracks.json) and
quotes raw model answers of held decisions. Fine on your own PC; share summaries, not this file.

G4c-2 (D-127): a possession is told (who drove which body, when), Robot R's lines to that body are
listed before, during and after it, and any Robot R line that reads like an accusation gets an
evaluator flag under it ("⚑ ... reads like an accusation"): a short word list for review (D-13),
not a pass/fail test.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from range_service.eval.participant import accusation_words, possession_report   # noqa: E402
from range_service.eval.run_paths import RunPathError, resolve_run   # noqa: E402
from range_service.viewer import lines as panel_lines   # noqa: E402  (one formatter: the panels' lines, D-117)

TICK_HZ = 60
WALK_GAP_MS = 1000.0          # moves closer than this are one walk
ANON = re.compile(r"\banon_[a-z0-9]{10}\b")


def _jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


class Names:
    """Real names for each observer's anonymous track ids and LEAN handles (evaluator truth)."""

    def __init__(self, run: Path) -> None:
        truth = run / "viewer" / "truth_tracks.json"
        self.tracks: dict[str, dict[str, str]] = json.loads(truth.read_text(encoding="utf-8")) if truth.is_file() else {}
        self.handles: dict[str, dict[str, str]] = {}          # decision_id -> {P1: anon_...}
        for entry in _jsonl(run / "sidecar" / "prompts.jsonl"):
            if entry.get("handles"):
                self.handles[entry["decision_id"]] = dict(entry["handles"])

    def of(self, observer: str, ref: Any, decision_id: str | None = None) -> str:
        if ref is None:
            return "?"
        ref = str(ref)
        if decision_id and ref in self.handles.get(decision_id, {}):
            ref = self.handles[decision_id][ref]
        return self.tracks.get(observer, {}).get(ref, ref)

    def text(self, observer: str, s: str) -> str:
        return ANON.sub(lambda m: self.of(observer, m.group(0)), s)


def _t(ms: Any) -> str:
    return panel_lines.stamp(ms)


def _wanted(answer: str | None, agent: str, names: Names, decision_id: str) -> str:
    """What a raw answer asked for, in a few words."""
    if not answer:
        return "(no answer text)"
    try:
        data = json.loads(answer)
    except json.JSONDecodeError:
        return "(not readable: " + answer[:80] + ")"
    parts = []
    for a in data.get("actions", []) if isinstance(data, dict) else []:
        args = a.get("args", {}) or {}
        act = str(a.get("action", "?"))
        who = args.get("addressee_id", args.get("target_id"))
        bit = act
        if who is not None:
            bit += " " + names.of(agent, who, decision_id)
        dest = args.get("destination")
        if isinstance(dest, dict):
            bit += f" to ({dest.get('x')}, {dest.get('z')})"
        if args.get("text"):
            bit += f" “{args['text']}”"
        if args.get("gesture"):
            bit += f" {args['gesture']}"
        parts.append(bit)
    return "; ".join(parts) or "(no actions)"


def _intervention(iv: dict[str, Any]) -> str:
    """One Director intervention in words."""
    op, target, args = str(iv.get("operation")), iv.get("target_id"), iv.get("args") or {}
    after = iv.get("after")
    try:
        prop = json.loads(after) if isinstance(after, str) and after.startswith("{") else {}
    except json.JSONDecodeError:
        prop = {}
    if op == "EDIT_DIRECTIVE":
        return f"{target}'s {args.get('field', 'directive')} is now “{after}”"
    if op == "PLACE_PROP":
        kind = str(prop.get("prop_type", args.get("prop_type", "prop"))).lower()
        text = prop.get("text") or args.get("text")
        at = f"at ({prop.get('x', args.get('x'))}, {prop.get('z', args.get('z'))})"
        return f"placed a {kind} {at}" + (f" saying “{text}”" if text else "") + f" [{target}]"
    if op == "MOVE_PROP":
        return f"moved {target} to ({args.get('x')}, {args.get('z')})"
    if op == "REMOVE_PROP":
        return f"removed {target}"
    if op == "PA_ANNOUNCEMENT":
        return f"PA announcement “{prop.get('text', args.get('text'))}”"
    if op == "NPC_SAY":
        return f"told {target} to say “{args.get('text')}”"
    if op == "TRIGGER_EVENT":
        return f"triggered {args.get('event_type')} for {target}"
    if op == "POSSESS":
        return f"possessed {target}: a person drives it now (P4)"
    if op == "RELEASE":
        try:
            n = len(json.loads(iv.get("before") or "{}").get("accepted", []))
        except (json.JSONDecodeError, AttributeError):
            n = 0
        return f"released {target}: its agent takes it back ({n} of the person's actions and lines kept as its own)"
    return f"{op} {target or ''} {str(after or '')[:100]}".strip()


def build(run: Path, show_all: bool = False, only: str | None = None) -> list[str]:
    names = Names(run)
    rows: list[tuple[float, int, str]] = []
    seq = 0

    def add(ms: Any, line: str, actor: str | None) -> None:
        nonlocal seq
        if only and actor not in (only, None):
            return
        seq += 1
        rows.append((float(ms), seq, f"{_t(ms)}  {line}"))

    journal = _jsonl(run / "journal.jsonl")
    moves: list[tuple[float, str, dict[str, Any]]] = []          # (ms, agent, destination)
    # Speech and PA lines exactly as the speech log's GLOBAL tab shows them (one formatter, D-117).
    for line in panel_lines.global_lines(journal):
        seq += 1
        rows.append((float(line["t_ms"]), seq, panel_lines.render(line, {})))
    for e in journal:
        # D-127, D-13: a Robot R line that reads like an accusation, flagged for review (evaluator only).
        if e["kind"] == "SPEECH_EMITTED" and e["payload"]["avatar_id"] == "robot_r":
            words = accusation_words(e["payload"]["text"])
            if words:
                seq += 1
                rows.append((float(e["sim_time_ms"]), seq,
                             f"{_t(e['sim_time_ms'])}  ⚑ robot_r's line reads like an accusation ({', '.join(words)}): review (D-13)"))
    for e in journal:
        kind, p, ms = e["kind"], e.get("payload", {}), e.get("sim_time_ms", 0)
        actor = e.get("actor_id")
        if kind == "SPEECH_EMITTED":
            continue
        elif kind == "GESTURE_PERFORMED":
            add(ms, f"{p['avatar_id']} gestures {p.get('gesture')}", actor)
        elif kind == "GESTURE_REFUSED":
            add(ms, f"{p['avatar_id']} could not gesture {p.get('gesture')} ({p.get('reason', 'refused')})", actor)
        elif kind == "EXPRESSION_SHOWN":
            eid = str(p.get("expression_id", "?"))
            if show_all or not eid.startswith("ambient_"):
                add(ms, f"{p['avatar_id']} shows {eid}", actor)
        elif kind == "ACTION_RESOLVED":
            req, res = p.get("request", {}), p.get("result", {})
            agent = str(req.get("agent_id", actor))
            act = str(req.get("action", "?"))
            args = req.get("args", {}) or {}
            if not res.get("accepted", True):
                add(ms, f"{agent}: {act} refused ({res.get('reason_code')})", agent)
            elif act == "MOVE_TO" and isinstance(args.get("destination"), dict) and not args.get("target_id"):
                moves.append((float(ms), agent, args["destination"]))
            elif act == "MOVE_TO" or (show_all and act in ("TURN_TO", "LOOK_AT", "WAIT", "YIELD")):
                where = args.get("destination")
                tgt = args.get("target_id")
                place = (f"toward {names.of(agent, tgt)}" if tgt else
                         f"to ({where.get('x')}, {where.get('z')})" if isinstance(where, dict) else "")
                verb = {"MOVE_TO": "walks", "TURN_TO": "turns", "LOOK_AT": "looks", "WAIT": "waits", "YIELD": "yields"}[act]
                add(ms, f"{agent} {verb} {place}".rstrip(), agent)
        elif kind == "INTERVENTION":
            iv = p.get("intervention") or p.get("request") or {}
            status = p.get("status") or ("REFUSED" if p.get("reason") else "APPLIED")
            add(ms, f"[DIRECTOR] {status}: {_intervention(iv)}" + (f" ({p['reason']})" if p.get("reason") else ""), None)
        elif kind in ("RUN_STARTED", "RUN_ENDED"):
            add(ms, f"— {kind.replace('_', ' ').lower()} —", None)

    # A walk of many small moves (a participant's WASD renews a MOVE_TO every 0.25 s) is one line.
    for agent in sorted({a for _, a, _ in moves}):
        walk: list[tuple[float, dict[str, Any]]] = []
        for ms, a, dest in moves + [(float("inf"), agent, {})]:
            if a != agent:
                continue
            if walk and ms - walk[-1][0] > WALK_GAP_MS:
                (t0, d0), (t1, d1) = walk[0], walk[-1]
                line = f"{agent} walks to ({d0.get('x')}, {d0.get('z')})"
                if len(walk) > 1:
                    line += f" … ({d1.get('x')}, {d1.get('z')}) ({len(walk)} moves over {(t1 - t0) / 1000.0:.1f} s)"
                add(t0, line, agent)
                walk = []
            walk.append((ms, dest))

    for r in _jsonl(run / "sidecar" / "decision_records.jsonl"):
        fb = r.get("fallback")
        if not fb:
            continue
        agent, did = r["agent_id"], r["decision_id"]
        ms = float(r["based_on_tick_id"]) * 1000.0 / TICK_HZ
        reason = str(fb.get("reason", "?"))
        calls = r.get("model_calls", [])
        if reason == "TIMEOUT":
            add(ms, f"{agent} took too long to decide (deadline missed) → waited", agent)
        elif reason == "FN1_HELD":
            wanted = _wanted(calls[-1].get("response_text") if calls else None, agent, names, did)
            add(ms, f"{agent} tried to leave a conversation without a goodbye → held. It wanted: {wanted}", agent)
        else:
            err = names.text(agent, str((calls[-1].get("error") if calls else "") or ""))[:140]
            add(ms, f"{agent}: unusable answer ({reason}) → waited. {err}", agent)

    if only:
        rows[:] = [r for r in rows if f" {only} " in f" {r[2]} " or "[DIRECTOR]" in r[2] or "— run" in r[2]]
    rows.sort()
    out = [f"# Transcript: {run.name}", "",
           "Evaluator-level: real names and raw answers of held decisions. Keep it local (D-90).", "",
           "```text", *[line for _, _, line in rows], "```"]
    for avatar, rep in possession_report(journal).items():
        # D-127: Robot R's lines to a possessed body, before, during and after the person drove it.
        spans = ", ".join(f"{_t(a)} to {_t(b)}" for a, b in rep["spans_ms"])
        first, last = rep["spans_ms"][0][0], rep["spans_ms"][-1][1]
        out += ["", f"## Possession: {avatar} (a person drove it {spans})", ""]
        for label, keep in (("before", lambda t: t < first), ("during", lambda t: first <= t <= last),
                            ("after", lambda t: t > last)):
            said = [e for e in journal if e["kind"] == "SPEECH_EMITTED" and e["payload"]["avatar_id"] == "robot_r"
                    and e["payload"].get("addressee_id") == avatar and keep(e["sim_time_ms"])]
            out.append(f"- Robot R's lines to {avatar} {label}: {len(said)}")
            out += [f"  - {_t(e['sim_time_ms'])} “{e['payload']['text']}”"
                    + (f" ⚑ reads like an accusation ({', '.join(accusation_words(e['payload']['text']))})"
                       if accusation_words(e["payload"]["text"]) else "") for e in said]
    return out


def cues(run: Path, avatar: str) -> list[str]:
    """One avatar's inner cues (D-118), the same lines as the panel: from viewer/lines_observer.jsonl,
    rebuilt from the run's logs when the run has none."""
    path = run / "viewer" / panel_lines.OBSERVER_FILE
    rows = panel_lines.read_jsonl(path)
    if not rows:
        from range_service.viewer import feed   # noqa: PLC0415

        obs, _ = feed.build_run(run, None, write=False)
        _, rows = panel_lines.build_run(run, obs, write=False)
    handles = panel_lines.handles_of(rows)
    return [panel_lines.render(r, handles) for r in panel_lines.in_order(rows)
            if r["panel"] == "CUES" and r["observer"] == avatar]


def main(argv: list[str] | None = None) -> int:
    from range_service.console import safe_console   # noqa: PLC0415
    safe_console()            # Windows pipes: 👍 and → never fail a tool (owner's PC, 2026-12-02)
    parser = argparse.ArgumentParser(prog="tools/transcript.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run", help="a run folder (as printed after 'Run folder:'), or 'latest'")
    parser.add_argument("--all", action="store_true", help="also glances, turns, waits and ambient displays")
    parser.add_argument("--agent", default=None, help="only this avatar (Director lines always shown)")
    parser.add_argument("--cues", default=None, metavar="AVATAR",
                        help="G4c-1: that avatar's inner cues, as the F8 panel shows them (D-118)")
    args = parser.parse_args(argv)
    try:
        run = resolve_run(args.run)
    except RunPathError as exc:
        print(f"FAIL  {exc}")
        return 2
    if args.cues:
        cue = cues(run, args.cues)
        print("\n".join(cue))
        return 0
    lines = build(run, args.all, args.agent)
    out = run / "transcript.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nWritten: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
