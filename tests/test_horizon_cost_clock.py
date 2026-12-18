"""D-170 (the G5b review): HORIZON's cost reports the CPU clock it used and its elapsed time separately, and a
CPU distribution the clock cannot resolve is INCONCLUSIVE, never a pass or a fail."""
from range_service.horizon.lanes import cost_summary

FINE = {"name": "thread_time", "implementation": "clock_gettime(CLOCK_THREAD_CPUTIME_ID)", "resolution_us": 0.001}
COARSE = {"name": "thread_time", "implementation": "GetThreadTimes()", "resolution_us": 15625.0}


def test_a_resolved_cpu_clock_is_judged():
    c = cost_summary([100] * 95 + [2000] * 5, [150] * 100, clock=FINE)
    assert c["cpu_status"] == "RESOLVED" and c["p95_us"] == 2000 and c["wall_p95_us"] == 150


def test_a_windows_tick_clock_is_inconclusive_whatever_it_reads():
    # Mostly 0, the rest a whole 15.625 ms tick: the p95 can read 15625 us without the update being slow.
    samples = [0] * 90 + [15625] * 10
    c = cost_summary(samples, [300] * 100, clock={**COARSE, "resolution_us": 0.1})   # Windows reports 100 ns
    assert c["cpu_status"] == "INCONCLUSIVE" and "elapsed" in c["cpu_reason"]
    assert c["wall_p95_us"] == 300
    assert cost_summary([0] * 100, clock=COARSE)["cpu_status"] == "INCONCLUSIVE"


def test_no_updates_is_not_run():
    c = cost_summary([], [], clock=FINE)
    assert c["cpu_status"] == "NOT RUN" and c["p95_us"] is None and c["updates"] == 0


def test_the_observer_records_both_clocks():
    from tests.test_horizon_g5b import WHEELED, ZONES, packet
    from range_service.horizon.observer import HorizonObserver
    h = HorizonObserver("robot_r", WHEELED, ZONES)
    for t in (100, 200, 300):
        h.on_packet(packet(t))
    assert len(h.cost_us) == 3 and len(h.wall_us) == 3
    c = cost_summary(h.cost_us, h.wall_us)
    assert c["cpu_clock"]["name"] == "thread_time" and c["wall_p95_us"] is not None
