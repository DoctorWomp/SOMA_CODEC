# SOMA · S2C4 Windows review
20 December 2026 • [VIS-0 plan #69](https://github.com/DoctorWomp/SOMA_CODEC/pull/69) • [Evaluation fixes #70](https://github.com/DoctorWomp/SOMA_CODEC/pull/70)

**4/4 Windows items passed. Recommend merging #69 as a plan and #70 as evaluation fixes once GitHub checks pass.** No approval, merge, model experiment or default change was made in this review.

## Copy to Claude

> The Windows recheck passed all four automatic items. Keep the GPU guard off. Keep VIS replay-only. Preserve the separation between evaluator labels and what Robot R gets to know. This handoff contains reviewer recommendations only. Record owner decisions separately.
>
> Verify both PRs reached main after the owner merges them. Check the actual files, the D-191 and D-192 amendments, D-194’s status and the checklist split. Keep new PRs independent and aimed at main when possible.
>
> Once S2-4 is explicitly approved, start PRISM Q-A in shadow. In the first PR, freeze the §10.3 equivalence cases and add the two scorer controls below before tuning. Give A0 and the candidate the same immutable per-event evidence windows. Reject invalid keys before sorting. No live prompt, wake, action or motion changes. Report a small set of replayable successes, wrong commitments, misses, abstentions and genuine ambiguities alongside coverage.
>
> For VIS-0 implementation after owner approval, use the attached pose samples alongside the original fixture. Test head rotation separately from body rotation. Keep the Director’s lock separate from FOCUS. Preserve opacity and FX controls and the clean blind footage.
>
> Before the separately approved budget study, handle a failed or incomplete rating batch without revealing the key. Do not launch that study from this review. The escort options and S2-6 remain separate decisions.

## What was verified

Both draft heads were fetched directly without changing the owner’s checkout. GitHub CI was still in progress at the Windows recheck. The base was `22dc4b2`. #69 was `4b9fdf5`, #70 was `1895b86`. Only the revision pins in two checklists changed between `b039ec3` and the #70 head. I ran the head so those preconditions were real.

- The initial recovery commit `137aefd` has exactly the original VIS tree `32540ffe01c3772dd64944bd6ae57f2fcb5d2cb4`. The subsequent plan amendments intentionally change the head.
- Both orders of `git merge-tree --write-tree` produced `95ac1ddd75fdf738502415718fb74131b3f56c4f`. I checked the plan, design, recorded fixture and D-194 in that result. Neither PR had merged at review time. The original design document has one Markdown hard line break flagged by Git’s whitespace check. It does not change runtime behavior.
- #69 is documentation and a test fixture. The only service code change in #70 is the offline evaluation module. I ran the Windows suite on #70. I did not independently repeat Claude’s ten-setup comparison against main, or test a VIS renderer or PRISM reader. Both features are still proposals in these revisions.

```powershell
uv run python tools/review_run.py docs/gates/G5_S2C4_RECHECK.yaml
```

| Selected automatic item | Outcome | Evidence |
|---|---|---|
| Full check | PASS | Contracts, configs, Godot data, Python suite, 111 Godot tests and 58 scenarios. Windows 11, Python 3.14.7 and Godot 4.7.2. |
| Archive join | PASS | 24 runs, 829 records, 322/322 timestamps, 0 premature reads accepted. |
| Duplicate folder | PASS | Two overlapping patterns selected one distinct folder, 0 problems. |
| Default selection | PASS | The S2C3 checklist selected only check, old_runs, recheck_runs and escort_reread. |

The archives were 24 distinct Windows runs. All 96 local files checked against the prior copies matched by SHA-256, covering journals, decisions, prompts and received packets. No new real-model calls or timing comparisons ran. The owner step is separate.

### Delivery timing and scorer behavior

The archive cross-check used the first audio sample in the sidecar’s received packets as an independent source for each observer/event join. All **322** labels had the same simulation timestamp, including **276** scorable labels. The sample followed emission by 17–100 ms. This is a difference in simulation time, not a measurement of network delay.

For every line, an injected revision 1 ms before delivery was PREMATURE. At delivery and at the inclusive deadline it was READ. A revision 1 ms after the deadline was LATE. All **1,288** checks were correct. The deadline remains emission + 4,000 ms. No synthetic revisions were written to any recording.

The synthetic scorer correctly passed a perfect reader, failed a weaker one against a valid perfect A0, and returned INCONCLUSIVE for incomplete baselines. A verified non-response through the deadline counts as a miss. Repetition without a declared scene cannot satisfy scene diversity.

## Two controls for the first shadow reader

These are synthetic input cases, not observed failures in the 24 archives. Both are in `S2c4_Controls.py`. Fix them before relying on a PRISM acceptance verdict. The archived runs need no recapture. Bundle these changes with the first shadow implementation to avoid another standalone Windows validation cycle.

1. **Same IDs, different evidence windows.** In `range_service/eval/utterance_labels.py`, `matched_baseline` stores keys, the deadline duration and aggregate status counts. The join does not bind the actual time window to each key. A baseline read at 5,050 ms is late when the deadline is 5,000 ms. With those rows the result is INCONCLUSIVE. Moving only A0’s row clocks forward by 100 ms still matches the original candidate and produces PASS. Use one opportunity table for both or compare sorted entries including scene, run, observer, event, emission, availability and absolute deadline. Keep per-key read or verified-absence evidence. A mismatch should withhold the comparison while preserving independent failures.
2. **One missing run in a mixed batch.** One missing run ID among otherwise valid clear positives raises `TypeError` while sorting strings and nulls, before the missing-key reason can be returned. Validate identifiers before grouping and sorting. Return an explicit invalid-input result such as INCONCLUSIVE with RUN_KEY_MISSING. The existing all-missing case is a different test.

## Before budget ratings

The actual opt-in checklist selected zero experiments by default in the mocked selection test. Explicitly selecting budget reached only a stub. No trial ran. The normal two-window test held the arm names until both windows closed.

A failed window (exit 1) and a separate case with no ratings both ended with the arm key printed and exit 0. In `tools/rate_batch.py`, closing a window is treated as locking that part of the study. Preserve the shuffled assignment for retries, withhold names and the comparison command after errors, and return incomplete until each planned item has a rating or explicit skip. Count missing replies separately from skipped ratings. Only reveal the key after the batch is final. Keep BET-ACK ratings free of VIS and diagnostics.

## VIS-0 replay controls

The recovered fixture matches the earlier recorded case. The amended plan adds a head-motion test, but the fixture has no yaw samples at 11.600 s. `VIS0_Pose_Controls.json` fills that gap from the original guided A0 run. All 11 selected packets matched the receiver copy. Local event reference 1 is an alias. The derived angular checks supplement the recorded values.

| Time | Observation | Test |
|---|---|---|
| 2.200 → 2.300 s | Front sound precedes proposal | Seeking back removes only the proposal. |
| 11.400 s | Rear audio, −2.9334 rad, unknown range | Open arc. No point, identity or addressee. Never attach the missing visual track’s 3.4166 m. |
| 11.400 → 11.600 s | Body yaw 2.3173 rad, head yaw −0.8203 → −1.1345 | A head turn alone leaves the sampled bearing unchanged. |
| 11.900 → 12.300 s | Body yaw changes to 2.2173 then 2.1747 | The sampled world direction stays −0.6161 rad. A current-body-up inset shows −2.8334 then −2.7908. A frozen sample uses −2.9334 throughout. Never estimate a new physical location. |
| 12.501 → 13.300 → 13.700 s | Expiry, explicit end, empty proposal set | Keep these events separate. Never imply that the robot answered or turned because of the proposal. |

## Reproduction

Extract the bundle outside the checkout. Run from the #70 repository root, substituting the extracted path.

- `uv run python PATH/TO/S2c4_Controls.py` exercises the repository’s own bench and mocked rating and opt-in paths. Compare the output to the included results. The edge cases capture behavior before any follow-up fixes.
- `uv run python PATH/TO/S2c4_Archive.py` requires the 24 local archives. The aggregate output is included for reviewers without those files.
- The checklist summary contains revision metadata, statuses and durations. The bundle excludes raw recording files, speech, local user paths and personal identifiers.
