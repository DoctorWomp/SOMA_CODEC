"""D-155 regression test. Run this file from SOMA_CODEC with project Python.
No model, network, live inputs or recorded data. Exit 3 means a failed invariant.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path.cwd()))
from range_service.horizon.anchor import Anchor


def packet(anchor, ms, x=0.0):
    anchor.on_packet({"sim_time_ms": ms, "observer_pose": {"x": x, "y": 0.0, "z": 0.0, "yaw_rad": 0.0}})


def exercise(target):
    a = Anchor({})
    packet(a, 0)
    args = {"target_id": "synthetic_target"} if target else {"destination": {"x": 4.0, "z": 0.0}}
    a.on_result({"action": "MOVE_TO", "args": args}, {"accepted": True, "executed": True}, 50)
    for ms in (100, 3000):
        packet(a, ms)
        state = a.state(ms)["motion"]["state"]
        expected = "FOLLOWING_TARGET" if target else ("MOVING" if ms == 100 else "NO_PROGRESS")
        if state != expected:
            raise AssertionError((state, expected))
    a.on_result({"action": "YIELD", "args": {}}, {"accepted": True, "executed": True}, 3100)
    packet(a, 3200)
    if a.state(3200)["motion"]["state"] != "NO_COMMAND":
        raise AssertionError("YIELD did not clear command")


if __name__ == "__main__":
    failed = 0
    for target in (False, True):
        label = "target-only" if target else "fixed-goal"
        try:
            exercise(target)
            print(label, "PASS")
        except Exception as exc:
            print(label, "FAIL", type(exc).__name__, str(exc))
            failed += 1
    sys.exit(3 if failed else 0)
