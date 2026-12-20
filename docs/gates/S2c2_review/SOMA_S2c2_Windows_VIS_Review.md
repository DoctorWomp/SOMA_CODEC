# SOMA CODEC • Windows recheck and VIS-0 recommendation

20 December 2026 · [PR #66](https://github.com/DoctorWomp/SOMA_CODEC/pull/66) merged · `0fadbc39b15bcb640a643ea1673237ed11b06dbe`

**Proceed with a small replay-only VIS-0 PR in parallel with PRISM preparation.** Keep live VIS off for the answer-budget tests. Close the scoring and comparison gaps below before relying on them for decisions. S2-3 is the existing measurement approval. This review grants no additional approvals.

### Suggested message to Claude

> Plan VIS-0 separately, starting with one observer in the existing 2D replay viewer. Use the included recorded case to test observation time, shadow proposals, stale tracks and missing range. Keep the opacity slider and FX toggle. Keep the blind BET-ACK footage clean.
>
> Run S2c2_Edges.py on the merged tree. Fix the revision clock and input handling, count distinct scoring opportunities, check both arms for promotion and partition moves relative to the declared boundary. Add the fixes to automated tests. Keep the current tokenizer grammar. Leave the guard off. Show which changes require owner decisions before enabling anything live.
>
> For the 200 vs 90 proposal, include useful complete answers by deadline, diagnostic breakdowns and blind quality ratings. In the old control, 39 of 82 valid addressed responses exceeded 90 tokens. Keep the neutral notice and escort interventions as separate named conditions pending approval.

## Host evidence

The final PR commit only corrects the checklist's reference to `6fbebe3`. I verified identical file trees between the tested revision and merge `d419b79`. Used an isolated Windows checkout, existing local F3 and N3, Godot 4.7.2 and the locked Python environment. The full command was `uv run python -u tools/review_run.py docs/gates/G5_S2C2_RECHECK.yaml --allow-load`. No live defaults were changed. The 200 vs 90 comparison was not run.

| Check | Result | Evidence |
|---|---|---|
| Automated suite | PASS | Contracts, configs, Godot data, Python tests, 111 Godot tests and 58 scenario runs |
| Existing Windows runs | PASS | 22/22, zero problems across 792 decisions, 742 prompts and 66,840 journal lines. All 66 source files matched the prior local run originals byte for byte. |
| Focused SB-04 | PASS, provisional | 43 records and prompts and 2,891 journal lines validated. All 11 R and 10 NPC calls overlapped frames. No focus loss. |
| Natural SB-12 | PASS for execution and validation | Valid scripted input, packet integrity and end handshake. 24 records and prompts plus 3,861 journal lines validated. |

The runner recorded 4 PASS and 1 NOT RUN, the owner-only approval row. The focused item was provisional. The precheck recorded 2,963 MiB of other GPU use and the scenario recorded 3,203 MiB before its servers. Both exceed 1,024 MiB.

### Escort result • repeatable ordering, variable distance

| Natural escort | Together | Rule ended | First move evidence | Sent | Executed | Path after co-arrival |
|---|---:|---:|---:|---:|---:|---:|
| Prior run | 38.900 s | 40.300 s | 39.700 s | 41.400 s | 41.516 s | 21.06 m |
| Recheck | 39.400 s | 40.700 s | 40.100 s | 42.000 s | 42.066 s | 2.37 m |

I matched the action request in the sidecar's outbound records to its journal execution. In both cases the first later move was triggered by PULSE_REVIEW and based on evidence from 600 ms before completion. Its dispatch came after completion. This is a direct, repeatable reason to test checking the task revision at dispatch. It does not establish that either move was inappropriate.

The new run's second move used evidence at 43.500 s and executed at 45.716 s, triggered by PERSON_NEAR. The robot remained in the zone and settled 8.1 s after co-arrival. Of its 2.37 m, 1.79 m was attributed to CHOSEN and 0.58 m to the previous ESCORT_GO. Neither proposed intervention was running. The shorter distance cannot be credited to a fix.

### What the frame split adds

The focused F3 + N3 run began with 3,203 MiB used by other programs. Transport and shutdown passed. Overall frame p95 was 18.40 ms, maximum 159.83 ms. Robot R had 4 model timeouts in 11 calls. Its in-call frame p95 was 30.16 ms versus 17.93 ms between calls. Splitting frames by both servers reveals why the aggregate can be misleading.

| Recorded call windows | Frames | p95 ms | Frames over 25 ms |
|---|---:|---:|---:|
| Neither | 2,804 | 17.84 | 16 |
| Robot R only | 1,442 | 18.16 | 41 |
| NPC only | 279 | 31.04 | 31 |
| Both | 581 | 31.47 | 102 |

NPC call windows covered 860 of 5,106 frames and 133 of the 190 frames over 25 ms. These intervals include queue time. Overlap does not prove simultaneous GPU execution or causation. The previous standalone focused run was near 18 ms in every bin when reprocessed with the current warm-up rule. Treat this as a reason to stratify future tests, not evidence of a regression. VIS was absent. The 25 ms count is a descriptive cut, not a new acceptance threshold.

## What I would change before trusting the next gates

These are synthetic counterexamples on the merged code unless a host run is named. The scripts and aggregate results are included. They do not change the outcome of the four checklist commands.

### PRISM • allow shadow development, freeze the scorer first

The positive control passes. Missing and late outputs now fail coverage, and an output exactly on the deadline is accepted. Keep those fixes. I found three further issues in `range_service/eval/utterance_labels.py`.

- **Causality.** With the line at 5,000 ms, a revision stamped 100 ms got full credit. A revision dictionary without a timestamp also passed. A string timestamp and a null revision crashed the scorer instead of returning MALFORMED. Validate type and clock before sorting. Bound publication by the evidence actually available to this observer and the reply deadline, inclusively. Distinguish forecast from attribution. Reserve instant tuple shorthand for synthetic tests. Define a deterministic tie rule and reject duplicate conflicting revisions.
- **Sample independence.** Repeating one example per group ten times was reported as 30 valid reads with a PASS. Require unique opportunities scoped by run, observer and event. Key revisions to that scope, then report unique scenes and correlated repeats separately. One copied scenario is still one scenario. Ten examples per class can be a smoke test. At ten negatives, one false engagement is already 10%. Zero out of ten does not demonstrate a population rate below 5%.
- **Matched baseline.** The scorer accepts a scalar A0 rate. The caller must prove that the event set, observer, cutoff and scoring definition match. Log that join and return INCONCLUSIVE when unmatched. Keep equivalent-observation and loudness controls frozen before tuning. No PRISM prompt injection or live wake changes.

### Timing • validate the control as well as the candidate

In `tools/ab_runs.py::batch_record`, I supplied synthetic measured rows to the real decision logic. The control had 3,000 MiB of other GPU usage, the candidate 500 MiB. The candidate got BETTER and eligible=true despite the loaded baseline. Check completeness, comparable settings, sufficient distinct runs, timing validity and load on both sides before promotion. Reject mixed or unknown load for that decision. Preserve the provisional comparison as evidence. No live setting changed.

The archived 20-run batch still reports both D-87 results as NOT_MET_CENSORED. The guard remains ineligible on the new logic. Keep it off.

### Budget • 200 vs 90 is a useful stress test

The proposed arms match on streaming, guard and salvage. With the guard off, **72 of 131 valid calls** used more than 90 server tokens. For valid calls triggered by addressed speech, **39 of 82** exceeded 90 and **14 of 82** exceeded 120. The server reported six more tokens than content chunks on every valid control call. This makes chunk-rate arithmetic a weak predictor of the cap's effect. These are historical lengths, not forecasts of how many responses would fail with a different cap.

Recommend measurement-only approval for the counterbalanced pair. Preserve blind task ratings. Score complete useful replies by four seconds across all eligible bids, missing actions or speech, repairs, salvaged truncations, timeouts, NPC queue cost and answer length. Count incomplete or unusable answers explicitly even when the output parses. If 90 is faster but loses substance, a middle budget is worth measuring. Do not change defaults from loaded runs.

### Escort • align all counts to the same boundary

The original real run now yields the expected one crossing and eight later decisions. In a synthetic case, the pair entered the zone at 4 s and the rule completed at 6 s. Three moves executed at 5, 7 and 9 s. One crossed completion and only one was based on post-completion evidence. The current report counted two after, because it treats every linked non-crossing move after co-arrival as after completion.

In `range_service/eval/escort.py`, partition by the declared boundary into before, crossing, after and unlinked. Carry the request ID through the join internally, not just execution time. Track evidence, dispatch and execution separately. Protect independent goals and urgent actions. Start with the note and a logging-only recheck. A logging-only recheck cannot change motion, so use it to estimate exposure before spending a full experimental arm on it. Test enforcement separately once authorized.

### Validation • make missing files explicit

The new tokenizer grammar correctly preserves the revision separator. The previous separator replacement was an in-memory diagnostic. I support the field-specific fix.

`tools/validate_run.py` accepts a folder containing a single valid journal example and zero decision records or prompts. Its glob resolution also cannot establish how many folders were expected. Keep generic journal-only validation available, but require the expected 22 names and nonempty model artifacts for this checklist. This run independently verified all 66 input files against the originals.

## VIS-0 • plan now, build in a separate replay PR

The most revealing demo is the instant a viewer can say, “R heard someone behind it. It still doesn't know exactly where the speaker is or who they meant.” The recorded example already supports this distinction. PRISM and a 3D replay world are unnecessary for that first demonstration.

### Smallest useful delivery

1. **One observer, one replay clock.** In `godot_app/scripts/main.gd::_run_replay`, the dispatcher starts with a null world and a 2D canvas. Use a body-centered inset in `view_run.py` first. A full 3D reconstruction would need its own transforms, occlusion handling and replay scene. Leave that out of VIS-0.
2. **One authorized projection.** `range_service/viewer/feed.py::layer_summary` supplies presentation text. Derive a typed, versioned geometric projection from authorized structured evidence. Build it on demand from an existing run, with no new live writer or GPU work. The Godot inset and optional local HTML exporter should use the same fields and tests. If the feed is absent, say unavailable.
3. **Enforce before reading.** In `configs/permissions.yaml`, the default observer audience maps to VIEW_LAYERS, which includes Spectator and Participant for their own avatar. Add a dedicated geometry capability, scoped to one authorized observer for Director and Evaluator. Check it in the feed builder, replay loader and exporter. Do not widen the existing grants. Keep evaluator truth, private cuts, speech, prompts and stable identifiers out. Clear cached geometry, labels and FX on lock change or permission loss. Treat exported pages as local evidence.
4. **Keep the controls people liked.** Eye VIS beside Solo and Mute, master opacity, FX toggle, clear all and an observer badge. VIS starts off. Muting preserves the selection. Solo preview restores it on exit. Operator lock never changes L4 FOCUS. FX off keeps every evidence distinction. Use mint ANCHOR, blue HALO, coral ECHO and dashed gold FOCUS. Reserve magenta for TRAIL and violet for HAZE. Keep illustrated brackets out of recorded mode unless a real target was published.
5. **Preserve time.** Show sample and decision times separately. Keep source time, publication or availability time if known, expiry, validity, frame and provenance distinct. The L4 proposal carries the triggering event's time. Its snapshot may be later. Do not infer a live viewer's first sight from either timestamp. A missing track cannot supply a current target, even if its record still contains a distance. A proposal and the audio that triggered it are one piece of evidence for attribution.

### Acceptance case from a real guided A0 escort

The included `VIS_0_Recorded_Case.json` is a small proposed test fixture. I verified all ten inputs against the earlier guided archive at `6976f02`. It contains simulation-time observations with no dialogue or person identifiers. These checks concern the recorded observer state. Live display latency is unknown.

| Replay time | Expected display |
|---|---|
| 2.133 → 2.200 → 2.300 s | Front sound onset, observation packet, then the speech-onset FOCUS proposal. Seeking to 2.2 s must remove that proposal. |
| 9.500 → 9.600 s | Last degraded sighting, then missing. Remove the current target immediately. |
| 11.400 s | Incoming sound at −2.9334 rad, about 168° right, range unknown. Draw an open arc and a dashed notice proposal. Three of eight HALO sectors are covered. No endpoint, name, addressee or implied turn. |
| 12.400 → 12.500 s | Raw sound and last-seen visual records reach their respective expiry times. Expiry alone cannot establish when speech ended. |
| 13.300 → 13.700 s | Speech end, then a snapshot with no new FOCUS proposal. A backward seek must match linear playback. |

**Negative control.** The 11.4 s packet also has a MISSING visual record last observed at 9.5 s. The 3.4166 m distance refers to the old position relative to the moving robot. Mutate that stale distance and bearing. The unplaced audio arc must remain identical. No code may infer a speaker location by joining these two fields. This should also become a PRISM equivalence test.

### Evaluation and timing

Use the same source clips for two studies. First show clean footage with VIS and internal diagnostics hidden. Ask whether the robot noticed, appeared to agree, or actually turned. Record and lock those ratings. Separately test whether the overlay helps people distinguish hearing, localization, proposed attention, interpretation and action. Use fresh raters or counterbalanced equivalent clips to control for learning. The overlay itself gives away the answer to the first study.

Keep live VIS off during answer-budget measurements. After a stable baseline, profile VIS off, lines only and lines plus FX with matching camera and load. Use CPU/GPU timing or an uncapped diagnostic pass to detect small costs, then check frame misses and model throughput at the real cap. Share the existing 10% rendering allowance. Keep the 1 ms target experimental. Add PRISM and BET outcome marks when their real records exist, and retain line-only rendering as the functional baseline. Prefer later presentation work for particles, glow and an exploded atlas.

## Reproduce and share

Inside the handoff ZIP, `review_package.zip` is the checklist's own local summary. The other JSON files contain the independent checks. No raw host journals, prompts, speech transcripts or model caches are included. The scripts only read the repository and existing runs or create temporary synthetic inputs. Run from the reviewed repository root, adjusting paths to the extracted scripts.

- `uv run python S2c2_Edges.py` runs the synthetic checks without host data. The intentionally adverse cases describe the state of the reviewed code. They are not all expected to pass.
- `uv run python S2c2_Archive.py` reads the prior 22 Windows folders. Use the included aggregate results elsewhere.
- `uv run python S2c2_Frames.py runs/review_G5_S2C2_frames_focused_20261220_121357` splits the new run. The included comparison also reprocesses the prior focused run and both earlier scheduling arms with the current warm-up rule.
- `VIS_0_Recorded_Case.json` is a proposed acceptance fixture, not a shipped protocol or a live feed.

The full Windows check was run independently. The earlier comparison of ten scenario journals and prompts against main is Claude's reported result. I did not repeat that comparison. This recheck does not approve any owner decision.