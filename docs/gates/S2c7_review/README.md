# The S2c7 Windows review: the handoff as received (2026-12-21)

`SOMA_S2c7_Windows_Review.md` reviews #74 at `344ecea` and #73 at `c1b5a52`. The official `--only edges` item passed,
and 75 focused Python tests and seven standalone Godot tests passed. The full checklist did **not** complete: Python's
loopback socket setup hung on that Windows machine (error 10013 on a local listener), so the run is partial coverage.

| File | What it shows | On #74 now |
|---|---|---|
| `S2c7_Extra.py` | The cue's 150 ms bracket (9 ticks accepted, 10 inconclusive); a missing run together with a list or mapping event id; list-wrapped scenes; a list or mapping action in a VALID record | Prints `S2c7_after.json` exactly (tested in `tests/test_s2a_review_probes.py`); the cue bracket unchanged |
| `S2c7_before.json`, `S2c7_after.json` | #74 before the fixes, and the reviewer's patch | The fixes match the "after" file |
| `S2c7_Optional.patch` | The reviewer's suggested fix | Read; #74 makes the same three changes with its own tests |
| `Windows_edges_only.json` | The `--only edges` runner summary | Unchanged |
