# SOMA · S2C5 Windows review

21 December 2026 · [Draft PR #71](https://github.com/DoctorWomp/SOMA_CODEC/pull/71) · Reviewed code `00d70fe` · Tested head `cce5dbd` · Base `a4644da`

**Hold the merge.** The targeted S2C4 controls passed. The full Windows run failed in the P3 tester reveal. GitHub’s repeated load step failed in a different SB12 scenario, the guided rear cue. The latter also fails on main.

| Item | Windows result |
|---|---|
| Full check | **FAIL** after 951.5 s. Contracts, configs, export and Python passed. All 111 Godot tests passed. The 58 scenario runs reported one problem, SB12_p3. |
| S2C4 controls | **PASS**. Both error paths withhold the blind key and return 1. |
| Owner decisions | **NOT RUN**. No approvals, live model runs, budget comparison, merge or default change. |

The head adds only the reviewed SHA and prerequisites to the recheck YAML relative to 00d70fe. I used its real ancestry check. I ran the head in a separate checkout with Python 3.14.7, Godot 4.7.2 and a copy of the S2C4 virtual environment, with no dependency sync. The project and lockfile match the preceding review. The first attempt passed 1,370 Python tests with 19 skipped, then failed at project import because Godot could not open its user directory. I set a writable process-local profile and reran both items. The complete run’s own saved log contains the end of the check. Its summary shows Python PASS.

## Windows finding · P3 tester reveal

The reveal was emitted at **30.133 s**. The report has no later Robot R speech explicitly addressed to Visitor X. The harness deletes the temporary scenario folders in a finally block. Neither delivery to the robot nor the reason for the missing reply can be recovered from that failed run’s summary.

I repeated just the repository’s P3 configuration four times in parallel with the fake model and closed viewer. All four passed the original reveal checks. The line was addressed to Robot R at 30.133 s, delivered at 30.200 s and answered at 30.233 s in all four. These repeats cannot explain or override the original failure. The full suite used eight simultaneous jobs. Scheduling and contention are hypotheses. The P3 checker looks for any later speech to Visitor X, so that timestamp alone cannot establish what the reply meant.

## Copy to Claude

> Keep #71 draft until the repeated CI check passes. On Windows the full suite failed SB12_p3 after the tester spoke at 30.133 s. Four isolated repeats passed. Before cleanup, preserve a small local diagnostic for failures with cue emission, addressee, event delivery, decision trigger and tick, proposed and resolved action, actual reply target and suppression or rejection reason. No prompts or speech in the review package. Run P3 under the full suite’s concurrency and keep it separate from the guided rear cue. The regular checks passed in the GitHub jobs I inspected. The repeated CPU-load step failed on SB12 guided rear-cue geometry, also on base a4644da. Diagnose and correct that measurement separately from the scorer changes. Keep the trigger, rear threshold, prompt visibility and agent behavior unchanged. Please avoid another wider angular tolerance.
>
> Run S2c5_Replay.py from the #71 root with its trace next to it. One real movement produces different judgments at different sample offsets. Record evaluator-only geometry on the exact firing tick, with the arm reference, actor, target and matching cue identity. Independently recompute the predicates and verify speech occurred. Keep the ordinary observation clock unchanged. A future pose cannot give the agent knowledge at an earlier time. Replay all six offsets, genuinely invalid cases and the old packet-only path. Check that nothing new enters observations, prompts or the review package. Then run the regular suite and the repeated CI load command.
>
> Run S2c5_Controls.py before and after reviewing S2c5_Optional.patch. It demonstrates the three remaining issues. Derive or check A0's miss rate from its matched evidence, handle absent event IDs before grouping, and prevent --skip after unblinding. The patch is a tested suggestion for these Python fixes. It leaves the SB12 work to you. Keep the budget study opt-in, GPU guard off, VIS-0 replay-only, and the owner decisions open. No further naming or timing experiments are needed for this review.
>
> With S2-4 approval, start the first shadow PRISM Q-A reader on the existing equivalence fixtures. Keep the reader out of prompts, movement and live decisions. Reuse the existing fixtures, label what the observer could actually know, and show the first errors on held-out scenes before tuning. Keep the SB12 repair independent of the offline reader.

## What passed in the targeted review

- The original controls now withhold comparison when A0’s clock shifts by 100 ms. Independent tests also change only one timestamp by **1 ms**, once for emission and once for availability. Both produce `A0_WINDOWS_DIFFER`.
- Missing run and observer IDs return INCONCLUSIVE. A perfect synthetic reader passes. A reader with one error in ten clear positives fails against a valid perfect A0.
- The mocked failed viewer and unrated batch each exit 1 with names withheld. The complete batch reveals names after both windows close. The opt-in budget mock selects nothing by default.
- The VIS-0 test compares recorded pose and bearing fixtures. This checks sampled world direction, body rotation, missing range and an empty proposal set. It does not exercise a renderer.

## Why the CI failure matters

The failures below are from the extra repeated determinism step in the two #71 workflows. The guided fixture inside that step runs in LIVE mode with a fake model. The failing message concerns the cue geometry check. It does not report different hashes for repeated journals.

| Workflow | Python 3.12 | Python 3.13 | Python 3.14 |
|---|---|---|---|
| [Base push a4644da](https://github.com/DoctorWomp/SOMA_CODEC/actions/runs/50699960497) | Fail | Fail | Fail |
| [#71 push](https://github.com/DoctorWomp/SOMA_CODEC/actions/runs/50737122281) | Fail | Fail | Pass |
| [#71 PR](https://github.com/DoctorWomp/SOMA_CODEC/actions/runs/50737150957) | Fail | Pass | Fail |

The #71 failing jobs reported five guided A0 or A0 + partner cases. Cue times were 12.050–12.083 s and sampled angles were 1.61–1.74 rad. All five had sufficient progress and range and reported motion. Base logs show the same failure. There is no diff from base in Godot, the stimulus evaluator or the Godot test driver.

The controller in `godot_app/scripts/participant/participant_controller.gd` tests head-relative angle ≥2.0 rad on the physics tick. In `range_service/eval/stimulus.py`, `_pose_at` takes the latest packet at or before the cue. The sampled threshold is 1.75 rad after a 0.25 rad allowance. A quick head turn can exceed that allowance between packets.

### Controlled Windows experiment

I recorded the geometry immediately before the scripted line in a disposable Godot project. Four preliminary runs passed natively. Then I recorded each physics tick around the cue. Holding the movement and cue fixed, I fed the repository’s unchanged `_cue_geometry` every sixth tick with all six possible starting offsets. This changes only the timing of the evaluator’s samples.

In the first phase test the exact angle was **2.0092 rad at 12.316 s**. Native PASS. Results in order of sample age follow.

| Pose age at cue | 0 ms | 16 ms | 33 ms | 50 ms | 66 ms | 83 ms |
|---|---|---|---|---|---|---|
| Reported angle in radians | 2.01 | 1.93 | 1.84 | 1.76 | 1.68 | 1.59 |
| Verdict | PASS | PASS | PASS | PASS | FAIL | FAIL |

The two failures are alternative samples of a single event. They are not an estimate of the failure rate. This demonstrates a mechanism consistent with CI. The failed CI jobs lack exact-tick data to prove their individual causes.

A second capture gave the same exact angle, timing and six verdicts. Its compact trace is included for offline replay. The sample phases here come from controller-tick poses. The live native result is shown separately. The replay oracle recomputes the angular test from relative positions and head direction, then checks movement, speed and range. Negative controls cover an invalid heading, a stopped target, insufficient progress, excessive distance and missing evidence.

### Suggested acceptance tests for the fixture repair

1. Preserve the same exact cue result across all six sampling phases, even when turning through the boundary. Do not alter the controller’s trigger.
2. Independently require sufficient displacement from the arming pose, speed above 0.2 m/s, angle ≥2.0 rad and range within the script limit. Keep missing evidence separate from an observed invalid event. A bare controller “OK” proves too little.
3. Tie the measurement to the right speaker, target, script step, tick and actual utterance. Verify the speech check and geometry independently. Keep truth local to the evaluator. The current `scenario_event` schema disallows extra properties, so any embedded snapshot needs a versioned contract or a separate local record.
4. Explicitly flag legacy packet-only results. Treat cases that cannot be judged near a boundary as INCONCLUSIVE. A guided fixture must demonstrate an actual valid opportunity to pass the automated check. Keep real agent responses on their original evidence clock.
5. Verify the normal suite plus the repeated GitHub load step. Avoid re-running full Windows checklists for every evaluator edit. Use the quick replay first.

## Three follow-ups from independent controls

| Finding | Reproduction on #71 | Proposed handling |
|---|---|---|
| Baseline summary can contradict the evidence | A0’s ten clear positive reads are correct. A reader missing one fails. Change **only** the A0 cached miss value from 0 to 0.1 and the weaker reader passes. Removing that value raises KeyError. | Recompute or check the summary from matched evidence. Reject missing or inconsistent records. The current test helper also overwrites this value, so update the helper. |
| Missing event ID still crashes | Drop a single event ID from a scored row. Grouping raises KeyError before the run and observer checks. | Validate all three parts of the opportunity key. Mark malformed input INCONCLUSIVE. |
| A locked rating batch still accepts a new skip | Finish and reveal two fully rated mock runs. Invoke the same command with `--skip 1`. It exits 0 and changes the saved skip list. | Reject changes to exclusions after the key is visible. Keep retry and pre-reveal skips available. Document skips beside any comparison. |

These are constructed input and workflow cases. I have no evidence of a corrupted real comparison or changed owner ratings. The optional patch covers these cases only. It protects the skip list through the CLI. It does not make files immutable or give the comparison tool a new exclusion policy.

## Reproduce from the handoff

Extract the ZIP outside a disposable #71 checkout. From the project root, replace PATH with the extracted folder. The first two commands require Python and the project dependencies only. The replay checks the **original** packet verdicts and compares them to the exact cue. Once the evaluator changes, turn those into regression tests for the new path.

```powershell
uv run python PATH/S2c5_Controls.py
uv run python PATH/S2c5_Replay.py
git apply --check PATH/S2c5_Optional.patch
```

The optional patch passed `git apply --whitespace=error` in a separate clean worktree at cce5dbd. The full Windows Python test suite there returned **1,372 passed and 19 skipped**. I also checked the four targeted test modules and the before/after JSON. These checks cover the Python patch. The SB12 production repair is still pending.

For a fresh capture use `uv run python PATH/S2c5_Capture.py` with GODOT_BIN set to the Godot 4.7.2 console executable in a disposable, imported project. The capture temporarily adds print statements to the controller and restores its bytes in a finally block. It uses the fake model and a closed viewer. A fresh run can follow a different trajectory. The archived trace is the stable regression case.

The ZIP contains no real participant recordings, prompts, speech, raw run folders or rating keys. The trace contains only the simulated test bodies’ poses and cue measurements. The owner retains D-183 through D-194, S2-4, the budget comparison, escort conditions, S2-6 and the VIS-0 decision.

Use `uv run python PATH/S2c5_P3.py` in a checkout with an existing review directory to run the four isolated P3 checks. The resulting synthetic run folders stay local under review. Only aggregate timestamps and statuses are in the handoff.
