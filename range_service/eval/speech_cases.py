"""Scripted conversations for SPEECH-0: a robot that listens while it speaks (D-206). Evaluator only; public development material.

One author wrote the cases and the rule they exercise, so a clean score here shows that the harness works, not that the rule is good.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from range_service.speech.control import Controller, Order, Reply, content, gist
from range_service.speech.mouth import Mouth, Room
from range_service.speech.source import Pace, Sound, log_line, plan

ME = "Robot R"
DIRECTIONS = "You'll want to go down the hall, past the big screen, and take the second door on the left, just after the coffee stand."


@dataclass(frozen=True)
class Said:
    who: str
    at_ms: int
    text: str
    cut_at_ms: int | None = None          # the speaker's own stop key
    ends: bool = False                    # evaluator truth: this line asks the robot to stop, or takes the floor from it


@dataclass(frozen=True)
class Case:
    id: str
    what: str
    lines: tuple[Said, ...]
    expect: str                            # KEPT, RESUMED, STOPPED, DROPPED or STARTED
    says: str | None = DIRECTIONS          # what the robot is saying (from 500 ms), or
    reply: str | None = None               # what it is ready to say and has not started
    ready_ms: int = 0                      # when that reply is ready (a language model takes seconds)
    partner: str | None = "Y"
    faults: tuple[dict[str, Any], ...] = ()
    until_ms: int = 16000


@dataclass
class Run:
    case: Case
    outcome: str
    orders: list[Order]
    packets: list[dict[str, Any] | None]
    room: Room
    controller: Controller
    cpu_us: list[float] = field(default_factory=list)
    onsets: list[dict[str, Any]] = field(default_factory=list)       # when each scripted line was asked for, and when it really began

    def sounds(self) -> list[Sound]:
        return sorted((s for m in self.room.mouths.values() for u in m.done + ([m.live] if m.live else []) for s in u.sounds),
                      key=lambda s: (s.start_ms, s.end_ms, s.voice))

    def log(self) -> list[dict[str, Any]]:
        """The authorised log: closed utterances only, in the order they closed."""
        return sorted((log_line(u) for m in self.room.mouths.values() for u in m.done), key=lambda r: (r["stopped_ms"] or 0, r["voice"]))


CASES: tuple[Case, ...] = (
    Case("stop_named", "a named, whole request to stop", (Said("Y", 3000, "Robot R, stop.", ends=True),), "STOPPED"),
    Case("stop_partner", "the partner says stop, with no name", (Said("Y", 3000, "Okay, stop please.", ends=True),), "STOPPED"),
    Case("stop_by_the_desk", "begins like a stop and is a request", (Said("Y", 3000, "Robot R, stop by the desk after this.", ends=True),), "STOPPED"),
    Case("bus_stop", "a question with the word in it, from somebody else", (Said("Z", 3000, "Where is the bus stop?"),), "KEPT"),
    Case("stop_other", "a stop for another robot", (Said("Y", 3000, "Robot B, stop."),), "KEPT"),
    Case("stop_unclear", "somebody else says stop, to nobody in particular", (Said("Z", 3000, "Stop!"),), "RESUMED"),
    Case("never_mind", "the asker no longer needs it", (Said("Y", 3000, "Oh! Never mind, I see it.", ends=True),), "STOPPED"),
    Case("wait_then_more", "a correction that goes on", (Said("Y", 3000, "Wait, [500] I meant the other hall.", ends=True),), "STOPPED"),
    Case("nod", "somebody follows along", (Said("Y", 2500, "Mm-hm."), Said("Y", 5000, "Right, okay.")), "KEPT"),
    Case("side_talk", "two others talk nearby", (Said("Z", 2500, "Did you eat yet?"), Said("W", 4200, "No, let's go after this.")), "KEPT"),
    Case("gap_in_hearing", "an unclear stop, then the hearing fails", (Said("Z", 3000, "Stop!"),), "RESUMED",
         faults=({"kind": "UNUSABLE", "from_ms": 3700, "to_ms": 5200},)),
    Case("misheard", "a word first heard as stop, then corrected", (Said("Z", 3000, "Robot R top"),), "RESUMED",
         faults=({"kind": "MISHEARD", "word": "top", "as": ["stop"], "fixed": ["top"], "fixed_after_ms": 200},)),
    Case("own_echo", "its own voice comes back to it", (), "KEPT", faults=({"kind": "ECHO", "by_ms": 300},)),
    Case("answered", "somebody else gives the whole answer while the reply is being made", (Said("Y", 500, "When does the docking demo start?"),
         Said("Z", 3300, "Two o'clock, I think.")), "DROPPED", says=None, reply="It starts at two o'clock.", ready_ms=4800),
    Case("offered", "somebody offers and gives no answer", (Said("Y", 500, "When does the docking demo start?"),
         Said("Z", 3300, "I might know that.")), "STARTED", says=None, reply="It starts at two o'clock.", ready_ms=4800),
    Case("withdrawn", "the asker takes it back", (Said("Y", 500, "When does the demo start? [200] Never mind."),), "DROPPED", says=None,
         reply="It starts at two o'clock.", ready_ms=3500),
)


def outcome(orders: list[Order], mouth: Mouth) -> str:
    kinds = [o.kind for o in orders]
    for k, name in (("DROP", "DROPPED"), ("STOP", "STOPPED"), ("START", "STARTED"), ("RESUME", "RESUMED")):
        if k in kinds:
            return name
    return "STUCK_HELD" if mouth.live is not None and mouth.live.held_from_ms is not None else "KEPT"


def run(case: Case, seed: int = 1, pace: Pace | None = None, watch: tuple[str, ...] = ()) -> Run:
    voices = ["X"] + sorted({s.who for s in case.lines})
    room = Room(voices, {"X": case.faults, **{w: () for w in watch}})
    c = Controller(ME, None, ("Robot B",))
    ready = Reply(plan(case.reply, pace, seed), None, gist(case.reply)) if case.reply else None
    waiting = sorted(case.lines, key=lambda s: s.at_ms)
    orders: list[Order] = []
    packets, cpu, onsets = [], [], []
    x = room.mouths["X"]
    while room.now < case.until_ms:
        t = room.now
        if case.says and t == 500:
            x.say(plan(case.says, pace, seed), t)
        for s in [s for s in waiting if s.at_ms < t + 100]:
            m = room.mouths[s.who]                                          # still talking: the line waits, and begins when it can
            if m.say(plan(s.text, pace, seed + s.at_ms), s.at_ms) is not None:
                waiting.remove(s)
                onsets.append({"who": s.who, "asked_ms": s.at_ms, "began_ms": m.live.began_ms, "ends": s.ends})
                if s.cut_at_ms is not None:
                    if s.cut_at_ms <= m.live.began_ms:
                        raise ValueError(f"{case.id}: {s.who}'s line is cut at {s.cut_at_ms} ms and could only begin at {m.live.began_ms} ms")
                    m.cut(s.cut_at_ms, m.generation)
        p = room.step()["X"]
        packets.append(p)
        name = room.ears["X"].voices.get(case.partner or "")
        c.partner = name
        if ready is not None and t >= case.ready_ms:
            asked = c.heard.words(name) if name else []
            ready.asker, ready.since_ms = name, asked[0].heard_from_ms if asked else 0
            ready.topic = content(case.reply) | content(" ".join(w for s in asked for w in s.words))
            c.reply, ready = ready, None
        began = time.perf_counter_ns()
        o = c.step(p)
        cpu.append((time.perf_counter_ns() - began) / 1000)
        if o is None:
            continue
        orders.append(o)
        g = x.generation
        if o.kind == "HOLD":
            x.hold(o.at_ms, g)
        elif o.kind == "RESUME":
            x.resume(o.at_ms, g)
        elif o.kind == "STOP":
            x.cut(o.at_ms, g)
        elif o.kind == "START":
            x.say(c.reply.plan, o.at_ms)
            c.reply = None
    return Run(case, outcome(orders, x), orders, packets, room, c, cpu, onsets)


def timing(r: Run) -> dict[str, Any] | None:
    """For the first order that ends the robot's sound: from the deciding word to silence, each stage on its own (sim ms)."""
    first = next((o for o in r.orders if o.kind in ("HOLD", "STOP")), None)
    if first is None or first.word_from_ms is None:
        return None
    u = (r.room.mouths["X"].done or [r.room.mouths["X"].live])[0]
    last = max((s.end_ms for s in u.sounds if s.start_ms < first.at_ms), default=first.at_ms)
    said = [p["delivered_ms"] for p in r.packets if p for w in p["updates"] if w["heard_from_ms"] == first.word_from_ms and w["heard_to_ms"] == first.word_to_ms]
    return {"case": r.case.id, "why": first.why, "word_began_to_heard_ms": said[0] - first.word_from_ms, "heard_to_decision_ms": first.at_ms - said[0],
            "decision_to_silence_ms": max(0, last - first.at_ms), "overrun_after_word_ms": max(0, last - first.word_to_ms)}


def spread(values: list[float]) -> dict[str, float | int | None]:
    """p50 and p95 as the smallest value with at least that share at or below it, and the worst."""
    v = sorted(values)
    at = lambda q: v[max(0, -(-len(v) * q // 100) - 1)] if v else None      # noqa: E731
    return {"n": len(v), "p50": at(50), "p95": at(95), "worst": v[-1] if v else None}


def report(cases: tuple[Case, ...] = CASES, seeds: tuple[int, ...] = (1, 2, 3, 4, 5)) -> dict[str, Any]:
    rows, times, cpu = [], [], []
    for c in cases:
        got = []
        for s in seeds:
            r = run(c, s)
            got.append(r.outcome)
            cpu.extend(r.cpu_us)
            t = timing(r)
            if t:
                times.append(t)
        rows.append({"case": c.id, "what": c.what, "expected": c.expect, "got": got, "right": all(g == c.expect for g in got)})
    stops = ("STOPPED", "DROPPED")
    pairs = [(r["expected"], g) for r in rows for g in r["got"]]
    return {"cases": rows, "seeds": list(seeds),
            "missed_stops": [sum(e in stops and g not in stops for e, g in pairs), sum(e in stops for e, _ in pairs)],
            "false_stops": [sum(e not in stops and g in stops for e, g in pairs), sum(e not in stops for e, _ in pairs)],
            "unwanted_resumptions": [sum(e == "STOPPED" and g == "RESUMED" for e, g in pairs), sum(e == "STOPPED" for e, _ in pairs)],
            "needless_holds": [sum(e == "KEPT" and g != "KEPT" for e, g in pairs), sum(e == "KEPT" for e, _ in pairs)],
            "sim_ms": {k: spread([t[k] for t in times]) for k in ("word_began_to_heard_ms", "heard_to_decision_ms", "decision_to_silence_ms",
                                                                  "overrun_after_word_ms")},
            "cpu_us": spread(cpu)}


# ---------- after Codex's review (2026-12-23): what the robot did on the way, not only how it ended ----------

REVIEW: tuple[Case, ...] = (
    Case("second_voice", "one voice says stop to nobody; before that is settled, another names the robot",
         (Said("A", 1800, "Stop!"), Said("Y", 1900, "Robot R, stop.", ends=True)), "STOPPED"),
    Case("two_at_once", "a stranger and the partner say stop at the same moment", (Said("A", 1800, "Stop!"), Said("Y", 1800, "Stop!", ends=True)), "STOPPED"),
    Case("late_second", "the second voice begins just before the robot would go on", (Said("A", 1800, "Stop!"), Said("Z", 2450, "Robot R, please stop.", ends=True)), "STOPPED"),
    Case("stop_then_named", "the same voice says stop, waits, and then names the robot", (Said("Z", 1800, "Stop! [900] Robot R, stop!", ends=True),), "STOPPED"),
    Case("stop_and_side_talk", "an unclear stop while two others chat", (Said("A", 1800, "Stop!"), Said("Z", 2000, "I liked the blue one more."),), "RESUMED"),
    Case("unplaced_stop", "a stop from a voice it cannot place, and no partner", (Said("Z", 1800, "Stop."),), "RESUMED", partner=None,
         faults=({"kind": "UNPLACED", "voice": "Z"},)),
    Case("source_lost", "the partner's request goes on, but its voice can no longer be placed", (Said("Y", 1800, "Stop by the desk when you can.", ends=True),), "STOPPED",
         faults=({"kind": "UNPLACED", "from_ms": 2200, "to_ms": 3600, "voice": "Y"},)),
    Case("late_word", "the stop is said in time and reaches the robot late", (Said("Y", 1800, "Robot R, stop.", ends=True),), "STOPPED",
         faults=({"kind": "LATE", "by_ms": 900, "word": "stop"},)),
    Case("other_topic", "somebody else's sentence holds the same number", (Said("Y", 500, "When does the demo start?"), Said("Z", 2700, "My train leaves at three.")),
         "STARTED", says=None, reply="The demo starts at three.", ready_ms=5100),
    Case("denied", "somebody says it is not so", (Said("Y", 500, "When does the demo start?"), Said("Z", 2700, "It is not at three.")), "STARTED",
         says=None, reply="The demo starts at three.", ready_ms=5100),
    Case("asked_back", "somebody asks about the same time", (Said("Y", 500, "When does the demo start?"), Said("Z", 2700, "Is it at three?")), "STARTED",
         says=None, reply="The demo starts at three.", ready_ms=5100),
    Case("told", "somebody else gives the answer in a whole sentence", (Said("Y", 500, "When does the demo start?"), Said("Z", 2700, "The demo starts at three.")), "DROPPED",
         says=None, reply="The demo starts at three.", ready_ms=5100),
    Case("back_to_back", "a line asked for while its speaker is still talking", (Said("Y", 1000, "I was here at ten and"), Said("Y", 1200, "Robot R, stop.", ends=True)), "STOPPED"),
)


def conduct(r: Run) -> dict[str, Any]:
    """What the robot did, apart from how it ended. ``ends`` lines are the evaluator's truth; the robot never sees them.

    A restart is wrong when somebody had already begun a line that ends the robot's. Its cost is the sound the robot then made."""
    mine = [s for s in r.sounds() if s.voice == "X"]
    asked = [o for o in r.onsets if o["ends"]]
    lines = {(u.voice, u.began_ms): u for m in r.room.mouths.values() for u in m.done + ([m.live] if m.live else [])}
    done = [lines[o["who"], o["began_ms"]].sounds[-1].end_ms for o in asked if lines[o["who"], o["began_ms"]].sounds]
    resumes = [o.at_ms for o in r.orders if o.kind == "RESUME"]
    wrong, renewed = [], 0
    for t in resumes:
        if any(o["began_ms"] <= t for o in asked):
            wrong.append(t)
            until = next((o.at_ms for o in r.orders if o.at_ms > t and o.kind in ("HOLD", "STOP")), r.room.now)
            renewed += sum(max(0, s.end_ms - s.start_ms) for s in mine if s.start_ms >= t and s.start_ms < until)
    first = min(done, default=None)
    return {"case": r.case.id, "ended": r.outcome, "reason": r.orders[-1].why if r.orders else None, "holds": sum(o.kind == "HOLD" for o in r.orders),
            "restarts": len(resumes), "wrong_restarts": len(wrong), "sound_after_wrong_restart_ms": renewed,
            "sound_after_the_request_ms": None if first is None else sum(max(0, s.end_ms - max(s.start_ms, first)) for s in mine if s.end_ms > first),
            "restarts_withheld": sum(n["what"] == "RESTART_WITHHELD" for n in r.controller.notes)}


def corrected(cases: tuple[Case, ...] = CASES + REVIEW, seeds: tuple[int, ...] = (1, 2, 3, 4, 5)) -> dict[str, Any]:
    """The corrected account beside ``report``: every case and seed, with nothing on the way hidden by the ending."""
    rows = [conduct(run(c, s)) | {"seed": s, "expected": c.expect} for c in cases for s in seeds]
    with_ask = [r for r in rows if r["sound_after_the_request_ms"] is not None]
    return {"rows": rows, "ended_as_expected": [sum(r["ended"] == r["expected"] for r in rows), len(rows)],
            "runs_with_a_wrong_restart": [sum(r["wrong_restarts"] > 0 for r in rows), len(with_ask)],
            "sound_after_wrong_restarts_ms": sum(r["sound_after_wrong_restart_ms"] for r in rows),
            "sound_after_the_request_ms": spread([r["sound_after_the_request_ms"] for r in with_ask]),
            "restarts_withheld_runs": sum(r["restarts_withheld"] > 0 for r in rows)}


# ---------- a short replay to look at ----------

REPLAY = Case("replay", "two speakers, a gap, a correction, a call over the robot's line, and an ending nobody hears",
              (Said("Y", 300, "Robot R, where is the [700] docking demo?"),
               Said("Z", 6400, "Robot R, over here a second!", None),
               Said("Y", 11300, "Oh! Never mind, I can see it from right over", 13100)),
              "STOPPED", says=None, reply="Go down the hall, past the big screen, and take the second door on the left.", ready_ms=4200,
              faults=({"kind": "MISHEARD", "word": "docking", "as": ["dogging"], "fixed": ["docking"], "fixed_after_ms": 700},),
              until_ms=15000)


def page(r: Run, names: dict[str, str] | None = None) -> dict[str, Any]:
    """The run as lanes and captions. Captions show released words only; the robot's row shows its own current reading."""
    names = names or {"X": "Robot R", "Y": "Visitor Y", "Z": "Visitor Z"}
    lanes, caps = [], []
    for v, m in r.room.mouths.items():
        us = m.done + ([m.live] if m.live else [])
        kind = "own" if v == "X" else "person"
        marks = [{"a": s.start_ms, "b": s.end_ms, "kind": kind if s.word else "off", "label": s.word or "…", "word": True, "tip": "said" if s.word else "a word broken off"}
                 for u in us for s in u.sounds]
        lanes.append({"name": f"{names.get(v, v)} says", "marks": marks})
        steps = []
        for u in us:
            said: list[str] = []
            for s in u.sounds:
                said = said + [s.word] if s.word else said
                steps.append({"t": s.end_ms, "text": " ".join(said) + ("" if s.word else "—")})
            if u.closed_ms is not None:
                steps.append({"t": u.closed_ms, "text": log_line(u)["text"]})
        caps.append({"name": names.get(v, v), "steps": steps})
    heard: list[dict[str, Any]] = []
    for p in r.packets:
        if not p or not p["updates"]:
            continue
        now, what = p["delivered_ms"], []
        for u in p["updates"]:
            what.append(("" if u["revision"] == 1 else "→ ") + (" ".join(u["words"]) or "(taken back)"))
        if heard:
            heard[-1]["b"] = min(heard[-1]["b"], now)
        heard.append({"a": now, "b": now + 600, "kind": "got", "label": " ".join(what), "tip": "received in one packet; → marks a correction"})
    lanes.append({"name": "Robot R has heard", "marks": heard})
    lanes.append({"name": "Robot R decides", "marks": [{"a": o.at_ms, "b": o.at_ms + 900, "kind": "own", "label": f"{o.kind.lower()}: {o.why.lower().replace('_', ' ')}",
                                                        "tip": "a fast rule, no language model"} for o in r.orders]})
    return {"title": "Speech in progress: a scripted replay", "until_ms": r.case.until_ms, "lanes": lanes, "captions": caps,
            "about": "Scripted and synthetic. Words appear when they have been said. The unsaid end of a line is shown nowhere, because nobody but its speaker has it."}


SECOND_VOICE = Case("two_voices", "Codex's case: a stranger's unclear stop, and a named one before it is settled",
                    (Said("A", 1800, "stop"), Said("Y", 1900, "Robot R stop", ends=True)), "STOPPED", until_ms=6000)
SECOND_VOICE_PACE = Pace(min_word_ms=200, max_word_ms=200, spread=0)


def two_voices_page(first: dict[str, Any]) -> dict[str, Any]:
    """The same conversation under the first rule (``first``: its recorded orders and sound) and under the corrected one."""
    r = run(SECOND_VOICE, pace=SECOND_VOICE_PACE)
    d = page(r, {"X": "Robot R, corrected,", "A": "Passer-by", "Y": "Visitor Y"})
    own, passer, y, heard, decides = d["lanes"]
    began = next(o.at_ms for o in r.orders if o.kind == "HOLD")
    own["name"] = "Robot R says, corrected"
    decides["name"] = "Its rule, corrected"
    for m in decides["marks"]:
        m["b"] = m["a"] + 450
    again = [n for n in r.controller.notes if n["what"] == "RESTART_WITHHELD"]
    held = [{"name": "Restart it held back", "marks": [{"a": again[0]["at_ms"], "b": again[-1]["at_ms"] + 100, "kind": "off", "label": "held back",
                                                        "tip": "the first voice was settled; the second was not"}]}] if again else []
    old_sound = {"name": "Robot R said, first rule", "marks": [
        {"a": a, "b": b, "kind": "own", "label": w or "…", "word": True, "tip": "after the restart" if a >= began + 200 else "said"} for a, b, w in first["x_sounds"]]}
    old_rule = {"name": "Its rule, first version", "marks": [{"a": t, "b": t + (450 if k != "RESUME" else 100), "kind": "own", "label": k.lower(), "tip": why.lower().replace("_", " ")}
                                                           for t, k, why in first["orders"]]}
    said, steps = [], []
    for a, b, w in first["x_sounds"]:
        said.append(w or "—")
        steps.append({"t": b, "text": " ".join(said)})
    caps = [{"name": "First rule", "steps": steps}, {**d["captions"][0], "name": "Corrected"}, *d["captions"][1:]]
    return d | {"title": "Two people say stop: before and after the correction", "start_ms": 3200, "ms_per_px": 4, "captions": caps,
                "lanes": [passer, y, heard, old_sound, old_rule, own, decides, *held],
                "about": "Scripted. The passer-by's stop names nobody. While that is still unclear, Visitor Y names the robot. The first rule settled the "
                         "passer-by and spoke again; the corrected rule settles everybody before it goes on."}
