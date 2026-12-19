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


# ---------- Sprint 2a R3: the clock's measured granularity; all-zero samples ----------

def test_all_zero_cpu_samples_are_inconclusive_whatever_the_nominal_unit():
    # The G5b2 review: 6 of 27 Windows measurements read 0 for every update while elapsed p95 was 135-259 us.
    c = cost_summary([0] * 898, [161] * 898, clock={**COARSE, "resolution_us": 0.1})
    assert c["cpu_status"] == "INCONCLUSIVE" and "0" in c["cpu_reason"]


def test_a_measured_coarse_granularity_is_inconclusive_even_with_a_fine_nominal_unit():
    clock = {**FINE, "resolution_us": 0.1, "effective_us": 15625.0}
    c = cost_summary([100] * 95 + [2000] * 5, [150] * 100, clock=clock)
    assert c["cpu_status"] == "INCONCLUSIVE" and "15625" in c["cpu_reason"]


def test_the_clock_is_calibrated_by_measurement():
    """Any host: the measured step is positive, and the classification follows it (the Sprint 2a Windows review:
    the step there is 15,625 us, so this test may not assume a fine clock; the fine case is the FINE fixture)."""
    from range_service.horizon.lanes import COARSE_CLOCK_US, cpu_clock
    c = cpu_clock()
    assert c["effective_us"] is not None and c["effective_us"] > 0
    verdict = cost_summary([100] * 95 + [300] * 5, [150] * 100, clock=c)["cpu_status"]
    assert verdict == ("INCONCLUSIVE" if c["effective_us"] > COARSE_CLOCK_US else "RESOLVED")


def test_a_fine_measured_clock_resolves_microseconds():
    """The deterministic fine-clock case the host-dependent assertion used to stand in for."""
    c = cost_summary([100] * 95 + [300] * 5, [150] * 100, clock={**FINE, "effective_us": 0.4})
    assert c["cpu_status"] == "RESOLVED" and c["p95_us"] == 300
    coarse = cost_summary([100] * 95 + [300] * 5, [150] * 100, clock={**FINE, "effective_us": 15625.0})
    assert coarse["cpu_status"] == "INCONCLUSIVE"
