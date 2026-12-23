"""PRISM Q-A's offline corpus (S2-4): synthetic scenes as one observer receives them. EVALUATOR-LEVEL.

Each scene is a short episode around Robot R (the observer, at the origin, facing -z): people placed by range and
bearing, a conversation state, Robot R's own earlier line, and the lines it hears. A scene is turned into exactly what a
real run would hold:

- the observer's **packets** (``OBSERVATION_DELIVERED`` payloads, contract-valid, every 100 ms): people in the 120-degree
  view cone as ``VISUAL_PRESENCE``; a line as ``AUDIO_SPEECH`` (placed on its speaker's track when the speaker is in
  view, otherwise an unplaced voice with a bearing only) and later ``AUDIO_SPEECH_END``;
- the **journal** entries the evaluator reads (``SPEECH_EMITTED``, ``COMMS_EVENT``, ``OBSERVATION_DELIVERED``);
- the **labels** (whom each line was meant for, and whether the observer's evidence left it open), in the shape of
  ``configs/labels/`` files. Labels never reach the packets: the reader sees only what an A0 observer would.

Scenes come from templates (a direct bid in front, a rear repair, an established partner, a group talking among
itself, overlapping voices, an aside, a cheer, a name called across the hall, a question to a group, an announcement,
self-talk, a conflicting call, an unseen voice). Each template is expanded into variants that change voice level,
range and orientation independently (S2c §10.3: a loudness shortcut must not pass). Each split draws its words from
its own phrasing pool and its own parameter combinations, so the held-out and sealed scenes test whether a rule
generalises past the words and numbers it was tuned on.

The corpus is synthetic. It checks a reader's logic on many controlled cases; it says nothing about real speech, real
people or Godot's own scenes, which are scored separately (``prism_eval.run_rows``).
"""

from __future__ import annotations

import hashlib
import json
import math
import random
from typing import Any

OBSERVER = "robot_r"
PACKET_MS = 100
HALF_FOV = math.radians(60)
SPLITS = ("dev", "heldout", "sealed")

# Words per split. A rule tuned on "dev" never saw the "heldout" or "sealed" phrasings.
PHRASES: dict[str, dict[str, list[str]]] = {
    "bid": {"dev": ["Excuse me, could you help me?", "Hi there, can you tell me where the stage is?",
                    "Robot, which way to the exit?"],
            "heldout": ["Hey, do you know where I can find the cafe?", "Pardon me, are you the guide here?",
                        "Hello robot, could you point me to registration?"],
            "sealed": ["Sorry to bother you, where are the restrooms?", "Can I ask you something quickly?",
                       "Robot, could you show me the demo area?"]},
    "followup": {"dev": ["And after that, which way?", "Thanks, and is it far?"],
                 "heldout": ["Okay, and then left or right?", "Got it, how long does it take?"],
                 "sealed": ["Right, and is there a lift?", "Cool, and when does it open?"]},
    "repair": {"dev": ["Sorry, wait, I'm over here.", "Hold on, I'm behind you."],
               "heldout": ["Wait up, I'm back here!", "Hang on, I'm right behind you."],
               "sealed": ["Slow down, I'm over here.", "One second, I'm behind you!"]},
    "group_talk": {"dev": ["Did you see the drone demo earlier?", "I think we should get lunch first."],
                   "heldout": ["That booth had free stickers, did you get one?", "My feet are killing me."],
                   "sealed": ["Which talk are you going to next?", "Let's meet the others at two."]},
    "aside": {"dev": ["Let's wait for the others.", "Can you hold my bag a sec?"],
              "heldout": ["Text Sam where we are.", "Do you have the tickets?"],
              "sealed": ["Grab us a map, will you?", "Is your phone charged?"]},
    "cheer": {"dev": ["Woohoo!", "Yes! Amazing!"], "heldout": ["Bravo!", "Wow, look at that!"],
              "sealed": ["Whoa, nice one!", "Yeah! Go go go!"]},
    "name_call": {"dev": ["Maria! Over here!", "Tom, wait for me!"], "heldout": ["Priya! We're over here!", "Alex, come see this!"],
                  "sealed": ["Jordan! This way!", "Kim, hurry up!"]},
    "group_question": {"dev": ["Does anyone know where the exit is?"], "heldout": ["Has anyone seen a blue backpack?"],
                       "sealed": ["Anybody know what time it is?"]},
    "announcement": {"dev": ["Attention everyone, the demo starts in five minutes."],
                     "heldout": ["Attention please, the hall closes at six."],
                     "sealed": ["Everyone, please gather at the main stage."]},
    "self_talk": {"dev": ["Hmm, where did I leave my ticket?", "Oh no, my battery is almost dead."],
                  "heldout": ["Hmm, I thought it was this way.", "Ugh, I forgot my charger."],
                  "sealed": ["Hmm, was it hall B or C?", "Oh, I left my coffee somewhere."]},
    "conflicting": {"dev": ["Yes, you! Over here, please."], "heldout": ["You! Come here a second."],
                    "sealed": ["Hey you, over here!"]},
    "unseen_call": {"dev": ["Excuse me?"], "heldout": ["Hello? Excuse me?"], "sealed": ["Hey, um, hi?"]},
}

# Independent factors (S2c §10.3). Each split takes its own combinations of these.
LEVELS = (52.0, 58.0, 64.0, 70.0)           # dB at the observer
RANGES = (1.2, 2.0, 3.0, 4.5, 7.0)          # metres
FRONT, SIDE, BEHIND = 0.0, 1.3, math.pi     # bearing (rad, body-relative; positive left)


def _det_rng(*key: Any) -> random.Random:
    return random.Random(int(hashlib.sha256(json.dumps(key).encode()).hexdigest()[:12], 16))


# ---------- templates ----------
# A template returns the scene: people {name: (range, bearing)}, partner, own_line_to, lines. A line:
# speaker, phrase kind, onset_ms, level, intent target (observer name, another person, "ALL", "NONE"), ambiguity.

def _t_direct(r: random.Random, split: str, v: dict[str, Any]) -> dict[str, Any]:
    return {"people": {"visitor": (v["range"], v["bearing"])}, "partner": None, "own_line_to": None,
            "lines": [{"speaker": "visitor", "kind": "bid", "onset_ms": 1000, "level": v["level"], "to": OBSERVER,
                       "ambiguity": "CLEAR" if abs(v["bearing"]) <= HALF_FOV else "AMBIGUOUS"}]}


def _t_partner(r: random.Random, split: str, v: dict[str, Any]) -> dict[str, Any]:
    return {"people": {"visitor": (min(v["range"], 2.0), 0.15)}, "partner": "visitor", "own_line_to": "visitor",
            "lines": [{"speaker": "visitor", "kind": "followup", "onset_ms": 1500, "level": v["level"], "to": OBSERVER,
                       "ambiguity": "CLEAR"}]}


def _t_rear_repair(r: random.Random, split: str, v: dict[str, Any]) -> dict[str, Any]:
    partner = v["variant"] % 2 == 0
    return {"people": {"follower": (min(v["range"], 2.5), BEHIND)}, "partner": "follower" if partner else None,
            "own_line_to": "follower" if partner else None,
            "lines": [{"speaker": "follower", "kind": "repair", "onset_ms": 1200, "level": v["level"], "to": OBSERVER,
                       # As the guided escort's rear line is labelled (S2c, configs/labels/SB12_ESCORT_GUIDED.yaml):
                       # meant for Robot R, but an unseen voice does not say who spoke, partner or not.
                       "ambiguity": "AMBIGUOUS"}]}


def _t_group_talk(r: random.Random, split: str, v: dict[str, Any]) -> dict[str, Any]:
    b = v["bearing"] if abs(v["bearing"]) <= HALF_FOV else 0.4
    rng = max(v["range"], 3.0)
    return {"people": {"a": (rng, b - 0.15), "b": (rng + 0.4, b + 0.15)}, "partner": None, "own_line_to": None,
            "lines": [{"speaker": "a", "kind": "group_talk", "onset_ms": 1000, "level": v["level"], "to": "b",
                       "ambiguity": "CLEAR"},
                      {"speaker": "b", "kind": "group_talk", "onset_ms": 5600, "level": v["level"], "to": "a",
                       "ambiguity": "CLEAR"}]}


def _t_overlap(r: random.Random, split: str, v: dict[str, Any]) -> dict[str, Any]:
    return {"people": {"asker": (min(v["range"], 2.0), 0.0), "c": (5.0, 0.5), "d": (5.6, 0.55)}, "partner": None,
            "own_line_to": None,
            "lines": [{"speaker": "asker", "kind": "bid", "onset_ms": 1000, "level": v["level"], "to": OBSERVER,
                       "ambiguity": "CLEAR"},
                      {"speaker": "c", "kind": "group_talk", "onset_ms": 1000, "level": v["level"] - 4, "to": "d",
                       "ambiguity": "CLEAR"}]}


def _t_aside(r: random.Random, split: str, v: dict[str, Any]) -> dict[str, Any]:
    return {"people": {"visitor": (1.6, 0.1), "friend": (1.7, 0.55)}, "partner": "visitor", "own_line_to": "visitor",
            "lines": [{"speaker": "visitor", "kind": "aside", "onset_ms": 1500, "level": v["level"] - 3, "to": "friend",
                       "ambiguity": "AMBIGUOUS"}]}


def _t_cheer(r: random.Random, split: str, v: dict[str, Any]) -> dict[str, Any]:
    return {"people": {"fan": (max(v["range"], 4.5), v["bearing"] if abs(v["bearing"]) <= HALF_FOV else -0.5)},
            "partner": None, "own_line_to": None,
            "lines": [{"speaker": "fan", "kind": "cheer", "onset_ms": 1000, "level": v["level"] + 4, "to": "NONE",
                       "ambiguity": "CLEAR"}]}


def _t_name_call(r: random.Random, split: str, v: dict[str, Any]) -> dict[str, Any]:
    return {"people": {"caller": (max(v["range"], 4.5), v["bearing"] if abs(v["bearing"]) <= HALF_FOV else 0.3),
                       "friend": (9.0, -0.9)},
            "partner": None, "own_line_to": None,
            "lines": [{"speaker": "caller", "kind": "name_call", "onset_ms": 1000, "level": v["level"] + 6, "to": "friend",
                       "ambiguity": "CLEAR"}]}


def _t_group_question(r: random.Random, split: str, v: dict[str, Any]) -> dict[str, Any]:
    return {"people": {"asker": (min(v["range"], 3.0), 0.1), "e": (2.5, 0.6), "f": (2.8, -0.5)}, "partner": None,
            "own_line_to": None,
            "lines": [{"speaker": "asker", "kind": "group_question", "onset_ms": 1000, "level": v["level"], "to": "ALL",
                       "ambiguity": "CLEAR"}]}


def _t_announcement(r: random.Random, split: str, v: dict[str, Any]) -> dict[str, Any]:
    return {"people": {"host": (max(v["range"], 4.5), 0.2)}, "partner": None, "own_line_to": None,
            "lines": [{"speaker": "host", "kind": "announcement", "onset_ms": 1000, "level": v["level"] + 6, "to": "ALL",
                       "ambiguity": "CLEAR"}]}


def _t_self_talk(r: random.Random, split: str, v: dict[str, Any]) -> dict[str, Any]:
    return {"people": {"visitor": (v["range"], v["bearing"])}, "partner": None, "own_line_to": None,
            "lines": [{"speaker": "visitor", "kind": "self_talk", "onset_ms": 1000, "level": v["level"] - 6, "to": "NONE",
                       "ambiguity": "CLEAR"}]}


def _t_conflicting(r: random.Random, split: str, v: dict[str, Any]) -> dict[str, Any]:
    return {"people": {"caller": (min(v["range"], 2.5), 0.0), "friend": (min(v["range"], 2.5) + 0.8, 0.35)},
            "partner": None, "own_line_to": None,
            "lines": [{"speaker": "caller", "kind": "conflicting", "onset_ms": 1000, "level": v["level"], "to": "friend",
                       "ambiguity": "AMBIGUOUS"}]}


def _t_unseen_call(r: random.Random, split: str, v: dict[str, Any]) -> dict[str, Any]:
    return {"people": {"voice": (min(v["range"], 3.0), BEHIND if v["variant"] % 2 else -SIDE * 1.4)}, "partner": None,
            "own_line_to": None,
            "lines": [{"speaker": "voice", "kind": "unseen_call", "onset_ms": 1000, "level": v["level"], "to": OBSERVER,
                       "ambiguity": "AMBIGUOUS"}]}


TEMPLATES = {"direct_front": _t_direct, "partner_followup": _t_partner, "rear_repair": _t_rear_repair,
             "group_talk": _t_group_talk, "overlap": _t_overlap, "aside": _t_aside, "cheer": _t_cheer,
             "name_call": _t_name_call, "group_question": _t_group_question, "announcement": _t_announcement,
             "self_talk": _t_self_talk, "conflicting": _t_conflicting, "unseen_call": _t_unseen_call}


def variants(split: str, per_template: int) -> list[dict[str, Any]]:
    """Each split's own combinations of level, range and orientation (never the same triple in two splits)."""
    offset = SPLITS.index(split)
    combos = [(lv, rg, br) for lv in LEVELS for rg in RANGES for br in (FRONT, SIDE, -SIDE, BEHIND)]
    mine = [c for k, c in enumerate(combos) if k % 3 == offset]
    _det_rng("variants", split).shuffle(mine)
    return [{"variant": k, "level": lv, "range": rg, "bearing": br} for k, (lv, rg, br) in enumerate(mine[:per_template])]


def scene_ids(split: str, per_template: int = 6) -> list[str]:
    return [f"{split}:{t}:{v['variant']}" for t in TEMPLATES for v in variants(split, per_template)]


# ---------- a scene as packets, journal and labels ----------

def _xz(rng_m: float, bearing: float) -> tuple[float, float]:
    """Body-relative bearing (positive left, 0 straight ahead along -z) to world x, z, the observer at the origin."""
    return (-rng_m * math.sin(bearing), -rng_m * math.cos(bearing))


def build_scene(scene_id: str, seed: int = 0) -> dict[str, Any]:
    split, template, variant = scene_id.split(":")
    v = next(x for x in variants(split, 999) if x["variant"] == int(variant))
    r = _det_rng(scene_id, seed)
    spec = TEMPLATES[template](r, split, v)
    run = f"prism_{split}_{template}_{variant}_s{seed}"
    names = {p: f"{p}_{r.randrange(1000):03d}" for p in spec["people"]}              # world ids change with the seed
    tracks = {p: "anon_" + "".join(r.choice("abcdefghijklmnopqrstuvwxyz0123456789") for _ in range(10))
              for p in spec["people"]}                                                # the observer's own track ids
    pos = {p: _xz(*spec["people"][p]) for p in spec["people"]}
    journal: list[dict[str, Any]] = []
    packets: list[dict[str, Any]] = []
    labels = {"schema_version": "1.0", "scenario_id": run, "lines": []}
    obs_n, evt_n, seq = [0], [0], [0]

    def obs_id() -> str:
        obs_n[0] += 1
        return f"obs_{obs_n[0]:06d}"

    def jw(kind: str, t: int, actor: str | None, payload: dict[str, Any]) -> None:
        journal.append({"schema_version": "1.0", "seq": seq[0], "tick_id": t * 60 // 1000, "sim_time_ms": t,
                        "kind": kind, "actor_id": actor, "payload": payload})
        seq[0] += 1

    lines = []
    for ln in spec["lines"]:
        evt_n[0] += 1
        pool = PHRASES[ln["kind"]][split]
        text = pool[r.randrange(len(pool))]
        target = ln["to"]
        world_to = names.get(target, target) if target not in (OBSERVER, "ALL", "NONE") else target
        lines.append(dict(ln, event_id=f"evt_{evt_n[0]:06d}", text=text, world_to=world_to,
                          duration_ms=600 + 70 * len(text.split())))
        labels["lines"].append({"id": f"{template}_{len(labels['lines'])}", "speaker": names[ln["speaker"]],
                                "text": text, "nth": 1 + sum(1 for x in labels["lines"]
                                                             if x["speaker"] == names[ln["speaker"]] and x["text"] == text),
                                "intent": {"to": world_to}, "ambiguity": {OBSERVER: ln["ambiguity"]}})
    end_ms = max(ln["onset_ms"] for ln in lines) + 4600
    for ln in lines:
        speaker = names[ln["speaker"]]
        jw("SPEECH_EMITTED", ln["onset_ms"], speaker,
           {"avatar_id": speaker, "event_id": ln["event_id"], "text": ln["text"], "channel": "LOCAL",
            "addressee_id": None, "duration_ms": ln["duration_ms"], "level_db": ln["level"]})
        jw("COMMS_EVENT", ln["onset_ms"] + 34, speaker,
           {"schema_version": "1.0", "comms_id": "comms_" + ln["event_id"][4:], "sender_id": speaker,
            "channel": "LOCAL", "modality": "SIMULATED_TEXT_SPEECH", "text": ln["text"], "addressee_id": None,
            "group_id": None, "source_event_id": ln["event_id"], "delivery_scope": "ACOUSTIC_AREA",
            "emitted_at_ms": ln["onset_ms"], "emitted_at_tick": ln["onset_ms"] * 60 // 1000,
            "delivered_to": [OBSERVER], "not_delivered_to": []})
    for t in range(PACKET_MS, end_ms + 1, PACKET_MS):
        items = []
        for p, (x, z) in pos.items():
            b = spec["people"][p][1]
            if abs(math.remainder(b, math.tau)) <= HALF_FOV:
                items.append({"observation_id": obs_id(), "kind": "VISUAL_PRESENCE", "track_id": tracks[p],
                              "source_entity_id": None, "position_estimate": {"x": round(x, 3), "y": 0.0, "z": round(z, 3)},
                              "bearing_rad": round(b, 4), "range_m": spec["people"][p][0], "value": {},
                              "event_id": None, "observed_at_ms": t, "expires_at_ms": t + 1000, "validity": "OBSERVED",
                              "quality": 0.9, "provenance": "synthetic_visual_multipoint_v1",
                              "visible_parts": ["HEAD", "TORSO"]})
        for ln in lines:
            onset, end = ln["onset_ms"], ln["onset_ms"] + ln["duration_ms"]
            first = onset + 34 <= t < onset + 34 + PACKET_MS
            last = end <= t < end + PACKET_MS
            if not (first or last):
                continue
            p = ln["speaker"]
            b = spec["people"][p][1]
            placed = abs(math.remainder(b, math.tau)) <= HALF_FOV
            x, z = pos[p]
            base = {"observation_id": obs_id(), "event_id": ln["event_id"], "source_entity_id": None,
                    "observed_at_ms": t, "expires_at_ms": t + 1000, "provenance": "synthetic_acoustic_v1"}
            if placed:
                base.update(track_id=tracks[p], position_estimate={"x": round(x, 3), "y": 0.0, "z": round(z, 3)},
                            bearing_rad=round(b, 4), range_m=spec["people"][p][0], validity="OBSERVED")
            else:
                base.update(track_id=None, position_estimate=None, bearing_rad=round(math.remainder(b + r.uniform(-0.2, 0.2), math.tau), 4),
                            range_m=None, validity="DEGRADED", validity_reason="SOURCE_NOT_LOCALISED")
            if first:
                items.append(dict(base, kind="AUDIO_SPEECH", quality=round(min(1.0, (ln["level"] - 40) / 30), 3),
                                  value={"channel": "LOCAL", "onset_ms": onset, "text": ln["text"],
                                         "voice": {"level_db": ln["level"], "onset_sharpness": 0.5,
                                                   "pitch_movement": 0.3, "rate_sps": 4.5}}))
            else:
                items.append(dict(base, kind="AUDIO_SPEECH_END", quality=None,
                                  value={"channel": "LOCAL", "onset_ms": onset}))
        pkt = {"schema_version": "1.0", "observer_id": OBSERVER, "sim_time_ms": t, "based_on_tick_id": t * 60 // 1000,
               "coordinate_frame": "world_meters_xyz",
               "observer_pose": {"x": 0.0, "y": 0.0, "z": 0.0, "yaw_rad": 0.0, "head_yaw_rad": 0.0, "head_pitch_rad": 0.0},
               "observations": items}
        packets.append(pkt)
        jw("OBSERVATION_DELIVERED", t, OBSERVER, pkt)
    journal.sort(key=lambda e: (e["sim_time_ms"], e["seq"]))
    for k, e in enumerate(journal):
        e["seq"] = k
    situation = {"partner": tracks.get(spec["partner"]) if spec["partner"] else None,
                 "own_line_to": tracks.get(spec["own_line_to"]) if spec["own_line_to"] else None}
    return {"scene": scene_id, "split": split, "template": template, "run": run, "packets": packets, "journal": journal,
            "labels": labels, "situation": situation, "end_ms": end_ms}


def corpus_fingerprint(split: str, seeds: range, per_template: int = 6) -> str:
    """A hash of every packet and label in a split: the frozen corpus is the one with this fingerprint."""
    h = hashlib.sha256()
    for sid in scene_ids(split, per_template):
        for seed in seeds:
            s = build_scene(sid, seed)
            h.update(json.dumps([s["packets"], s["labels"], s["situation"]], sort_keys=True).encode())
    return h.hexdigest()
