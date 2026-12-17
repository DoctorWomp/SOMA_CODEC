# SOMA RANGE · G5a independent gate review

**17 December 2026 · For DoctorWomp and Claude Code · Recommendation only**

> **Source:** written for the owner by an independent reviewer (ChatGPT) and passed on by the owner on 2026-12-17. Its tables were converted to Markdown; the wording is unchanged. It approves nothing and changes no default.
>
> **Re-checked in the cloud (Claude Code, 2026-12-17)** at main `9441909` with Godot 4.7.2 after a fresh import, using the probe in this folder ([G5a_Ramp_Probe.gd](G5a_Ramp_Probe.gd)):
> - The direct run exited 3 with 5 flagged cases. The `--via` run exited 0 with none flagged.
> - Times and outcomes matched the review's table.
> - The direct run printed the owner's own line, `STUCK robot_r at (14.03, 0.00, 8.25)`, identically.
>
> Also confirmed in the code:
> - `tools/ab_runs.py` catches a failed run, continues, leaves out an empty arm and exits 0.
> - Only `tools/godot_check.py` imports the Godot project; `run_scenario.py` and `ab_runs.py` launch Godot without an import.
> - `G5a_OWNER_CHECKLIST.md` step 1 checks out the build branch, not main.

Proceed with G5b, then G5c in shadow mode. Keep navigation and conversation retention independently switchable and reviewable. Hold blanket approval of D-137 through D-149. The evidence supports a specific navigation repair experiment. It does not establish that the ramp must be replaced or that a shorter model answer is better.

## 1. Handoff to Claude Code

Please start from main at 9441909. Keep G5a defaults unchanged, including the GPU guard off. Treat this as review evidence. No owner approval or change of default is implied.

1. Fix the test procedure first. Import and compile before benchmarking. Reject incomplete arms, record failed run IDs and exit nonzero. Confirm that expected participant actions actually happened. Use explicit run IDs throughout. Update the checklist’s branch instruction to the reviewed SHA so the results are reproducible.
2. Add the SB-12 approach cases below to Godot regression coverage. Compare a bounded host-side replan against the current path. Evaluate a walkable ramp separately if it improves the same tests. Preserve clearance, body capabilities, curbs and step-down limits.
3. Develop ANCHOR and TRAIL under G5b, then derive G5c lanes from those records. Keep distinct commits and separate acceptance results in the same sprint. Verify evidence replay, coverage, context expiry and absence of unintended behavior changes.
4. Test conversational continuity behind an opt-in condition. Leave the existing one-decision A0 control available. Defer changing the token cap until a valid rendered timing comparison.

## 2. What was verified

PR #56 was the tip of main at review time. No open pull requests were returned. GitHub check run 213 succeeded. G4 approvals run through D-136. The G5a proposals remain open in the decision register.

The host checkout on drive G was at a499030. The four-commit difference is documentation only. All 727 checked runtime, test, contract, configuration and dependency files matched the committed archive after line-ending normalization. The older scaffold under Documents was excluded. The tests used a separate archive, the existing Python 3.14 environment and Godot 4.7.2. No branch switch, working-tree edit, new model load or GPU process termination.

**Automated checks** · `python tools/check.py --require-godot` exited 0. Contracts, configs, exported data, Python and Godot passed. 1,141 Python tests passed with 16 skips. All 101 Godot tests passed, including all nine G5a tests. The 49 scenario runs passed their checks, including the G5a summary, replay and the 40-item A0 addressee leak test. A separate rerun confirmed 14 Windows skips for POSIX-only fake server scripts and two cases without runtime agents. Godot issued a UI anchor sizing warning.

### Checklist evidence

| Checklist | Result | Interpretation |
|---|---|---|
| 1 · Default timing | Invalid batch | All three December 6 SB-04 runs failed before world creation. No valid memory or timeout baseline. |
| 2 · Automated checks | PASS · exit 0 | See above. Demo coverage and live language-model behavior are separate results. |
| 3 · Speech behind R | Scripted test succeeded. Saved model pair inconclusive. | The exact phrase never appeared in the two saved input journals. A zero prompt count in those runs cannot test delivery. |
| 4 · Re-greeting | Scripted with the fake model, drop gave 3 X IDs and 1 re-greeting. Reassociation gave 1 X ID and 0 re-greetings with no wrong matches. | No Visitor X waves were recorded in either saved model run. |
| 5 · Ramp | Partially satisfied | A real approach stall, recovery and completed ascent. The controlled test below reproduces the stall. Curb contact in the original run remains unverified. |
| 6 · Shorter answers | Unmeasured | No completed default versus tail batch found. The December 4 diagnosis predates this test. |

### Model runs already on the PC

The five latest completed SB-12 sessions used seed 4212, live rendering and llama. Run suffixes identify saved evidence. Different inputs, visibility intervals and GPU loads prevent causal comparisons. No raw prompt or private conversation is included.

| Run suffix | Condition | Calls / timeouts / fallbacks | p50 / p95 ms | Bids / missed | Re-greetings / greetings | X IDs | Free MiB after servers |
|---|---|---|---|---|---|---|---|
| 20261207-031041 | AO | 12 / 0 / 0 | 2724 / 3120 | 2 / 1 | 0 / 1 | 2 | 1154 |
| 20261214-020336_a0 | A0 | 24 / 4 / 5 | 2967 / 4000 | 10 / 5 | 4 / 6 | 4 | 1568 |
| 20261214-032956 | Drop | 16 / 1 / 1 | 1968 / 3508 | 5 / 1 | 0 / 1 | 2 | 2094 |
| 20261214-033400_reassoc | Reassociate | 8 / 5 / 5 | 4006 / 4010 | 1 / 1 | 1 / 2 | 3 | 1925 |
| 20261214-034553 | Ramp | 7 / 1 / 1 | 2315 / 4003 | 2 / 1 | 0 / 1 | 2 | 1951 |

All five recorded zero wrong-recipient replies and zero clarification checks under D-149. Four had less than the 2048 MiB reserve. None was the SB-04 timing benchmark.

**Speech.** The automated LIVE fixture uses the fake model and a trip to the chairs. AO had zero matching prompts. A0 had one in the decision section, followed by LOOK_AT and WAIT. Neither stored the marker in agent memory. The manual checklist requests an escort to the platform. To test that variant, trigger the broadcast when R is actually leading and X is behind it, then verify audibility, prompt delivery, next action and delay. D-149 excludes broadcasts from the bid denominator. An overall missed-bid score cannot adjudicate this case.

**Tracking.** In the participant controller, G opens a menu. Press 1 to select WAVE for the human walker. The two saved trials recorded zero X gestures. X disappeared from R’s visual observations for about 88 s on drop, then 13.2 s and 69.4 s on reassociate. These exceed the nominal 3 s drop plus 6 s retention window. The one successful reassociation by R at 45.2 s belonged to Y. Verify four emitted waves, three returns, observer visibility, elapsed times and per-person identity before scoring. Record a separate ambiguous-crossing case to detect mistaken merges.

## 3. Ramp diagnosis and reproducible counterexample

The owner’s last run contains `STUCK robot_r at (14.03, 0.00, 8.25) heading to (22.80, 0.60, 7.00)`. Robot R was on level ground. Its accepted goal (22, 7) had resolved to the landing. R continued climbing after a turn request near 40 s and later received a second move to (23, 5). It ended at (22.991, 0.601, 5.041) with platform_ramp recorded. The second move prevents attributing final clearance entirely to the first goal. A separate saved session logged Visitor Y blocked on the floor.

I held R at the observed starting pose (15, 0, 10), yaw 0, and sent the host the same destination. Stationary human walkers reproduced the geometry. No model, HORIZON policy, replayed dialogue or live keyboard input was needed. A second condition requested an approach via (13.1, 8.0), keeping the ramp, avoidance and destination identical. Times use 60 physics ticks per simulated second and include the extra approach in the second condition.

| Test geometry, x and z in meters | Direct to top | Via approach to top |
|---|---|---|
| Empty or Y only | 11.6 s, clean | 13.2 s, clean |
| X at (15, 8.5), alone or with Y | 18.65 s, STUCK then recovered | 13.25 s, clean |
| X at (14.5, 8.5), with Y | BLOCKED | 13.6 s, clean |
| X at (15.5, 8.5), with Y | 11.6 s, clean | 13.2 s, clean |
| X at (15, 7.5), occupying entrance | BLOCKED | BLOCKED |

**Why it matters.** The initial waypoint was about 0.46 m from X. The two configured avoidance radii sum to about 1.00 m. Even the far edge of the 0.40 m waypoint tolerance is only about 0.86 m from X. While respecting that clearance, R cannot satisfy the original waypoint. The trace showed R approach within 0.54 m of the waypoint, slow almost to zero, then select a different point after replanning. This strongly implicates the interaction between path following and local avoidance. It leaves open other failure modes.

**Requested fix.** Detect poor progress toward an obstructed waypoint and consider a reachable alternative with a bounded retry. Preserve safe waiting if no clear route exists. The static detour is a diagnostic control. It adds time on the empty approach and should stay out of production. Test other corners, both ramp directions, a moving follower, a blocked entrance that clears and capability restrictions. Measure contact, replan count, time, actual ascent and final clearance independently. In the occupied-mouth case, links_used listed the ramp twice without a completed crossing.

### Independent reproduction

Place the accompanying G5a_Ramp_Probe.gd outside the checkout. In an imported checkout with GODOT_BIN set, run the following from its root, substituting the probe’s full path.

```powershell
$probe = 'C:\path\to\G5a_Ramp_Probe.gd'
& $env:GODOT_BIN --headless --path godot_app --fixed-fps 60 --script $probe
& $env:GODOT_BIN --headless --path godot_app --fixed-fps 60 --script $probe -- --via
```

The direct run returned code 3 with five flags including a repeat. The approach control returned 0 with zero flags. Each run had 11 cases including one observation-only occupied entrance. Look for RAMP_AUDIT_DONE and inspect each case. An absent completion record is invalid. These are deterministic checks of selected geometries, not estimated failure rates. An early diagnostic run emitted a Jolt job-capacity warning. The final two runs completed without that warning. The probe does not certify collision safety.

## 4. Timing and the memory decision

Make a bad benchmark impossible to mistake for a passing one. The three December 6 starts (UTC suffixes 20261207-020040, -020054, -020106) all reported an undeclared HonestSenses at observer_filter.gd:255, followed by failure to construct SB-04. The A/B report has only headings. A fresh import and compile succeeded during this review. A stale class cache is plausible, but the old log alone cannot prove it.

The A/B runner catches a run error and continues, omits empty arms and returns success at the end. Change it to list planned, completed and failed runs by arm, retain partial diagnostics, and reject incomplete comparisons. Test a zero-completion arm and a two-of-three arm. Tie diagnosis to the six listed run IDs. A generic “last six” query can mix unrelated runs.

Run the rendered F3 + N3 batch only with sufficient GPU headroom, after the checks finish. Collect three standalone default runs. Then run three interleaved default/tail pairs as the checklist requests. Keep the standalone baseline separate. For D-87 in normal LIVE with NPCs, require p95 below 4,000 ms and fallback decisions at most 10%. Report timeouts separately. Check lost actions, discarded fields, full answer loss, salvage, NPC latency and GPU warnings. Repeat borderline results before changing the default. No benchmark was launched during this review. No other application was closed.

**Conversational continuity.** I support a short-lived turn for an established partner in the same interaction when the evidence supports it. Under the current proposal D-139 counts an exchange for a partner within 60° of R’s head direction. D-140 discards words after the next decision. Separate those two things in the acceptance test.

- Use the active partner track, present orientation, recent exchange and competing speakers. Hold ambiguity open. Never read the evaluator’s addressee.
- Retain only the minimum useful context with source, uncertainty, situation and expiry. Clear it at partner change, uncertain identity, interaction end or timeout. No episode card, durable agent memory or retelling. Keep the existing local research logs subject to their own handling rules.
- Test a two-turn follow-up, a partner talking to somebody else, a rear broadcast, a lookalike return and an interaction boundary. The rear broadcast should still reach one A0 decision under the baseline. Facing someone alone cannot authorize storing their words.

## 5. Repeatable owner review

Have Claude supply each gate’s exact revision, declared behavior change, acceptance criteria and scripted input. An independent reviewer runs the checks and tries to falsify the proposed conclusion before escalating anything.

| Review stage | Evidence to return |
|---|---|
| Preflight | Branch and commit, dependency and engine versions, import status, available GPU memory, expected arms |
| Deterministic checks | Test counts, skips, actual input events, observable outputs, privacy checks, replay deltas |
| Local model trials | Explicit run IDs, controlled conditions, timing distributions, fallback share, invalid trials with reasons |
| Independent critique | Smallest reproduction, plausible competing cause, counterexample, specific retest |
| Owner decision | Only value judgments, privacy and retention policy, default changes and unresolved tradeoffs |

Use PASS, FAIL, INCONCLUSIVE and NOT RUN per item. Missing stimuli and invalid runs do not count as behavioral failures. Keep raw logs local and make only the redacted review available to collaborators. A green automated suite and a failed live usability check can both be accurate.

The repo already provides --participant-script, sb12_follow_over_here.jsonl and sb12_step_away.jsonl. Reuse those for repeatable input, with precondition checks for variable real-model timing. Reserve manual review for naturalness or a genuine disagreement between metrics and what the user experiences.

Terminology for the next sprint. D-08 and HS-27 reserve CDC for the Contextual Directive Core. Context differentiation capacity is a measured property. Build strategy *(the owner's copy ends here)*
