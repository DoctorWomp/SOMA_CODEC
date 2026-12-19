# SOMA Codec · G5b2 independent Windows review

18 December 2026 · [PR #59](https://github.com/DoctorWomp/SOMA_CODEC/pull/59) · Tested snapshot `61eb4af` matches the merged code. The following reference-image update in #60 does not change the runtime.

**Recommendation — proceed with offline PRISM evaluation and rig planning. Keep live defaults unchanged.** The original defects reproduced in the earlier review now pass their targeted checks. The Windows suite still needs a complete clean run. The live escort comparison did not produce the intended cue, and neither answer cap met D-87. No design decisions are approved by this review.

## What passed and what remains open

- Python passed 1,242 tests with 17 skipped. Godot passed 109 tests. During the first 54-scenario run, SB04 possession lost the final 11 of 900 packets for each of two participants starting at 89 seconds. The concurrent rendered trials may have contributed. An isolated retry passed within the allowed grace period. The second suite reached 109 passing Godot tests and 13,552 contract records before its log stopped. No final exit status was saved.
- The ANCHOR movement and continuity ordering probes passed. Both headless and windowed participant probes moved 2.957 m of the requested 3 m without same-tick cancellation. Rechecking 18 historical recordings caught both damaged streams and accepted the other 16. Surviving decision snapshots replayed correctly.
- The viewer displayed increasing evidence ages at 40, 120 and 182 seconds. At 1080p the suffix can be clipped. Shorten the label or wrap it and verify at that resolution.

## SB-12 escort

The fixed-time front control passed 9 of 9 checks, produced one prompt and left no marker in memory. Exclude the first AO trial because of takeover. The clean AO repeat, A0 control and A0 partner trials all passed packet integrity and replay. Each had six holds, eight passes and one inconclusive result at 36.133 seconds. None delivered the test cue or produced a corresponding prompt. Only the partner trial showed R moving, at 49.666 seconds. Other dialogue registered one keep, five non-keeps and one clear.

**Separate two questions.** Measure whether R voluntarily starts leading in one scenario. Guarantee a valid movement and cue opportunity in another, then test retention and clearing. Move the 21-second farewell beyond the roughly 36-second opportunity window. Keep continuity off by default until the actual cue is exercised. In checklist step 3, read the integer with `st.get('holds', 0)`.

## D-87 timing under existing load

RTX 4070 Ti SUPER, 2,962 MiB in use and 13,100 MiB free at the initial reading. Applications remained open. All nine rendered runs completed and replayed exactly. Both batches exited successfully. Timing remains provisional because initial GPU usage exceeded the requested baseline.

| Three runs per row | Timeouts | Eligible fallbacks | p95 | Verdict |
|---|---:|---:|---:|---|
| Standalone, cap 200 | 17/48 | 17/47 (36%) | 4,001 ms | Miss |
| Paired default, cap 200 | 19/54 | 19/54 (35%) | 4,004 ms | Miss |
| Paired short, cap 120 | 12/41 | 15/41 (37%) | 4,000 ms | Miss |

The target requires p95 below 4,000 ms and eligible fallback at most 10%. One intentional hold is excluded from the standalone denominator. The short arm hit its cap seven times. Four responses were salvaged and three were lost. Fewer timeouts did not translate into fewer eligible fallbacks as a share of calls.

Keep cap 200 and the GPU guard off. Frame p95 was 17.68–17.86 ms with no VRAM warnings. R queue p95 was zero and deadlines expired during model calls. The NPC server overlapped 85–90% of timed-out call time. That association warrants a controlled comparison with and without concurrent inference. Record tokens generated at cancellation, time to first token and generation rate.

## Follow-up checks for Claude

1. Run the full Windows suite without simultaneous rendered work. Retain final exit status and per-scenario results. Investigate shutdown delivery if SB04 fails again.
2. Add negative fixtures from `G5b2_Edge_Check.py`. A required continuous observer can be silent on both sides or have both streams stop together at 44.6 of 90 seconds and still pass. Check expected coverage independently from sender/receiver agreement. Reject unexpected speech accompanying a raw move and a missing stop.
3. Treat all-zero CPU samples as inconclusive. Six of 27 Windows measurements were marked resolved with all-zero CPU despite elapsed p95 of 135–259 microseconds. The nominal 0.1-microsecond clock unit alone cannot establish effective measurement precision.
4. Repair the escort opportunity and run a controlled timing comparison before changing defaults. Keep private dialogue and raw traces local.
