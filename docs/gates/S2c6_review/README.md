# The S2c6 Windows review: the handoff as received (2026-12-21)

`SOMA_S2c6_Windows_Review.md` is the review of #71 and #72 combined. All three automatic items passed:
- the full check;
- five repeats under CPU load;
- the S2c5 controls.

Both PRs merged into main (`7621b74`, then `52cc8e7`). Main's tree is `0b5d9da…`, the one the review validated.

| File | What it shows | After the follow-ups |
|---|---|---|
| `S2c6_Edges.py` | Four probes: the cue's corroboration, model text in the P3 diagnostic, ids that are not scalars | `S2c6_edges_fixed.json`: a displaced next packet FAILs, only old packets is INCONCLUSIVE, no model text in the diagnostic, malformed ids are INCONCLUSIVE. Tested in `tests/test_s2a_review_probes.py` |
| `S2c6_edges_before.json`, `S2c6_edges_after.json` | Main before the fixes, and the reviewer's patch (which left the scorer cases as TypeError) | Superseded by `S2c6_edges_fixed.json` |
| `S2c6_Optional.patch` | The reviewer's suggested cue and diagnostic fix | Read, not applied. The follow-ups bracket the tick within 150 ms instead of assuming a 10 Hz schedule, and take the cast from the run's own journal instead of a fixed list |
| `S2c6_controls.json` | The S2c5 controls on the combined drafts | Identical to `S2c5_review/S2c5_patch_results.json` |
