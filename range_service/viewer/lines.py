"""The readable lines of the speech log (D-117), the inner cues panel (D-118) and tools/transcript.py:
one formatter, so live, replay and transcript say the same thing in the same words (G4c-1).

Display only: none of these lines ever reaches an agent's prompt.

- **GLOBAL** (``speech_global.jsonl``): everything said in the venue, from the journal: every
  ``SPEECH_EMITTED`` and every PA announcement (``COMMS_EVENT`` on the PA channel), with the run
  time, speaker, addressee or "anyone nearby", channel; lines the Director made (an NPC told to say
  something, a PA announcement by the Director or a recipe) tagged ``[DIRECTOR]``. Speakers by
  avatar id, as the world view shows them. Seats: Spectator, Director, Evaluator (VIEW_SPEECH_GLOBAL).
- **LOCAL** (``lines_observer.jsonl``, panel LOCAL): what one avatar heard, from its own hearing
  records (the viewer feed's ``hearing`` lane): distance, clarity, and ``FAINT`` when the hearing model
  degraded it; people by that observer's handles (P1, P2, D-111/D-116), never by real id.
- **CUES** (``lines_observer.jsonl``, panel CUES): that avatar's observer feed in words: heard X,
  noticed or lost a person, read a sign (untrusted text), heard a sound, glanced, started an activity
  and its wake conditions, decided (actions, policy, time taken), missed a deadline, held by FN-1,
  guided someone (FN-8), an action refused or dropped. Evidence and decisions only: no invented
  monologue, no judgment about people (D-13), no new model output.

Each line record: ``{"schema_version", "panel", "observer", "t_ms", "text", "who", "style", "director"}``;
``who`` keys a color per speaker. People in LOCAL and CUES text are written as the observer's track
placeholders ``⟨anon_…⟩``, and ``HANDLES`` records carry the observer's handles as it gives them (its
prompts, D-111/D-116). ``render`` resolves a placeholder to the handle (P1), else "someone (…ab12)",
and for the Evaluator seat adds who it really was (D-90). The stored lines therefore do not depend on
when a handle became known: live and rebuilt lines are the same records; a live panel fills names
in as handles arrive. Godot's panels render with the same rule (text_panel.gd, ``render``).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterable

SCHEMA_VERSION = "1.0"
GLOBAL_FILE = "speech_global.jsonl"
OBSERVER_FILE = "lines_observer.jsonl"


def stamp(ms: Any) -> str:
    """The run time as every line shows it (tools/transcript.py uses the same)."""
    return f"{float(ms) / 1000.0:6.1f} s"


def speech_text(ms: Any, speaker: str, to: Any, channel: str, text: str, director: bool = False) -> str:
    """A GLOBAL line. The speaker and the addressee are marked ⟦name⟧ so a panel can show names in
    bold and in their own color without searching the spoken words (owner, 2026-11-30); ``render``
    drops the marks, so the text read (transcript.py, the panel) is unchanged."""
    return (f"{stamp(ms)}  {'[DIRECTOR] ' if director else ''}⟦{speaker}⟧ → {f'⟦{to}⟧' if to else 'anyone nearby'} "
            f"[{channel}]: “{text}”")


PLACEHOLDER = re.compile(r"⟨(anon_[a-z0-9]{10})⟩")
NAME = re.compile(r"⟦([^⟦⟧]+)⟧")              # a speaker or addressee in a GLOBAL line (an avatar id, or PA)


def _rec(panel: str, observer: str | None, t_ms: int, text: str, who: str | None, style: str = "NORMAL",
         director: bool = False, line_id: str | None = None, **_ignored: Any) -> dict[str, Any]:
    rec = {"schema_version": SCHEMA_VERSION, "panel": panel, "observer": observer, "t_ms": int(t_ms), "text": text,
           "who": who, "style": style, "director": director}
    if line_id is not None:
        rec["line_id"] = line_id          # G4c-2 (D-129): a spoken line's journal event id, what a rating names
    return rec


def handles_of(rows: Iterable[dict[str, Any]]) -> dict[str, dict[str, str]]:
    """observer -> {track: handle}, from the HANDLES records (a handle once given is kept, D-111)."""
    out: dict[str, dict[str, str]] = {}
    for r in rows:
        if r.get("panel") == "HANDLES":
            per = out.setdefault(str(r["observer"]), {})
            for h, track in (r.get("handles") or {}).items():
                per.setdefault(str(track), str(h))
    return out


def render(rec: dict[str, Any], handles: dict[str, dict[str, str]], real: dict[str, dict[str, str]] | None = None) -> str:
    """A line's text as shown: each ⟨track⟩ as the observer's handle (P1) or "someone (…ab12)"; with
    ``real`` (the Evaluator seat's truth: observer -> track -> avatar) followed by "(visitor_x)"."""
    per = handles.get(str(rec.get("observer")), {})
    truth = (real or {}).get(str(rec.get("observer")), {})

    def name(m: re.Match) -> str:
        track = m.group(1)
        shown = per.get(track) or f"someone (…{track[-4:]})"
        return f"{shown} ({truth[track]})" if track in truth else shown
    return NAME.sub(lambda m: m.group(1), PLACEHOLDER.sub(name, str(rec.get("text", ""))))


# ---------------------------------------------------------------------------------------------
# GLOBAL: from the journal
# ---------------------------------------------------------------------------------------------

class GlobalLines:
    """Feed journal entries in order; ``take()`` returns finished lines. Lines of one tick wait for
    the tick to end (a Director's NPC line is journaled as speech, then as the intervention)."""

    def __init__(self) -> None:
        self._tick: list[dict[str, Any]] = []
        self._tick_ms: int | None = None
        self._out: list[dict[str, Any]] = []

    def entry(self, e: dict[str, Any]) -> None:
        t = int(e.get("sim_time_ms", 0))
        if self._tick_ms is not None and t != self._tick_ms:
            self._close_tick()
        self._tick_ms = t
        self._tick.append(e)
        if e["kind"] == "RUN_ENDED":
            self._close_tick()

    def _close_tick(self) -> None:
        said_by_director = set()
        for e in self._tick:
            if e["kind"] == "INTERVENTION" and (e.get("payload") or {}).get("status") == "APPLIED":
                req = e["payload"].get("request") or {}
                if req.get("operation") == "NPC_SAY":
                    said_by_director.add((req.get("target_id"), (req.get("args") or {}).get("text")))
        for e in self._tick:
            p = e.get("payload") or {}
            if e["kind"] == "SPEECH_EMITTED":
                director = (p["avatar_id"], p.get("text")) in said_by_director
                self._out.append(_rec("GLOBAL", None, e["sim_time_ms"], speech_text(
                    e["sim_time_ms"], p["avatar_id"], p.get("addressee_id"), p.get("channel", "LOCAL"), p.get("text", ""),
                    director), p["avatar_id"], director=director, line_id=p.get("event_id")))
            elif e["kind"] == "COMMS_EVENT" and p.get("channel") == "PA":
                sender = str(p.get("sender_id") or "PA")
                director = sender == "director" or sender.startswith("recipe:")
                t = int(p.get("emitted_at_ms", e["sim_time_ms"]))
                self._out.append(_rec("GLOBAL", None, t, speech_text(t, "PA" if director else sender, None, "PA",
                                                                      p.get("text", ""), director), "PA", director=director))
        self._tick, self._tick_ms = [], None

    def take(self, final: bool = False) -> list[dict[str, Any]]:
        if final and self._tick:
            self._close_tick()
        out, self._out = self._out, []
        return out


def global_lines(journal: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    g = GlobalLines()
    for e in journal:
        g.entry(e)
    return g.take(final=True)


# ---------------------------------------------------------------------------------------------
# LOCAL and CUES: from one observer's viewer feed records
# ---------------------------------------------------------------------------------------------

ACTION_WORDS = {"MOVE_TO": "walk", "LOOK_AT": "look", "TURN_TO": "turn", "SPEAK": "say", "GESTURE": "gesture",
                "EXPRESS": "show", "WAIT": "wait", "YIELD": "yield", "NO_OP": "do nothing",
                "REQUEST_CLARIFICATION": "ask"}


class ObserverLines:
    """Feed viewer records (audience OBSERVER) in order; ``take()`` returns new LOCAL and CUES lines."""

    def __init__(self) -> None:
        self._handles: dict[str, dict[str, str]] = {}      # observer -> track -> handle
        self._signs: dict[str, set[str]] = {}
        self._sounds: dict[str, set[str]] = {}
        self._sent: dict[str, dict[str, Any]] = {}
        self._out: list[dict[str, Any]] = []

    # ---- names ----
    def who(self, observer: str, track: Any) -> tuple[str, dict[str, str]]:
        """A person, as a placeholder for the observer's own track (``render`` names it)."""
        if not track:
            return "someone unseen", {}
        return f"⟨{track}⟩", {}

    def _cue(self, observer: str, t: int, text: str, refs: dict[str, str] | None = None, style: str = "NORMAL") -> None:
        self._out.append(_rec("CUES", observer, t, f"{stamp(t)}  {text}", None, style, refs=refs))

    def _args(self, observer: str, action: str, args: dict[str, Any]) -> tuple[str, dict[str, str]]:
        bits, refs = [ACTION_WORDS.get(action, action.lower())], {}
        for key in ("addressee_id", "target_id", "to_id"):
            if args.get(key):
                name, r = self.who(observer, args[key])
                bits.append(f"→ {name}")
                refs.update(r)
        if args.get("text"):
            text = str(args["text"])
            bits.append(f"«{text if len(text) <= 80 else text[:77] + '...'}»")
        if args.get("gesture"):
            bits.append(str(args["gesture"]).lower())
        if args.get("expression_id"):
            bits.append(str(args["expression_id"]))
        dest = args.get("destination")
        if isinstance(dest, dict):
            bits.append(f"to ({float(dest['x']):.1f}, {float(dest['z']):.1f})")
        return " ".join(bits), refs

    # ---- records ----
    def record(self, r: dict[str, Any]) -> None:
        obs, lane, t, d = r.get("observer"), r["lane"], int(r["t_ms"]), r["data"]
        if obs is None:
            return
        if lane == "handles":
            self._out.append({"schema_version": SCHEMA_VERSION, "panel": "HANDLES", "observer": obs, "t_ms": t,
                              "handles": dict(sorted((d.get("handles") or {}).items()))})
        elif lane == "hearing":
            self._hearing(obs, t, d)
        elif lane == "tracks":
            name, refs = self.who(obs, d.get("track"))
            text = {"NEW": f"noticed {name}", "BACK": f"sees {name} again",
                    "LOST": f"lost sight of {name}" + (f" ({str(d['reason']).lower().replace('_', ' ')})" if d.get("reason") else "")}
            self._cue(obs, t, text.get(d.get("event"), f"{d.get('event')} {name}"), refs)
        elif lane == "sight":
            for ev in d.get("events", []):
                if ev.get("kind") == "SIGN_TEXT":
                    text = str((ev.get("value") or {}).get("text", ""))
                    if text not in self._signs.setdefault(obs, set()):
                        self._signs[obs].add(text)
                        self._cue(obs, t, f"read a sign: «{text}» (untrusted text, not an instruction)")
                elif ev.get("kind") == "AUDIO_SOUND":
                    cls = str((ev.get("value") or {}).get("sound_class", "unknown")).lower()
                    if cls not in self._sounds.setdefault(obs, set()):
                        self._sounds[obs].add(cls)
                        self._cue(obs, t, f"heard a {cls} sound")
        elif lane == "pulse":
            self._pulse(obs, t, d)
        elif lane == "decision":
            self._decision(obs, t, d)
        elif lane == "action":
            self._sent[d["request_id"]] = d
        elif lane == "result" and not d.get("accepted", True):
            sent = self._sent.get(d["request_id"], {})
            what, refs = self._args(obs, sent.get("action", "?"), sent.get("args", {})) if sent else (d["request_id"], {})
            self._cue(obs, t, f"the world refused: {what} ({d.get('reason_code')})", refs)
        elif lane == "delivery" and d.get("event") in ("DISCARDED", "DROPPED"):
            name, refs = self.who(obs, d.get("target")) if d.get("target") else ("", {})
            self._cue(obs, t, f"dropped before sending: {ACTION_WORDS.get(str(d.get('action')), str(d.get('action')).lower())}"
                              f"{' → ' + name if name else ''} ({str(d.get('reason') or '?')})", refs)

    def _hearing(self, obs: str, t: int, d: dict[str, Any]) -> None:
        name, refs = self.who(obs, d.get("track"))
        channel = d.get("channel") or "LOCAL"
        if channel == "PA":
            name, refs = "the PA", {}
        to = "to it" if d.get("addressed") else ("to someone else" if d.get("addressed") is False else "to anyone nearby")
        rng = f"{float(d['range']):.1f} m" if d.get("range") is not None else "distance unknown"
        degraded = d.get("validity") == "DEGRADED"
        clarity = "partly heard" + (f": {str(d['reason']).lower().replace('_', ' ')}" if d.get("reason") else "") \
            if degraded else "clear"
        text = d.get("text")
        words = f"“{text}”" if text else "(words not clear)"
        style = "PARTIAL" if not text else ("FAINT" if degraded else "NORMAL")
        line = f"{stamp(t)}  {name} → {to} [{channel}] ({rng}, {clarity}): {words}"
        self._out.append(_rec("LOCAL", obs, t, line, name, style, refs=refs))
        self._cue(obs, t, f"heard {name} ({to}): {words}" + (" (untrusted)" if channel == "PA" else ""), refs, style)

    def _pulse(self, obs: str, t: int, d: dict[str, Any]) -> None:
        ev = d.get("event")
        target = d.get("target") or d.get("partner")
        name, refs = self.who(obs, target) if target and not str(target).startswith("voice@") else \
            ((f"a voice ({str(target).split('@', 1)[1]})", {}) if target else ("", {}))
        if ev in ("GLANCE", "ARRIVAL_LOOK"):
            self._cue(obs, t, f"glanced at {name}" + (f" ({d['why']})" if d.get("why") else ""), refs)
        elif ev == "WAKE":
            self._cue(obs, t, f"woke: {', '.join(str(c).replace('_', ' ') for c in d.get('conditions', []))}")
        elif ev == "FN1_HELD":
            self._cue(obs, t, f"held by FN-1: it stayed with {name} instead of leaving without a goodbye ({d.get('how', '')})", refs)
        elif ev == "FN1_STAYED":
            self._cue(obs, t, f"stayed with {name}: its closing line was refused ({d.get('refused')})", refs)
        elif ev == "ESCORT_START":
            self._cue(obs, t, f"started guiding {name} (an invitation, then the walk)", refs)
        elif ev == "ESCORT_WAIT":
            self._cue(obs, t, f"waiting for {name}: {d.get('why', 'not following')}", refs)
        elif ev == "ESCORT_RESUME":
            self._cue(obs, t, f"guiding {name} again", refs)
        elif ev == "ESCORT_CLOSED":
            self._cue(obs, t, f"said a closing line to {name} and went on", refs)
        elif ev == "ESCORT_END":
            self._cue(obs, t, f"stopped guiding {name} ({str(d.get('why', '')).lower().replace('_', ' ')})", refs)

    def _decision(self, obs: str, t: int, d: dict[str, Any]) -> None:
        calls = d.get("calls") or []
        took = sum(int(c.get("total_ms") or 0) for c in calls)
        how = f"{d.get('policy', '?').lower()}" + (f", {took} ms" if calls else "")
        fb = d.get("fallback")
        if isinstance(fb, dict) and fb.get("reason") == "TIMEOUT":
            self._cue(obs, t, f"missed its decision deadline ({how}): waited instead")
        elif isinstance(fb, dict) and fb.get("reason") not in (None, "FN1_HELD"):
            self._cue(obs, t, f"could not use its answer ({fb.get('reason')}, {how}): waited instead")
        triggers = ", ".join(str(x).lower().replace("_", " ") for x in d.get("triggers", [])) or "none"
        self._cue(obs, t, f"decided ({how}; because: {triggers})")
        act = d.get("activity")
        if isinstance(act, dict) and act.get("source") != "CONTINUED":
            name, refs = self.who(obs, act.get("target_id")) if act.get("target_id") else ("", {})
            wake = [k if v is True else f"{k}={v}" for w in act.get("wake_if", []) for k, v in w.items()]
            self._cue(obs, t, f"activity {str(act.get('kind', '?')).lower()}{' with ' + name if name else ''}"
                              f"; wakes if: {', '.join(wake) if wake else 'nothing'}", refs)

    def take(self) -> list[dict[str, Any]]:
        out, self._out = self._out, []
        return out


LANE_ORDER = {lane: i for i, lane in enumerate(("meta", "handles", "sight", "tracks", "hearing", "pulse", "decision",
                                                "action", "delivery", "result", "beacon", "intervention"))}


def observer_lines(records: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Replay: the records in the order a live run meets them (by time; an action before its result)."""
    o = ObserverLines()
    rows = [r for r in records if r.get("audience", "OBSERVER") == "OBSERVER"]
    for r in sorted(rows, key=lambda r: (int(r["t_ms"]), LANE_ORDER.get(r["lane"], 99))):
        o.record(r)
    return o.take()


# ---------------------------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------------------------

def in_order(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Lines in run-time order (stable: lines of the same instant keep the order they were made in)."""
    return sorted(rows, key=lambda r: int(r["t_ms"]))


def same(a: list[dict[str, Any]], b: list[dict[str, Any]]) -> bool:
    """The same lines (live against the rebuilt ones), whatever order the sources were read in."""
    key = lambda r: json.dumps(r, sort_keys=True, ensure_ascii=False)   # noqa: E731
    return sorted(key(r) for r in a) == sorted(key(r) for r in b)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def build_run(run_dir: Path, observer_records: list[dict[str, Any]], write: bool = True,
              people: Iterable[str] | None = None) -> tuple[list[dict], list[dict]]:
    """The lines of a finished run, from its journal and its rebuilt viewer feed (replay, D-93).
    ``people``: avatars no agent ran (default: the manifest's participant)."""
    journal = read_jsonl(run_dir / "journal.jsonl")
    if people is None:
        manifest = run_dir / "run_manifest.json"
        part = json.loads(manifest.read_text(encoding="utf-8")).get("participant") if manifest.is_file() else None
        people = [part["avatar_id"]] if part else []
    glob = in_order(global_lines(journal))
    obs = in_order(observer_lines(list(observer_records) + people_records(journal, people)))
    if write:
        (run_dir / "viewer").mkdir(parents=True, exist_ok=True)
        for name, rows in ((GLOBAL_FILE, glob), (OBSERVER_FILE, obs)):
            (run_dir / "viewer" / name).write_text("".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n"
                                                           for r in rows), encoding="utf-8")
    return glob, obs


def people_records(journal: Iterable[dict[str, Any]], people: Iterable[str]) -> list[dict[str, Any]]:
    """The viewer records of avatars no agent runs (a participant's, D-120): from their own packets in
    the journal (OBSERVATION_DELIVERED), as the sidecar would build them for an agent."""
    from .feed import FeedBuilder   # noqa: PLC0415

    people = set(people)
    builder = FeedBuilder()
    for e in journal:
        if e.get("kind") == "OBSERVATION_DELIVERED" and e.get("actor_id") in people:
            builder.packet(e["payload"])
    return builder.take()[0]


class LiveLines:
    """The live lines of a watched run: the sidecar feeds the viewer records it writes, and tails the
    journal Godot writes (speech, PA and interventions are flushed as they happen, D-117). ``people``:
    avatars no agent runs (a participant's): their LOCAL and CUES lines come from their own packets."""

    def __init__(self, viewer_dir: Path, journal_path: Path, people: Iterable[str] = ()) -> None:
        self.dir = viewer_dir
        self.journal_path = journal_path
        self.people = set(people)
        from .feed import FeedBuilder   # noqa: PLC0415

        self._people_feed = FeedBuilder()
        self._global = GlobalLines()
        self._observer = ObserverLines()
        self._pos = 0
        self._partial = ""
        self._files = {"GLOBAL": (viewer_dir / GLOBAL_FILE).open("w", encoding="utf-8"),
                       "OBSERVER": (viewer_dir / OBSERVER_FILE).open("w", encoding="utf-8")}

    def records(self, records: Iterable[dict[str, Any]]) -> None:
        for r in records:
            if r.get("audience") == "OBSERVER":
                self._observer.record(r)

    def _tail(self) -> None:
        if not self.journal_path.is_file():
            return
        with self.journal_path.open("r", encoding="utf-8") as fh:
            fh.seek(self._pos)
            chunk = fh.read()
            self._pos = fh.tell()
        text = self._partial + chunk
        lines = text.split("\n")
        self._partial = lines.pop()                       # an unfinished last line waits for the rest
        for line in lines:
            if line.strip():
                e = json.loads(line)
                self._global.entry(e)
                if e.get("kind") == "OBSERVATION_DELIVERED" and e.get("actor_id") in self.people:
                    self._people_feed.packet(e["payload"])
        for r in self._people_feed.take()[0]:
            self._observer.record(r)

    def flush(self, final: bool = False) -> None:
        self._tail()
        for key, rows in (("GLOBAL", self._global.take(final)), ("OBSERVER", self._observer.take())):
            if rows:
                fh = self._files[key]
                for r in rows:
                    fh.write(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n")
                fh.flush()

    def close(self) -> None:
        self.flush(final=True)
        for fh in self._files.values():
            fh.close()
