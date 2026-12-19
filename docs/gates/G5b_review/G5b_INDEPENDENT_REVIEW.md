# SOMA Codec | Sprint 1 independent Windows review

18 December 2026 · RANGE / HORIZON · G5b and G5c · Owner handoff for Claude Code

**Recommendation — hold Sprint 1 acceptance.** First fix ANCHOR's crash on a target-only move and make the runner detect incomplete observer streams. Keep the ramp repair. Validate rendered escort input and simultaneous speech before enabling partner continuity. G5d PRISM design and offline labeling can continue. Wait for those repairs before trusting live shadow comparisons. Retain current defaults. D-137–149 and D-150–164 remain owner decisions.

## Read this first

The Windows suite passed. Two paired timing runs then lost agent observations following an ANCHOR exception. The tool marked both complete. That invalidates both A/B comparisons, including the apparent drop in timeouts on the shorter arm. A separate rendered probe found a failure that the suite misses. In both real-model SB-12 trials, the input checker awarded 9/9 while the visitor stood directly in front of a stationary robot at the cue. The controller stopped every scripted walk on the same simulation tick. This breaks the field trial before we can judge rear speech or conversational memory. A separate synthetic test also found that changing the order of simultaneous voices changed which words survived to a later prompt.

| Owner item | Mark | Evidence or limit |
|---|---|---|
| 1 · Source and import | PASS | [PR #58](https://github.com/DoctorWomp/SOMA_CODEC/pull/58) was already merged. Reviewed [8fc358e](https://github.com/DoctorWomp/SOMA_CODEC/commit/8fc358e58676a358dd76d53e90d959e9ca706809). Ancestor check against d4eff98 returned 0. All 61 scripts compiled and the project imported. |
| 1 · Checkout, pull, fresh sync | NOT RUN | Isolated archive of the merge. Existing Python 3.14 environment, matching lockfile and local model configuration. Kept the working checkout at a499030 untouched. |
| 1 · Low-load precondition | INCONCLUSIVE for clean timing | About 2.75 GB used at initial inspection. Owner authorized testing under load with headroom. Applications left open. |
| 2 · Full Windows check | PASS | Exit 0. Python 1,213 passed, 17 skipped. Godot 106 passed. 13,428 contract checks on records and messages. All 52 scenario runs completed. |
| 2 · FN-14, ramp and original probes | PASS | Repair enabled 0/27 flagged, no contact ticks. Disabled 7/27 flagged. Independent direct and via probes 0/11 each. |
| 2 · D-62 steps 1 and 2 | PASS | All three replay, isolation and fixture checks passed. |
| 3a · Rendered scripted movement and validation | FAIL | Both arms showed 6/6 same-tick cancellations. Independent two-operation windowed probe failed both. |
| 3a · Rear speech during an active escort | INCONCLUSIVE | Both cues arrived from the front before R led. Counts below. No marker found in either final agent memory. |
| 3b · D-62 step 3 | PASS | All three live foreground rotations ended OK. Replay and isolation passed on each. Largest packet gap 100 ms throughout. |
| 3b · D-163 per-update CPU p95 | INCONCLUSIVE | The Windows thread clock produced 0 or 15,625 µs in the calibration. The 1,000 µs threshold is unresolved. |
| 3c · D-87 baseline | FAIL under observed load, provisional | Both complete baselines exceeded the fallback target. Retain AO, drop, guard off, 200-token default. |
| 3c · D-151 and D-155 | FAIL | ANCHOR exception in each paired batch. Both paired batches reported success despite lost agent traffic. |
| 3c · D-87 paired comparison | INCONCLUSIVE | Initial and repeated pairs lost coverage. Tables below are diagnostic only. |
| D-164 simultaneous speakers | FAIL | A competing voice at identical onset blocked retention in only one ordering. |
| 4 · Lane content and group | PASS on native replay | Live SB-06 ran. Inspected rendered frames by replaying that feed in Godot. Direct live-window inspection was not completed. A last-decision snapshot can hide a long-lived group. |

[PR checks](https://github.com/DoctorWomp/SOMA_CODEC/actions/runs/50196936634), [branch checks](https://github.com/DoctorWomp/SOMA_CODEC/actions/runs/50196875369) and [merge checks](https://github.com/DoctorWomp/SOMA_CODEC/actions/runs/50219513622) were successful when checked. The PR and branch matrices covered Python 3.12, 3.13 and 3.14. The merge tree matched the PR tip. I did not independently repeat the 17 pre-merge journal and prompt comparisons. Windows had 15 more skips than the supplied Linux result. Nonbenchmark checks overlapped some live trials. Part E ran separately.

### P0 · D-155 ANCHOR can break LIVE, and D-151 counts the run as complete

**Fix this first.** An accepted MOVE_TO with a target ID and no resolved point stores `goal=None` in `range_service/horizon/anchor.py`. The next observation enters `on_packet()`, which calls `_left(None)` and tries to read coordinates. That TypeError propagates through the runtime and the sidecar connection handler. A layer intended to be passive can disrupt the agent's connection. This path occurred with the stock configuration and the shorter arm.

| SB-04 run | Target accepted | First replay failure | Handler failures | Last X and Y packet | Last decision across observers |
|---|---:|---:|---:|---:|---:|
| g5b_pairs_04_tail | 44.633 s | 44.700 s | 76 | 44.600 s | 43.700 s |
| g5b_pairs_2_03_default | 18.100 s | 18.200 s | 120 | 18.100 s | 14.700 s |

Both worlds ran to 90.066 s. Both summaries reported zero sidecar problems and zero step timeouts. The timing tool accepted both. Healthy runs had 898 packets per observer to 90 s. In the two failed cases, the visitors had only 444 and 179 packets each, respectively. These are incomplete model trials even though the simulator reached its time limit. The 196 handler failures are repeated exceptions in two runs.

**Minimal control tested.** In `Anchor.on_packet`, keep updating pose and self-motion. Only measure point progress when the command has a point. `state()` already recognizes FOLLOWING_TARGET. In an isolated in-memory copy I changed the guard before `_left` to the following.

```python
if self.command is not None and self.command.get("goal") is not None:
    left = self._left(self.command["goal"])
    # existing progress logic
```

The original failed the synthetic target-only case and both recorded replays. With the guard, fixed-point motion, a stationary timeout, target following and YIELD passed. All surviving decisions replayed identically for all three observers in both cases. A replay cannot recover the decisions lost during the live disconnect. No patched live timing is claimed.

**Acceptance test.** Add target-only, unresolved point, resolved point, blocked, retarget and cancellation cases. Ensure a passive observer error is surfaced to the evaluator, fails the run and cannot silently starve other agents. Test this by injecting a handler exception. Check expected packet coverage to the final observation, connection failures and replay before crediting a batch. An invalid run should make `ab_runs.py` exit nonzero. Rerun whole pairs on the corrected revision, with new batch names. Do not substitute a single favorable run.

## 1. Repair the escort test before judging the robot

The rendered F3 + N3 runs used SB-12, participant X, A0 and the checklist fixture. Each had a single broadcast cue at 10.133 s. Positive angles or negative angles indicate the side of the head axis. Zero means directly ahead.

| Observation | Continuity off | Partner |
|---|---:|---:|
| Built-in stimulus PASS / checked | 9/9 | 9/9 |
| Walk commands followed by YIELD on the same tick | 6/6 | 6/6 |
| Range at cue / head-relative angle | 1.50 m / 0° | 1.50 m / 0° |
| R displacement in preceding second | 0 m | 0 m |
| First executed R MOVE_TO, run time | 80.333 s | 79.516 s |
| R prompts containing cue | 1 | 2 |
| Cue in final agent memory / repeated in R speech | No / No | No / No |
| KEEP / NOT_KEPT / CLEARED, whole run | Disabled | 7 / 5 / 3 |
| Frame p95 / free MiB after start | 17.79 ms / 3,090 | 17.83 ms / 3,230 |

There was no VRAM warning. Both runs included later input outside the fixture, including an extra visitor utterance at 65.583 s and 63.333 s respectively. Treat later behavior as contaminated. Those events came well after the cue. The isolated probe reproduces the cancellation without any model or typing.

**Continuity interpretation.** The partner arm kept the front-facing cue at 10.2 s and cleared it on interaction end at 23.9 s. Two matching prompts are consistent with a short-lived partner turn given this geometry. The checklist prediction of one prompt in both arms requires a valid rear trial. These results establish neither a privacy violation nor a live rear-cue pass. The retained words are absent from final agent memory in this sample. Local evaluator traces can still contain words. A prompt instruction alone cannot guarantee a model will never repeat them.

### Reproduction and causal control

In `godot_app/scripts/participant/participant_controller.gd`, `_process()` calls `_play_script()`. A walk sets `_moving` and submits MOVE_TO. In a window, hardware polling then runs. With idle keys, `move(Vector2.ZERO)` sees a moving participant and submits YIELD. The headless path skips hardware polling. Both full trials showed this at 5.133, 6.633, 8.133, 9.633, 11.633 and 13.133 s.

| Independent 3 m target | walk_to displacement | walk_toward displacement | Process exit |
|---|---:|---:|---:|
| Original, headless | 2.957 m | 2.957 m | 0 |
| Original, windowed, idle controls | 0.000 m | 0.000 m | 3 |
| Windowed, separate scratch control with keyboard movement suppressed during script authority | 2.957 m | 2.957 m | 0 |

The failing windowed probe had matching move and stop ticks 17 and 18 respectively. The control latched scripted ownership when a nonempty script loaded and skipped hardware movement after playback each frame, including after the final step. This is a diagnostic experiment only. It left the reviewed source and owner checkout unchanged.

### Requested fixes and acceptance tests

1. **Give scripted runs exclusive input.** Suppress incidental movement, mouse look and chat input for the whole trial. Preserve emergency exit. An explicit manual takeover should end or invalidate the scripted assessment. Test the last queued walk as well as the first. Require the windowed and headless probes to reach both targets.
2. **Separate input validity from scenario validity.** In `range_service/eval/stimulus.py`, an initial distance of 1.50 m satisfies the fixture's 1.40 m stop range plus 0.30 m tolerance. That can be a legitimate hold. It says nothing about following. Two additional synthetic checks passed incorrectly for their intended tasks. A walk increasing the distance to a stationary target from 3 to 4 m passed on displacement alone. One observed wave at 1.5 s satisfied two requested waves at 0 and 1 s. Require directed progress or a verified hold, detect cancelled commands, match events one-to-one and flag unplanned controls.
3. **Trigger the rear cue on evidence.** Wait for an active escort with measured forward progress, X behind R relative to body and gaze, within hearing range, and no explicit addressee. Record the cue-time pose and delivery. Use evaluator-only truth for scoring. If the opportunity never occurs, return INCONCLUSIVE. Keep a separate deterministic replay with a guaranteed opportunity so CI can exercise both outcomes.
4. **Test opposite conditions.** Rear unplaced cue should reach one decision in both arms. A facing established partner can persist only while eligible. Check expiration, reassociation, competing speech, partner switch and third-party disclosure. In `range_service/agents/continuity.py` the reason currently implies the speaker faces R. The implemented check measures R facing the speaker. Describe the observed direction and leave reciprocal facing unknown.

### D-164 regression independent of the escort — FAIL

A separate experiment used the repo's scene builder, real AgentRuntime and a fake model. It started an established conversation and delivered simultaneous partner and competing speech with identical onset timestamps. Each packet passed the observation contract. The only variation between contested cases was the order of the final two audio entries. All six cases delivered the test cue to the initial prompt.

| Input | Off, appears again | Partner, appears again |
|---|---|---|
| Partner alone | No | Yes |
| Partner first, simultaneous competitor second | No | **Yes** |
| Competitor first, simultaneous partner second | No | No |

In `range_service/agents/runtime.py`, `_honest_lines()` iterates the packet. In `range_service/agents/continuity.py`, `consider()` checks competitors already processed. Whichever speaker is processed first cannot see the tied second speaker. In the partner-first case the retained line reached a later prompt. This is a demonstrated retention error under the proposed no-competing-speaker rule. No external disclosure was observed.

**Fix.** Compute competition across the complete set of simultaneous heard lines before mutating continuity or exchange state. Use only information available in the packet and eligible recent history. Preserve the one-decision hearing path. Test both orderings, an unplaced competing voice and the three-second boundary. Keep the solo positive control. Avoid fixing the test by sorting speakers or reading the evaluator addressee.

## 2. What passed and what that supports

### Ramp and sensing

- `RAMP_CASES_DONE cases=27 flagged=0 repair=true` · exit 0. Twenty-four CLEAN and three OBSERVE. No contact ticks. Two occupied entrance cases waited and blocked safely. The clearing case reached the goal at 21.60 s. The moving follower case was observational. Zero flags does not require everyone to cross a blocked entrance.
- `RAMP_CASES_DONE cases=27 flagged=7 repair=false` · expected exit 3. X_only, both, X_left_0.5, X_near_mouth, X_repeat, north_corner and down_past_foot_corner. Direct X_only went from a stall with arrival at 18.65 s to clean arrival at 13.47 s. Direct X_left_0.5 went from blocked to arrival at 19.25 s.
- `RAMP_AUDIT_DONE cases=11 flagged=0` · exit 0 for direct and via separately. The original independent probe matched the repo copy after newline normalization.
- **G5a PASS.** A0 addressee check covered 40 speech items with no leak. The headless rear cue appeared in one A0 decision and zero AO prompts. No persistent copy found in agent memory. The repaired three-excursion test yielded two identities and one re-greeting with drop. Reassociation yielded one identity, three returns kept, zero wrong and zero re-greetings. This supersedes the earlier inference from gesture counts in the FN-15 fixture.
- **G5b PASS.** 100 decision snapshots reconstructed identically alone and together. Every tested memory item carried `formed_in`. The automated SB-12 partner condition gave one prompt, no stored cue and 0 KEEP / 3 NOT_KEPT / 0 CLEARED. That headless result and the rendered failure are compatible.
- **G5c PASS for recorded functionality.** SB-06 R had seven decisions, six event wakes, four agreements, two misses and 24 proposals with 19 unfollowed. Zero additional HORIZON model calls. Separate cost caveat below.

The repair has a working negative control. I would keep it and retain the failed cases as regressions. Revisit a walkable ramp if a new reproducible failure justifies the cost. The invalid escort cannot support conclusions about the ramp.

### D-62 observer isolation

Stepped SB-14 reconstructed nine decision snapshots across four observers. All 880 sampled snapshots matched alone and together. Perturbing quadruped changed 141 of its own snapshots and zero others. Legged never saw the speaker. Wheeled first saw the speaker at 8,400 ms and quadruped at 8,300 ms. Only quadruped located the final utterance.

Rendered LIVE, 1920 × 1080, preset v0, local F3 + N3. No timeouts or VRAM warnings. The live fixture allows agents to turn and talk independently. The fixed perception expectations apply to the stepped fixture.

| Foreground | Focal / visitor model calls | Frame p95 ms | Free MiB | Rebuilt decisions | Identical snapshots | Changed on wheeled perturbation, wheeled / other |
|---|---:|---:|---:|---:|---:|---:|
| Legged | 5 / 2 | 17.92 | 3,117 | 16 | 872 | 150 / 0 |
| Wheeled | 3 / 3 | 17.88 | 3,160 | 12 | 872 | 193 / 0 |
| Quadruped | 6 / 4 | 17.88 | 3,160 | 19 | 872 | 95 / 0 |

FOCUS columns give decisions / agreed / missed / proposed but unfollowed. A dash means no response sample. A measured zero is shown as 0. CPU columns reproduce the raw Windows readings.

| Foreground | Observer | FOCUS | Response p95 ms | CPU p95 / max µs | Max packet gap ms |
|---|---|---|---:|---:|---:|
| Legged | Legged | 6 / 2 / 0 / 2 | 0 | 0 / 15625 | 100 |
| Legged | Wheeled | 5 / 4 / 0 / 2 | 100 | 0 / 0 | 100 |
| Legged | Quadruped | 2 / 1 / 0 / 1 | — | 0 / 0 | 100 |
| Legged | Visitor P | 3 / 2 / 0 / 5 | — | 0 / 15625 | 100 |
| Wheeled | Legged | 3 / 2 / 0 / 2 | 116 | 0 / 0 | 100 |
| Wheeled | Wheeled | 3 / 1 / 1 / 3 | 1150 | 0 / 15625 | 100 |
| Wheeled | Quadruped | 2 / 1 / 0 / 1 | — | 0 / 0 | 100 |
| Wheeled | Visitor P | 4 / 2 / 0 / 4 | — | 0 / 15625 | 100 |
| Quadruped | Legged | 2 / 1 / 0 / 0 | — | 0 / 0 | 100 |
| Quadruped | Wheeled | 6 / 4 / 1 / 1 | 116 | 0 / 15625 | 100 |
| Quadruped | Quadruped | 6 / 1 / 1 / 6 | — | 0 / 15625 | 100 |
| Quadruped | Visitor P | 5 / 3 / 0 / 5 | — | 0 / 0 | 100 |

**D-163 measurement issue.** `range_service/horizon/observer.py` times work with `time.thread_time_ns()`. Across five offline passes over 2,397 SB-06 R packets, 11,957 of 11,985 thread deltas were zero. All remaining 28 were exactly 15,625 µs. Both the zero p95 and occasional 15.625 ms maxima reflect clock granularity. Neither establishes what a typical individual update cost.

A second clock around the replayed `_packet()` call gave a median of per-pass wall p95 values of 60.9 µs for SB-06 R. The nine SB-14 robot streams gave per-pass p95 values from 6.0 to 51.5 µs across five passes. This is encouraging offline wall time. For Windows, log the clock used, mark an unresolved distribution INCONCLUSIVE, record live high-resolution elapsed p95 and report thread CPU separately over batches large enough to resolve. Keep the metrics distinct.

## 3. What the viewer reveals about HORIZON

SB-06 live with the fake model had 7 R decisions and frame p95 17.76 ms. The replay matched 8,207 observer and 91 evaluator records. Native Godot replay showed L0 ANCHOR and L8 TRAIL passive, L1 HALO through L5 CONTOUR shadow, L6 PRISM and L7 HAZE marked unbuilt. L4 compared shadow and live triggers, including SPEECH_ONSET against PARTNER_LEFT. L5 showed a two-person group with R as bystander. The default speech panel covered part of the lanes and some labels still clipped when collapsed.

| Sim time | Evidence |
|---|---|
| 25.2 s | A decision recorded a two-person group, bystander, LEAN. |
| 27.1–182.2 s | Sampling after every replayed packet showed COMMIT for 155.1 seconds. |
| 182.2–183.9 s | Packet replay returned to LEAN, then the group disappeared. |
| 186.1 s | Next decision. The viewer had carried forward the earlier tentative reading through the gap. |

Sampling the intervening packets reproduced the original seven decision snapshots unchanged. A decision view answers what the robot used. A packet view answers how support changed while it waited. Label the age of the displayed decision and offer a replay-only packet timeline or state-change markers. No extra wake or model call is necessary. Keep standing-person facing unknown until observations supply it.

**G5d next experiment.** Use evaluator labels for intended recipient, bystander and genuinely ambiguous speech. Compare PRISM in shadow on validated rear repair, established partner, nearby group, overlapping voices and a third-party aside. Score missed direct bids, unwanted interventions, appropriate clarification, response delay and disclosure separately. The 19/24 unfollowed proposals measure disagreement with the existing wake policy. They cannot by themselves establish a false-positive rate. Leave live gating and the Contextual Directive Core out of this test.

## 4. Part E | provisional local model performance

SB-04 rendered LIVE with NPCs, 1920 × 1080. NVIDIA RTX 4070 Ti SUPER, 16,376 MiB. Three runs per arm. The default uses 200 tokens. Tail uses 120 with salvage. The guard stayed off. Other applications exceeded the checklist's 1 GB baseline. These figures describe performance under the observed load. They cannot certify clean-machine D-87 or isolate other applications as a cause. Timings are reported per batch, with no pooling across baselines, pair comparisons or repeats.

The target is p95 **below 4,000 ms** and fallback decisions **at most 10%**. The script labels a row BORDERLINE if either metric is within 10% of its threshold. A latency near the deadline can therefore generate BORDERLINE even when fallback share is much too high. The parenthesized MET or NOT MET still matters. The tables reproduce the tool's losses column verbatim. Use the corrected audit below to interpret it.

**Integrity audit.** All four batch processes exited 0. All six baseline runs and 10 of 12 paired runs had complete observer streams and passed independent replay on the unmodified merge. Each paired batch had one failed run, identified above. The Runs column counts what the runner accepted. **Both paired comparisons are INCONCLUSIVE.** No default change is warranted. All six raw arm verdicts were BORDERLINE (NOT MET). Each initial batch was repeated once under a new name.

### Standalone default · `g5b_standalone`

| Arm | Runs reported | R timeouts / calls | R p95 ms | Fallbacks / decisions | D-87 verdict | Generated p50 / max | Cuts (salvaged) | Reported lost |
|---|---:|---:|---:|---:|---|---:|---:|---|
| default | 3/3 | 9/38 (24%) | 4004 | 9/38 (24%) | BORDERLINE (NOT MET, repeat) | 101 / 159 | 0 (0) | – |

| Arm | C1 timeouts and p95 ms | C2 timeouts and p95 ms | Other MiB max | Free after start MiB min | VRAM warnings |
|---|---|---|---:|---:|---:|
| default | 3 of 16 (19%), p95 3000 vs 3000 | 0 of 46 (0%), p95 3535 vs 6000 | 2782 | 3079 | 0 |

- default timeouts/calls in order were 5/13, 3/10, 1/15. Queue p95 0 ms. Other server busy during 45% of R call time and 70% of timed-out call time.

### Standalone default repeat · `g5b_standalone_2`

| Arm | Runs reported | R timeouts / calls | R p95 ms | Fallbacks / decisions | D-87 verdict | Generated p50 / max | Cuts (salvaged) | Reported lost |
|---|---:|---:|---:|---:|---|---:|---:|---|
| default | 3/3 | 14/53 (26%) | 4001 | 14/53 (26%) | BORDERLINE (NOT MET, repeat) | 101 / 153 | 0 (0) | – |

| Arm | C1 timeouts and p95 ms | C2 timeouts and p95 ms | Other MiB max | Free after start MiB min | VRAM warnings |
|---|---|---|---:|---:|---:|
| default | 3 of 24 (12%), p95 3002 vs 3000 | 1 of 48 (2%), p95 4324 vs 6000 | 2562 | 3063 | 0 |

- default timeouts/calls in order were 6/14, 2/24, 6/15. Queue p95 0 ms. Other server busy during 56% of R call time and 83% of timed-out call time.

### Interleaved default and tail · `g5b_pairs`

| Arm | Runs reported | R timeouts / calls | R p95 ms | Fallbacks / decisions | D-87 verdict | Generated p50 / max | Cuts (salvaged) | Reported lost |
|---|---:|---:|---:|---:|---|---:|---:|---|
| default | 3/3 | 8/44 (18%) | 4003 | 8/44 (18%) | BORDERLINE (NOT MET, repeat) | 97 / 141 | 0 (0) | – |
| tail | 3/3 | 4/33 (12%) | 3906 | 9/33 (27%) | BORDERLINE (NOT MET, repeat) | 101 / 120 | 9 (2) | (between fields) 1, WHOLE_ANSWER 7, activity 1 |

| Arm | C1 timeouts and p95 ms | C2 timeouts and p95 ms | Other MiB max | Free after start MiB min | VRAM warnings |
|---|---|---|---:|---:|---:|
| default | 1 of 23 (4%), p95 2979 vs 3000 | 0 of 31 (0%), p95 3719 vs 6000 | 2774 | 3077 | 0 |
| tail | 2 of 8 (25%), p95 3012 vs 3000 | 0 of 31 (0%), p95 3401 vs 6000 | 2588 | 3022 | 0 |

- default timeouts/calls in order were 3/14, 3/18, 2/12. Queue p95 0 ms. Other server busy during 45% of R call time and 78% of timed-out call time.
- tail timeouts/calls in order were 4/16, 0/8, 0/9. Queue p95 0 ms. Other server busy during 60% of R call time and 88% of timed-out call time.

### Interleaved default and tail repeat · `g5b_pairs_2`

| Arm | Runs reported | R timeouts / calls | R p95 ms | Fallbacks / decisions | D-87 verdict | Generated p50 / max | Cuts (salvaged) | Reported lost |
|---|---:|---:|---:|---:|---|---:|---:|---|
| default | 3/3 | 8/36 (22%) | 4004 | 8/36 (22%) | BORDERLINE (NOT MET, repeat) | 76 / 142 | 0 (0) | – |
| tail | 3/3 | 11/49 (22%) | 4002 | 11/49 (22%) | BORDERLINE (NOT MET, repeat) | 76 / 120 | 4 (3) | WHOLE_ANSWER 1, activity 3 |

| Arm | C1 timeouts and p95 ms | C2 timeouts and p95 ms | Other MiB max | Free after start MiB min | VRAM warnings |
|---|---|---|---:|---:|---:|
| default | 3 of 12 (25%), p95 3005 vs 3000 | 0 of 41 (0%), p95 3582 vs 6000 | 2512 | 3094 | 0 |
| tail | 4 of 21 (19%), p95 2999 vs 3000 | 0 of 42 (0%), p95 3838 vs 6000 | 2775 | 3089 | 0 |

- default timeouts/calls in order were 7/17, 0/5, 1/14. Queue p95 0 ms. Other server busy during 67% of R call time and 76% of timed-out call time.
- tail timeouts/calls in order were 3/20, 4/12, 4/17. Queue p95 0 ms. Other server busy during 63% of R call time and 86% of timed-out call time.

### What the arm comparison actually measures

**Diagnostic defect in D-147 reporting.** For the initial tail arm, the tool counted nine cap hits and seven WHOLE_ANSWER losses. Checking individual records found two parseable, VALID answers at the cap that needed no salvage. Two more were salvaged, one between fields and one dropping activity. Only five were invalid truncated answers followed by fallback. Four other fallbacks were timeouts. The paired default had eight timeout fallbacks and zero invalid outputs. The initial raw timeout counts were 8/44 vs 4/33, with fallback counts of 8/44 vs 9/33. The interrupted run biases this comparison. The repeated tail arm had four cap hits. Three were salvaged with activity dropped and one was valid intact. Its reported one whole-answer loss was also a misclassification. All 11 repeat tail fallbacks were timeouts.

In `range_service/eval/live_diag.py`, `robot_breakdown()` treats every cap hit without salvage as a whole-answer loss. In `range_service/agents/gateway.py`, the provider's length flag establishes a cap hit before validity is known. Split cap outcomes into valid intact, valid salvaged, invalid and other, then separately count whether the decision ended in fallback. Add a regression with a complete valid JSON answer ending exactly at the cap. A failed call followed by a successful repair should remain one successful decision. In `tools/ab_runs.py`, use the eligible decision count for fallback share so that a repair call cannot dilute it.

Decision counts equaled call counts in these batches. The denominator issue has no numerical effect here. The second standalone batch also had one FN1_HELD outcome excluded from fallbacks by design.

**Next diagnostic.** All observed R timeouts were at the model. Queue p95 was zero. In the two complete baselines, the other server was busy for 70% and 83% of timed-out call time versus 45% and 56% of all R call time. This association does not establish cause. Timed-out calls lack a generated-token count. Instrument partial token progress and server overlap at cancellation before attributing the problem to long answers. Preserve separate cap loss, validity, fallback and latency outcomes. Repeat on a corrected build with lighter load before any default proposal.

## 5. Handoff and reproducibility

**Suggested next PR for Claude Code.** Fix the ANCHOR failure and propagate observer failures into the batch verdict first. Fix rendered input ownership, invalidate unachieved escort geometry and make same-onset retention independent of item order. Include all three regression probes in the test suite. Correct the facing description. Make Windows timing resolution explicit and give the viewer a snapshot-age label. Rerun affected checks with a positive front control and a valid rear cue. Use offline PRISM fixtures until rendered integrity checks pass. Keep model defaults and live routing fixed until separate evidence supports changing them.

Run these from an imported checkout of the reviewed version. Set `$review` to the folder containing the four companion files. The participant probe opens a small window on its second pass. The evidence reader takes actual local run directories. Keep local records private.

```powershell
uv run python (Join-Path $review 'G5b_Anchor_Probe.py')
$probe = Join-Path $review 'G5b_Participant_Probe.gd'
& $env:GODOT_BIN --headless --path godot_app --fixed-fps 60 --script $probe
& $env:GODOT_BIN --path godot_app --fixed-fps 60 --resolution 640x360 --script $probe
uv run python (Join-Path $review 'G5b_Continuity_Order_Probe.py')
uv run python (Join-Path $review 'G5b_Evidence_Check.py') $offRun $partnerRun $viewerRun
```

All three regression probes exit 3 on a reproduced defect and 0 when their checks pass. The participant probe is expected to fail only in windowed mode on the reviewed version. The evidence reader's exit 0 means it could read the inputs. Inspect the printed conclusions separately. Optional `--profile 5` adds offline wall timing on matching HORIZON streams. Keep it separate from live performance tests.

This handoff contains aggregate results, test conditions and reproducible code only. It omits the owner's speech, prompts, transcripts, run folders, screenshots and track identifiers. No owner approvals, repository edits, PR comments or default changes were made by the reviewer.
