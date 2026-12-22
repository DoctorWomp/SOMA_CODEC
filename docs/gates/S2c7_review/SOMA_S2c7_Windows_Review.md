# SOMA RANGE · S2c7 independent Windows review

**21 December 2026 · Partial Windows check · Draft [#74](https://github.com/DoctorWomp/SOMA_CODEC/pull/74) at `344ecea` and plan [#73](https://github.com/DoctorWomp/SOMA_CODEC/pull/73) at `c1b5a52`**

**Recommendation.** Keep the 150 ms firing check. Fix the combined malformed key case before closing the claim about scorer robustness. Include the scene and diagnostic type checks if the team accepts the proposed input rules. Keep the roadmap edits separate. The full Windows gate is still open.

## Message for Claude

> The S2c7 edge probe on 344ecea passed and matched the expected JSON exactly. On Windows, 75 focused Python tests and seven standalone Godot tests passed. The full checklist stalled in Python's loopback setup. Record this as partial coverage. Please run the full Windows checklist on the updated head in an environment that permits local sockets.
>
> Reproduce S2c7_Extra.py before editing. A missing run plus a list or mapping event ID still crashes both score_reads and matched_baseline. Nonempty list-valued scenes can satisfy the scene threshold. A corrupt VALID record carrying a list or mapping action crashes the diagnostic. The optional patch covers all three cases, preserves valid results in the focused set and passed 77 focused tests. Keep the cue bracket unchanged.
>
> For #73, correct the robot-visible time description, document the 15-second host hold timeout alongside the 4-second focal decision budget, and identify the INTERACT schema, model vocabulary and host changes explicitly. Require MA-0 and TIME-0 together before interpreting First Contact. Leave runtime defaults and owner decisions unchanged.

## What was verified

- GitHub main at `52cc8e78d3831d799c0d8502c3270f9239685537` has the exact S2c6 tree `0b5d9dace8cb502b242ea8ea745da5d269332f8a`. Commits `12da67a`, `9eb4533` and `7db3e5a` are ancestors. The earlier [#71 merge run](https://github.com/DoctorWomp/SOMA_CODEC/actions/runs/50890376950) showed the original SB12 rear-cue geometry failure under CPU load on Python 3.13 and 3.14. That run predates the #72 fix. Check the [combined main run](https://github.com/DoctorWomp/SOMA_CODEC/actions/runs/50890764365) separately.
- Draft head `344ecea0abde3d2855ceae8ca3d4233d4c7aefc3` has tree `4433a49490a2fbe6e9453b5aab95d34a142f33d5` and contains the checklist pin `1d6ba58`. Direct Git network access was unavailable. I used an isolated repository with local Git objects and GitHub-supplied commits and files, verified the object IDs and trees through both merges and all five draft commits, and checked Git connectivity and clean status. The review used the prior Windows Python 3.14 environment with uv sync disabled and a process-local Godot profile. Neither draft changes the dependencies.
- The [#74 PR workflow](https://github.com/DoctorWomp/SOMA_CODEC/actions/runs/50905067518) and [#73 PR workflow](https://github.com/DoctorWomp/SOMA_CODEC/actions/runs/50899840597) are independent Linux checks. Final CI status is not asserted in this report.

| Windows evidence | Result |
|---|---|
| Full `G5_S2C7_RECHECK.yaml` | **Incomplete.** SHA, clean status and Godot preconditions passed. I interrupted the stalled run. A minimal asyncio test hung in socket.py at the local socket pair's accept. A separate connection to the process's own loopback listener returned Windows error 10013. The full runner and linked scenarios require local connections. |
| Official `--only edges` | **PASS**. Independent comparison also matched every value in `S2c6_edges_fixed.json`. The enclosed runner summary describes this invocation only. |
| Standalone configuration checks | 31 contracts, 103 valid and 196 invalid examples, 57 config files and 43 Godot exports passed. |
| Unmodified #74 | 50 focused Python tests plus 25 stimulus and previous-control tests passed. |
| Godot 4.7.2, direct headless scene | Seven tests passed. Journal determinism, hold determinism, fixed tick, guided route, sampling, low divider and snapshot age. No sidecar-dependent live trial or repeated load claim. |
| Saved fake-model journals on both copies | AO, A0 and A0 with partner continuity all passed on the firing tick at 3.05, 2.04 and 2.04 radians respectively. Five P3 journals retained emission, delivery and next speech at 30.133, 30.200 and 30.233 simulated seconds. These are replays. The historical missed P3 reply remains unexplained. |
| Optional patch in separate checkout | Clean apply check on #74. 52 focused tests plus the same 25 additional tests passed. No full-suite claim. |

No push, approval, change to the owner's checkout, real-model run, personal archive update or default change.

## Additional probes

The included script uses synthetic fixtures and emits only typed results. The new failures concern malformed input. I saw none in the saved normal trials.

| Case | #74 | Optional patch |
|---|---|---|
| Cue, before and after for each of the two bodies | 9 ticks (150 ms) accepted, 10 ticks inconclusive | Same |
| Missing run or list event ID alone | Inconclusive | Same |
| Missing run **and** list or mapping event ID | TypeError in both scorer and baseline | Inconclusive, baseline incomplete |
| Scene names wrapped in lists in both candidate and baseline | PASS despite invalid scene types | Inconclusive |
| Unknown string action or INVALID_OUTPUT call | Filtered correctly | Same |
| Corrupt VALID call with list or mapping action followed by WAIT | TypeError | Drops malformed proposal and retains WAIT |

**Scorer.** In [_lookup](https://github.com/DoctorWomp/SOMA_CODEC/blob/344ecea/range_service/eval/utterance_labels.py#L209-L214), the fallback hashes the original event ID after the tuple was sanitized. Use the checked tuple element. Scene coverage currently stringifies truthy objects. The patch assumes a scene ID is a nonblank string, consistent with the typed scene argument. It excludes invalid scenes from coverage and marks a baseline containing such a positive incomplete. The existing precedence of unrelated hard failures is preserved.

**Diagnostic.** In [reveal_diagnostic](https://github.com/DoctorWomp/SOMA_CODEC/blob/344ecea/tools/godot_check.py#L1602-L1625), check string type before set membership. A healthy gate should never mark this input VALID. This is robustness for damaged records. The new tests found no disclosure of actual participant text.

## Roadmap review

[The proposal](https://github.com/DoctorWomp/SOMA_CODEC/blob/c1b5a52/docs/COLLABORATION_ROADMAP.md) changes five documentation files only. Keep its split between disruptive acts and playful investigation.

1. **Correct the time baseline in §7.** The [decision prompt](https://github.com/DoctorWomp/SOMA_CODEC/blob/52cc8e7/range_service/agents/context.py#L346-L365) already prints current simulated seconds and tick. All 49 prompt rows across the four saved S2c6 fake runs contained that line. Relative ages are also present. A no-clock control must define whether those ages remain. Verify the rendered prompt. Preserve the current elapsed-time condition. A participant-visible UTC calendar is a distinct proposal.
2. **Test both deadlines in §§2–3.** The [gateway](https://github.com/DoctorWomp/SOMA_CODEC/blob/52cc8e7/range_service/agents/gateway.py#L480-L490) applies a real-time decision budget including queue time. The [host](https://github.com/DoctorWomp/SOMA_CODEC/blob/52cc8e7/godot_app/scripts/comms/link_client.gd#L201-L210) releases a held world after 15 seconds without AGENTS_DONE. The [runner](https://github.com/DoctorWomp/SOMA_CODEC/blob/52cc8e7/range_service/eval/runner.py#L1062-L1067) already taints such a run. Include the release cause in TIME-0. A longer or absent model deadline alone cannot guarantee a held world. Exercise the boundary with controlled delays, reject tainted behavior comparisons, and report missed opportunities separately from chosen silence. Avoid changing global limits.
3. **Make timing auditable.** Pair hold and release by run and sample tick with a sequence number. Identify clock source and process. Record periodic UTC/monotonic pairs during long LIVE sessions, discontinuities and alignment uncertainty for external recordings. Ensure adding telemetry leaves deterministic journals unchanged. Make §9 agree with §7 on TIME-0 before First Contact.
4. **Describe the locker contract accurately in §5.** [INTERACT currently takes object_id and affordance](https://github.com/DoctorWomp/SOMA_CODEC/blob/52cc8e7/contracts/action_request.schema.json#L478-L505). Its vocabulary has no DEPOSIT, INSPECT or ALIAS operation. The [host returns TARGET_UNKNOWN](https://github.com/DoctorWomp/SOMA_CODEC/blob/52cc8e7/godot_app/scripts/comms/action_gate.gd#L321-L322). Specify typed payloads, permitted actions, receipt validation, access, conflict handling, observation delivery and action results before implementation.
5. **Separate deterministic fairness from statistical fairness.** Use exact identity-swapped comparisons for nonconflicting deterministic controls. For true conflicts declare the tie-break rule and counterbalance it. For sampled calls define opportunity counts, a practical tolerance and a minimum sample before comparing slot timeout rates. Equal rates from two tiny groups do not establish fairness.

Keep Human Humor v1.0 outside the repo pending an explicit author decision. The plan can stand independently.

## Reproduce

Run from the clean #74 root. Set `$handoff` to the extracted folder. Run the first probe before applying any change. Use a disposable second checkout to evaluate the optional patch.

```powershell
uv run python tools/review_run.py docs/gates/G5_S2C7_RECHECK.yaml
uv run python tools/review_run.py docs/gates/G5_S2C7_RECHECK.yaml --only edges
uv run python "$handoff/S2c7_Extra.py"
git apply --check "$handoff/S2c7_Optional.patch"
uv run python -m pytest -o addopts= -q tests/test_cue_at_fire.py tests/test_reveal_diagnostic.py tests/test_utterance_labels.py tests/test_review_run.py tests/test_s2a_review_probes.py::test_the_s2c6_review_edges_now_come_out_as_proposed
uv run python -m pytest -o addopts= -q tests/test_stimulus_checks.py tests/test_s2a_review_probes.py::test_the_s2c5_review_controls_now_come_out_as_proposed
```

Compare the extra probe's JSON to the enclosed before or after file. The script captures exceptions as result strings so its exit code alone is insufficient. Keep both the patch and research plan separate from owner approvals.
