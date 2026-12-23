# SOMA S2d2 · Independent R2 review and Claude handoff

22 December 2026 · DoctorWomp / SOMA_CODEC · Proposed development work, pending owner direction

**Open the separate SB04 possession-test draft against main. Keep the brief interruption experiment offline. Keep PRISM v2 frozen as the leading research candidate.** R2 found a substantial improvement over the fixes-only control. The false-engagement bound still exceeds the published limit. Keep the existing shadow default and live behavior unchanged.

## 1. Work order for Claude

1. **Repair the shared possession test independently.** Reproduce the counterexamples in §2. Preserve the latency evidence and make missed test coverage visible. Link the result to [#80](https://github.com/DoctorWomp/SOMA_CODEC/pull/80) and rerun on the combined tree. Leave a failed run available for comparison.
2. **Correct the offline repair evaluator before tuning behavior.** Start with future information, simultaneous arrivals, event credit and withdrawals in §4. Add regression tests first. Keep a snapshot of the original 34-episode results and show the changes from each correction. Preserve the frozen readers.
3. **Record R2 once against the exact candidate.** Report INCONCLUSIVE and the reason verbatim. Retain v0, v1 and C, both versions of the development selection rule, and the original labels. Do not seek the private cases, rerun R2, pool it with R1, or spend the sealed split. The earlier v1 FAIL stands.
4. **Test the cost of acting on incomplete evidence.** Keep the owner's permission to test brief interruptions and the nod-and-wait comparison. Add the discriminating and indistinguishable scenarios in §5. Leave the timing constants alone until there is evidence to choose between them.
5. **Design in parallel.** POSE-0 head and torso first, plus the narrow gesture and SB-15 work in §6 if the owner agrees. No default changes, live behavior, model training or automatic merges.

Preserve stack order [#75](https://github.com/DoctorWomp/SOMA_CODEC/pull/75) → [#77](https://github.com/DoctorWomp/SOMA_CODEC/pull/77) → [#78](https://github.com/DoctorWomp/SOMA_CODEC/pull/78) → #80. [#76](https://github.com/DoctorWomp/SOMA_CODEC/pull/76) and [#79](https://github.com/DoctorWomp/SOMA_CODEC/pull/79) are independent designs. A green build and a reader passing its research gate are separate decisions.

## 2. The shared possession test

[The failed pull-request job](https://github.com/DoctorWomp/SOMA_CODEC/actions/runs/51070775372/job/157690482096) logged **2 before, 0 during, 1 after** and a failed X memory assertion. The push run passed. The relevant possession checks are shared with main. Claude's load experiment also failed on main, at a different maximum load. This supports a shared timing weakness. The missing CI run folder leaves the exact memory cause and any additional cost from shadow inference unresolved.

A fresh headless Windows LIVE run with a fake model passed on #80. All times below are simulation time.

| Event | Seconds | Evidence |
|---|---:|---|
| Director takes X | 27.066 | Control changes |
| Typed question | 28.566 | X speaks |
| Delivery to R | 28.600 | Basis of the accepted action |
| R starts speaking | 28.633 | Earlier than the scripted wave |
| Release | 34.066 | Original script |
| X decides twice | 38.200, 53.100 | C2 includes the question both times |
| X decides again | 67.000 | C1 omits it |

**Three checker controls.** On disposable copies, keeping only the late C1 decision failed memory. Removing all later X decisions passed the same check. Moving the sole R speech before the question still gave the summary counter one line “during”. These isolate individual checks. The edited copies are deliberately incomplete and carry no replay verdict.

### Acceptance criteria for the new draft

- Match X's accepted question to its delivery to R, then to a fresh accepted R speech action and corresponding speech onset while possession is still active. Check target where available, causal tick, action identity and journal order. With the deterministic fake responder, verify the expected response where possible. An unrelated line, a pending request or a stale rejection cannot count. Preserve the host's freshness checks.
- A reply can arrive before the scripted wave at 31 s. Keep possession through that required action and the qualifying response, then release within a declared hard limit. Keep the later scripted goodbye in the correct order. Fail on no reply. Report late replies separately against the original 34 s boundary. Retain fixed-time stress coverage so the functional fix cannot conceal a latency regression.
- Test **acquisition** at handback separately from **prompt inclusion**. X's own turn history, tier, intervening turns and context budget matter. C1 can show only the latest turn. The 60–65 s observation does not establish a universal expiry. Define eligibility from inputs before searching the prompt. Require exact text in a known eligible prompt. A missing eligible line fails. An expected but missing record is an integrity failure.
- With no eligible decision, report **INCONCLUSIVE / NOT TESTED**. Ensure completion requires an eligible observation in this run or an explicitly separate deterministic coverage test. Never count zero opportunities as success. Preserve the other control, leak and replay assertions.
- On failure emit a compact timeline with question, delivery, decision basis, action outcome, onset, wave, release, subsequent X tiers, decision counts and exclusion reasons. Log host tick minus observed tick and real queue duration separately. Keep a sanitized CI artifact. Compare both branches at matched load before attributing overhead.

## 3. Fresh private R2

Frozen commit `cf1effb8a6fd12289bce093c31498c6071e4b939`. Both fingerprint checks passed. One evaluation per reader on identical evidence with fresh reader state per case, common matched A0, the published time window and `reads_v6`. Arm C used the requested fixes-only settings, partner flag with reach and called disabled. Bank and output digests are in `R2_summary.json`.

| Reader | False claims / 208 | 95% upper | Clear bids missed / 112 | Ambiguous held / 144 | Verdict |
|---|---:|---:|---:|---:|---|
| v0 | 104 (50.00%) | 55.92% | 48 | 32 | FAIL |
| v1 | 44 (21.15%) | 26.35% | 34 | 88 | FAIL |
| C | 44 (21.15%) | 26.35% | 34 | 88 | FAIL |
| **v2** | **9 (4.33%)** | **7.43%** | **20** | **118** | **INCONCLUSIVE** |

**Reason — `FALSE_ENGAGEMENT_UNDERPOWERED`.** The gate requires the one-sided upper bound at or below 5%. V2 left 17.86% of clear bids open, held 81.94% of ambiguous lines open and missed fewer bids than A0 (56/112). All 20 v2 misses were abstentions. All arms had timely reads on all 464 gated events. The 16 group lines were recorded separately.

| Layout family | v2 false | v2 clear missed | v2 ambiguous held | Improved vs C | Regressed vs C |
|---|---:|---:|---:|---:|---:|
| Close | 0/48 | 8/24 | 24/32 | 8 | 0 |
| Middle | 0/48 | 4/24 | 32/32 | 30 | 2 |
| Outer | 0/48 | 0/24 | 32/32 | 39 | 0 |
| Asymmetric | 0/48 | 8/24 | 24/32 | 4 | 0 |
| No visible companion | 9/16 | 0/16 | 6/16 | 0 | 0 |

A gain or regression means the line changed sides on the relevant criterion, claiming a clear bid, refraining on a negative or holding ambiguity open. **81 improved and 2 regressed** against C. Both regressions were clear partner bids left open in the middle layouts. Across all layouts, 10 missed bids involved a partner and 10 did not. C and v1 differed in some specific listener choices despite equal headline scores.

- **Self-talk.** All nine false claims occurred with no visible companion. In this small subset v2 claimed 8/8 self-directed lines with prior partnership and 1/8 without. It claimed 0/192 negatives in company. The negative mix differs by layout. “Nobody else visible” leaves open self-talk, an unseen listener and a bid to the robot.
- **Which other listener?** Of 64 clear lines with evidence linking another listener, v2 named the right one 12 times and the wrong one zero times. It avoided specific names on all 64 unlinked clear lines to others. On ambiguous lines it still named a particular other listener eight times. Each reader gave identical reads within all 72 hidden-intent twin pairs. Consistency and justified specificity measure different things.
- **A tentative read has value.** Every v2 false claim was a LEAN. So were 60 of its 92 correct claims. Discarding all LEANs would sacrifice most correct uptake. Compare how much evidence different actions require.
- **Limits.** This is a synthetic English challenge set with repeated templates, paired histories and 20 layouts. The reviewer knew the project and prior findings. Clear labels are reviewer judgments. The scorer's bound is the registered decision rule. Correlated cases and deliberate sampling limit any estimate of real-world frequency. Freeze a new, independently authored and sized bank for a future candidate before inspecting its results.

## 4. Offline repair on #80

I reproduced the published results at `bb054eefd1b2f2a2d0e4ea24b29ae9d41582854c`. These are proposals against fixed scripts. The follow-up lines cannot show whether a person saw, welcomed or acted on a nod.

| 34 scripted episodes | Nod and wait | Brief interruption |
|---|---:|---:|
| Clear requests late or unanswered | 5/42 | 2/42 |
| X starts speaking during another turn | 0/55 | 4/56 |
| X's proposed speech intersects another turn at any point | 2/55 | 6/56 |
| Break-ins on a line for someone else | No break-ins | 1/4 |
| Owed turns returned | 24/24 | 24/24 |
| Engagement on a line for others | 5/16 | 5/16 |

**Three more timely replies cost four interruptions, one misdirected.** The two additional overlaps in each arm are cases where another voice resumes after X begins. Under the existing assumed 1.5 s utterance they overlap by 900 ms and 600 ms in `d08/corrected` and `d13/early`. Report the initiator, duration and any opportunity to yield separately. A proposal to yield alone cannot establish that speech actually stopped.

**Timing.** In `long/called`, X acknowledges at 3.1 s, Z finishes at 3.9 s and X breaks in at 7.0 s based on the delivered end. Y finishes at 8.0 s, and X returns at 8.5 s. The control returns to Y at 8.4 s and answers Z at 9.9 s. On these 34 episodes all nine combinations of a 4, 5 or 6 s floor with a 2, 3 or 3.5 s wait yielded 2 late bids, 4 interruptions and 1 wrong interruption. A 7 s floor or 4 s wait yielded 5 late bids with the same interruption counts. Keep 5 s / 3 s as the offline reference. A late interruption can incur the cost and miss the benefit.

### Public regression probes

The keys below refer to `extra` in `repair_observed.json`. Reproduce on the reviewed revision, then add failing tests before changing the implementation. New diagnostics are independent of the private bank.

| Priority | Probe | Observation and requested test |
|---|---|---|
| First | `past_only`, `past_and_future`, `future_at_prefix` | An acknowledgement at 2.4 s makes X keep listening at 3.1 s. Appending another at 8 s changes 3.1 s to ACKNOWLEDGE. The existing prefix check reports no discrepancy. In `repair.run`, collapsing acknowledgements by track before filtering loses the earlier act. Filter by decision time first, then take the latest eligible act. Truncate all time-varying inputs in the prefix test. |
| First | `simultaneous`, `reverse_packet` | Two simultaneous callers get two directed acknowledgements at the same tick. Reversing observation order swaps the sole interruption target at 6 s. Batch same-tick evidence, arbitrate movements the body can execute and test packet permutations, mirrored positions and reassigned IDs. A genuine tie can stay open. |
| First | `two_requests_one_speaker` | One answer at 3 s links only to the second request. Speaker-based scoring credits both. Score against the request event or an explicit list of covered events. Include unrelated untracked voices. The stricter linkage leaves the 34-episode late counts intact. |
| First | `bus_stop` | “Robot, where is the bus stop?” produces STOP. The scorer uses the same word rule to remove the bid. Label speech acts independently on the evaluator side. Test actual stop requests alongside ordinary noun uses. |
| First | `midturn_retraction` | Y withdraws at 8.2 s. X closes at 8.3 s, then returns to the withdrawal at 9.1 s. Cancel the corresponding obligation and remove it from the owed-turn denominator. Preserve unrelated obligations. |
| First | `one_timeout` | A fault on one event skips the whole step and suppresses a concurrent partner stop. Isolate the failed event or mark the whole batch explicitly unavailable. No timeout should masquerade as a social choice. |
| Specify | `nonpartner_stop`, `no_prior_nod` | A second speaker's stop is scored as ignored even when the pending answer disappears. Define observable compliance separately from explicit acknowledgement. A held quadruped unable to nod still breaks in. Decide whether a prior signal is required or merely preferred, and describe the fallback accurately. |

The public probes exercise proposed actions. They do not establish physical execution, human comfort or a general robot policy.

## 5. The next experiment — what makes a costly response justified?

**The key ambiguity is already in #80.** `long/called` and `long/other_robot` have identical packet sequences and identical proposals. The hidden addressee label changes, yet no second robot appears in the visible evidence. Keep that pair as a test of equal behavior under equal evidence. A hidden-intent miss is a real cost to report. It cannot demonstrate failure to use a visible cue.

Add a separate matched series with two observable robots. Begin with the same call and identical history. Vary only later evidence, such as a unique name, a repeat aimed at one robot, a correction, withdrawal or the other robot already responding. Add ambiguous, occluded and no-follow-up branches. Introduce facing only through an observer-visible contract once supported. Before the evidence diverges the proposals should match. Afterward the robot should be free to revise.

Compare three offline arms with identical reader output.

1. Nod and wait.
2. The current brief interruption under the owner's approved experimental condition.
3. An experimental arm that can use a tentative read for a small acknowledgement, then seeks additional independent evidence before interrupting. In particular, test whether X actually asked a question that is still awaiting an answer. Keep the option to wait, clarify at a gap or drop a withdrawn bid. A robot's own nod is no confirmation that it was addressed.

At the time of each interruption in `d07/named`, `long/called`, `long/twice` and `long/other_robot`, the most recent read was LEAN. A COMMIT-only switch would remove all four, including the useful ones. Preserve the distinction between strength of evidence and consequence of action. Count late bids, avoidable interruptions, wrong addressees, lost returns, repeated acknowledgements, unresolved cases and correct withdrawals separately. Include a quiet participant, an aside and two people joining at once. Keep voluntary silence distinct from missed computation. Use blind human ratings later to assess timing and comfort.

## 6. Embodiment and verification

- **POSE-0** — support head and torso direction as distinct uncertain observations first. Test stationary speakers, a glance away and changing observer pose. Evaluate torso alone, head alone, both, disagreement and occlusion. Keep hidden rig state, exact intended recipients and evaluator labels out of the observer. Arms and articulated hands can follow later.
- **ANCHOR** — support the two narrow self-gesture fixes. Derive duration from actual accepted execution instead of a universal 1.5 s, include supported expressive acts and test slow, fast, refused, interrupted and cancelled actions. Verify what actually ran before treating it as self-history.
- **SB-15** — retain the original run and labels. Add a separate held-turn fixture with a check on realized orientation during speech. Obtain a second observer-only blind annotation before showing the intended addressee or reader verdict. Publish disagreements side by side. The fresh replay proposed ACKNOWLEDGE at 78.1 s on UNKNOWN / HELD_OPEN. Keep this example for comparing signal cost.
- **Scheduling** — keep TEMP-0, TIME-0 and MA-0 distinct. Use simulation time for social timing and measure dispatch delay separately. Before interpreting groups of independent robots verify evidence isolation, timing fairness and taint handling.

### Windows rechecks

| Reviewed head | Automated checklist | Full check | Owner item |
|---|---:|---|---|
| #78 `be63bd78b44a5cbe8545ac8dc20633d907d1c07f` | 8/8 PASS | PASS · 111 Godot tests and 58 scenarios | Pending |
| #80 `bb054eefd1b2f2a2d0e4ea24b29ae9d41582854c` | 5/5 PASS | PASS · 111 Godot tests and 58 scenarios | Pending |

Windows, headless Godot 4.7.2, local sockets available. The two suites ran concurrently in separate checkouts. Both finished with clean tracked trees. The v2 cost sample recorded 4,716 updates, p95 32.9 μs with an open question and 5.5 μs idle, zero model calls. Treat timing as descriptive. I compared the decoded R1 public probe output and inspected the six requested repair traces. No owner approval is inferred.

I did not run a rendered session, a real model or a matched heavy-load reproduction. At review, #75 through #79 had passing latest workflows. #80's push workflow passed and its pull-request workflow failed. The Windows passes leave that CI failure open. No GitHub changes were made.

### Reproduction notes for Claude

Run from the reviewed repository root with the extracted public scripts together in a separate folder. Replace the example paths below. The private inputs, per-line results and sealed project cases are excluded.

```text
# At cf1effb
uv run python tools/prism_freeze.py
uv run python tools/prism_freeze.py --candidate v2

# At be63bd7
uv run python tools/review_run.py docs/gates/S2D2_V2_RECHECK.yaml

# At bb054ee
uv run python tools/review_run.py docs/gates/S2D2_REPAIR_RECHECK.yaml
uv run python tools/repair_report.py --trace long/called
uv run python tools/repair_report.py --trace long/other_robot
uv run python PATH/repair_probes.py
uv run python PATH/timing.py
uv run python tools/run_scenario.py SB04_POLITE_BID --model fake --mode live --viewer closed --seat director --director-script godot_app/tests/fixtures/director/sb04_possess.jsonl --out NEW_RUN
uv run python PATH/p4_probe.py NEW_RUN
```

Compare decoded JSON with the matching observed files. LIVE timing and prompt tiers can vary. The P4 diagnostic works on a temporary copy for counterexamples. Use an unmodified fresh run for the original check. Return exact heads, commands, original and corrected outcomes, CI coverage and remaining owner decisions. Leave all changes in draft for review.
