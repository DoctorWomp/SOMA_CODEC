"""G5b2 independent edge cases, using synthetic data and the repository's existing test helpers.
From the reviewed repository root, run with uv run python PATH/TO/G5b2_Edge_Check.py.
An exit of 3 identifies the proposed coverage gaps. No run data or models are required.
"""
from pathlib import Path
from types import SimpleNamespace
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path.cwd()))
from tests.test_stimulus_checks import J
from tests.test_run_integrity import _journal, _sidecar
from range_service.eval.runner import run_integrity
from range_service.eval.stimulus import stimulus_checks


def audit():
    issues = 0
    who = "visitor_x"
    agents = {who: SimpleNamespace(horizon_errors=[])}
    times = list(range(100, 90100, 100))
    for case, produced, received, expected in (
        ("complete", times, times, True),
        ("receiver loss", times, times[:446], False),
        ("no observer output over full run", [], [], False),
        ("world and receiver both silent after 44.6s", times[:446], times[:446], False),
    ):
        journal = _journal(who, produced)
        journal.append({"kind": "RUN_ENDED", "sim_time_ms": 90066, "payload": {}})
        result = run_integrity(journal, _sidecar(who, received), agents, "LIVE")
        print(case, "integrity valid", result["valid"], "expected for continuous observer", expected)
        issues += result["valid"] != expected

    j = J()
    j.act(1000, who, "MOVE_TO")
    j.act(2000, who, "YIELD")
    j.pose(5000, who, 0, 0)
    script = [{"op": "move", "at_s": 1.0, "forward": 1.0}, {"op": "stop", "at_s": 2.0}]
    for extra in (False, True):
        if extra:
            j.said(3000, who, "synthetic extra")
        r = stimulus_checks(j.journal(), script, who)
        print("move plus stop, extra speech", extra, "valid", r["valid"], "unplanned", len(r["unplanned"]))
        issues += r["valid"] != (not extra)

    j = J()
    j.act(1000, who, "MOVE_TO")
    for t in range(1000, 5100, 100):
        j.pose(t, who, 0, -t/1000)
    r = stimulus_checks(j.journal(), script, who)
    print("no stop request and motion continues", "valid", r["valid"])
    issues += r["valid"]
    from range_service.horizon.lanes import cost_summary
    clock = {"name": "thread_time", "implementation": "GetThreadTimes()", "resolution_us": 0.1}
    for case, samples in (("all zero", [0] * 898), ("one tick", [0] * 897 + [15625])):
        result = cost_summary(samples, [161] * 898, clock=clock)
        print(case, "CPU classification", result["cpu_status"], "wall p95", result["wall_p95_us"])
        issues += result["cpu_status"] != "INCONCLUSIVE"
    return issues


if __name__ == "__main__":
    issues = audit()
    print("Unexpected results under proposed tests", issues)
    sys.exit(3 if issues else 0)
