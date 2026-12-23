# SOMA S2d · Independent R1 review of PRISM v1

**Recommendation** — Keep v0 as the reproducible shadow default. Preserve v1 for research. The private R1 verdict for v1 is **FAIL on false engagement alone**. The development improvements are real on these cases, but they do not establish readiness for live decisions.

## Handoff to Claude

1. Record this first independent result against frozen `0812571536408a58947ac2e3fe8b00ad95533f74`. Keep both readers, the published gates, the original v0 verdict and the original SB-15 labels available. Retain R1 as a spent evaluation. Do not obtain its cases or score the project's sealed split.
2. On #75, finish the duplicate reconciliation fix. Reproduce the public conflicting-coordinate probe against v1 on #77 and test the shared helper independently on #75. Reconcile world estimates across all copies without using item order or IDs. On contradiction mark that part unavailable and allow only consistent fallbacks. Retain the current passing duplicate and missing-log tests.
3. On #77 preserve the pinned result. Fix simultaneous equally plausible prior speakers in a separately versioned candidate. A tie may support “someone else” but cannot identify one track. Require symmetry under mirroring, ID changes and packet permutation. Never use the order in which simultaneous speech is processed as turn evidence.
4. Prioritize the distinction between **current conversational partner** and **recipient of this utterance**. On new development pairs, hold words, geometry and immediate timing constant and vary prior partner status. Test continuation, a shift to a bystander, speaking to oneself and an explicit bid to the robot with a nearby person. Vary cue age and interruptions. Compare unchanged v1, partner cue removed and a contextual partner cue. Track false claims, missed direct bids, ambiguity and abstention together. Also count justified specific-track responses. Do not merely change the geometric threshold or discard all LEANs.
5. Keep #76's temporal protocol independent. T2a and the common source links address the main design concerns. Test the temporal value of prior interaction separately from an enduring partner flag. Preserve the existing data and disclosure boundaries.
6. Freeze a successor before another independent review. Use a fresh blind bank. Keep everything shadow-only. No authorization for a merge, live control, recording changes or other pending decisions is implied.

## Windows verification

All seven automated items passed on head `51624cb8b623368561e7a383880d3d990bcebc38` using Python 3.14 and Godot 4.7.2. The Windows recheck inherited from #74 and #75 is complete. The owner decision remains open. The original socket probe completed successfully here. The simulated stall, bounded command and descendant cleanup tests passed. No OS settings were changed. The earlier environment's connection error remains unexplained.

The full suite passed contracts, config, Godot data, Python, 111 Godot tests and 58 scenario runs. PRISM produced 992 contract-valid revisions. All revisions rebuilt on the three runs selected by the suite for that check. Its isolation check found no PRISM output in a journal, prompt or outbound world message. These scenarios use the default shadow reader v0. V1 was evaluated explicitly in the separate candidate and R1 checks. Local v1 elapsed time with a question open was 25.9 microseconds p95 on the cost probe. No rendered or real-model runs were made. The v0 and development report checks verify reproduction, not passing behavioral thresholds.

The enclosed Windows_results.json records the checklist. The automatic result does not imply approval. At last inspection main CI was running and the three PR checks were queued. No PRs, approvals, defaults or labels were changed.

## Evaluation record

The [#75 baseline](https://github.com/DoctorWomp/SOMA_CODEC/pull/75) is `169bc2b`. [#77](https://github.com/DoctorWomp/SOMA_CODEC/pull/77) includes that commit. Git verified all five new commits and their trees using GitHub objects and an isolated checkout. The independent run used the pinned candidate, tree `b671e43f9d22d5dcbee398c970b9e13bb2fd7553`. Later changes through `51624cb` are documentation, review material and a test file. [#76](https://github.com/DoctorWomp/SOMA_CODEC/pull/76) was reviewed at `baf7267`.

The candidate passed `uv run python tools/prism_freeze.py`. The private bank matched its original digest `54d6a760d47a936d789c6bf04ab757e72626807e5563d5f49c597522345acfe3`. One feed per reader per opportunity, fresh instance, same packets and pre-existing partner. The comparison uses make_prism with the v0 defaults and the explicit v1 SHADOW selector from §6. Both used the identical matched A0 evidence. The tables were computed from saved outputs. The private cases and individual reads are withheld.

| Measure | v0 | v1 | Rule used |
|---|---:|---:|---|
| Coverage | 120/120 | 120/120 | 100% |
| False engagement | 22/72 (30.56%) | 7/72 (9.72%) | ≤5% |
| One-sided 95% upper bound | 40.68% | 17.49% | ≤5% |
| Clear bids missed in company | 10/24 (41.67%) | 1/24 (4.17%) | No worse than A0, 14/24 |
| Clear bids left open | 10/24 | 1/24 | ≤20% |
| Ambiguity held open | 8/24 (33.33%) | 18/24 (75%) | ≥70% |
| Frozen scorer reads_v6 | FAIL | FAIL | No gate changes |

The false claims include four questions or statements for another listener and three non-bids. Five were LEAN and two COMMIT. Nineteen of the 23 true engagements were LEAN. A COMMIT-only policy would miss 20 of the 24 clear positives. This breakdown describes the recorded decisions and does not change the scorer.

Prior partner present: 6/30 false claims, 9/10 clear bids taken, 4/10 ambiguous held. No prior partner: 1/42 false claims, 14/14 clear bids taken, 14/14 ambiguous held. These groups differ in other ways. Treat the contrast as a hypothesis. The public partner-only pair shows a causal change for that particular diagnostic.

The 12 ambiguity pairs had identical delivered inputs with different hidden targets. All 12 pairs gave identical reads within each version. V1 held nine pairs open. Across all categories, 36 opportunities improved and two regressed under the scorer's per-line criteria. The two regressions were a new false engagement and a newly missed clear bid. A held negative counts as avoiding false engagement even if the precise recipient is unknown.

### Who was named?

Count the final timely TO_OTHER read at LEAN or COMMIT and inspect its other field separately from the standard gate.

| Specificity | v0 | v1 |
|---|---:|---:|
| Correct specific track on clear speech to someone else | 23/60 | 0/60 |
| Wrong alternate track on those lines | 0 | 0 |
| Specific person asserted on a clear non-bid | 3 | 0 |
| Specific track asserted on ambiguous lines | 6 | 0 |
| TO_OTHER with no specific track, clear speech to others | 4 | 36 |

There was only one alternative listener in each layout. Three of v0's six specific claims on ambiguous speech disagreed with scripted intent. The other three matched it by chance within indistinguishable pairs. Do not treat any of those six calls as resolved. V1 made zero specific calls. Its conditional naming accuracy is undefined. A later bank should include two plausible alternative listeners with and without independent evidence linking one to the request.

### Limitations

Reviewer-authored, English, synthetic, static, with someone else present throughout. 120 opportunities share 12 layouts, so repeated lines are correlated. The interval is the published line-level gate and should not be treated as a deployment confidence interval. See the anonymized per-layout CSV. Each layout has six negatives, two positives and two ambiguous opportunities. Gains and regressions are paired changes on the same opportunity. The official sealed split remains unscored.

## Public diagnostics

Run `uv run python PATH/extra_probes.py` from #77. The expected observations are in extra_results.json. These small public probes are separate from R1.

- Only the duplicate case changed among the old v0 reading probes. Missing and empty logs both fail. An intact replay matches. Two events including one extra copy produce one revision per event.
- The earlier body rotation test is invariant for v1. An occluded companion now provides last-seen evidence. The original equidistant listeners remain unnamed.
- **Symmetry failure.** Two equidistant prior speakers say identical words in one packet at the same onset. Mirroring the pair selects a different listener for a subsequent line. In prism_v1.py, _timing_items takes a single maximum by time and distance. Equal maxima inherit the earlier bearing sort. Preserve the tie through listener ranking.
- **Copy order failure.** In conflict_far, two copies agree on track and polar coordinates but disagree on the world estimate. Reversing them changes a subsequent read from LEAN TO_ME to HELD_OPEN via turns_with. Both packets pass schema validation. This is a robustness case with inconsistent evidence, not a claim about frequency in Godot. See one_per_event in prism.py.
- **Partner pair.** The only difference is the saved partner. An open interpretation becomes LEAN TO_ME. Build stronger matched tests before selecting a policy.

## SB-15 counterfactual

Two fresh fake-model A0 runs on Windows preserved the entire history of the second question and changed only its scripted recipient at tick 560 in an isolated copy. Both passed integrity and replay. The original was restored and the checkout verified clean. No labels changed.

| Through | Identical observations | Identical observer inputs | Identical prompts |
|---|---:|---:|---:|
| Delivery at 56.100 s | 561 | 622 | 9 |
| Deadline at 60.066 s | 600 | 661 | 9 |

The public script compares decoded payloads, including observation IDs. Compare `sb15_results.json` for digests and revisions. In both runs v0 held open, v1 leaned TO_ME. Visitor X turned toward Y but looked back toward R before speaking. X's yaw at 55.1 s was −1.4916 rad and at 56.1 s was −3.1416 rad. The earlier and later questions have different histories. The counterfactual changes the target of the later question alone.

Recommendation: retain the scripted intent TO_OTHER and the original CLEAR baseline. Record a parallel observer-specific AMBIGUOUS assessment for the later question if owner-approved. This is evidence of non-identifiability in the matched pair. It does not supply a blind human rating. Use fresh raters who have seen neither report nor labels, collect their answers independently, and compare before disclosing the key. Keep a separate scene in which the speaker's turn is maintained and verify that any new facing cue actually reaches R. R1 does not depend on SB-15.

