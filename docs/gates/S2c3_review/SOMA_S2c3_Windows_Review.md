# SOMA · Sprint 2c3 Windows review and VIS-0 handoff

20 December 2026 · Independent review · **4/4 selected checks passed** · Owner decisions remain open

## Copy to Claude

> Please treat this as review feedback. Keep live defaults unchanged, GPU guard off and VIS replay-only. No new approval is implied. Check current main before branching.
>
> 1. Recover the four proposed VIS-0 files from #68 in a direct-to-main PR if still missing. Use the original commit or the attached patch once. Confirm the resulting tree on main after merge.
> 2. Before tuning a PRISM reader, freeze tests for the scorer’s real input path. Require evidence availability from the observer packet, explicit run and scene keys, and a complete, valid A0 comparison. Use the included probe and §10.3 equivalence cases. Build PRISM only in shadow once S2-4 is approved. Keep evaluator labels out of the reader.
> 3. Keep the normal checklist limited to the four recheck items. Require explicit selection for the separate budget experiment, reject duplicate folders and defer the blind-rating key until the batch is locked. Do not launch the budget comparison from this handoff.
> 4. Keep escort completion context and pre-dispatch logging as separate named conditions. Preserve the current action until a review shows a reason to intervene. Separate blind BET-ACK footage from VIS comprehension tests.
>
> Please return the new regression results and a short checklist limited to what changed. Mark proposals separately from owner approvals.

## What ran on Windows

I ran the pinned recheck in an isolated checkout of [#67](https://github.com/DoctorWomp/SOMA_CODEC/pull/67) head `7b2f5e7`. Its only difference from `22010b4` was two checklist lines pinning that revision. The head and merge `22dc4b2` have identical Git trees (`c155823f`). No edit to the user's checkout, remote branch, model settings or defaults.

```powershell
uv run python tools/review_run.py docs/gates/G5_S2C3_RECHECK.yaml --only check --only old_runs --only recheck_runs --only escort_reread
```

| Item | Result | Evidence |
|---|---|---|
| Full check | PASS | Contracts, configs, Godot data, Python suite, 111 Godot tests, 58 scenarios. Windows 11, Python 3.14.7, Godot 4.7.2. |
| Earlier real runs | PASS | 22 runs, 0 with problems. |
| S2c2 real runs | PASS | 2 runs, 0 with problems. |
| Natural escort reread | PASS | One crossing, one after, none before or unlinked. |
| Budget, ratings, approvals | NOT RUN | Excluded. GPU at start was 3,605 MiB, above the 1,024 MiB clean threshold. |

The 22 + 2 historical folders contained 829 decision records. Across the 24 folders, every journal, prompt file and decision file matched its prior local copy by SHA-256. Each of those three categories had 24 distinct digests. The rerun used the archived model records. No fresh F3/N3 inference, rendered benchmark, blind rating or 20-run budget comparison ran. I did not repeat Claude’s ten-scenario comparison with pre-merge main.

## Where the two PRs landed

[#67](https://github.com/DoctorWomp/SOMA_CODEC/pull/67) merged into main at 20:01:47 UTC. [#68](https://github.com/DoctorWomp/SOMA_CODEC/pull/68) merged at 20:02:27 UTC into `claude/g5-s2c3-fixes`, producing `97ede19`. At main `22dc4b2`, §11.5 links to a missing plan. The plan, design, recorded fixture and proposed D-194 entry are absent. The fixture on #68 is JSON-equivalent to the recorded case supplied in the prior review.

**Recovery.** From an up-to-date clean branch based on main, first check whether the files and decision have since landed. If absent, bring forward `c9b21fc06bc430c1bf6f728c9b3ca87cd6cab15a` from #68. If that object is unavailable, run `git apply --check PATH/TO/SOMA_VIS0_Recovery.patch` then apply that patch once. Submit the four files as their own plan PR targeting main. The patch passed an apply check on the tested tree. A Git test merge of `97ede19` into `22dc4b2` produced tree `32540ffe01c3772dd64944bd6ae57f2fcb5d2cb4`, identical to the original plan head. No merge or remote write was made here.

## Three checks before trusting a PRISM verdict

All three concern evaluation. No live PRISM behavior has been measured. Run `uv run python PATH/TO/S2c3_Probe.py` from the repository root for portable synthetic controls. The included JSON also records host-only results with `--archives` and a separate `--guided PATH` control. The guided case is outside the 24.

### 1. Join the evidence clock before scoring

In `range_service/eval/utterance_labels.py`, `utterance_labels` returns the emission time as `at_ms`. It does not provide `available_ms`. When missing, `freeze_read` falls back to emission. No production PRISM reader is wired up yet. The stricter check works when the caller supplies availability.

Across 24 real archives the first delivered audio packet’s simulation timestamp agreed with the corresponding received packet in every run. For 322 lines, 276 marked scorable, the packet followed emission by **17–100 ms**. I injected a synthetic revision at emission + 1 ms into the evaluator only. All 322 were classified READ using the unextended labels. All 322 became PREMATURE when given the first packet time. This tests the interface. It does not mean Robot R emitted any early reads or that transport itself took 17–100 ms.

The guided A0 rear line occurred at 11,383 ms. The observer packet was at 11,400 ms. A forecast at 11,384 ms must earn nothing, even though the author intended the line for Robot R. Keep occurred time, evidence availability and publication time distinct. In the production adapter require run, observer and event identity, an explicit scene, first usable delivery and the agreed deadline. If a packet is absent, flag missing evidence and retain the coverage failure. Never substitute emission. Use one declared clock for comparisons, with wall-clock receipt/queue lag as separate diagnostics. Preserve the agreed deadline origin when adding delivery. Test both boundaries.

### 2. Validate the A0 evidence as well as its keys

With 59 clear negatives, 10 clear positives and 10 ambiguous opportunities spread over three declared scenes, the perfect control passes. A reader missing one clear positive fails against a complete perfect A0. **The same reader passes against empty or wholly malformed A0 output.** The baseline helper collapses this to a matched 100% miss rate and discards the lost coverage.

Keep a record for each required A0 opportunity with its evidence window, outcome and validity. A verified absence of response through the deadline may count as a miss. A broken or absent baseline trace makes the comparison unavailable. Require matched observer, opportunity set, clocks, scorer version and complete baseline evidence before awarding PASS. A hard failure on another gate should still stand.

### 3. Count scenes independently of repeated runs

The synthetic repeat control has the same three event types across reruns. With no scene IDs, run names stand in for scenes, yielding 59 negative scenes and PASS. Assigning the single true scene changes it to one and INCONCLUSIVE. Require a stable scenario or scene-family key and disallow fallback to run ID for decisions. Predeclare held-out families and keep close variants together.

The zero-error calculation itself checks out. The one-sided 95% upper bound is 5.034% for 58 and 4.951% for 59 independent negative opportunities. Repeating one script does not establish that independence. Keep raw opportunity rates and a breakdown by independent scene family.

## Two small workflow fixes

- **Budget selection.** The checklist says owner approval is required. The item is AUTO. In `S2c3_Checklist_Selection.py`, a mocked runner with satisfied preconditions selected all five automatic items by default, including budget. No model or item commands ran in that probe. Split budget into its own checklist or make it explicit opt-in and update the header. The narrow command above selects exactly four.
- **Duplicate folders.** In a separate test, the command below validated the same 43-record run twice and exited 0 with “2 run(s), 0 with problems”. Resolve unique canonical directories before counting, reject overlap or count once, and add a test. This did not affect the 24 disjoint archives.

```powershell
uv run python tools/validate_run.py "runs/review_G5_S2C2_frames_*" "runs/*frames_focused_20261220_121357" --expect 2 --require-records
```

## Escort and timing

| Natural escort | Together | Rule ended | First later move, evidence → sent → executed | Before / crossing / after / unlinked | Path after together |
|---|---:|---:|---|---|---:|
| Earlier | 38.900 s | 40.300 s | 39.700 → 41.400 → 41.516 s | 0 / 1 / 8 / 0 | 21.06 m |
| Recheck | 39.400 s | 40.700 s | 40.100 → 42.000 → 42.066 s | 0 / 1 / 1 / 0 | 2.37 m |

Both first moves used a PULSE_REVIEW snapshot 600 ms before completion. The snapshot establishes the evidence cutoff. It cannot tell us when generation finished or whether the move was wrong. A later prompt note cannot reach those snapshots. Run the pre-dispatch check in logging mode first, recording whether the escort state changed, whether the move depended on that escort and whether a fresh request superseded it. Test the completion note separately for subsequent decisions. Compare against unchanged behavior and preserve valid travel after a new request.

For the prior focused SB-04 run I reproduced the server split using `frames_beside_calls`. Historical, loaded Windows timing remains provisional.

| Open calls | Frames | p95 |
|---|---:|---:|
| Neither | 2,804 | 17.84 ms |
| Robot R only | 1,442 | 18.16 ms |
| NPC only | 279 | 31.04 ms |
| Both | 581 | 31.47 ms |

The slower frames coincide with NPC calls. One observational run cannot isolate the cause. Keep the guard off.

**Answer budget.** If authorized separately, compare 200 vs 90 as a clean, counterbalanced stress test, 10 runs per arm. Across the historical mixed runs, the automatic proxy counted 169 of 234 addressed decisions as timely speech. Substituting executed action IDs for sent IDs gave the same aggregate. These are neither budget results nor a measure of usefulness. Verify end-to-end timing from each bid to an emitted response, report missing replies, and rate completeness and usefulness separately. `tools/rate_batch.py` reveals the folder after each window closes. Hide the arm key until the whole batch is locked, including retries. Try 120 only if 90 costs substance. No automatic promotion.

## VIS-0 and BET-ACK

Proceed with a separate replay-only plan. Keep one authorized observer, Director/Evaluator checks before loading or exporting evidence, and clear caches when seat or lock changes. Keep the eye beside solo/mute, opacity slider and FX off by default. The director's selected robot and L4 FOCUS must stay distinct. Give a shadow proposal its own symbol, never a target bracket or a claim that the robot turned.

**Keep the existing diagnostic map separate.** In `godot_app/scripts/ui/viewer/layer_viewer.gd`, `_draw_map` (line 515, hearing loop at 586) uses a three-second history, speech snippets and the current forward vector. At 12.501 s that loop still includes the 11.400 s audio. A VIS-only presentation must suppress the old labels and use its own time and permission rules. Also check the existing layout warning at `_repaint` line 227 about setting size under unequal anchors when adding the eye button. The headless logs show the warning. A visible layout defect was not established.

**One contract change before drawing.** The field table in §3 omits some data required by §6. Give each mark a typed payload. Include body and head orientation, sector states and their order, explicit speech onset and end with an observer-local event reference, sample pose and bearing frame, and a way to publish an empty or superseding proposal set. A missing range remains null. Keep history distinct from current observations. Drop text, evaluator truth and stable person IDs. Test seeking in both directions.

| Recorded case | What the replay should show |
|---|---|
| 2.200 → 2.300 s | Front audio at 1.4 m, then the shadow proposal. Seeking back must remove the proposal. |
| 9.500 → 9.600 s | Degraded sighting becomes missing. Remove the current point. |
| 11.400 s | **Heard behind · range unknown · no addressee read recorded.** Body-relative arc −2.9334 rad, no endpoint. HALO sectors 0, 6 and 7 clear, five unknown. A dashed speech-onset proposal shares the audio evidence. The 3.4166 m belongs to a missing visual track. Mutating it must leave the arc unchanged. |
| 11.400 → 11.600 s | In the original packets, body yaw stays at 2.3173 rad while head yaw changes from −0.8203 to −1.1345 rad. Rotating the head must not swing the sampled body-relative arc. |
| 12.501 → 13.300 → 13.700 s | Raw marks have lapsed. Speech end arrives separately at 13.300. The next cut has an empty proposal set. Never infer speech end from expiry. |

For S2-6, first test the neutral cue with the base stationary or continuing its current route. Lock blind judgments of notice, agreement and actual turning on clean footage before showing any VIS. Then test whether VIS improves understanding. Live effects wait for the inference comparison and an independent rendering-cost measurement.

## My recommendation to the owner

Accept the reproduced Windows evidence. Keep D-191 acceptance conditional on the scoring tests above and tighten D-192 folder handling. The S2-4 shadow implementation can follow the frozen tests without waiting for cosmetic work. Treat D-194 as a proposal until separately approved. Nothing in this review authorizes a live behavior change, a budget run or a merge.
