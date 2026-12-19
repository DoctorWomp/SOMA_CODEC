"""G5b review P0 (D-165): a passive observer never breaks its agent, and an incomplete trial is never credited.

On the owner's PC a target-only MOVE_TO left ANCHOR with no goal point; the next packet raised a
TypeError in ``Anchor.on_packet``, which escaped through the runtime and the sidecar's connection
handler. The agents lost traffic for the rest of the run, the world reached its time limit, and the
summary reported no sidecar problem, so ``ab_runs.py`` counted both runs as complete.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from websockets.asyncio.client import connect

from range_service.eval.runner import RunError, run_integrity
from range_service.horizon.anchor import Anchor
from tools import ab_runs

from .test_continuity import P, Q, robot, run
from .agent_helpers import Scene
from .test_link_sidecar import HELLO, TOKEN, TOKEN_HEADER, envelope, packet, started, url, wave


def _pose(a: Anchor, ms: int, x: float = 0.0, blocked: int | None = None) -> None:
    p = {"sim_time_ms": ms, "observer_pose": {"x": x, "y": 0.0, "z": 0.0, "yaw_rad": 0.0}}
    if blocked is not None:
        p["self_motion"] = {"state": "BLOCKED", "goal": {"x": 4, "y": 0, "z": 0}, "since_ms": blocked}
    a.on_packet(p)


def _move(a: Anchor, ms: int, args: dict, resolved: dict | None = None) -> None:
    res = {"accepted": True}
    if resolved is not None:
        res["resolved"] = resolved
    a.on_result({"action": "MOVE_TO", "args": args}, res, ms)


# ---------- ANCHOR: every kind of command ----------

def test_a_target_only_move_never_raises_and_reads_following_target():
    a = Anchor({})
    _pose(a, 0)
    _move(a, 50, {"target_id": "anon_target"})                         # the failing case on the owner's PC
    for ms in (100, 3000):
        _pose(a, ms)                                                   # main raised TypeError here
        assert a.state(ms)["motion"]["state"] == "FOLLOWING_TARGET"


def test_resolved_unresolved_blocked_retarget_and_cancel():
    a = Anchor({})
    _pose(a, 0)
    _move(a, 10, {"target_id": "anon_target"}, resolved={"point": {"x": 4.0, "y": 0.0, "z": 0.0}, "how": "ON_LINK"})
    _pose(a, 100, x=0.5)
    assert a.state(100)["motion"]["state"] == "MOVING"                 # a resolved point is measured
    _move(a, 200, {"destination": {"x": 6.0, "z": 0.0}})               # retarget to a point
    for ms in range(300, 2600, 100):
        _pose(a, ms, x=0.5)
    assert a.state(2500)["motion"]["state"] == "NO_PROGRESS"
    _move(a, 2600, {"target_id": "anon_other"})                        # retarget to a person: no point
    _pose(a, 2700, x=0.5)
    assert a.state(2700)["motion"]["state"] == "FOLLOWING_TARGET"
    _pose(a, 2800, x=0.5, blocked=2750)
    assert a.state(2800)["motion"]["state"] == "BLOCKED"
    for cancel in ("YIELD", "STOP", "TURN_TO"):
        _move(a, 2900, {"target_id": "anon_target"})
        a.on_result({"action": cancel, "args": {}}, {"accepted": True}, 3000)
        _pose(a, 3100)
        assert a.state(3100)["motion"]["state"] == "NO_COMMAND", cancel


# ---------- the passive guard ----------

class Exploding:
    """A HORIZON observer whose packet update raises (a planted fault)."""

    calls = 0

    def __getattr__(self, name):
        def fail(*args, **kwargs):
            Exploding.calls += 1
            raise TypeError("planted fault")
        return fail


def test_an_observer_error_is_recorded_once_and_the_agent_goes_on():
    fake, rt = robot("OFF")
    rt.horizon = Exploding()
    s = Scene()
    run(rt, s.see(P, 15, 8.5).packet())
    job, _ = run(rt, s.see(P, 15, 8.5).hear_honest(P, "Hello there").packet())
    assert job is not None and fake.calls                              # the agent still decided
    assert len(rt.horizon_errors) == 1 and rt.horizon_errors[0]["error"] == "TypeError: planted fault"
    before = Exploding.calls
    run(rt, s.see(P, 15, 8.5).packet())
    assert Exploding.calls == before                                   # stopped after the first error
    assert all("formed_in" not in m for m in rt.memory.items if m["observed_at_ms"] > 0)


# ---------- the sidecar: one agent's error never drops the link ----------

def test_a_handler_error_is_a_problem_and_the_next_message_is_handled():
    async def go():
        sidecar = await started()
        real = sidecar._scripted_observation

        async def planted(ws, agent, payload):
            if agent.agent_id == "robot_quadruped":
                raise TypeError("planted handler fault")
            await real(ws, agent, payload)
        sidecar._scripted_observation = planted
        async with connect(url(sidecar), additional_headers={TOKEN_HEADER: TOKEN}) as ws:
            await ws.send(envelope("link.hello", HELLO))
            await asyncio.wait_for(ws.recv(), 2)
            await ws.send(envelope("world.observation", packet("robot_quadruped", [wave("anon_visitor0001")]), tick=601))
            await ws.send(envelope("world.observation", packet("robot_legged", [wave("anon_visitor0001")]), tick=602))
            reply = json.loads(await asyncio.wait_for(ws.recv(), 2))          # the link is still served
        await sidecar.stop()
        return sidecar, reply
    sidecar, reply = asyncio.run(go())
    assert reply["type"] == "agent.action_request" and reply["payload"]["agent_id"] == "robot_legged"
    assert sidecar.handler_errors == 1
    assert sidecar.problems and "planted handler fault" in sidecar.problems[0]


# ---------- the run verdict ----------

def _journal(agent: str, times: list[int], end_ms: int | None = None) -> list[dict]:
    """A journal with RUN_STARTED (10 Hz samples) and, by default, RUN_ENDED just after the last expected sample."""
    end = end_ms if end_ms is not None else 90066
    return ([{"kind": "RUN_STARTED", "sim_time_ms": 0, "actor_id": None, "payload": {"sample_hz": 10}}]
            + [{"kind": "OBSERVATION_DELIVERED", "actor_id": agent, "sim_time_ms": t, "payload": {"sim_time_ms": t}} for t in times]
            + [{"kind": "RUN_ENDED", "sim_time_ms": end, "actor_id": None, "payload": {}}])


def _sidecar(agent: str, times: list[int], handler_errors: int = 0, end: dict | None = None, ages: list[float] | None = None):
    """The sidecar as run_integrity reads it. ``end`` is the world's link.end (S2-1); by default it came, nothing
    dropped. ``ages``: packet ages at receipt, ms."""
    return SimpleNamespace(received=[{"type": "world.observation", "payload": {"observer_id": agent, "sim_time_ms": t}}
                                     for t in times], handler_errors=handler_errors,
                           link_end=end if end is not None else {"phase": "END", "sent": [], "dropped": 0, "send_failed": 0},
                           packet_ages={agent: ages} if ages is not None else {})


def test_integrity_flags_lost_traffic_and_errors():
    rts = {"visitor_x": SimpleNamespace(horizon_errors=[])}
    times = list(range(100, 90100, 100))
    assert run_integrity(_journal("visitor_x", times), _sidecar("visitor_x", times), rts, "LIVE")["valid"]
    # The owner's run: the agent stopped hearing from the world at 44.6 s of 90 s.
    lost = run_integrity(_journal("visitor_x", times), _sidecar("visitor_x", [t for t in times if t <= 44600]), rts, "LIVE")
    assert not lost["valid"] and "never reached its agent" in lost["problems"][0]
    # S2-1: the world now drains the link before it quits (link.end), so a missing tail is a loss, not "in flight".
    tail = run_integrity(_journal("visitor_x", times), _sidecar("visitor_x", times[:-2]), rts, "LIVE")
    assert not tail["valid"]
    assert not run_integrity(_journal("visitor_x", times), _sidecar("visitor_x", times[:-2]), rts, "STEPPED")["valid"]
    assert not run_integrity(_journal("visitor_x", times), _sidecar("visitor_x", times, 3), rts, "LIVE")["valid"]
    rts["visitor_x"].horizon_errors = [{"at_ms": 44700, "method": "on_packet", "error": "TypeError: x"}]
    assert not run_integrity(_journal("visitor_x", times), _sidecar("visitor_x", times), rts, "LIVE")["valid"]


def test_ab_runs_refuses_an_invalid_run(tmp_path):
    (tmp_path / "summary.json").write_text("{}", encoding="utf-8")
    good = SimpleNamespace(exit_code=0, godot_errors=[], run_dir=tmp_path,
                           summary={"integrity": {"valid": True, "problems": []}, "sidecar_problems": []})
    ab_runs.check_run(good)
    bad = SimpleNamespace(exit_code=0, godot_errors=[], run_dir=tmp_path,
                          summary={"integrity": {"valid": False, "problems": ["visitor_x: 446 of 898 packets never reached its agent"]},
                                   "sidecar_problems": []})
    with pytest.raises(RunError, match="invalid run"):
        ab_runs.check_run(bad)
    old = SimpleNamespace(exit_code=0, godot_errors=[], run_dir=tmp_path, summary={"sidecar_problems": []})
    with pytest.raises(RunError, match="no integrity record"):
        ab_runs.check_run(old)


# ---------- S2-1 (sprint 2a R1): expected coverage, the end handshake, packet age ----------

T = list(range(100, 90100, 100))           # 10 Hz from 100 ms to the last sample before RUN_ENDED at 90066


def _rt():
    return {"visitor_x": SimpleNamespace(horizon_errors=[])}


def test_an_observer_with_no_packets_at_all_is_invalid():
    r = run_integrity(_journal("visitor_x", []), _sidecar("visitor_x", []), _rt(), "LIVE")
    assert not r["valid"] and "no packets" in r["problems"][0]


def test_world_and_receiver_silent_together_is_invalid():
    # The review's case: sender and receiver agree, both stopped at 44.6 s of 90 s.
    r = run_integrity(_journal("visitor_x", T[:446]), _sidecar("visitor_x", T[:446]), _rt(), "LIVE")
    assert not r["valid"] and "expected" in r["problems"][0]
    assert r["agents"]["visitor_x"]["coverage_missing"] == len(T) - 446


def test_a_gap_in_the_world_s_own_delivery_is_invalid():
    gap = [t for t in T if not 30000 <= t < 31000]
    r = run_integrity(_journal("visitor_x", gap), _sidecar("visitor_x", gap), _rt(), "LIVE")
    assert not r["valid"] and r["agents"]["visitor_x"]["coverage_missing"] == 10


def test_complete_coverage_is_valid_in_both_modes():
    for mode in ("LIVE", "STEPPED"):
        assert run_integrity(_journal("visitor_x", T), _sidecar("visitor_x", T), _rt(), mode)["valid"]


def test_a_run_without_the_end_handshake_is_invalid():
    sc = _sidecar("visitor_x", T)
    sc.link_end = None
    r = run_integrity(_journal("visitor_x", T), sc, _rt(), "LIVE")
    assert not r["valid"] and "link.end" in " ".join(r["problems"])


def test_messages_the_world_dropped_or_failed_to_send_are_problems():
    for key in ("dropped", "send_failed"):
        end = {"phase": "END", "sent": [], "dropped": 0, "send_failed": 0}
        end[key] = 3
        r = run_integrity(_journal("visitor_x", T), _sidecar("visitor_x", T, end=end), _rt(), "LIVE")
        assert not r["valid"], key


def test_the_world_s_sent_count_is_compared_with_what_arrived():
    end = {"phase": "END", "sent": [{"agent_id": "visitor_x", "count": len(T)}], "dropped": 0, "send_failed": 0}
    assert run_integrity(_journal("visitor_x", T), _sidecar("visitor_x", T, end=end), _rt(), "LIVE")["valid"]
    end["sent"][0]["count"] = len(T) + 4
    assert not run_integrity(_journal("visitor_x", T), _sidecar("visitor_x", T, end=end), _rt(), "LIVE")["valid"]


def test_packet_age_at_receipt_is_summarised_not_judged():
    ages = [2.0] * 95 + [1200.0] * 5
    r = run_integrity(_journal("visitor_x", T), _sidecar("visitor_x", T, ages=ages), _rt(), "LIVE")
    a = r["agents"]["visitor_x"]["packet_age_ms"]
    assert r["valid"] and a["n"] == 100 and a["p50"] == 2.0 and a["p95"] == 1200.0 and a["max"] == 1200.0
    assert run_integrity(_journal("visitor_x", T), _sidecar("visitor_x", T), _rt(), "LIVE")["agents"]["visitor_x"]["packet_age_ms"] is None


def test_the_handshake_needs_both_halves():
    """The Sprint 2a Windows review: END arriving at the sidecar is not the world confirming the ACK."""
    ok = run_integrity(_journal("visitor_x", T), _sidecar("visitor_x", T), _rt(), "LIVE", world_ack=True)
    assert ok["valid"] and ok["end_received"] and ok["end_acked_by_world"] and ok["end_handshake"]
    for ack in (False, None):
        r = run_integrity(_journal("visitor_x", T), _sidecar("visitor_x", T), _rt(), "LIVE", world_ack=ack)
        assert not r["valid"] and r["end_received"] and not r["end_handshake"]
    from range_service.eval.runner import world_ack_from
    assert world_ack_from(["x", "LINK END ACKED sent=[] dropped=0 send_failed=0"]) is True
    assert world_ack_from(["LINK END NO ACK sent=[]"]) is False and world_ack_from(["SCENARIO DONE"]) is None
