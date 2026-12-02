"""G3d measurement tooling (D-69): frame pacing, peak VRAM, the per-run report, the bake-off's
render-tax and pulse on/off tables, and the command lines. No Godot, no GPU."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from range_service.eval import bakeoff as bk
from range_service.eval.run_report import FRAME_TARGET_MS, VramSampler, frame_summary, run_report
from range_service.eval.runner import RunOptions, godot_command

SCEN = {"cast": {"robot_r": {}, "visitor_x": {}}}


def _frames(tmp: Path, frame_ms: list[float], server: str = "X11") -> Path:
    path = tmp / "frames.json"
    path.write_text(json.dumps({"frame_ms": frame_ms, "display_server": server, "rendering_method": "forward_plus",
                                "window_size": [1920, 1080], "max_fps": 60, "vsync_mode": 1,
                                "godot_video_mem_peak_mib": 812.5}), encoding="utf-8")
    return path


def test_frame_summary_reports_tails_and_spikes_against_the_target(tmp_path):
    frames = [500.0] + [16.6] * 900 + [21.5] * 80 + [40.0] * 20         # first second is loading: skipped
    s = frame_summary(_frames(tmp_path, frames))
    assert s["available"] and s["skipped_start_frames"] == 32           # 500 ms + 31 frames = the first second
    assert s["p50_ms"] == 16.6 and s["p95_ms"] == 21.5 and s["p99_ms"] == 40.0 and s["spikes"] == 20
    assert s["meets_target"] is False and s["target_p95_ms"] == FRAME_TARGET_MS == 20.0     # D-109
    # D-109: ordinary jitter just above the 16.7 ms frame period meets the target; D-69's did not.
    jitter = frame_summary(_frames(tmp_path, [16.7] * 900 + [17.9] * 100))
    assert jitter["meets_target"] is True and jitter["spikes"] == 0
    assert frame_summary(_frames(tmp_path, [16.0] * 200))["meets_target"] is True
    assert frame_summary(_frames(tmp_path, [1.0] * 2000, "headless"))["meets_target"] is None   # headless: no claim
    assert frame_summary(tmp_path / "none.json")["available"] is False


def test_vram_sampler_says_why_when_nothing_can_be_read():
    async def go():
        v = VramSampler(every_s=0.01)
        v.start()
        await asyncio.sleep(0.05)
        await v.stop()
        return v.summary()
    s = asyncio.run(go())
    assert (s["peak_mib"] is None and s["reason"]) or (s["peak_mib"] is not None and s["samples"] >= 1)


def _ev(kind, t, actor, payload):
    return {"kind": kind, "sim_time_ms": t, "actor_id": actor, "payload": payload}


def _resolved(t, rid, action, accepted=True, args=None):
    return _ev("ACTION_RESOLVED", t, "robot_r", {"request": {"action": action, "action_request_id": rid, "args": args or {}},
                                                 "result": {"action_request_id": rid, "agent_id": "robot_r",
                                                            "accepted": accepted, "reason_code": "OK" if accepted else "STALE_OBSERVATION"}})


def _say(t, who, to, text):
    return _ev("SPEECH_EMITTED", t, who, {"avatar_id": who, "addressee_id": to, "text": text})


def _poses(until_ms, robot=(15.0, 10.0), visitor=(15.0, 8.5)):
    """Each avatar's own packets every 100 ms (the report reads positions from them, D-108)."""
    out = []
    for t in range(0, until_ms + 1, 100):
        for who, (x, z) in (("robot_r", robot), ("visitor_x", visitor)):
            out.append(_ev("OBSERVATION_DELIVERED", t, who, {"observer_id": who, "sim_time_ms": t,
                                                             "observer_pose": {"x": x, "z": z, "yaw_rad": 0.0}}))
    return out


AWAY = {"destination": {"x": 22.0, "z": 16.0}}


def test_run_report_counts_offered_accepted_latency_and_fn1(tmp_path):
    (tmp_path / "sidecar").mkdir()
    rec = {"agent_id": "robot_r", "fallback": {"action": "WAIT", "reason": "TIMEOUT"},
           "model_calls": [{"outcome": "TIMEOUT", "timings": {"total_ms": 4000}}]}
    (tmp_path / "sidecar" / "decision_records.jsonl").write_text(json.dumps(rec) + "\n", encoding="utf-8")
    (tmp_path / "sidecar" / "delivery.jsonl").write_text(
        json.dumps({"agent_id": "robot_r", "event": "DISCARDED", "reason": "TARGET_NOT_PERCEIVED"}) + "\n", encoding="utf-8")
    journal = [_say(1000, "visitor_x", "robot_r", "Where is the demo?"), _resolved(1200, "a1", "SPEAK"),
               _say(1200, "robot_r", "visitor_x", "On the platform."), _resolved(1300, "a2", "LOOK_AT"),
               _resolved(5000, "a3", "MOVE_TO", args=AWAY),                             # left without a goodbye
               _say(9000, "robot_r", "visitor_x", "Excuse me, I need to go."), _resolved(9100, "a4", "MOVE_TO", args=AWAY),
               _resolved(9200, "a5", "SPEAK", accepted=False)]
    r = run_report(tmp_path, journal + _poses(9200), ["robot_r"])["robot_r"]
    assert r["actions"] == {"offered": 5, "accepted": 4, "refused": 1, "dropped_before_send": 1,
                            "dropped_before_send_by_reason": {"TARGET_NOT_PERCEIVED": 1}}
    assert r["response_latency_ms"]["p50"] == 200 and r["response_latency_ms"]["unanswered"] == 0
    assert r["model_calls"] == 1 and r["timeouts"] == 1 and r["fallbacks"] == {"TIMEOUT": 1}
    assert r["glances_accepted"] == 1
    assert r["fn1"] == {"departures_mid_conversation": 2, "with_goodbye_first": 1, "without_goodbye": 1, "escort_moves": 0,
                        "after_lost_track": 0}


def test_rendered_runs_declare_resolution_and_preset_and_record_frames(tmp_path):
    opts = RunOptions("SB04_POLITE_BID", "godot", mode="LIVE", headless=False, resolution="2560x1440",
                      render_preset="v0_compat")
    cmd = godot_command(opts, SCEN, tmp_path, 1234, 7)
    assert cmd[cmd.index("--resolution") + 1] == "2560x1440" and cmd[cmd.index("--max-fps") + 1] == "60"
    assert "gl_compatibility" in cmd and any(a.startswith("--frame-stats=") for a in cmd)
    headless = godot_command(RunOptions("SB04_POLITE_BID", "godot"), SCEN, tmp_path, 1234, 7)
    assert "--resolution" not in headless and not any(a.startswith("--frame-stats=") for a in headless)
    # G4a: a watched run reads the live viewer feed (closed until F3); headless runs write none.
    assert "--viewer=closed" in cmd and any(a.startswith("--viewer-dir=") for a in cmd)
    assert not any(a.startswith("--viewer") for a in headless)
    assert any(a.startswith("--truth-tracks=") for a in headless) and "--seat=spectator" in headless


def _row(mode, p50, p95, npm, pulse=True, render=None):
    return {"label": "F3 gemma Q4", "npc_label": "N3", "mode": mode, "pulse": pulse, "render": render, "decisions": 9,
            "p50_ms": p50, "p95_ms": p95, "npc_calls_per_min": npm, "timeouts": 0, "robot_actions_accepted": 20,
            "frame_p95_ms": 15.0 if render else None}


def test_bakeoff_tables_compare_headless_with_rendered_and_pulse_on_with_off():
    f = lambda v: "–" if v is None else str(v)   # noqa: E731
    tax = bk.render_tax_lines([_row("LIVE", 2000, 3000, 10.0), _row("LIVE_RENDERED", 2200, 3300, 9.0, render="1920x1080 v0")], f)
    assert any("+10%" in line and "-10%" in line for line in tax)
    ab = bk.pulse_ab_lines([_row("LIVE", 2000, 3000, 10.0), _row("LIVE", 2100, 2900, 10.0, pulse=False)], f)
    assert len(ab) == 6 and "2000 / 3000 | 2100 / 2900" in ab[-1]


def test_render_tax_compares_rows_of_the_same_conditions_and_the_newest_one():
    """Owner's PC, 2026-11-27: results.json held a G3f headless row (full answers) before the LEAN
    rows; the render-tax table paired the new LEAN rendered row with that old one."""
    f = lambda v: "–" if v is None else str(v)   # noqa: E731
    old = _row("LIVE", 2730, 4007, 14.4)
    lean_old = dict(_row("LIVE", 2500, 3900, 13.0), conditions={"answer": "LEAN"})
    lean = dict(_row("LIVE", 2765, 3944, 14.0), conditions={"answer": "LEAN"})
    rendered = dict(_row("LIVE_RENDERED", 3165, 4001, 11.3, render="1920x1080 v0"), conditions={"answer": "LEAN"})
    tax = bk.render_tax_lines([old, lean_old, lean, rendered], f)
    assert "2765 / 3165" in tax[-1] and "2730" not in tax[-1]
    assert bk.render_tax_lines([old, rendered], f) == []              # no headless row of the same conditions
    off = dict(_row("LIVE", 2100, 2900, 10.0, pulse=False), conditions={"answer": "LEAN"})
    ab = bk.pulse_ab_lines([old, lean, off], f)
    assert "2765 / 3944 | 2100 / 2900" in ab[-1]


def test_a_relative_run_folder_reaches_godot_as_an_absolute_path(tmp_path, monkeypatch):
    """Owner's PC, 2026-11-24: `run_scenario.py ... --out runs\\g4a_cost_off` failed with "Godot wrote
    no journal". Godot runs with --path godot_app, so a relative --journal= landed in
    godot_app/runs/... instead of the run folder. Every path handed to Godot must be absolute."""
    monkeypatch.chdir(tmp_path)
    opts = RunOptions("SB04_POLITE_BID", "godot", mode="LIVE", headless=False)
    cmd = godot_command(opts, SCEN, Path("runs") / "rel", 1234, 7)
    paths = [a.split("=", 1)[1] for a in cmd
             if a.split("=", 1)[0] in ("--journal", "--frame-stats", "--truth-tracks", "--operator-log", "--viewer-dir")]
    assert len(paths) == 5
    for p in paths:
        assert Path(p).is_absolute(), p
        assert Path(p).is_relative_to(tmp_path / "runs" / "rel"), p


def test_fn1_report_agrees_with_the_runtime_definition_d108(tmp_path):
    """The owner's G4a run: the report said 1 departure without a goodbye, the pulse log 0 FN-1
    violations. The report counted every MOVE_TO within 20 s of an exchange; the runtime counts only
    moving away from a conversation that is still open (D-61, D-66). Same fixture, both rules: see
    tests/test_fn1_goodbye.py::test_after_the_partners_farewell_leaving_is_no_violation_d108."""
    (tmp_path / "sidecar").mkdir()
    talk = [_say(1000, "visitor_x", "robot_r", "Where is the demo?"), _say(1200, "robot_r", "visitor_x", "On the platform.")]
    cases = {
        # The partner said goodbye first: the conversation is closing, leaving is fine.
        "after_partner_farewell": (talk + [_say(3000, "visitor_x", "robot_r", "Great, thanks. Bye!"),
                                           _say(3500, "robot_r", "visitor_x", "Glad I could help."),
                                           _resolved(5000, "m1", "MOVE_TO", args=AWAY)], (0, 0)),
        # Toward the partner is not a departure.
        "toward_partner": (talk + [_resolved(5000, "m1", "MOVE_TO", args={"destination": {"x": 15.0, "z": 9.2}})], (0, 0)),
        # Mid-conversation, away, no goodbye: a departure without one.
        "away_no_goodbye": (talk + [_resolved(5000, "m1", "MOVE_TO", args=AWAY)], (1, 0)),
        # LOCAL to nobody in particular within earshot counts as a goodbye (D-66).
        "local_goodbye_in_earshot": (talk + [_ev("SPEECH_EMITTED", 4000, "robot_r", {"avatar_id": "robot_r", "addressee_id": None,
                                                                                    "channel": "LOCAL", "text": "Sorry, I have to go."}),
                                             _resolved(5000, "m1", "MOVE_TO", args=AWAY)], (1, 1)),
    }
    for name, (journal, (dep, good)) in cases.items():
        r = run_report(tmp_path, journal + _poses(6000), ["robot_r"])["robot_r"]["fn1"]
        assert (r["departures_mid_conversation"], r["with_goodbye_first"]) == (dep, good), name
    far = run_report(tmp_path, talk + [_resolved(5000, "m1", "MOVE_TO", args=AWAY)] + _poses(6000, visitor=(15.0, 4.0)),
                     ["robot_r"])["robot_r"]["fn1"]
    assert far["departures_mid_conversation"] == 0                                    # partner 6 m away: no conversation


def test_an_escort_is_not_a_departure_d115(tmp_path):
    """FN-8 (D-115): an invitation to the partner before the move (a line they could hear with
    "follow me" and the like, or a BECKON at them) makes the move an escort: neither a departure nor
    a violation, as in the runtime (tests/test_escort.py). Without it the same move is a departure."""
    (tmp_path / "sidecar").mkdir()
    (tmp_path / "viewer").mkdir()
    (tmp_path / "viewer" / "truth_tracks.json").write_text(json.dumps({"robot_r": {"anon_xxxxxxxxxx": "visitor_x"}}),
                                                           encoding="utf-8")
    talk = [_say(1000, "visitor_x", "robot_r", "Could you please show me the demo?")]
    beckon = {"gesture": "BECKON", "target_id": "anon_xxxxxxxxxx"}
    cases = {
        "invited_by_speech": (talk + [_say(1500, "robot_r", "visitor_x", "Please follow me, this way."),
                                      _resolved(1600, "m1", "MOVE_TO", args=AWAY)], (0, 0, 1)),
        "invited_by_beckon": (talk + [_resolved(1500, "g1", "GESTURE", args=beckon),
                                      _resolved(1600, "m1", "MOVE_TO", args=AWAY)], (0, 0, 1)),
        "beckon_at_someone_else": (talk + [_resolved(1500, "g1", "GESTURE", args={"gesture": "BECKON", "target_id": "anon_zzzzzzzzzz"}),
                                           _resolved(1600, "m1", "MOVE_TO", args=AWAY)], (1, 0, 0)),
        "no_invitation": (talk + [_say(1500, "robot_r", "visitor_x", "The demo is on the platform."),
                                  _resolved(1600, "m1", "MOVE_TO", args=AWAY)], (1, 0, 0)),
        "invitation_after_the_move": (talk + [_resolved(1500, "m1", "MOVE_TO", args=AWAY),
                                              _say(1600, "robot_r", "visitor_x", "Follow me!")], (1, 0, 0)),
    }
    for name, (journal, (dep, good, escorts)) in cases.items():
        r = run_report(tmp_path, journal + _poses(3000), ["robot_r"])["robot_r"]["fn1"]
        assert (r["departures_mid_conversation"], r["with_goodbye_first"], r["escort_moves"]) == (dep, good, escorts), name


def test_fn1_counts_agree_in_the_owners_live_run_d119(tmp_path):
    """Owner's live run …233056 (2026-12-01): the report said Robot R left 1 conversation and Visitor X
    4 without a goodbye; the pulse log said 0. Three causes, each a case here (the run itself stays
    on the owner's PC: run folders hold raw prompts):
    - Robot R walked on toward the place it was guiding Visitor X to, 8 s after its invitation: an
      escort continuing (the runtime's ESCORT_START at 11 s), not leaving.
    - Robot R answered Visitor X's "Bye!" with "You are very welcome! Have a great day.": a closing
      reply does not reopen the conversation, so Visitor X walking off later is not leaving it.
    - Visitor X lost sight of Robot R (its track expired, the runtime ended the conversation as
      PARTNER_LEFT) and then walked: a perception miss, counted apart (`after_lost_track`), not a
      violation of the goodbye rule."""
    (tmp_path / "sidecar").mkdir()
    (tmp_path / "viewer").mkdir()
    (tmp_path / "viewer" / "truth_tracks.json").write_text(json.dumps({"robot_r": {"anon_xxxxxxxxxx": "visitor_x"}}),
                                                           encoding="utf-8")
    talk = [_say(1000, "visitor_x", "robot_r", "Could you please show me the demo?")]
    escort = (talk + [_say(1500, "robot_r", "visitor_x", "Please follow me, this way."),
                      _resolved(1600, "m1", "MOVE_TO", args=AWAY),
                      _say(9000, "visitor_x", "robot_r", "Is it far?"),
                      _say(9500, "robot_r", "visitor_x", "It is just ahead of us."),
                      _resolved(9500, "m2", "MOVE_TO", args=AWAY)])
    r = run_report(tmp_path, escort + _poses(12000), ["robot_r"])["robot_r"]["fn1"]
    assert (r["departures_mid_conversation"], r["escort_moves"]) == (0, 2)
    # In the owner's run the escort's first walk never reached the world (dropped before sending:
    # someone else was talking to the robot); the runtime's ESCORT_START says where it was heading.
    first_dropped = [e for e in escort if e["payload"].get("request", {}).get("action_request_id") != "m1"]
    r = run_report(tmp_path, first_dropped + _poses(12000), ["robot_r"])["robot_r"]["fn1"]
    assert r["departures_mid_conversation"] == 1                     # nothing says it was guiding ...
    (tmp_path / "pulse.jsonl").write_text(json.dumps({"agent_id": "robot_r", "at_ms": 1500, "event": "ESCORT_START",
                                                      "partner": "anon_xxxxxxxxxx", "destination": AWAY["destination"]})
                                          + "\n", encoding="utf-8")
    r = run_report(tmp_path, first_dropped + _poses(12000), ["robot_r"])["robot_r"]["fn1"]
    assert (r["departures_mid_conversation"], r["escort_moves"]) == (0, 1)    # ... until its runtime's record does
    (tmp_path / "pulse.jsonl").unlink()
    elsewhere = escort[:-1] + [_resolved(9500, "m2", "MOVE_TO", args={"destination": {"x": 5.0, "z": 16.0}})]
    r = run_report(tmp_path, elsewhere + _poses(12000), ["robot_r"])["robot_r"]["fn1"]
    assert r["departures_mid_conversation"] == 1                     # walking somewhere else is leaving

    closing_reply = (talk + [_say(3000, "robot_r", "visitor_x", "On the platform."),
                             _say(4000, "visitor_x", "robot_r", "Great, thanks. Bye!"),
                             _say(5000, "robot_r", "visitor_x", "You are very welcome! Have a great day."),
                             _resolved(7000, "m1", "MOVE_TO", args=AWAY)])
    r = run_report(tmp_path, closing_reply + _poses(9000), ["robot_r"])["robot_r"]["fn1"]
    assert r["departures_mid_conversation"] == 0

    lost = talk + [_say(2000, "robot_r", "visitor_x", "On the platform."), _resolved(6000, "m1", "MOVE_TO", args=AWAY)]
    (tmp_path / "pulse.jsonl").write_text(json.dumps({"agent_id": "robot_r", "at_ms": 4000, "event": "CONVERSATION_END",
                                                      "partner": "anon_xxxxxxxxxx", "why": "PARTNER_LEFT"}) + "\n",
                                          encoding="utf-8")
    r = run_report(tmp_path, lost + _poses(8000), ["robot_r"])["robot_r"]["fn1"]
    assert (r["departures_mid_conversation"], r["after_lost_track"]) == (0, 1)
    (tmp_path / "pulse.jsonl").unlink()
    r = run_report(tmp_path, lost + _poses(8000), ["robot_r"])["robot_r"]["fn1"]
    assert (r["departures_mid_conversation"], r["after_lost_track"]) == (1, 0)    # it still saw them: leaving
