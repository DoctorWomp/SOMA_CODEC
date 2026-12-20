# SOMA Codec | Sprint 2a fixes and Sprint 2b Windows review

**19 December 2026 · [#63](https://github.com/DoctorWomp/SOMA_CODEC/pull/63) and [#64](https://github.com/DoctorWomp/SOMA_CODEC/pull/64) · [tested tree 6976f02](https://github.com/DoctorWomp/SOMA_CODEC/commit/6976f02af91f48a299f1a8175d4165fee660bb41)**

**Recommendation** — keep current live defaults. Prioritize an experiment that gives Robot R precedence over background inference, and correct the PRISM labels before evaluating the shadow classifier. The strongest evidence concerns generation time under concurrent load. The stock frame comparison is invalid.

## Scope and execution

At review start, #63 was merged into main at fdbad83. #64 was merged into the fixes branch at 6976f02. That combined tree contains the reviewed commits required by both checklists. Verify that the intended main includes the 2b tools before branching for the next sprint.

I used an isolated checkout, Python 3.14.7, Godot 4.7.2 and the RTX 4070 Ti SUPER. S2A and S2B ran sequentially with `--allow-load`. Both full Windows suites passed, including the previous clock test. S2A passed 10/10 automatic items. S2B passed 5/5. All 51 checklist scenario runs had valid integrity and shutdown acknowledgements. Owner approvals remain open. The owner’s live visual ratings were not scored. The earlier 1080p replay check concerned #62.

**All performance evidence is provisional.** Other applications stayed open and occupied more than the 1,024 MiB baseline. All 35 dual-model timing runs started below the 2,048 MiB reserve after server load. The 10 scripted-NPC timing runs had no reserve warning. That is an important confound. A clean X3 comparison remains outstanding. Execution PASS means the trial ran. It says nothing about meeting D-87. No current result warrants changing a default. Temporary model slot caches generated in this isolated review were cleared after the completed runs. All journals and measurement records were retained.

## Inference results

| Condition | Runs | Fallbacks / eligible decisions | Fallback share | p95 call latency | D-87 |
|---|---:|---:|---:|---:|---|
| S2A rendered default, F3 + N3 | 5 | 13/74 | 17.6% | Censored | Miss |
| X2 rendered, streamed F3 + N3 | 10 | 30/147 | 20.4% | Censored | Miss |
| X2 rendered, F3 + scripted NPCs | 10 | 3/135 | 2.2% | 3.154 s | Meets numerical limits |
| X4 rendered, 12 s probe | 10 | 0/141 | 0% | 5.501 s | Miss |
| X5 headless, streamed F3 + N3 | 10 | 19/156 | 12.2% | Censored | Miss |

- **X1 offline.** All 75 F3 Robot R items in the 119-item set were valid before repair. Median 1.996 s, nearest-rank p95 2.897 s, maximum 3.489 s. Live interactions have different prompt mixes. X1 omits the GPU precondition, so treat its result as provisional even when the runner omits that flag.
- **X2 interleaved.** The fallback share fell 18.2 percentage points with scripted NPCs. The runner’s 95% interval by whole run was 11.2–25.4 points of reduction. Both arms fell short of 150 eligible decisions. Changing NPC behavior also changed prompts and interactions. Repeat with matched inputs and vary inference scheduling independently.
- **Where time went.** All 33 X2 timeouts had received streamed content. R’s queue p95 was 0 ms. The other server overlapped about 82% of timed-out call time in the dual-model arm. Median first content on completed calls was 537 ms with N3 and 438 ms without. Median generation rate for valid calls was 47.1 vs 57.4 tokens/s. This supports testing contention and co-residency. It cannot isolate a single cause.
- **X4 longer window.** Summing model call durations including repairs, 14/141 eligible decisions finished by 2 s, 79 by 3 s, 107 by 4 s, 138 by 6 s and all by 6.582 s. This excludes one intentional hold. These are call durations, not visible response times. The stock per-trigger curve counts only first-attempt validity, missing three repaired answers. A six-second comparison for still-relevant replies is worth testing alongside stale-reply cancellation. Keep the four-second default.
- **X5 headless.** 19 of 156 eligible decisions fell back, 8.2 points below the rendered X2 rate. The exploratory run-resampled reduction interval is 1.0–15.9 points. These batches were sequential. Rendering may contribute, while headless execution alone did not meet D-87. All 19 timeouts occurred after output began.
- **Streaming units.** `llama.py` increments the counter for each nonempty content delta. In X2, every completed call with both counts available had six more server-reported tokens than content chunks. Label the stream counter as chunks, and the first received content as such. A timeout without visible content alone cannot distinguish prompt processing, server waiting and output buffering.

## Measurement fixes

**Frame attribution.** All 20 X2 windows stayed focused. Median run p95 was 32.27 ms with N3 and 32.22 ms with scripted NPCs. The 20 ms frame target was missed. In the stock scenario path, `FrameStats.world` is unset. Every frame timestamp was −1 in all 35 rendered runs. The evaluator discards these timestamps, yet reports the comparison as available. Overall frame timing remains usable. Per-call attribution does not.

`S2b_Frame_Timestamps.patch` attaches the world in `_run_scenario`, rejects an empty post-warm-up timeline, and includes a regression test. The patch applied cleanly to 6976f02. A separate checkout passed 28 targeted tests and one rendered SB-04 streamed trial with valid integrity. Its 4,829 timestamps ranged from 133 to 90,050 ms. After warm-up, R had 1,752 frames during calls (p95 31.61 ms) and 3,052 between calls (28.36 ms). This validates collection only. The full checklist used the unmodified tree. The existing evaluator estimates call intervals from decision ticks. Use wall-clock start/end instrumentation for precise alignment. Repeat a matched, focused pair after the fix.

**Reporting.** The earlier four probes now pass. New synthetic probes identify a rounding case at 6/119 timeouts and a sample flag that can be true for incomplete or loaded batches. Compare raw timeout counts before rounding. Rename the flag to describe sample size alone, or require completeness, load eligibility and comparative evidence before claiming support for a default change.

**Privacy.** I opened both generated archives, parsed their JSON, and checked member names, track patterns, local paths, cue text and speech matches. Neither matched the 484 distinct journal lines of 10+ characters. These checks cover the observed outputs only. A single word in an unfamiliar field can still pass the token format check. The companion probe demonstrates this with synthetic data. Prefer explicit exported fields and enumerated values. The handoff contains no raw runs, transcripts, model prompts, user paths or runner archives.

## Behavior and PRISM

**The cue exposes a label defect.** All three real-model guided trials passed 25/25 input checks. In AO, A0 and A0 + partner, respectively, the rear cue reached 0/8, 1/10 and 1/16 prompts and never appeared in saved agent memory. The partner trial logged five NOT_KEPT and zero KEEP, so the positive faced-partner case still needs its own marker and clearing check.

All three rear cues were labeled `NOT_A_BID` solely because the explicit addressee was absent. This is the owner’s intended re-engagement case. Preserve three independent evaluator fields — scenario intent, explicit addressing and ambiguity from the observer’s evidence. Absent addressing should stay unlabeled unless evaluator truth establishes the recipient or lack of a bid. Never expose those labels to the acting agent. The guided line should be tested as intended for R with potentially ambiguous evidence.

**Arrival and settling.** The previous #62 natural trial reached the chair area together at 38.9 s. Reanalysis shows one escort start and an ARRIVED end at 41.1 s. Of 14 further moves, one was ESCORT_GO and 13 were model decisions after the rule ended. In this new trial R moved at 47.3 s, arrived at 62.5 s and joined the visitor at 65.9 s. Four later model decisions produced another 9.18 m of movement inside the zone. No escort-rule events were logged. This points toward task completion and decision context as the next investigation. It does not establish why the model moved. Keep follower tracking unchanged pending a matched test. A first line after arrival does not establish recognition, and a last movement command does not measure physical rest.

## Suggested next build

1. Integrate the frame fix, harden export and timing checks, and add a positive continuity fixture.
2. Keep PRISM in shadow. Separate intent from ambiguity and include unaddressed bids, bystander speech, announcements and genuine non-bids.
3. Compare current scheduling against deferring new NPC generations while R answers. Use matched scripts, measure NPC delays as well as R, and track frame focus, GPU load, time to acknowledgement, valid content and stale replies.
4. Compare current task state against an explicit arrival signal using the same natural escort. Score arrival together, distance after arrival, re-entry into leading, and time physically stationary. Keep approvals with the owner.
