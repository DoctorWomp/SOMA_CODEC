# G5 sprint 2c: the Sprint 2b review, an evaluator for PRISM, and the next questions

**2026-12-19 · cloud session · draft PR, nothing merged · PRISM Q-A not built (S2-4 is not approved)**

Inputs: the owner's prompt (`docs/gates/S2b_review/`: Codex's Windows review of `6976f02`, its probes, its frame patch,
and the HORIZON × BET orchestration survey v0.1). The concept images, the timing lab and the survey's numbers are
treated as approximate references: no approval, sensor capability or performance guarantee is read from them.

## 1. Baseline

| | Commit | Note |
|---|---|---|
| Tested by Codex | `6976f02` | #64 merged into `claude/g5-sprint2a-fixes` |
| Main at start | `b83f167` | #63 and #65 merged; **2b missing** (FN-23) |
| This branch | main + merge of `6976f02` + the fixes below | every 2b tool, plus #65's reference sheets |

Live defaults are unchanged throughout: senses AO, tracks drop, GPU guard off, Robot R's cap 200, continuity off,
the four-second deadline. Every default scenario journal and prompt is main's (§8).

## 2. What reproduced

| Finding (Codex) | Reproduced here | Fixed |
|---|---|---|
| Probe: an unlisted single word reaches the archive | yes (probe: 4 unexpected on this tree before the fixes) | strings leave only as enumerated values; the run summary stays local (D-183) |
| Probe: p95 not censored at 6/119 | yes | censoring on raw counts; shares exact everywhere (D-183) |
| Probe: the sample flag true for incomplete or loaded batches | yes | `sample.size_met` alone; `default_change` names every missing condition; the old key means all held (D-183) |
| Every frame time -1 in stock rendered runs, comparison still "available" | yes: SB-04 LIVE, 5,397 frames, all unset | Codex's patch, plus wall-clock frames and calls (D-184); after: 0 unset, sim 133–90,050 ms (Codex's numbers exactly) |
| Stream counter counts chunks, not tokens | yes (by reading; the stand-in sends one token per chunk) | `content_chunks`, `first_content_ms`, `server_tokens`; timeouts NO_CONTENT_YET / CONTENT_STARTED (D-184) |
| Per-trigger completion misses repaired answers | yes (synthetic) | completion counts the repair; first attempt beside it; FN1 holds apart (D-184) |
| The rear cue scored NOT_A_BID | yes: guided A0 fake run, `12316 ms visitor_x None NOT_A_BID` | three evaluator facts (D-186) |
| A first line after arrival is not recognition; a last command is not rest | agreed | `first_line_after_ms`; rest from poses (D-185) |

**Found here, not in the review:** streamed decision records broke the `decision_record` contract (FN-25); with
`--continuity partner`, Robot R kept a line its partner said to someone else (FN-26); and an always-abstaining reader
passes every PRISM gate proposed in §5.5 of the sprint 2 plan (§5 below).

## 3. Where I differ from Codex, and the smallest test that would settle it

**3.1 "Defer new NPC generation while R answers" is already built, and was measured worse once.** It is the focal-first
GPU guard (D-78, with D-89's DECISIONS hold). On the owner's PC (D-135) it gave 14 of 52 Robot R timeouts against 11
of 52, and NPC C2 p95 3835 → 4851 ms, so it stayed off. That run had 3 runs per arm, well under S2-5's rule (5 runs,
150 decisions), so it was inconclusive rather than negative. Codex's own evidence points at the limit of the guard: all
33 X2 timeouts had already received content (CONTENT_STARTED), and the guard stops new NPC starts, not NPC generation
already running when Robot R's call begins. *Smallest test:* `ab_runs.py --arms stream stream_guard --runs 10` on a
clean baseline (the new arm is the guard with streaming on, nothing else changed), reading Robot R's fallbacks and
first content beside the NPCs' timeouts and p95, and `other_busy_timeouts` (the other server's share of each timed-out
call). If the guard cuts the overlap but not the timeouts, the cause is not admission.

**3.2 The deadline sits on the steep part of the curve, so small slowdowns look like big effects.** X4 (12 s probe):
107 of 141 decisions finished by 4 s and 138 by 6 s. Codex measured generation at 47.1 tokens/s with N3 against
57.4 without, a 22% slowdown. An answer that takes 3.3 s alone takes about 4.0 s at that rate, so a modest change in
generation speed moves many calls across the deadline. X2's 20.4% against 2.2% is consistent with that alone, before
prompt mix or headroom. *Smallest test:* already in the data: the completion curve per arm (`completed_by_ms`, now
repair-inclusive) shifted by the measured rate ratio should predict the other arm's fallback share; if it does, the
lever is tokens per second or tokens per answer (the `tail` arm, D-147), not scheduling.

**3.3 X5's rendering effect is confounded by time.** X5 (headless) ran as its own batch after X2 (rendered), with
other programs' memory changing between them. Codex says so; I would not quote the 8.2-point gap at all until the two
arms are interleaved in one batch. *Smallest test:* `ab_runs.py --arms stream` twice in one interleaved batch, one
rendered and one `--headless`. ab_runs interleaves arms, but rendered and headless are a run option, not an arm, so
this needs a `headless` arm (one line; not added until S2-3 is approved).

**3.4 "Explicit addressing" from a participant is the world's choice, not the person's.** Enter sends to the person in
front (`to_front`): the world picks the addressee from geometry. The label module calls that EXPLICIT, the same as a
scripted `to:`. For a scripted participant that is what the author meant; for a live person it can be wrong (they
pressed Enter facing someone they did not mean). Authored labels override it, and a disagreement is a CONFLICT, so this
cannot silently corrupt a score, but live-participant lines should be authored before they are scored.

**3.5 The escort's "explicit arrival signal" must reach the decision, not just the rule.** In #62's run the rule
already ended with ARRIVED; the 13 later moves were model decisions after it. A signal only the escort rule sees
changes nothing there. Codex's comparison (current task state against an explicit arrival signal) needs the arrival to
appear in Robot R's decision context, which is a prompt change: a named condition, never a default, and journals
change only under it. *Smallest test:* §6.2.

**3.6 "Plausibly directed" does not belong in FOCUS.** The survey's notice path fires on "a salient, recent,
plausibly directed cue". Directedness is PRISM's question. If FOCUS also judges it, the same evidence (a voice behind,
a turn toward) votes twice: once to wake, once in PRISM's read. A notice should be driven by salience alone (onset,
proximity, motion toward), and stay neutral in meaning (a listening light, a bounded glance), which is the survey's
own rule for the cue itself.

**3.7 Two things called HAZE.** In the code, HAZE is a set of named, seeded perturbations applied to the senses for
tests (D-142). In the survey, L7 HAZE is the layer that reports what cannot be relied on. They must not merge: the
layer must never read which perturbation is active (that is evaluator truth), only the evidence's age, gaps and
conflicts. I propose calling the test conditions "haze conditions" in prose and the layer "L7 HAZE", and a test that
no HORIZON module imports the conditions' configuration.

**3.8 Beat forecasts may not bypass the gate.** Chart C sends HORIZON's provisional beat times straight to the host.
Under CLAUDE.md's first rule, HORIZON only proposes. That holds if the gate first grants a bounded lease (one channel,
one round, a time window) and the forecast may only move the action's time inside that window, never choose the
action or extend the lease. §6.4 writes it that way.

**3.9 At RANGE's packet rate, prediction needs the onset's own timestamp.** A0 packets arrive at 10 Hz. If an onset is
timed by the packet that carried it, beat-four prediction is late by half a packet on average and its error is wide.
A quick offline simulation (scratch, not committed; 15 ms human jitter, median-interval predictor): +50 ms mean
error and 145 ms p95 at 10 Hz against +8 ms and 60 ms at 60 Hz, at 80, 120 and 160 beats/min alike. The fix is the
"occurred" time the owner asked for (G5_SPRINT2_PLAN §10.2): speech already carries `started_at_ms`; gesture onsets
need the same before any rhythm bench means anything. The survey's 40 ms reserve and 140 ms primitive are below what
arrival-timed 10 Hz sensing can resolve.

**Agreed without reservation:** keep the defaults; keep PRISM in shadow; separate execution status from D-87 verdicts
from evidence for a default change; treat all loaded timing as provisional; keep follower tracking unchanged until a
matched test; telegraph the shared count and conceal the private choice.

## 4. What changed (this branch)

- **Reporting (D-183):** censoring on raw counts; exact timeout shares in bakeoff and NPC rows; `sample.size_met`;
  `default_change` {eligible, missing: INCOMPLETE, UNDER_LOAD, LOAD_UNKNOWN, SAMPLE_TOO_SMALL, NO_COMPARISON,
  COMPARISON_INCONCLUSIVE}, the comparison run-resampled against the batch's first arm. The review export: strings only
  from an enumerated list (codes, cast ids, a resolution), field-shaped keys, the run's summary local, the final
  archive audited.
- **Measurement (D-184):** frames and calls on one wall clock, invalid timelines refused with a reason; stream fields
  renamed to what they count, the server's own count beside them; timeouts by what was seen; completion with repairs;
  the decision-record contract carries `stream` and `wall`.
- **Escort (D-185):** first line after arrival (renamed), first and final rest from the poses, distance after
  arrival by the move's source, the rule's events after arrival, the follower's distance.
- **Evaluator (D-186):** intent, explicit addressing and ambiguity per heard line; `configs/labels/` (SB-12 guided
  and natural, SB-15); coverage; a reads scorer with the always-abstain result; SB-15, six matched cases and a positive
  continuity control; isolation tested (imports, and a full rerun with every label flipped: same journal and prompts).
- **Tools:** `tools/labels_report.py RUN [--marker 4471]`; `ab_runs.py --arms stream stream_guard`;
  [G5_S2C_CHECKLIST.yaml](G5_S2C_CHECKLIST.yaml).

## 5. PRISM Q-A, scoped to one question (design only: S2-4 is not approved)

*Who is this line for?* A read is formed at the decision time from the cut (the evidence available to this observer
then), and scored against the label at the moment a reply was due.

| Layer | Supplies to Q-A | Rule |
|---|---|---|
| L0 ANCHOR | self pose, task, current partner | context, never evidence about the speaker |
| L1 HALO | where people are, what sector is blind | a blind sector is UNKNOWN, never "nobody" |
| L2 ECHO | onset, bearing, placed or unplaced voice | a bearing alone never names a speaker |
| L3 WAKE | turns and approaches | form, not intent |
| L4 FOCUS | what to look at next | adds no evidence of its own (§3.6) |
| L5 CONTOUR | groups, audience | a group may explain speech nearby |
| L7 HAZE | age, gaps, conflicts | lowers coverage, never support |
| L8 TRAIL | recent dialogue, who just spoke to whom | history with provenance |

**Count once.** Every support item carries the id of the observation it came from; a family's support is the
strongest item per observation, and an observation that reached Q-A through two layers (a turn that is both a WAKE
event and a CONTOUR change) counts once. A revision is appended with its cause and may ask FOCUS for a later
observation; the original read is never rewritten.

**Recipient and strength stay apart:** candidate (TO_ME, TO_OTHER(track), NOT_A_BID, UNKNOWN) and strength (COMMIT,
LEAN, HELD_OPEN, UNKNOWN). TO_GROUP is an evaluator label only in v0 (an announcement includes the observer and
solicits no reply); whether PRISM should have it as a candidate is part of S2-4.

**Measures,** on held-out scenes at reply time: false engagement (COMMIT/LEAN TO_ME on a clear line not for the
observer), missed bids, **abstention on clear positives**, ambiguous lines held open, revisions (with cause and time),
and clarification opportunities (a HELD_OPEN read when a reply was due, graded against the label).

**The always-abstain result.** `score_reads` (`tests/test_utterance_labels.py`): a reader that never commits has 0%
false engagement, 0% missed bids (a miss needs a committed wrong read) and 100% of ambiguous lines held open. It
passes every gate in the sprint 2 plan's §5.5. **Recommendation for S2-4:** add a limit on abstention on clear
positives (I suggest at most 20%, a starting point), and count a HELD_OPEN read on a clear bid that got no reply by
the deadline as a miss.

**Gates still proposed (S2-4):** FP ≤ 5% on clear negatives; FN ≤ A0's interim rate; ≥ 70% held open on ambiguous
lines; the abstention limit above; p95 ≤ 1 ms CPU per update on a resolved clock; 0 model calls; exact replay;
journals and prompts byte-identical to main.

**What is ready for it:** the label shape, SB-15's six cases and its continuity control, the scorer, the isolation
tests. What is not: the corpus (SB-15 is a seed; strategy §7 asks for scenes in pairs differing in one evidence
family), the hypothesis contract 1.1, the rules file, and the layer itself.

## 6. Follow-ups, each proposed separately (none built beyond what §4 lists)

### 6.1 Inference: a matched scheduling test

- **Arms:** `stream` (the default, streamed) against `stream_guard` (new NPC generation held during Robot R's real
  decisions), interleaved, 10 runs each, SB-04 rendered with F3 + N3, the same seed and scripted visitors, a clean
  baseline (no `--allow-load`), the window focused.
- **Robot R:** fallback share against D-87's 10%, first content, content chunks before a timeout, completion by
  2/3/4/6 s with repairs, `other_busy_timeouts`.
- **The NPCs' cost:** their calls, timeouts, p95 against their deadlines (C2 6 s, C1 3 s), and stale replies.
- **Context:** frame p95 in and between Robot R's calls (now on the wall clock), unfocused share, GPU utilisation,
  other programs' memory.
- **Reading:** the guard is worth a default only if `default_change.eligible` holds (complete, unloaded, enough
  decisions, the run-resampled difference excludes zero) and the NPCs stay within their deadlines.
- **If it does not help:** the next lever is tokens per answer (`tail`, D-147) or a pre-emptive arm (cancel NPC
  generation in flight), which would be new code and a new decision.

### 6.2 Escort: what happens after arriving together

- **Condition (proposed, not built):** `--escort-arrival note`: when the escort rule ends ARRIVED, Robot R's next
  decisions carry one labelled line, "You have brought Visitor X to the chairs; that request is complete", until the
  visitor makes a new request or the conversation ends. A prompt change, so a named condition whose journals differ
  only under it.
- **Arms:** the natural escort, F3 + N3, current against the condition, 10 runs each, interleaved.
- **Scores:** arriving together (yes/no, time); final rest after arrival (from the poses); distance after arrival by
  source (CHOSEN against the rule's); renewed leading (ESCORT_START after arrival, and the follower's own distance);
  the first line after arrival kept as a time only.
- **Left open:** the cause. If the condition removes the CHOSEN distance, the cause was task state; if not, it is
  elsewhere (the pulse's survey, or the model's reading of a nearby person).

### 6.3 BET and movement: noticing, interpreting, authorizing, executing

| Stage | Who | Output | May it move the base? |
|---|---|---|---|
| Notice | FOCUS (salience only) | a reversible attention request, with expiry | no |
| Interpret | PRISM | a read with strength, expiry, what would resolve it | no |
| Convey | BET | advice: channel, intensity, timing (earliest, desired visible landmark, latest useful), expiry, cancel-if | no |
| Authorize | agent policy, then the host's action gate | accepted, modified, deferred, declined | the gate decides |
| Execute | host scheduler and body | actual channel, onset, first visible change, completion, refusal reason | the host only |

- **A neutral cue shows awareness, not agreement:** a listening light or a bounded glance, never a nod (which can read
  as yes), and never a base turn on a body whose head cannot turn.
- **The interface (proposed contract, 2d):** an advisory carries `event_id`, `revision`, observer-local target,
  reason code, suggested primitive, permitted channels, strength (D-10's categories), earliest, desired landmark and
  latest useful time (each with its clock), cancel conditions and evidence references. No joint angles or velocities
  cross it. The host answers ACCEPTED, MODIFIED, DEFERRED, DECLINED, CANCELLED or COMPLETED with the actual timing.
- **Times:** the five times stay (occurred, sensed, available, decided, executed). A sixth is added only for motion:
  the first visible change, from rendered frames or pose events, never from a socket receipt.
- **Measure apart:** time to the first visible response; time to useful content.
- **Retargeting from actual motion** (measured pose and velocity, bounded jerk and yaw rate, planted feet kept,
  wheels blending speed and curvature) is the host's and belongs to the rig track (S2-7, E-phases), not to BET.

### 6.4 Shared rhythm: an isolated marker bench

- **What:** a Python bench first, then a Godot marker (a light on a post), never a rigged hand in this step. Synthetic,
  timestamped partner onsets ("one, two, three") carry their occurred time.
- **Arms:** *reactive* (start the reveal when beat four is sensed) against *predictive* (schedule beat four from the
  median of accepted intervals: start = predicted landmark − the primitive's lead, submitted by start − a scheduling reserve; e.g. beat four at 1,500 ms, a 140 ms lead and a 40 ms reserve: submit by 1,320 ms, start at 1,360 ms, never at the submission deadline).
- **Sweep:** 80, 120 and 160 beats/min; jitter; tempo drift; a dropped onset; an unrelated voice; sensing at 10 and
  60 Hz; onsets timed by arrival against by occurrence (§3.9).
- **Scores, over all offered rounds:** mean signed error and p95 absolute error against the agreed target; offset
  against the partner's observed landmark; skipped and cancelled rounds with their reasons (a skipped hard round is
  counted, never dropped).
- **Fairness:** the private choice is fixed before the count and hidden from the partner, the observer's inference and
  the evaluator until scoring. A choice-specific tell before the landmark is scored (first motion, first
  choice-specific tell, first readable pose).
- **Cancel** on withdrawal, a missed scheduling deadline, lost lock, a channel conflict or a hazard; settle and offer a
  restart. No language-model call in the beat loop.
- **The gate:** a joint activity is a lease (one channel, one round, a window) granted through the action gate; the
  forecast moves timing inside the window only (§3.8).
- **Deferred:** games, dance, live motor changes, PRISM inferring that a game is on.

## 7. Not verified

- Nothing here ran with real models or on Windows. Every timing statement above about F3 + N3 is Codex's measurement
  (provisional, under load) or arithmetic on it.
- The frame fix is verified headless with frame stats on (cloud, Xvfb not used); a focused, rendered pair on the owner's
  PC is the S2C checklist's `frames_rendered`.
- The natural escort's new measures have only run with the fake model, which still stalls 4 m out (FN-22).
- The rhythm numbers in §3.9 are a scratch simulation, not a committed bench.

## 8. Checks

See the PR. `uv run python tools/check.py --require-godot`, and the default journals and prompts compared with main.

## 9. Decisions for the owner

| # | Decision | Recommendation | If it waits |
|---|---|---|---|
| D-183 to D-186 | This branch's fixes (reporting, measurement, escort measures, the evaluator's three facts) | Approve | The S2C checklist still runs; its numbers carry no approved meaning |
| S2-3 | The 2b conditions (streaming, `npc_none`, the probe, GPU sampling) and the new `stream_guard` arm | **APPROVED** (owner, 2026-12-19, measurement only); run on the PC, see §10 | — |
| S2-4 | PRISM Q-A in shadow: the hypothesis contract 1.1, rules, the label shape of D-186, §5.5's gates **plus an abstention limit on clear positives** (20% suggested), TO_GROUP kept evaluator-only | Approve with the abstention limit | PRISM stays unbuilt; 2c is evaluator work only |
| S2-6 | BET-ACK as a named condition, with §6.3's split: a neutral notice cue that never steers the base or implies agreement | Approve the condition; the advisory contract when its PR is ready | 2d waits |
| New: escort | `--escort-arrival note` as a named condition (§6.2) | Approve building it as a condition | the later movement stays unexplained |
| New: rhythm | The marker bench (§6.4), Python first, no rig | Approve, after S2-4 | nothing blocks; it waits |
| Earlier | D-137 to D-182 as recorded | unchanged | unchanged |

## 10. The Sprint 2c Windows review (2026-12-20)

Codex ran the S2C checklist on `847ff4b` ([S2c_review/](S2c_review/SOMA_S2c_Windows_Review.md)): the full check passed;
the focused SB-04 failed only on record validation; the natural escort passed its input and integrity checks; the
scheduling batch ran (10 runs per arm, both arms NOT_MET_CENSORED, provisional under load). **S2-3 is approved for
measurement** (including `stream_guard`). The guard stays off.

### 10.1 Reproduced and fixed

| Finding | Reproduced here | Fix |
|---|---|---|
| All 742 context-bearing real records fail `context.tokenizer`, plus a second whole-context message | yes, offline with the review's probe (focal, NPC, fallback and long names all refused) | the field's own grammar, the producer within it, old names readable, one diagnostic per field (D-187, FN-27) |
| — (found while validating a smoke batch) | `SIMGPU` records fail the provider enum | `SIMGPU` added (D-187, FN-28) |
| A reader with no ambiguous output, or no output, passes | yes (probe matrix) | reads frozen at the reply deadline; MISSING, LATE, MALFORMED earn nothing; coverage gate; denominators; A0 required (D-188) |
| A call wholly outside the frames reads as available | yes | per-side status, overlap, ≥ 100 frames per bin, focus, one warm-up cut; `comparable` (D-189) |
| A clear regression is eligible for a default | yes (+25 points, eligible) | `direction`; promotion only when BETTER, D-87 met, no NPC tier censored (D-189) |
| C1's p95 printed beside 40% timeouts | yes (by reading) | every tier censored on raw counts in every table (D-189) |
| The focused item was not labelled provisional at 3,192 MiB | yes | every timing row records its load; PROVISIONAL above 1,024 MiB or unknown (D-189) |
| The control always ran first | yes | `--counterbalance` (D-189) |
| The first later move crossed the escort's end | (needs the PC's run) | each later move tied to its decision; `crossed_completion` (D-190) |

### 10.2 Where I differ

- **The separator control is not the fix.** Replacing `@` with `:` cleared the errors, but it would merge the model id and its
  revision into one token, so a model id containing `:` could no longer be read back. The fix keeps `@`, with a grammar
  only for this field. The review's probe now reports that control as refused, on purpose.
- **A 120-token budget is probably not enough to test.** In the scheduling batch, Robot R's timed-out calls had about
  110 content chunks at the deadline, after a first content at about 650 ms: about 33 chunks per second under load. A
  120-token cap then ends near 4.3 s, still past the deadline, so 200 against 120 could show nothing even if budgets
  matter. I added `budget_90` (ending near 3.4 s) and recommend 200 against 90. This is arithmetic on the review's
  medians, not a measurement.
- **The guard moved cost; it did not remove it.** Robot R's fallbacks went from 12.7% to 10.3%, with an interval of −7.2
  to +2.9 points. Its overlap with the other server fell from 48% to 28%. But C1's timeouts went from 9.7% to 40%, with a
  901 ms median queue. All 35 of Robot R's timeouts had content, with a median of 110 to 128 chunks. The time is going on
  generation length, not admission, which agrees with Codex. The budget comparison is the next lever, before any
  scheduling change.
- **Coverage at 100%** is the strict reading of "absence earns nothing". In shadow, a read costs no model call, so
  anything short of full coverage is a fault, not a choice. If the owner wants a tolerance, it belongs in S2-4 and must
  be counted against the reader.

### 10.3 What Robot R could have known (a requirement for PRISM, from the review's SB-15 counterfactual)

Changing only the hidden recipient of a line changed none of Robot R's 539 observation payloads and none of its 13
prompts: the input isolation holds. Changing the speaker's turn changed 82 payloads, through ECHO's level and onset
sharpness only (no facing measurement exists). So:

- equivalent observations with equivalent history must give equivalent reads, whatever the evaluator knows;
- held-out scenes must vary voice level, range and orientation independently, so a loudness shortcut cannot pass;
- observation ids stay out of PRISM's features.

These are acceptance tests for S2-4, alongside D-188's scorer, frozen before any rule is tuned. The review's script
(`S2c_review/S2c_SB15_Matched_Pair.py`) is the starting point.

### 10.4 The escort: two conditions, proposed, not built

- **Completion note:** a line in Robot R's next decisions after it reaches the place it was asked to go: "you reached
  the place they asked for". The follower's arrival is stated only if Robot R's own senses place them there. Record
  whether each prompt received the note.
- **Recheck at dispatch:** the task revision is recorded at the decision's snapshot and again at dispatch. A move decided
  before completion and dispatched after it is logged as stale, and not refused at first. Independent goals and urgent
  actions are never touched.
- **Arms:** note, recheck, both, and the control, 10 natural escorts each, counterbalanced.
- **Report for every assigned run:**
  - exposure: whether completion occurred, by the rule or by agent-visible progress; arriving together is evaluator
    truth and stays out of prompts;
  - D-190's crossing moves and moves after completion;
  - final rest and distance by source.

  A run with no exposure cannot settle anything.
- In the review's run, the move decided at 39.7 s crossed the rule's end. Only the recheck could have caught it.

### 10.5 Decisions for the owner (replaces §9 for what changed)

| # | Decision | Recommendation | If it waits |
|---|---|---|---|
| D-183 to D-190 | The fixes and measures of both review rounds | Approve | The recheck still runs; the numbers carry no approved meaning |
| S2-4 | PRISM Q-A in shadow, scored by D-188 (coverage 100%, FE ≤ 5%, abstention ≤ 20%, ambiguous held open ≥ 70%, effective miss ≤ A0's, ≥ 10 lines per group), with §10.3's equivalence tests frozen first | Approve | PRISM stays unbuilt |
| Budget | `budget_200` against `budget_90`, 10 runs each, counterbalanced, clean baseline | Approve as measurement | the generation-length question stays open |
| Escort | §10.4's two conditions | Approve building them as named conditions | later moves stay unexplained |
| S2-6 | BET-ACK as a neutral notice cue (light or bounded glance, base still) | Approve the condition | 2d waits |
| VIS | the Director VIS study (`S2c_review/SOMA_HORIZON_VIS_Prototype.html`) as a parallel viewer track; its opacity and FX controls never touch Robot R's cues and are off for timing baselines | Note only | nothing blocks |

## 11. The S2c2 Windows recheck (2026-12-20)

PR #66 merged as `d419b79`. Codex's recheck ([S2c2_review/](S2c2_review/SOMA_S2c2_Windows_VIS_Review.md)) passed all
four automated items:
- the full suite;
- 22 of 22 earlier runs, now valid (792 decisions, 742 prompts, 66,840 journal lines);
- the focused SB-04, provisional at about 3.2 GB of other GPU use;
- the natural escort.

No approvals were granted.

### 11.1 Reproduced and fixed (D-191 to D-193)

| Finding | Here | Fix |
|---|---|---|
| A revision stamped before the line, or unstamped, got full credit; a string or null timestamp crashed | reproduced (the review's edges) | validated revisions on the evidence clock, PREMATURE and MALFORMED with reasons (D-191) |
| Ten copies of one line passed | reproduced | one opportunity per (run, observer, event); scenes counted; FE upper bound (D-191) |
| A bare A0 rate was accepted | by reading | `matched_baseline`; unmatched is INCONCLUSIVE (D-191) |
| A loaded control let a candidate be promoted | reproduced | the control checked too (D-192) |
| A journal-only folder validated; a glob could not say how many runs were meant | reproduced | `--require-records`, `--expect N` (D-192) |
| Two moves counted "after" where one was decided after | reproduced | BEFORE / CROSSING / AFTER / UNLINKED with three times; `escort_report.py` (D-193) |

### 11.2 Where Codex corrected me

- **The 90-token budget arithmetic was weak.** I estimated from chunks per second, but chunks are not tokens: the server
  reported six more tokens than chunks on every valid control call. Codex's historical lengths are the better guide.
  - 72 of 131 valid calls used more than 90 server tokens.
  - Of the 82 valid answers to addressed speech, 39 used more than 90 and 14 more than 120.

  200 against 90 is therefore a stress test that will cut about half of those answers. It must be read on useful,
  complete replies, not latency. If 90 loses substance, measure 120 as the middle. Blind ratings (`rate_batch.py`,
  D-129) belong in it.
- **The blind BET-ACK test and the VIS comprehension test must be separate studies.** I had suggested one study could
  serve both. It cannot: an overlay that shows what Robot R heard gives away whether it noticed. Run the clean-footage
  BET-ACK ratings first and lock them, then the VIS test with fresh raters or counterbalanced clips. The same recordings
  can serve both.

### 11.3 Escort: the pattern repeats

| Natural escort | Together | Rule ended | First later move: evidence → dispatched → executed | Path after |
|---|---:|---:|---|---:|
| Earlier run | 38.9 s | 40.3 s | 39.7 → 41.4 → 41.5 s (PULSE_REVIEW) | 21.06 m |
| Recheck | 39.4 s | 40.7 s | 40.1 → 42.0 → 42.1 s (PULSE_REVIEW) | 2.37 m |

In both runs the first later move was decided 600 ms before completion and dispatched after it. The distances differ
by a factor of nine with no intervention running, so path length alone cannot judge a fix. The proposal (§10.4) stands:
the completion note and the dispatch recheck as separate named conditions, the recheck logging only at first. Its first
use is to measure exposure: how often a move would have been flagged.

### 11.4 Frames by server (a reason to stratify, not a regression)

| Frames, split by which server had a call open | Frames | p95 ms |
|---|---:|---:|
| Neither | 2,804 | 17.84 |
| Robot R only | 1,442 | 18.16 |
| NPC only | 279 | 31.04 |
| Both | 581 | 31.47 |

These are from the recheck's focused SB-04. The slow frames sit where an NPC call is open, though the windows include
queue time and overlap does not prove simultaneous GPU work. `render.frames_beside_calls.by_server` now gives this split in every rendered run's summary (D-193).

### 11.5 VIS-0

Planned separately ([VIS0_PLAN.md](VIS0_PLAN.md), its own PR). Replay only, no live writer, no GPU cost in model runs.

### 11.6 Decisions for the owner

| # | Decision | Recommendation | If it waits |
|---|---|---|---|
| D-183 to D-193 | The fixes and measures of the three review rounds | Approve | The numbers carry no approved meaning |
| S2-4 | PRISM Q-A in shadow, scored by D-191: coverage 100%, FE ≤ 5% with its upper bound, abstention ≤ 20%, ambiguous held open ≥ 70%, effective miss ≤ a matched A0, ≥ 10 unique lines and 3 scenes per group, the equivalence tests frozen first | Approve | PRISM stays unbuilt |
| Budget | `budget_200` against `budget_90`, 10 runs each, counterbalanced, clean baseline, read on useful replies with blind ratings; 120 as a follow-up if 90 loses substance | Approve, measurement only | Answer length stays unmeasured as a lever |
| Escort | Completion note, and a dispatch recheck that only logs at first, as separate named conditions | Approve building them | The later moves stay unexplained |
| S2-6 | BET-ACK neutral notice cue; blind clean-footage ratings locked before any VIS study | Approve the condition | 2d waits |
| VIS-0 | The replay-only plan in VIS0_PLAN.md | Approve the plan | It waits; nothing else depends on it |
| GPU guard | Stays off | — | — |

## 12. The S2c3 Windows review (2026-12-20)

Codex ran the four selected recheck items on #67's head: all four passed.
- 22 + 2 real runs: 0 problems; every journal, prompt file and decision file matched its local copy by SHA-256.
- The natural escort re-read: one move crossing, one after.

The budget comparison, ratings and approvals were not run. The GPU baseline was 3,605 MiB.

**FN-29.** The VIS-0 plan (#68) landed on the fixes branch, not on main. It is recovered onto main by its own PR,
[#69](https://github.com/DoctorWomp/SOMA_CODEC/pull/69), with the review's plan amendments (VIS0_PLAN §11). From now on,
draft PRs open against main (CLAUDE.md).

### 12.1 Changed in this round (reproduced first with the review's probe)

| Finding | Fix |
|---|---|
| The labels carried only emission time, so a revision 1 ms after emission read as READ before any packet reached the observer | `available_ms` from the observer's first delivered packet; NO_EVIDENCE without one; both boundaries tested (D-191 amended) |
| A reader missing a clear positive passed against an empty or malformed A0 | Each A0 opportunity needs a valid record (a read, or a verified absence through the deadline); otherwise A0_INCOMPLETE (D-191 amended) |
| 59 runs of one script counted as 59 scenes | Explicit scene and run keys, no fallback (D-191 amended) |
| The budget item ran by default | `opt_in` items; `G5_S2C_BUDGET.yaml` is its own checklist; the recheck selects four items (D-192 amended) |
| One folder named twice passed `--expect 2` | Each canonical folder counted once (D-192 amended) |
| `rate_batch.py` named each run after its window closed | The key is printed only once the whole batch is locked (D-192 amended) |

### 12.2 Unchanged by design (proposals awaiting the owner, not built)

- **Escort:** the completion note, and a pre-dispatch check that only logs, as two separate named conditions. The
  logging condition records:
  - whether the escort state changed between the decision's snapshot and dispatch;
  - whether the move depended on that escort;
  - whether a fresh request superseded it.

  The current action is kept until a review shows a reason to intervene. Valid travel after a new request is
  preserved.
- **Budget:** 200 against 90, opt-in (`G5_S2C_BUDGET.yaml`). It is read on useful, complete replies, with end-to-end time
  from each bid to its reply and missing replies reported. Completeness and usefulness are rated blind. There is no
  automatic promotion.
- **S2-6:** the neutral cue, first with the base stationary or continuing its route. Blind clean-footage judgements are
  locked before any VIS study.
- **PRISM:** shadow only, built after S2-4 is approved, against these frozen tests. Evaluator labels never reach the
  reader.

### 12.3 Owner approvals still open (none implied by any review)

D-183 to D-194; S2-4; the budget comparison; the escort conditions; S2-6; the VIS-0 plan. S2-3 (measurement) is the only
sprint-2 approval since S2-1, S2-2, S2-5 and S2-8. The GPU guard stays off.

## 13. The S2c4 Windows review (2026-12-21)

Codex ran the S2C4 recheck on #70's head (`1895b86`): all four automatic items passed.
- Archive join: 24 runs, 322 of 322 lines carried the packet time; 0 premature reads were accepted.
- One folder named twice counted once.
- The S2C3 recheck selected only its four items.

Codex recommended merging #69 and #70, and both are merged (`459cd1e`, `a4644da`). On main at `a4644da`:
- the four VIS-0 files and D-194 (PROPOSED) are present;
- the D-191 and D-192 amendments are present;
- `G5_S2C3_RECHECK.yaml` holds check, old_runs, recheck_runs, escort_reread and approve;
- `G5_S2C_BUDGET.yaml` is opt-in.

### 13.1 Changed in this round (reproduced first on `a4644da` with the review's `S2c4_Controls.py`)

The review proposed bundling these with the first PRISM PR. They are fixed now, in their own PR against main, because
they are defects in code already on main and need no S2-4 approval. Their recheck is pure Python
(`G5_S2C5_RECHECK.yaml`) and can be folded into the next Windows cycle.

| Finding | Fix |
|---|---|
| `matched_baseline` bound ids, not windows: an A0 computed on clocks shifted 100 ms later matched the candidate's ids and passed | Each A0 record carries its opportunity's evidence window (run, scene, observer, event, emission, availability, absolute deadline) with its status. A different window is A0_WINDOWS_DIFFER: no comparison, and independent failures still stand. Completeness is recomputed from the per-opportunity evidence. Scorer `reads_v5` (D-191 amended) |
| One missing run key among valid rows raised TypeError while sorting | Keys are validated before anything is sorted, and the sort is total over mixed and missing ids. A missing run or observer is invalid input: INCONCLUSIVE with RUN_KEY_MISSING / OBSERVER_KEY_MISSING, never PASS or FAIL (D-191 amended) |
| A failed window or a batch with no ratings printed the key and exited 0 | The batch is final only when every planned run has all of Robot R's lines rated or was skipped explicitly (`--skip N`). Until then the key, the folder names and the comparison command are withheld, and the exit code is 1. Missing ratings are counted apart from skipped runs. The shuffle is kept beside the runs, so a retry reopens only the unfinished runs under the same labels (D-192 amended) |
| The VIS-0 fixture had no yaw at 11.6 s | The review's pose samples are committed as `tests/fixtures/vis/vis0_pose_controls.json`, checked against the recorded case (VIS0_PLAN §12) |

The old S2c2 edge probe's rows carry no run key, so they are now INCONCLUSIVE (invalid input) where they were FAIL.
The same defects on keyed rows still FAIL in `tests/test_utterance_labels.py`.

### 13.2 Unchanged by design

- PRISM Q-A is still not built (S2-4 awaits the owner). When it is approved, its first PR freezes §10.3's equivalence
  cases before any tuning. A0 and the candidate get the same evidence windows. The PR reports replayable successes,
  wrong commitments, misses, abstentions and genuine ambiguities alongside coverage. There are no live prompt, wake,
  action or motion changes, and evaluator labels never reach the reader.
- VIS-0 is still a plan (D-194), replay only.
- The budget study is not launched. The escort options and S2-6 remain separate decisions.

### 13.3 Owner approvals still open

Unchanged from §12.3: D-183 to D-194; S2-4; the budget comparison; the escort conditions; S2-6; the VIS-0 plan. The
GPU guard stays off.

## 14. The S2c5 Windows review (2026-12-21)

Codex held the merge.
- The S2C4 controls passed on #71.
- The full Windows check failed once in SB12_p3 (the tester reveal at 30.133 s had no reply addressed to Visitor X),
  and four isolated repeats passed.
- GitHub's repeated load step failed the guided rear cue's geometry. That step also fails on main `a4644da`.

### 14.1 Changed on #71 (reproduced first with the review's `S2c5_Controls.py`)

| Finding | Fix |
|---|---|
| Changing only A0's cached miss from 0 to 0.1 let a weaker reader pass; removing it raised KeyError | A0's miss is recomputed from its per-opportunity evidence; a missing, non-numeric or different summary is A0_INCONSISTENT. Scorer `reads_v6` (D-191 amended) |
| A row without an event id raised KeyError while grouping | EVENT_KEY_MISSING, INCONCLUSIVE; keys are checked on every scored row (D-191 amended) |
| A revealed rating batch accepted `--skip 1` | Refused with exit 2 once the key was shown; the batch file is unchanged (D-192 amended) |

The output of the review's controls now equals the reviewer's `S2c5_patch_results.json`
(`tests/test_s2a_review_probes.py`). The optional patch was read but not applied; #71 makes its own version of the
same three changes. The difference: `opportunity` keeps an id's type and flags a missing one, where the patch turned
every non-string id into None.

### 14.2 In its own PR against main (#72, D-195, FN-30)

The guided cue is judged on the controller's firing tick, not on sampled packets: the controller records the geometry
it fired on, and the evaluator recomputes the predicates exactly and ties them to the step, the tick and the line. A
failed SB12_p3 keeps a typed diagnostic in `runs/_check_failures/`. **Merge #72 first.** #71 then takes main, because
#71's CI runs the same repeated load step.

### 14.3 Unchanged

PRISM is not built (S2-4). When it is approved, its first shadow reader uses the existing equivalence fixtures, labels
only what the observer could know, and shows its first errors on held-out scenes before any tuning. It stays out of
prompts, movement and live decisions, independent of the SB12 repair. VIS-0 stays replay-only, the budget study
opt-in, and the GPU guard off.

### 14.4 Owner approvals still open

D-183 to D-195; S2-4; the budget comparison; the escort conditions; S2-6; the VIS-0 plan.

