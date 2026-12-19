"""Regression check for D-164. Run from the root of SOMA_CODEC with the project's Python.
No real speech, model, network or GPU. Exit 3 means a simultaneous competitor did
not prevent retention or presentation of the new turn. Exit 2 means an invalid control.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path.cwd()))
from range_service import contracts
from tests.test_continuity import P, Q, _talking, run

MARKER = "Synthetic marker 5279"
OTHER = "Synthetic competing voice 417"


def check(arm, order):
    fake, rt, s = _talking(arm)
    assert rt.conversation.partner == P
    s.see(P, 15, 8.5).see(Q, 16, 8.6).hear_honest(P, MARKER)
    if order != "solo":
        s.hear_honest(Q, OTHER, x=16, z=8.6)
    packet = s.packet()
    obs = packet["observations"]
    if order != "solo":
        assert obs[-2]["value"]["onset_ms"] == obs[-1]["value"]["onset_ms"]
        if order == "other-first":
            obs[-2], obs[-1] = obs[-1], obs[-2]
    if contracts.problems("observation", packet):
        print("Invalid observation fixture")
        return 2
    before = len(fake.calls)
    run(rt, packet)
    seen = any(MARKER in c.prompt for c in fake.calls[before:])
    kept = any(k.text == MARKER for k in rt.continuity.kept)
    start = len(fake.calls)
    for _ in range(10):
        run(rt, s.see(P, 15, 8.5).see(Q, 16, 8.6).packet())
    run(rt, s.see(P, 15, 8.5).see(Q, 16, 8.6).hear_honest(P, "Synthetic follow-up").packet())
    carried = any(MARKER in c.prompt for c in fake.calls[start:])
    print(arm, order, "initial", seen, "kept", kept, "later prompt", carried)
    if not seen or len(fake.calls) == start:
        return 2
    expected = arm == "PARTNER" and order == "solo"
    if kept == carried == expected:
        return 0
    return 2 if order == "solo" else 3


if __name__ == "__main__":
    results = [check(a, o) for a in ("OFF", "PARTNER")
               for o in ("solo", "partner-first", "other-first")]
    sys.exit(2 if 2 in results else max(results))
