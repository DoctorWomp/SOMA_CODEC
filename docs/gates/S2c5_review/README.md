# The S2c5 Windows review: the handoff as received (2026-12-21)

`SOMA_S2c5_Windows_Review.md` is the review. The scripts are the reviewer's, kept as handed over. Their results files
hold the state **before** the fixes.

| File | What it shows | After the fixes |
|---|---|---|
| `S2c5_Controls.py` | A0's cached miss, a missing event id, `--skip` after the key (#71) | Matches `S2c5_patch_results.json`; tested in `tests/test_s2a_review_probes.py` on #71 |
| `S2c5_Optional.patch` | The reviewer's suggested Python fix for those three | Not applied; #71 makes its own equivalent change (D-191, D-192 amended) |
| `S2c5_Replay.py`, `S2c5_Cue_Trace.json` | One valid cue judged PASS or FAIL by the packets' sampling phase | Asserts the old packet verdicts, so it fails on purpose now. Its cases are regression tests in `tests/test_cue_at_fire.py` (the trace copied to `tests/fixtures/participant/s2c5_cue_trace.json`; D-195) |
| `S2c5_Capture.py` | A fresh trace from an instrumented controller | Patches a controller line that D-195 changed, so it stops at its first assert |
| `S2c5_P3.py`, `S2c5_P3_results.json` | Four isolated P3 runs, all passing | Unchanged; a failed P3 in the suite now keeps `runs/_check_failures/<stamp>/SB12_p3.json` (D-195) |
