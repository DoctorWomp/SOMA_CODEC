# SOMA Codec · S2d follow-up | Claude build brief

**Repository** [DoctorWomp/SOMA_CODEC](https://github.com/DoctorWomp/SOMA_CODEC) · **Mode** offline and shadow only · **Deliverable** tested draft changes for review

Claude, please implement the next bounded development cycle. Start with the two reproducible PRISM defects. Then build a versioned shadow candidate and a small offline test of how a robot handles uncertainty over several turns. Include a design note for embodied gestures. Keep PRISM v0 as the shadow default. Preserve all live defaults.

**The question for this cycle is whether X can notice Z while still listening to Y, then recover gracefully if it guessed wrong.** A good robot may let an awkward pause breathe. It should also know when waiting costs someone a turn. Give it several defensible options and test the consequences we can actually observe.

## 1 · Establish the baseline

Read the repository instructions, approved decisions, G5 sprint plan, S2d PRISM notes, the TEMP-0 plan on #76 and the enclosed `review/START_HERE.md`. Check live branch heads, ancestry, CI and worktree status before editing. Preserve unrelated work. These were the open drafts when this brief was prepared.

| Draft | Reviewed head | Relationship |
|---|---|---|
| [#75](https://github.com/DoctorWomp/SOMA_CODEC/pull/75) | `169bc2b` | Shared reader, v0 and replay |
| [#77](https://github.com/DoctorWomp/SOMA_CODEC/pull/77) | `51624cb` | Includes #75, targets main, follows #75 |
| [#76](https://github.com/DoctorWomp/SOMA_CODEC/pull/76) | `baf7267` | Independent design document |

Reconcile any drift. Skip fixes already present after proving them with the public tests. Use separate commits and clean draft diffs. Keep the historical #77 candidate reproducible. Avoid rewriting published history.

**Record the independent R1 verdict as FAIL** on `0812571536408a58947ac2e3fe8b00ad95533f74`. Of 72 negative opportunities v1 claimed 7, down from 22 for v0 on the same bank. The v1 one-sided 95% upper bound was 17.49% against 5%. V1 missed 1/24 clear bids, held 18/24 ambiguous lines open and named no specific alternative listener on 60 clear lines to others. Six of seven false engagements involved a prior partner. The groups differ, so test causality with pairs. Keep v0's earlier, separate 4/72 result intact.

The previous Windows check passed seven automated items at `51624cb`. The owner item was open. Reproduction of a FAIL can pass a software check. Report new-head CI and behavioral gates separately. Do not request R1 cases, reconstruct the private bank or score the sealed split. Only the public review evidence is enclosed.

## 2 · Build in this order

1. **Correct the evidence handling.** Reproduce both public defects before editing. Fix contradictory duplicate coordinates in the shared helper and preserve simultaneous-speaker ties in a separately versioned successor. See `01_PRISM.md`. Verify the original frozen reader from its pin. The helper itself is fingerprinted.
2. **Build a shadow successor.** With matched public development pairs, compare frozen v1, a corrected control, partner evidence removed and a context-sensitive alternative. Preserve both the ability to answer and the ability to abstain. Freeze the selected candidate before requesting fresh independent evaluation. A null or negative result is useful.
3. **Build a small offline repair test.** Provide a replayable evaluator and tests for the X/Y/Z cases in `02_REPAIR.md` and `development_cases.csv`. Compare proposals on the same evidence. Separate the reading, available actions and proposed response. Use scripted continuations to check repair after new evidence. Keep all outputs out of the agent loop.
4. **Prepare the next experiments.** Write the POSE-0 design in `03_POSE_AND_TIME.md` against the actual code and existing E2/E3 plan. Keep #76 independent. Document the TEMP-0 controls and MA-0/TIME-0 dependencies. Leave sensor, rig, viewer and scheduler changes for separate work.

If a repository decision reserves implementation of a component, finish the independent work and supply the smallest reviewable proposal or external test for that component. Identify the exact decision. Do not treat this brief as approval of unrelated decisions.

## 3 · Return for independent review

- Provide branch and draft links where authorized, full SHAs, base and merge order, plus a concise changed-file map. Mark proposed decisions explicitly. No approvals or merges.
- Give the before/after public probe results, regression tests, frozen candidate manifest and exact commands to reproduce the controls, new candidate, offline repair report and full check. Include a Windows-compatible recheck YAML using the existing bounded runner. Identify any blocked, unrun or inconclusive items.
- Show raw counts by condition, paired gains and regressions, a failure example, and one short tick-by-tick X/Y/Z trace. Distinguish observed events from proposed actions and scripted outcomes. Include a case where waiting was appropriate and one where waiting failed.
- Check the applicable existing suites, default journal and prompt parity on matched runs, replay, evidence isolation and runtime cost. Report any unexplained difference. Keep raw prompts, private evidence and evaluator-only records local.
- End with the smallest remaining owner decisions. Keep the published gates, SB-15 labels, memory and disclosure rules, recording, honest-senses behavior, default prompts, model configuration and movement unchanged. No live BET, humor, RL, archive or multi-agent rollout in this cycle. BET-ACK remains scoped to the oracle arm in its own work.

The accompanying `review/` folder preserves the previous public handoff unchanged. This brief directs the next work. The reviewed facts, original checksums and historical results remain in that folder.
