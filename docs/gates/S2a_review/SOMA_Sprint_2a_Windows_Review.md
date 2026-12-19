# SOMA Codec | Sprint 2a Windows review

**19 December 2026 · [PR #62](https://github.com/DoctorWomp/SOMA_CODEC/pull/62) · [merge 3c9a3d8](https://github.com/DoctorWomp/SOMA_CODEC/commit/3c9a3d8cce9e17f0f4a955d44655c190bd35a8e1)**

**Recommendation — keep the validation gate open.** Fix the evidence export and Windows assertion first. Tighten D-175 and the timing reports. The real-model guided fixture now works, and the previously observed SB-04 tail loss did not recur here. Proceed with measurement-only Sprint 2b once authorized. Keep live defaults unchanged. No decision approvals are implied.

## Windows run

I ran the merged checklist with `--allow-load` in an isolated Git checkout containing the required ancestor. Python 3.14.7, Godot 4.7.2, F3 + N3 and an RTX 4070 Ti SUPER. The local environment matched the lockfile. Other applications stayed open.

- After the probe retry, 9 of 10 automatic items passed their execution checks. The original runner returned exit 1 with **8 PASS, 2 FAIL, 2 owner items not run**. Godot reported a save error during project import. With both application data directories set to writable review folders, the windowed checklist item passed on retry. The combined suite remained red.
- **Python** — 1,280 passed, 19 skipped, 1 failed twice. `tests/test_horizon_cost_clock.py:57` assumes every host has a clock step below 100 µs. The Windows step measured 15,625 µs. Assert a positive measured step and correct classification. Keep the microsecond expectation in a deterministic fine-clock fixture.
- **Godot** — 61 scripts compiled, 111 tests passed, 13,423 contract records checked. Both participant probes passed. All 55 scenario runs passed with six workers in 656 s. The combined command exited 1 solely because of the Python assertion.
- **Independent replay** — all 342 decision snapshots across 11 checklist runs rebuilt identically both individually and concurrently. All 11 had a Godot-side acknowledgement. All 32,953 observations counted as sent reached the sidecar. Initial grace is separate from sent packets.
- **SB-04 possession** — 900 observations generated per agent, 899 sent and 899 received per agent, final sample at 90 s. Packet age p95 for R, X and Y was 2.6, 5.5 and 8.0 ms respectively. No drops or refused sends. This clean run alone cannot establish the cause of the previous failure.
- **HORIZON** — 2,399 updates, 223 µs elapsed p95 and zero model calls. CPU correctly classified INCONCLUSIVE. The cost checklist item accepts that classification.
- **1080p viewer** — verified in rendered replay of the checklist's SB-06 recording. For the decision at 25.2 s, the label showed 14.8, 94.8 and 156.8 s at playheads 40, 120 and 182 s. No cropped suffix. Collapse Speech and Inner Cues with F7 and F8 to expose L0. The playhead line can cross the text. A live owner rating remains open.

## Findings to fix

### 1. Keep the stock review ZIP local

The packaged ZIP passed the privacy filter but contained **11 verbatim scripted speech entries** in four escort summaries at `participant.stimuli.checks[].what`. Eight files contained the local Windows user path. These were scripted lines. The raw ZIP is excluded from this handoff.

`range_service/eval/stimulus.py:147,163` copies speech into `what`. `tools/review_run.py:322,342,385–390` drops selected keys but retains other strings and log tails. Export a positive list of typed fields for each check, including counts, condition codes, numeric measurements and status. Keep free text, raw log tails, local paths and arbitrary collected files local. Test the final archive using synthetic markers in nested fields, stdout, stderr and collected Markdown. Refuse packaging on a failed audit.

### 2. Tighten the stop checks before D-175

The original G5b2 edge check now passes. The new independent probes found two additional false passes in `range_service/eval/stimulus.py`.

- Line 206 compares only the first and last settled poses. A 0.5 m excursion and return inside that second passes. Check maximum displacement from the settled pose over all samples. Mark inadequate coverage inconclusive.
- Line 187 extends a raw movement claim to at least 300 ms. A move at 1.0 s, stop at 1.1 s and unplanned movement request at 1.2 s passes. End ownership at the next movement step. Use request identity or tick provenance if late resolution needs allowance.

For cue auditability, distinguish arming from firing. The guided report says `cue_at_s = 8.0`, while the journal shows delivery of the cue event at 11.383 s. Store both times. Also distinguish receiving END from the world confirming ACK. `range_service/eval/runner.py:389` assigns `end_handshake` from END receipt alone. Godot reported ACKED independently in these trials.

### 3. Keep timing execution separate from performance acceptance

Five rendered 1920×1080 SB-04 trials completed. The checklist's timing PASS means the batch executed. **D-87 was NOT MET in this provisional batch.** External GPU usage was 3,187–3,247 MiB at start against a 1,024 MiB baseline. Minimum free memory just after server start was 2,237 MiB.

| Run | Eligible fallbacks | R packet age p95 | Frame p95 |
|---|---:|---:|---:|
| 1 | 3/20 | 3.8 ms | 32.05 ms |
| 2 | 1/10 | 3.8 ms | 31.90 ms |
| 3 | 5/17 | 4.2 ms | 32.00 ms |
| 4 | 3/19 | 3.9 ms | 31.96 ms |
| 5 | 1/13 | 3.6 ms | 31.92 ms |

- **13/79 eligible decisions fell back (16.46%)**, above the NPC limit of 10%. The runner's whole-run bootstrap interval was 11–24% with only five runs. This is below the 150-decision minimum for default changes. Two intentional holds were excluded from the fallback denominator. All 13 timeouts in 81 calls occurred at the model. Queue p95 was 0 ms in each run.
- The D-87 table correctly censors p95. The earlier table in the same Markdown still prints 3,998 ms. Apply censoring to every headline output, including `tools/ab_runs.py:99`. Label any completed-only latency with its denominator.
- `tools/ab_runs.py:127,184` rounds before comparing. 21/209 is above 10% but gets a borderline MET verdict. Compare counts at full precision and round only for display. Expose execution, performance, load and sample sufficiency as separate fields.
- All five runs missed the frame target. Previous Windows timing runs had frame p95 near 18 ms. Compare matched render settings, window focus, GPU load and model concurrency before attributing the change. Log frame times alongside prompt evaluation, first-token latency and generation rate. A single loaded batch cannot establish improvement or regression.

## What changed in the escort

As specified in the YAML, the four F3 + N3 escorts ran headless in LIVE mode with scripted participant input. The five timing trials were rendered.

| Guided condition | Valid input checks | R prompts with rear cue | Saved memory matches |
|---|---:|---:|---:|
| AO | 25/25 | 0 of 8 | 0 |
| A0 | 25/25 | 1 of 11 | 0 |
| A0 + partner | 25/25 | 1 of 15 | 0 |

This verifies the rear-voice boundary. The partner trial separately recorded one KEEP, three NOT_KEPT and one CLEARED. Add a positive faced-partner control with an identifiable test marker, a later eligible decision and an explicit clearing boundary. Counts alone cannot tie those events to the same line.

In the natural trial all 66 input checks passed. R first executed MOVE_TO at 25.566 s. R entered the chair zone at 36.1 s and the visitor at 38.9 s. R then executed 14 further moves and traveled approximately 14.0 m through the end of the run. Score first lead, arrival together and settling separately. Inspect whether the repeated movement served a purpose before changing policy.

## Reproduce and close

Run `uv run python S2a_Independent_Probes.py` from the repo root with the companion file. The two controls succeed. Four unexpected verdicts currently produce exit 3. The probes are synthetic and require no models. Re-run the stock checklist after fixes, inspect the final ZIP with canaries, and repeat timing under the standard baseline before any default decision. Leave owner approvals pending.
