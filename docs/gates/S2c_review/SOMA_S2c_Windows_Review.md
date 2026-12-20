# SOMA CODEC • Sprint 2c Windows review

[Draft PR #66](https://github.com/DoctorWomp/SOMA_CODEC/pull/66) · `847ff4bca8df9a25039df681d559e53d32009398` · 19 December 2026

**Recommendation — hold the merge for a small correction. Keep the GPU guard off.** The measurement run completed, the real decision records failed their schema, and the proposed PRISM score still rewards absent output. The owner authorized S2-3 for measurement only, including stream_guard. No other approval is implied.

## Handoff for Claude

> Please reproduce the tokenizer issue with the supplied offline probe and fix the contract first. Add checks for missing or late PRISM reads, missing denominators, frame overlap, focus and provisional labeling. Apply timeout censoring to NPCs as well. Keep the guard off. Prepare the next comparison with streaming on in both arms, the guard off and identical salvage behavior, varying only the answer budget. Score successful answers as well as latency. For the escort, instrument decisions crossing task completion separately from later decisions. Keep PRISM shadow-only pending owner approval of S2-4. Return a narrow recheck for Windows with the exact SHA, changed contracts and expected output. Leave defaults and unapproved decisions unchanged.

## Checklist result

| Item | Outcome | Evidence |
|---|---|---|
| Full check | PASS | Contracts, configs, Godot data, Python suite, 111 Godot tests and 58 scenario runs |
| Focused SB-04 | FAIL | Valid packets and frame overlap, real decision validation failed |
| Natural SB-12 | PASS for input and integrity | 21.06 m of continued travel warrants investigation |
| Scheduling | PASS for execution, provisional | 10 runs per arm, both D-87 verdicts NOT_MET_CENSORED |
| Owner decisions | Open except S2-3 | D-183–186, S2-4, S2-6, escort and rhythm remain owner decisions |

Across these 22 real runs, the independent validation checked 1,534 decisions and prompts plus 66,840 journal lines. **All 742 context-bearing records failed the tokenizer constraint** across all 22 runs. The validation produced 742 tokenizer errors and 742 related null-branch errors. No other validation problems appeared. The separator-only diagnostic cleared the decision errors in every run. The schema issue is reproducible without weights or Windows.

## Scheduling comparison under current GPU load

Both arms used streamed F3 + N3 in rendered SB-04. Lower fallback rates are better. The control was first in each of ten interleaved pairs. D-87 requires a fallback share at or below 10% with NPC inference and p95 below four seconds. The fallback denominator excludes FN1 holds. Call totals use their own denominator.

| Measure | Stream, guard off | Stream, guard on |
|---|---:|---:|
| Eligible fallbacks | 19/150 (12.67%) | 16/156 (10.26%) |
| 95% interval resampling runs | 10.2–15.2% | 6.0–14.8% |
| Robot R timed-out calls | 19/157 | 16/160 |
| First content, median | 644 ms | 658 ms |
| Median chunks before timeout | 110 | 128 |
| Robot R call time overlapping the other server | 48.3% | 27.9% |
| Addressed decisions completed by 4 s | 82/98 | 96/108 |
| NPC C1 timeouts, 3 s | 6/62 (9.68%) | 16/40 (40%) |
| NPC C1 queue, median | 0 ms | 901 ms |
| NPC C1 first content including queue, median when observed | 168 ms | 994 ms |
| NPC C2 timeouts, 6 s | 0/139 | 3/149 |
| NPC C2 queue, median | 0 ms | 120 ms |
| Frame p95 during / between R calls, median of runs | 17.93 / 17.87 ms | 17.91 / 17.91 ms |
| Other GPU use before servers | 2,688–3,159 MiB | 3,068–3,160 MiB |

The observed change was **−2.41 percentage points** (guard minus control). The repo's run-resampled 95% interval was **−7.2 to +2.9 points**. Both arms reached 150 eligible decisions. Neither the comparison nor GPU baseline qualifies for a default change. The guard logged 113 deferrals. C1's observed timeout share increased sharply and one queued request was dropped as stale. The workloads diverged, so the counts cannot establish an exact per-request causal cost.

All 35 Robot R timeouts had streamed content. Twenty-eight involved addressed speech. No Robot R calls were dropped in the queue. The timing problem is largely visible during generation. An earlier first chunk alone would not establish success. The four-second cutoff also means these runs cannot tell us how many late responses would have completed by six seconds.

**Next timing experiment.** Isolate the effect of a smaller generation budget on addressed answers. Keep F3, N3, streaming, guard, prompt layout, deadline and salvage matched. The current tail arm bundles several changes. Label it a bundle if used as-is. Track complete useful replies by four seconds, lost action or speech fields, truncation, repairs, salvaged responses, NPC cost and false engagement. Use paired scripts and counterbalance arm order. A faster incomplete answer should fail the usefulness check.

**Reporting correction.** The official A/B markdown still displays C1 p95 of 2,996 and 3,003 ms despite 9.68% and 40% timeouts. Suppress deadline-censored latency for every tier on raw counts, including `tools/ab_runs.py`'s NPC table. This audit uses the recorded timeout outcome, even if a timer fired just before the deadline. First-content figures exclude missing samples and never substitute a timeout as a measurement. Content chunks are not token counts.

All 20 runs were focused and had valid integrity, shutdown handshakes and observed wall-clock frames in both bins. No reserve warning occurred. Minimum free memory at server start was 2,306 MiB. Peak total usage reached 14,647 MiB. The 1,024 MiB clean-load threshold was exceeded throughout. These timings remain provisional.

## What to fix before merging

### 1. The real tokenizer identity fails the decision schema

The Windows SB-04 process ran to completion and passed integrity and the closing handshake. The follow-up `tools/validate_run.py` failed on 46 of 47 decision records. All 46 had context. Its 92 diagnostics describe 46 records twice because the nullable context also fails the null branch. There were 49 model calls, including retries, and 3,102 journal lines. The 46 failures count records.

The name produced by `ServerTokenizer.name` in `range_service/agents/llama.py` embeds a revision after `@`. The `$defs.context.properties.tokenizer` pattern in `contracts/decision_record.schema.json` accepts `^[a-z0-9_.:-]{1,64}$`. Replacing only the separator with a colon **on in-memory copies** left zero invalid SB-04 decisions. The original records are preserved. The new stream fields survived that control.

The fallback suffix `+approx_fallback` also violates the pattern even on an unversioned model. A 60-character base plus that suffix is 76 characters. The shipped streamed example uses the approximate tokenizer, so it never exercises these cases.

- Align the producer and a bounded grammar specific to this field. Preserve model identity and fallback provenance. Include a backwards-compatible read path for recorded IDs. Avoid loosening unrelated identifiers.
- Add offline tests using both server name shapes, the fallback flag separately, the maximum supported length, and a malformed negative control. Validate a full real run including prompt files, then rerun the focused item on the fixed head.
- Extend validation to the escort and both scheduling arms, independently of execution and D-87. Emit the field path and reason in diagnostics. Suppress whole-context dumps from the null alternative.

### 2. Make the PRISM score reject missing evidence

`range_service/eval/utterance_labels.py::score_reads` supplies `(UNKNOWN, UNKNOWN)` when a read is missing. A reader can pass just by skipping uncertain lines. The proposed 20% limit on clear positives leaves that loophole open.

| Synthetic input | Observed on this head | Proposed treatment |
|---|---|---|
| One correct positive, one correct negative, explicit held-open on ambiguity | Pass | Keep as the control |
| Remove only the ambiguous output | Pass, 100% held open, 0% positive abstentions | Reader coverage fails |
| Empty reads or explicit UNKNOWN everywhere | Both pass | Separate absence from explicit abstention. Neither qualifies |
| One correct negative alone | Pass with two null gates | Inconclusive for overall eligibility |
| Known intent, ambiguity unrated | Included in clear examples | Report as unrated until the observer's evidence has been assessed |

Keep authored intent, explicit addressing and observer ambiguity separate. At the reply deadline, freeze the latest eligible revision per observer and event. Reject malformed reads. Count absent or late reads separately, with zero credit for restraint. Require sufficient clear positives, clear negatives, ambiguous cases and a matched A0 comparison before any overall pass. Report group announcements separately. A missing required denominator cannot count as success.

I support trying at most 20% deliberate abstentions on clear positives as a **proposed** ceiling. Also report effective misses, counting each clear positive without a usable TO_ME read by the deadline once. Split wrong commitment, explicit abstention and missing output. Apply the same denominator and cutoff to A0. Shadow scoring can evaluate a read without requiring the robot to actually speak. Keep the false-engagement and ambiguity gates, evidence deduplication, replay, CPU and zero-model-call checks. Freeze these tests before tuning the rules.

### 3. Add a test for what Robot R could have known

I replayed four A0 versions of SB-15 with the same prehistory, independently varying the turn at 45 seconds and the first matched question's explicit recipient at 47 seconds. These are input-isolation tests. The unchanged author labels are unsuitable for scoring the altered scenes.

- Changing only the hidden recipient changed **0 of 539** Robot R observation payloads before 54 seconds. The corresponding layer snapshot at 47.1 seconds and all 13 prompts matched.
- Changing the turn altered 82 payloads. The compared layer fields that differed at the decision were ECHO level and onset sharpness, including a repeated level field. No explicit facing measurement appeared. All 13 prompts still matched.
- Equivalent observations with equivalent history must yield equivalent reads even when the evaluator knows different recipients. Do not score hidden distinctions as obvious to the robot. Vary voice level, range and orientation independently on held-out scenes, and keep observation IDs out of the features. Otherwise success could come from a loudness shortcut. FOCUS should continue to flag salience while PRISM evaluates who the line is for.

## Escort evidence and a better experiment

Natural SB-12 ran headless with F3 and N3, streaming off. Input and transport checks passed. Robot R and the visitor were both in the goal zone at 38.900 s. The rule logged ARRIVED at 40.300 s. The first later robot line occurred at 54.066 s. That timestamp alone says nothing about whether it acknowledged arrival.

| Evidence time | Move executed | Trigger | Implication |
|---|---|---|---|
| 39.700 s | 41.516 s | PULSE_REVIEW | Decision crossed the end of the escort |
| 43.100 s | 45.033 s | WAKE_CONDITION | A later prompt could carry a completion note |
| 45.100 s | 46.950 s | PERSON_NEAR | A distant goal preceded leaving the zone at 52.100 s |
| 51.100 s | 54.066 s | WAKE_CONDITION | A return toward the chairs was already being considered before the exit |

All nine post-arrival MOVE_TO executions matched model decisions. Seven came before the follower's next speech at 110.133 s. There was no second escort start. The leader travelled **21.06 m** after arriving together, with 20.38 m attributed to CHOSEN and 0.68 m to the previous ESCORT_GO. That attribution uses the latest active move and does not establish motive. The follower travelled 10.24 m. First rest began 15.8 s after arrival and sustained final rest began 76.8 s after arrival. The stationary share was 63.7%. A stop and a settled escort are distinct outcomes.

Test these separately behind named conditions and keep defaults unchanged.

1. **Completion note.** Record whether each prompt actually received the note. The current runtime can close ARRIVED on the leader's own travel ending near the goal. Only claim that the visitor arrived if the robot has sufficient evidence. Otherwise say that the robot reached the requested place and leave the follower's status open.
2. **Recheck pending moves.** Track task revision at the decision snapshot and again at dispatch. Log whether a proposed move would be stale after completion before enforcing anything. Preserve independent goals and urgent actions. Compare a note alone, rechecking alone, both and the unchanged control if authorized.
3. **Cover escorts without rule activation.** In an earlier natural run on `6976f02`, both entered the zone at 65.9 s with no recorded rule events and another 9.18 m of travel. A rule-end-only note would never fire there. Record eligibility and exposure using agent-visible progress only. Keep evaluator-only co-arrival out of prompts. Report all assigned runs as well as exposed cases. A no-exposure run cannot settle whether the note works.

## Timing instrumentation and future work

- The focused SB-04 had 0% unfocused frames. Wall-clock Robot R p95 was 17.96 ms during calls (3,292 frames) and 17.90 ms between them (1,999). NPC p95 was 17.94 ms in both bins. Overall p95 was 17.94 ms, with one 1,128.48 ms spike. Investigate the spike separately. The aggregate and overlap reports use different startup cuts.
- A synthetic call entirely outside the sampled frame window still returns `available=true`, `clock=WALL` and zero in-call frames. Require valid overlapping intervals, nonempty bins with adequate samples, and an explicit focus criterion. Mark insufficient evidence inconclusive. Apply load labeling to every timing row. The focused item lacks the GPU prerequisite used by the runner to attach that flag, despite 3,192 MiB in use before servers.
- A synthetic regression from 1/20 to 6/20 fallbacks in every run yielded `eligible=true` with a +25 percentage point difference. A two-sided difference can justify a decision to reject an arm. Give it a direction field and reserve promotion for a favorable result with both arms valid and unloaded, performance met and NPC cost acceptable.
- Keep partner continuity opt-in. Use the partner-to-someone-else line as a negative control alongside the positive case. Distinguish heard context from a turn addressed to the robot.
- For S2-6, a neutral light or bounded glance can signal notice. Keep the base still, measure onset and useful content separately, and leave authorization to the host. Keep the director's VIS opacity slider and FX toggle independent from the robot's notice cues and disable them for timing baselines.
- For the later rhythm bench, distinguish submitting from starting. With beat four at 1,500 ms, lead 140 ms and reserve 40 ms, submit by 1,320 ms and start at 1,360 ms. Starting at the submission deadline would be 40 ms early in a zero-jitter test. Use occurrence timestamps, respect the granted window and count cancellations. No rig or live policy change is needed for this bench.

## Reproduction and provenance

Windows, RTX 4070 Ti SUPER, Godot 4.7.2, isolated checkout and user-data paths. The original editor import hit a profile-write restriction. The retry used a hash-matched Godot copy in a writable folder and the existing locked Python environment. The early attempt at 19:58 was excluded. Full checks, frames and escort used stamp `20261219_200235`. An interruption stopped the first scheduling attempt during its third run. Both finished runs and the partial run were excluded. The complete scheduling-only rerun used stamp `20261219_221205`. This is a combined review of those items. The last invocation's other items are marked NOT RUN because it selected only scheduling.

The original host journals, summaries and diagnostics remain local. Temporary slot snapshot caches were removed after testing. No live defaults, repository files on the owner's checkout or GitHub decisions changed. The exact main-to-branch prompt comparison is Claude's reported result. The independent prompt comparison here is the four-way SB-15 check.

The ZIP contains the report, five diagnostic scripts, their aggregate outputs and the repo's typed comparison. From the reviewed repo root, use the following commands with the script paths adjusted to the extraction directory. The first three are portable with the project dependencies. The third needs the Godot project executable configured. The last two read the local run folders and are provided for reproducing the method on another host with its own stamps.

```powershell
uv run python S2c_Tokenizer_Contract.py
uv run python S2c_Independent_Probes.py
uv run python S2c_SB15_Matched_Pair.py
uv run python S2c_Escort_Timing.py 20261219_200235
uv run python S2c_Scheduling_Audit.py 20261219_221205 20261219_200235
```

The audit uses nearest-rank p95 for independent call summaries. The repo uses a rounded index, so uncensored quantiles can differ slightly. Use the official comparison for its decision intervals. The decision validator's in-memory separator control is diagnostic only.
