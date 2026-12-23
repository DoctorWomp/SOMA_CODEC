# SOMA · CT-0A / SPEECH-0 review and next draft

23 December 2026 · Owner and Claude copy · Aggregate results and new public tests only

**Recommendation.** Keep the causal speech source and the observer timeline. Request changes on [#84](https://github.com/DoctorWomp/SOMA_CODEC/pull/84) before merging. Keep playback offline. The next test should establish that the robot can stay quiet after a stop, including when two people speak at once. A robot can listen frequently and update a more expensive interpretation less often.

## Merge plan

Base reviewed at `29032605cbba20883f3d8be7c7ac13e88994c5aa`. This is a technical recommendation. The owner decides what to approve. No review, approval, merge, CI rerun or push was submitted to GitHub.

| Draft | Head | Recommendation at this review |
|---|---|---|
| #75 | `169bc2b` | Merge first. Includes the Windows loopback helper and replay changes. Keep the original v0 FAIL. |
| #77 | `8897630` | Next, preserving #75 ancestry. The v1 FAIL stays on record. |
| #78 | `1617191` | Next, as a frozen candidate. R2 remains INCONCLUSIVE. Keep the existing default. |
| #80 | `df7c6bb` | Next, offline repair only. Keep `breaks_in` as the reference and `earns_it` experimental. |
| #81 | `6e1e7db` | Recommend merging the possession checks after reconciling the shared documentation. Preserve late-answer and untested outcomes. |
| #76 | `f5d5352` | Documentation only. Can move independently. |
| #79 | `0e3a461` | Head and torso design only. Can move independently. Reconcile the project index. |
| #82 | `333eb74` | The gesture fixes look good. Integrate the replay changes with #75, then require green checks on the result. |
| #83 | `fc94281` | Hold. Re-run the failed job unchanged, retain the failure record, then integrate with #81 and test the resulting head. |
| #84 | `f3b4672` | Hold for the evidence, control, scoring and checklist fixes below. |

All were draft PRs against main when checked. Use merge commits to preserve #75 → #77 → #78 → #80, or explicitly rebase the remaining stack if squashing. I verified the three ancestor relationships. Check each new merge base and required jobs as the queue advances. A passing experiment reproduction can record a negative scientific result.

**#83.** I read the [Python 3.14 job log](https://github.com/DoctorWomp/SOMA_CODEC/actions/runs/51239774502/job/158273113930). The ordinary check passed. Under deliberate CPU load, SB06_fake_0 visitor_z and SB04_a0 visitor_y measured HORIZON update p95 of 1,017 and 1,033 µs against 1,000 µs. There is insufficient evidence to assign a cause. Keep the threshold fixed. If it recurs, compare base and candidate under matched load with identical run settings and retain per-agent timing. A repeat pass does not erase the excursion.

**Local integration.** I used exact Git objects in isolated Windows directories. I combined #80 including its ancestors, then #81, #82, #76, #79, #84 and #83. The local tree was `34ab76e91af2ae2f8e04b371fd0eedc92618d404`. It is a rehearsal, separate from the actual GitHub merge commits. Reconcile the shared index, decisions and field notes by content. Preserve these code paths together.

- `range_service/horizon/replay.py` needs #82's expression catalog and `gestures_against_the_world` alongside the #75 legacy-aware `compare` and missing-log checks.
- `tools/godot_check.py` needs #81's `NOT_TESTED` reporting and #83's held-turn checks.
- `tests/test_review_run.py` needs all the existing gate filenames plus the new speech checklist.

## What the private pilot decided

I verified the owner-held digest, wrote the scoring decision before obtaining forecasts, and counted contrasts with no reader. I used the frozen LastWord implementation once through the public reporting entry point, with passive capture for an independent aggregate calculation. GC-05 and GC-18 were left unscored. Keep the private material out of development.

**Question.** After 400 ms of observed quiet, will Y make sound again in the next 1,200 ms? Lower Brier loss is better. The complete set contains 96 questions from 24 matched families. There were 48 resumptions and zero split words. The words at the question differed in **44 of 96** opportunities across **11 of 24** families. The other 52 yielded identical forecasts. Use all 96 in the primary result. The 44 are a descriptive subset.

| Condition | Mean loss |
|---|---:|
| STREAM, words as delivered | 0.240000 |
| BATCH, delayed word delivery | 0.238333 |
| TIMING, no words, this reader predicts 0.5 | 0.250000 |

| Paired contrast | Estimate | 5th and 95th percentiles |
|---|---:|---:|
| BATCH − STREAM | −0.001667 | −0.012500 to +0.010000 |
| TIMING − STREAM | +0.010000 | −0.010833 to +0.030833 |
| BATCH − STREAM, differing cuts only | −0.003636 | −0.021818 to +0.023636 |

**Frozen result — USEFUL_GAIN_RULED_OUT.** The full-set upper bound of +0.0100 falls below the prespecified +0.0200 gain. Four families favored STREAM, seven favored BATCH and 13 tied. The interval includes zero. Neither arm has established superiority. The smaller subset still allows a useful improvement. This conclusion is specific to LastWord, this schedule, this horizon and this mix of synthetic cases. It cannot determine human comfort, the value of a richer reader or the benefit of being able to interrupt playback.

**Secondary decision.** I agreed to require a positive lower bound on TIMING − STREAM for any benefit claim, alongside the original lower bound above 0.02 on BATCH − STREAM. The comparison uses the same 10,000 paired family bootstrap draws, seed 2301 and ordered positions 500 and 9,500. Neither condition passed. That timing reference is weak. A future lexical claim should also beat a metadata-matched reader with the word values masked. Keep new criteria versioned separately from the historical verdict.

**Integrity.** All 96 legacy leaks were caught. No missing forecasts. An additional check without a reader matched all 669 words per causal arm to emitted text, local voice and acoustic span, with zero premature, duplicate or unmatched deliveries. TIMING received zero words. STREAM had 669 packets carrying words and BATCH had 311. Both sampled 10,171 packets. Coarse Windows thread CPU timing cannot establish zero cost. More word deliveries need not mean more model calls.

The public full-set verdict remains INCONCLUSIVE. The independent set gives a more restrictive conclusion for the prespecified effect. Reuse neither set to claim fresh independent validation after tuning.

## Verification on Windows

I used Python 3.14, the existing local uv environment in offline mode and headless Godot 4.7.2. The standard tests ran with the stand-in model. No rendered session, real-model trial or deliberate Windows CPU overload was run. The automated checklist leaves the owner viewing item marked NOT RUN. The owner had already accepted the two replays separately.

| Checkout | Automated checklist | Full check |
|---|---|---|
| Original #84 alone | 3 pass, 2 blocked by absent helper | Blocked before starting |
| Same #84, external YAML pointing only the loopback command at the exact #75 helper | 5 of 5 pass | Python suite passed, 111 Godot tests and 58 scenarios |
| Local combination of all ten drafts with conflicts resolved, standard YAML unchanged | 5 of 5 pass | Python suite passed, 112 Godot tests and 59 scenarios |

The helper's Git blob is `2872ccc88851d332608c8ce25ad5ee70a553eb88`. I left #84’s source unchanged. Both working trees were clean at completion. The integrated run matched 78 gestures to execution, passed all four held-turn lines, and passed 72 additional focused test selections. Both PRISM freeze checks matched. v0 and v2 development reports, the 34 repair episodes, the 14 follow-ups and repair controls reproduced. A fresh SB-15 stand-in replay completed. I also regenerated both HTML examples.

CT-0A reproduced the early-start observation. In stepped SB-04 with the instant stand-in, X began five of six lines before the estimated end of another line. There were no missing samples. Legacy text arrived up to 3.6 seconds before its estimated end. Those ends are estimates based on character count. No live interruption rate follows from this result.

**GitHub snapshot at 15:42 Eastern.** #75 through #82 had successful push and PR runs at the listed heads. #83's push passed and its PR run failed. Both [PR](https://github.com/DoctorWomp/SOMA_CODEC/actions/runs/51428056520) and [push](https://github.com/DoctorWomp/SOMA_CODEC/actions/runs/51428051115) runs for #84 were still in progress. Recheck the actual tip before each merge.

The public package includes the pre-score decision, anonymized aggregates, a source-to-delivery check, public probes with captured output, proposed regression tests and sanitized verification metadata. The owner-held bank, adapters, labels and individual forecasts are excluded.

## Reproduced edge cases and requested revisions

From the root of `f3b467293fd365a38e42b5c3cf6007803617acc3`, point these commands at the unpacked public review folder. The probes use artificial examples only.

```powershell
uv run python ../review-package/public_probes.py
uv run python -m pytest ../review-package/test_review_invariants.py -q
```

The external suite deliberately starts with **7 failures and 1 pass** on this head. These cases are additional to repository CI. The matched cut and natural ending produced identical observer packets through 1,200 ms. Keep that positive control.

### 1. Evaluate all voices before releasing a hold

In `range_service/speech/control.py`, `_while_held` considers the original voice alone. With fixed 200 ms words I observed this sequence.

| Sim time | What happened |
|---:|---|
| 2,000 ms | An unaddressed “stop” leads X to hold. |
| 2,500 ms | A different voice has now finished “Robot R stop”. |
| 2,600 ms | X resumes because the first voice was ambiguous. |
| 2,700 ms | X notices the second stop and holds again. |
| 2,800 ms | X stops. Another 200 ms of X's speech has escaped. |

The offline report returns STOPPED and 0 unwanted resumptions out of 1. It gives terminal STOP priority over RESUME. In the simultaneous variant, changing only a bystander's identifier from A to Z changes whether X resumes.

**Fix.** Update all credible holds from the current packet, then arbitrate once. Defer resumption while a competing directed stop is pending. Settling one speaker cannot settle another. Swapping opaque IDs and packet order should leave the result unchanged, allowing the same renaming. Track the actual reason, each inappropriate restart and the duration of renewed output separately from the terminal state. Freeze the original rows and add corrected metrics beside them.

### 2. Preserve uncertainty in identity and coverage

With no partner, a placed stranger's “stop” produced MAYBE_STOP. Masking that voice produced ASKED_TO_STOP because `None == None`. Require supported identities on both sides of a partner or asker match. Keep explicit name evidence separate. Test withdrawal as well.

With Y saying “stop by the desk”, removing attribution just after “stop” caused Y to be marked quiet while unplaced speech continued. X committed to ASKED_TO_STOP at 2,300 ms. The fully attributed condition yielded the floor at 2,900 ms for another reason. If an unassigned source could be Y, treat that interval as unresolved for Y. Holding remains available. Do not convert uncertain attribution into confirmed quiet.

### 3. Preserve time already experienced

`speech_cases.run` retries a busy speaker's next plan using the original requested start. I reproduced two Y words occupying the same 1,200–1,400 ms span, one first delivered at 2,100 ms. Separately, `Mouth.cut` accepted a cut stamped 200 ms after the source had advanced through 600 ms. The closure preceded already emitted sound.

**Fix.** Reject impossible scripts or queue them at the next available tick and retain both requested and actual onset. Enforce monotonic source time on start, hold, resume, cut and advance. Handle overdue controls at the earliest still available boundary or explicitly reject them. Verify no output escapes an owner cut, no stale generation can restart and all completed spans lie inside the actual utterance.

### 4. Protect outstanding questions

A demo answer containing “three” was dropped after “My train leaves at three” and “It is not at three”. Both produced the same ALREADY_ANSWERED as the genuine answer. Preserve the pending request if topic, audience or polarity is unresolved. A low-cost rule can delay or recheck an answer without declaring it redundant. Treat this as a policy limitation, separate from mechanical scoring errors.

### 5. Make the evaluator resist false wins

- **Word-blind negative control.** On public balanced data a deliberately poor reader looks only for delayed update metadata. STREAM 0.25, BATCH 0.50, TIMING 0.25. The existing comparison reports USEFUL_ADVANTAGE (+0.25). This demonstrates why a relative gain alone cannot establish lexical benefit. No such behavior was attributed to LastWord.
- **Content control.** Adding a future word to an otherwise legal early span passed the generic `ears.audit`. That audit deliberately allows recognition mistakes. Add a strict clean-source mode for GC-01 that compares text as well as time. For noisy tests validate against the declared recognition fault and delivery schedule. Keep both a future-span and a valid-span/wrong-content control. The separate private content check found no such error.
- **Checklist.** The Windows YAML depends on `tools/loopback_check.py` from #75. Rebase on a base containing the helper or include the verified helper when testing independently. Ensure missing dependencies are distinguished from blocked sockets.

## Next build order for Claude

1. Reproduce these public probes on the pinned head. Preserve the old results and public protocol. Put the corrections in a small offline revision. Add tests for the observed failure modes, including genuine stop vs “stop by…”, two voices, the timing-only placebo and observed post-resume sound.
2. Run the Windows checklist without path substitution after integration. Require clean upstream checks on the actual new head. Report every changed outcome by category. Keep the legacy full-text-at-onset condition explicit for historical PRISM and repair results.
3. Return a replay showing side-by-side evidence, competing voices, holds, actual sound and any suppressed restart. Keep playback timing independent of expensive interpretation. Use public material only. Leave new private forecasts, GC-05, GC-18, model tuning, TTS and live changes out of this revision.
4. Bring an opt-in world proposal back to the owner once these checks pass. Preserve the already approved controls. Enter begins paced speech with typing private. While speaking, Esc cuts the line, leaves the chat box, closes gestures and preserves the cursor state and any unsent draft. Otherwise Esc keeps its current behavior. Tab releases the cursor. Display Stop while speaking. Custom key bindings can follow.
