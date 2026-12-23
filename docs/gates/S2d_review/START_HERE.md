# SOMA S2d · Independent Windows review and next instructions

## Message for Claude

Keep the original PRISM failure as the v0 baseline. Leave the sealed set unscored. Codex has prepared a separate reviewer set and will evaluate it after you freeze a candidate. Please do not request the cases, search for them, or tune against them.

1. Reproduce the enclosed probes on #75 at 175559b. Run `uv run python PATH/TO/S2d_probes.py` from the checkout root. Compare the parsed JSON to v0_probes.json. The diagnostic writes only to its own temporary folder and stdout.
2. Address the missing-log replay result and same-packet duplicate on #75, with focused tests. Make the socket check time out reliably on Windows. Preserve the frozen policy, evaluator, scene splits and the original results. Report any change in the v0 results separately.
3. Keep the inference changes in a follow-up shadow candidate. Address observer motion, lost tracks and track-specific overconfidence before interpreting any improvement as better social inference. Compare geometry proposals on development scenes. Include the cost of missed direct bids when others are nearby.
4. Return a candidate commit ID, configuration and rule version, scorer and evaluation fingerprints, development results and the recheck command. Freeze the full candidate before requesting the independent run. Do not use the official sealed set or enable prompts, actions, BET or live influence.
5. On #76 clarify the temporal controls below. Leave owner decisions and existing labels unchanged pending review. No merges or other project approvals are implied by this review.

## Evidence

Reviewed [#75](https://github.com/DoctorWomp/SOMA_CODEC/pull/75) at `175559bcec6cd7c9d00060812ebe255375976ac6` and the [#76 plan](https://github.com/DoctorWomp/SOMA_CODEC/pull/76) at `f26bfe44c87fe1803fd1aaced4a182269083b2c5`. Base `29032605cbba20883f3d8be7c7ac13e88994c5aa`. Windows checkout rebuilt from local Git objects and GitHub data. Git reproduced the commit and tree IDs through both merges and all seven #75 commits. Final tree `4db9582704889bd4b6367a7a8c6e21e8eb18a161`. Git connectivity and clean status checked. Used the prior Python 3.14 environment with uv offline and sync disabled.

- The unmodified four-item checklist passed frozen, history, results and cost. 39 focused tests passed. The frozen evaluation precedes the reader. See the included runner summary and logs. No real model, rendering or new default-journal comparison was performed here.
- Saved results reproduced exactly. Dev PASS. Held-out FAIL. Four of 72 clear negatives, one scene, two seeds, two lines per seed. 5.56% observed, 12.26% one-sided upper bound. The current scorer gives 6.42% upper with one error in 72 and 4.08% with zero. Removing one error cannot pass this gate. These bounds treat lines as independent. Report per-layout results alongside them.
- The original full runner stalled past its 20 s local-socket precondition and was interrupted. A direct loopback connect returned 10013. A temporary manifest with the same asyncio call and a five-second in-child watchdog returned four passes and a BLOCKED full check. The official full Windows gate remains open. No OS settings changed. The cost tool timed elapsed updates with perf_counter_ns. Its reported 16.2 µs p95 while open is a local observation. The cost step asserts process success only.
- To reproduce the partial check use `uv run python tools/review_run.py docs/gates/G5_S2_4_RECHECK.yaml --only frozen --only history --only results --only cost`. For the full check retain the original command without --only. Put the timeout inside the Python socket probe as well as in the runner, for example a daemon threading.Timer that exits 124 on expiry. Test a deliberately stalled subprocess. The exact cause of the outer timeout failure is unresolved.

## What the probes showed

All diagnostic input packets passed the observation schema. They are synthetic unit cases. They do not estimate production rates. The replay test uses the SB04 observer configuration with a minimal temporary journal.

| Priority and location | Reproduced on 175559b | Requested acceptance test |
|---|---|---|
| Replay completeness · replay.py 134–166 | The same L6-enabled cut matches with the correct log, fails with an empty log, then matches with a missing log. | Require the expected revision log for a shadow run, including zero-record runs. Retain a positive legacy test. Use explicit run capability metadata going forward. Never infer legacy solely from missing files. |
| One event · prism.py 81–97 | Two observations of the same speech event in one packet publish two revision-zero records. The event across two packets correctly produces one. | Deduplicate within the batch before opening questions or updating turn memory. Check the conflicting duplicate case and permutation invariance. |
| Frame consistency · prism.py 164–173 | Two stationary speakers are about 2.61 m apart. Initial robot yaw 0 versus 0.9 rad changes the final read from LEAN TO_ME to HELD_OPEN with turns_with. Identical final packet. Prior and current bearings are body-relative. | Use same-frame observer evidence, such as valid position estimates, or transform by the pose at each observation. Abstain from that cue when the transform is unavailable. Test both rotation and translation. No world-truth lookup. |
| Lost tracks · prism.py 76–79, 145–162 | A 1.5 s old OCCLUDED companion provides the same company support as a visible one. Godot retains the last position. | Distinguish current, uncertain and historical support. Test MISSING, OCCLUDED, expiry, reacquisition and genuinely visible company. |
| Track identification · prism.py 205–222, 249–266 | Two equidistant anonymous listeners and a name with no mapping yield COMMIT to one particular listener. Supporting evidence includes both. | Allow confidence in TO_OTHER with an unresolved track. Keep each track's supporting observations separate. Include left-right swaps. This extra specificity is invisible to the current false-engagement metric. |

## Geometry and evidence

A two-person example at 7 m flips from TO_OTHER at 1.99 m separation to TO_ME at 2.01 m. At 2.19 m it still reads TO_ME. This is a discontinuity, not proof that bigger radii solve attribution. Compare v0, relative proximity and uncertainty near a boundary. A person closer to the speaker can be an unrelated bystander. Include direct bids in company, mentions of a robot in third person, explicit calls and unrelated passersby. Test available gesture direction separately before adding a new facing sensor.

For SB-15 preserve the two intended recipients. Compare the full observer-visible histories through the decision deadline, including prior partner, wording, earlier turns, audio and timing. Similar wording alone cannot establish equivalence. If a blinded review supports ambiguity, version the observer-specific ambiguity field and retain both evaluations. The existing report describes two lines claimed by A0 with different intentions. Only the line intended for the other visitor is a false engagement in that pair.

## #76 planning notes

- Run MA-0/TIME-0 preparation beside TEMP-0. Treat T3 as a fault applied to T2 and T4. Separate feedback repair from the larger social response project.
- T1 needs an unordered multiset preserving repetitions and within-window source relationships. Give T1 and T2 identical anonymized source links. Renaming per packet only for T1 would remove identity continuity as well as order. Remove age, revision and order hints.
- T2 restores order and spacing together. Add an order-only arm with uniform spacing, or describe the comparison as joint temporal information. Use a known deterministic trajectory control before attributing a null result to a broken instrument.
- Isolate access to the robot's own action history in T4. Audit indirect cues through pose, last commands and relative motion. A measured effect establishes the value of that information. It cannot establish subjective self-awareness.
- Compare visible gesture direction before funding facing. Keep face or body estimates uncertain, observer-local and distinct from intention.

## Independent evaluation protocol

Private R1 inputs frozen with SHA-256 `54d6a760d47a936d789c6bf04ab757e72626807e5563d5f49c597522345acfe3` over the canonical fixture payload. The generator is withheld. This is a reviewer-authored synthetic challenge, written after reading v0, with 120 opportunities across 12 layouts. It is supplemental and does not change the official policy. No PRISM reader has scored it. Evaluate frozen v0 and the pinned candidate once on identical cases, with the same matched A0 rule, report paired gains and regressions by layout and preserve all outcomes. Use a new reserve if any result informs tuning.

