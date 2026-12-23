# G5 sprint 2 plan: close validation, diagnose the bottleneck, PRISM in shadow, an embodiment track

**Status:** PROPOSED (2026-12-19). **Sprint 2a approved by the owner (2026-12-19), with S2-1, S2-2, S2-5 and S2-8**; the owner's clarifications are in §10. Everything else waits for the owner.
**Inputs:** the G5b2 independent Windows review ([G5b2_review/](G5b2_review/SOMA_G5b2_Independent_Review.md), with its `G5b2_Edge_Check.py`), main at `57d0a06` (PR #59 and the reference sheets of PR #60), [HORIZON_BUILD_STRATEGY.md](../HORIZON_BUILD_STRATEGY.md) §6 (PRISM v0), [RIG_PLAN.md](RIG_PLAN.md) (D-54), [ART_DIRECTION.md](../ART_DIRECTION.md).

## 1. Assessment of the review

The review is sound, and its central recommendation is right: proceed with offline PRISM work and rig planning, and keep live defaults unchanged. I reproduced every finding I could reproduce in the cloud. Two of its readings I would correct:

- **The SB-04 possession loss is most likely a shutdown and transport problem, not a simulation fault.** I could not reproduce it in the cloud (below), but the code shows a plausible mechanism.
- **The D-87 timing table cannot separate the two arms.** The review says so itself; the plan has to act on it (§4).

### 1.1 Reproduced (on main `57d0a06`, cloud, Godot 4.7.2)

`G5b2_Edge_Check.py`, as handed over, flags **5 unexpected results**: exactly the review's list.

| # | Case | Result today | Expected | Kind of defect |
|---|---|---|---|---|
| 1 | An observer with no packets for the whole run | integrity `valid` | invalid | **Instrumentation**: integrity compares sent against received, never against what should have been sent |
| 2 | World and receiver both silent after 44.6 s of 90 s | `valid` | invalid | Instrumentation (the same cause) |
| 3 | A raw `move` + `stop` script with an extra utterance | input `valid`, 0 unplanned | invalid | **Instrumentation**: any `move` step turns the unplanned-control check off for the whole script (`stimulus.py`, a blanket exemption I added because raw `move` resends MOVE_TO) |
| 4 | `stop` with no YIELD and the body still moving | input `valid` | invalid | Instrumentation: a `stop` step is marked PASS without looking at the journal |
| 5 | 898 CPU samples, all 0, with elapsed p95 161 µs | `RESOLVED` | INCONCLUSIVE | Instrumentation: my D-170 rule required at least one non-zero sample before suspecting the clock |

Also confirmed by reading the code:

- **Checklist defect (mine).** `participant.stimuli.holds` is an integer; the step 3 one-liner in `G5b2_OWNER_CHECKLIST.md` calls `len()` on it and raises. The review's `st.get('holds', 0)` is the fix.
- **Fixture defect (mine).** `sb12_follow_over_here.jsonl`:
  - The visitor says "Thanks, bye!" at 21 s, which ends the interaction (FN-1, CONTOUR's boundary) whatever Robot R is doing.
  - Its last follow step is at 13 s.
  - With F3 the first executed MOVE_TO came at 50 to 80 s (both reviews). So the cue's 30 s window (6 to 36 s) could not open, and the review's three INCONCLUSIVE results were guaranteed by the fixture, not by the model. The checker reported this honestly; the fixture still made the test useless.
- **Viewer presentation.** The age label is drawn in a fixed 228 px box at 9 px. "decision at 182.2 s, shown 3.9 s old" fits at 1x but not with UI scaling at 1080p. The review saw the suffix clipped; I have no 1080p screenshot to confirm the exact width.

### 1.2 Not reproduced, and what I think it is

**SB-04 possession: the last 11 of 900 packets for two participants missing at 89 s (first Windows suite run, with rendered trials running alongside).** Here, two LIVE possession runs under 8 busy processes on 4 cores were both valid (900 delivered, 0 missing beyond the head grace). What the code shows:

- `main.gd` `_on_scenario_finished` calls `world.end_run()` and then `get_tree().quit(0)` in the same frame. The link is not drained: no closing message, no acknowledgement. Frames still queued in the WebSocket send buffer are lost when the process exits.
- An 11-packet gap means the sidecar was about 1.1 s behind the world when the world quit. Under concurrent rendering a 1.1 s backlog is plausible, but **nothing measures it today**: the journal stamps a packet "delivered" when Godot queues it, not when Python reads it.

So this is an **instrumentation and shutdown defect**, with a possible **real** effect behind it: if the sidecar runs 1 s behind under load, agents decide on 1 s-old packets. That matters more than the 11 packets. Remediation R1 adds a drain handshake and measures packet age at receipt. The verdict waits for that measurement on the owner's PC.

### 1.3 Where I disagree, or would add

1. **"Timing remains provisional because initial GPU usage exceeded the requested baseline."** Agreed. But the bigger problem is **statistical**:
   - Three runs per arm give about 41 to 54 decisions. A 95% interval on a 36% share is roughly ±13 points.
   - The arms (36%, 35%, 37%) are indistinguishable, and so would be any effect under about 15 points.
   - A p95 of 4,000 to 4,004 ms is not a latency measurement: with over a third of decisions timing out, the 95th percentile **is** the deadline (censored data).
   - **Proposal:** stop reporting p95 for runs where more than 5% time out. Report the share completed by each deadline, and latency of completed calls only. Do not make default decisions on fewer than about 150 decisions per arm (§4.4).
2. **"Fewer timeouts did not translate into fewer eligible fallbacks."** True, and expected. The 120-token cap converts some timeouts into truncations (3 lost to the cap, 12 timeouts, against 19 timeouts at 200). The cap only shortens generation. If the delay is mostly waiting for the GPU while the NPC server runs (85 to 90% overlap of timed-out time), the cap cannot help. This supports the review's own next step.
3. **The regression since G3 deserves the first question, not the last.** D-87's approved target is p95 under 4 s with fallback decisions at most **5% for Robot R alone** and at most **10% with an NPC model**. G3 met it with F3 + N3 (a measured 8% fallback, p95 3,941 ms). G4d measured 21% timeouts with two model-driven NPCs; this review measured 36% fallback under load. Something changed between them:
   - model-driven NPCs (more inference);
   - prompt growth;
   - other applications' VRAM;
   - Windows scheduling.
   §4 is built to separate these before anyone tunes.
4. **The participant probe result (2.957 of 3 m) is a pass, not a shortfall.** The 3 m target is a goal point; the walker stops within its arrival radius. Same distance headless and windowed is the invariant that matters.
5. **The first AO trial's takeover** shows D-166 working: someone touched the window, the run was marked, and it was excluded. Worth keeping in the next checklist as an explicit "do not touch" step, which automated execution (§7) removes.

## 2. Required remediation (sprint 2a, short, blocks nothing else except as noted)

| # | What | Kind | Acceptance |
|---|---|---|---|
| R1 | **Integrity v2.** Expected coverage per agent: from its first expected packet (join time, head grace) to RUN_ENDED, the world must have delivered one every sense period. Each received packet carries the world's send wall time, so the sidecar records **packet age at receipt** (p50, p95, max). At the end the world sends `world.run_ended` with its last sequence number and waits up to 5 s for the sidecar's ack before quitting. Intentional pauses (possession, join-at, a removed body) are declared windows, not gaps. | Instrumentation, shutdown | The review's four integrity cases give the expected answers. A killed sender and a killed receiver are both caught. SB-04 possession under load ends with 0 missing or a named transport backlog. Packet-age p95 reported. |
| R2 | **Stimulus v3.** Raw `move` steps claim only the MOVE_TOs inside their own move-to-stop window; the blanket exemption goes. `stop` checks that a YIELD was journaled and that displacement stops within 0.5 s. | Instrumentation | The review's three stimulus cases; existing fixtures still valid. |
| R3 | **CPU clock classification.** Calibrate the thread clock's effective granularity at start (spin until `thread_time_ns` changes, several times), record it, and classify against that, not the nominal unit. All-zero CPU samples with non-zero elapsed time are INCONCLUSIVE. | Instrumentation | The review's all-zero and one-tick cases are INCONCLUSIVE. Linux stays RESOLVED. On Windows the calibration reads about 15.6 ms. |
| R4 | **Split the escort into two scenarios** (fixture defect). **SB12_escort_natural** measures whether Robot R starts to lead on its own and when; continuity is not judged there. **SB12_escort_guided** guarantees the opportunity: Robot R's body follows a declared route from 8 s (a journaled scenario script, §9 decision S2-2); Visitor X follows while it moves; the cue fires on the existing evidence rule; the goodbye waits until 10 s after the cue (or the cue's timeout). Continuity's retention and clearing are judged only in the guided scenario. | Fixture | Guided: the cue is said in at least 9 of 10 seeds with the fake model. A0 off: words in exactly 1 prompt. A0 partner: kept only while eligible, cleared at the boundary. Natural: reports a lead time or "never led", never PASS/FAIL. |
| R5 | **Checklist and viewer.** `st.get('holds', 0)`. The age label becomes "t=182.2 s · 3.9 s old", sized from the lane width and font scale. A Godot test checks it fits at 1920x1080 with UI scale 1 and 1.25. | Presentation | The Godot test; a 1080p screenshot in the review package. |
| R6 | **The review's edge check in the suite**, as handed over, like the G5b probes. | Test | `tests/test_g5b2_review_probes.py` exits 0. |

R1 and R2 are the only items that block PRISM (§5): PRISM's shadow metrics are only as good as the coverage and stimulus checks under them. Before shipping them I will reproduce each as a failing test first (CLAUDE.md "Bug fixes").

## 3. What blocks PRISM, and what runs alongside

| Item | Blocks PRISM v0 (shadow, Q-A)? | Why |
|---|---|---|
| R1 integrity v2, R2 stimulus v3 | **Yes**, briefly | PRISM's scores are computed per run; a silent observer or a phantom scripted step would corrupt the labels and the counts |
| R3 clock, R5 checklist and viewer | No | Reporting only |
| R4 escort split | No for Q-A; yes for any continuity verdict | Q-A uses its own labelled fixtures |
| Inference diagnosis (§4) | **No** | PRISM v0 is CPU rules and makes no model call; its shadow runs use the fake model and stepped mode |
| Embodiment track (§6) | No | Gestures enter PRISM later as Q-G (§6.4) |
| Owner approvals of D-137 to D-170 | Partly | PRISM builds on the A0 arm (D-137 to D-141) and TRAIL (D-156). It can be built in shadow on PROPOSED decisions, but nothing PRISM produces may reach a prompt until those are approved. |

## 4. The inference bottleneck: diagnose before compensating (sprint 2b, measurement only)

**Rule for this sprint:** no default changes, and no new compensations (caps, guards, deadline changes) in the default arm. Every condition below is named, opt-in and journaled with the run.

### 4.1 Instrumentation to add

| Measure | How | Notes |
|---|---|---|
| Time to first token, prefill vs generation | A streaming client for llama-server (`stream: true`). The first content chunk gives TTFT; the final chunk carries `timings` (`prompt_ms`, `predicted_ms`, `cache_n`) | A named condition at first (`--model-stream on`). Prompts and answers stay byte-identical. Only transport changes. |
| Tokens generated before cancellation | Count streamed tokens up to the deadline; on cancel also read the slot's `n_decoded` from `/slots` | Today a timed-out call has no token count, which is exactly the review's gap |
| Queue time, model time, server overlap | Already recorded (G3f); also report per call whether the other server was in prefill or in generation | Prefill of the 12B model is compute-bound and is hurt most by a concurrent NPC prefill |
| GPU utilisation and memory | NVML or `nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv -lms 100`, sampled into `gpu_samples.jsonl` per run | Also the Windows shared-memory (sysmem fallback) counter, if NVML exposes it, so VRAM spill is seen, not guessed |
| Packet age at receipt | From R1 | A late sidecar makes every decision start late |
| Deadline outcome per trigger category | Group decisions by trigger (addressed speech, partner left, ambient, glance, timer) | §4.3 |

### 4.2 Experiments, in order

Each is a batch with planned run ids, at least 10 runs per arm (about 150 Robot R decisions), on a clean GPU baseline (≤ 1 GB used before start, checked automatically, otherwise BLOCKED). Results are reported as completion share by deadline, with intervals.

| # | Question | Arms | What it settles |
|---|---|---|---|
| X1 | How fast is Robot R with no contention? | `bakeoff.py offline` on the prompts these runs actually sent (replayed), F3 alone | TTFT, prefill and generation per prompt: the floor |
| X2 | How much do NPCs cost Robot R? | SB-04 rendered: NPCs model-driven (default) vs Demo-policy NPCs (no NPC inference) | Contention, directly. If the fallback share falls to within D-87's 10% (G3 measured 8%), the bottleneck is shared-GPU scheduling, not Robot R's prompt |
| X3 | Does the load the review saw matter? | X2's default arm with a clean baseline vs with about 3 GB of other GPU memory held (a scripted allocator, not "whatever is open") | Memory pressure and spill |
| X4 | What deadline would each category need? | One measurement-only arm with Robot R's deadline lifted to 12 s (the world never waits longer than its own pulse rules allow; journaled as `deadline_probe`) | The uncensored latency distribution, from which completion at 2, 3, 4, 6 and 8 s is read per trigger category |
| X5 | Rendering's share | X2's default arm, headless vs rendered at 1080p | The render tax on inference (ART_DIRECTION §7) |

### 4.3 The four-second deadline

One deadline for all decisions (D-63) was a simplification. The evidence to collect in X4 is per category:

- **Addressed speech** needs a socially timely *acknowledgement* (hundreds of milliseconds) but can take longer for *content*.
- **Partner left** and **ambient** decisions rarely need speech at all.

A proposal for per-category deadlines comes only after X4. It goes together with §4.5, because a fast acknowledgement changes what "too late" means.

### 4.4 Reporting rules (proposed, decision S2-5)

- p95 latency is reported only when at most 5% of decisions timed out. Otherwise report the completion share by deadline, and the latency of completed calls separately.
- A default change needs at least 150 eligible decisions per arm, with a 95% interval on the difference that excludes zero. Every run in the batch must pass integrity v2.
- **Intervals account for correlation within a run** (owner, 2026-12-19). Decisions in one run share a GPU state, a conversation and a load, so they are not independent. The unit of resampling is the run: a cluster bootstrap over runs (resample whole runs, with replacement, 2,000 times) for shares and differences. Results report the number of runs and decisions and the design effect, so a batch of a few long runs is not mistaken for many independent trials. With fewer than 5 runs per arm the interval is reported as INCONCLUSIVE.

### 4.5 Latency as part of BET (your first point)

This is the right frame, and RANGE already has half of it: the pulse protocol's glance (FN-2, D-61) turns the head within 0.5 s of an onset, with no model call. The proposal:

- **BET-ACK**, a named condition. On an onset that is probably for Robot R (AO: the packet says so; A0: PRISM's LEAN or COMMIT on `TO_ME`), the host-side rule layer, not the model, does the following within 300 to 600 ms:
  - orients the head (and then the body if needed);
  - sets the Beacon to "listening";
  - after a brief pause, nods (rig step A already has NOD).
- The model's content follows when it is ready. If the model times out, the acknowledgement has already happened and a short holding line ("One moment") can follow. The holding line is BET's rule, not a new model call.
- **Measures:**
  - time to first observable response vs time to content;
  - share of bids acknowledged before 1 s;
  - your ratings (D-129) of perceived responsiveness, with and without BET-ACK, blind.
- This is a research question in its own right: computational latency vs perceived social latency. It should not be read as a patch for slow inference, so it is measured alongside §4, not instead of it.

## 5. G5d: PRISM in shadow (sprint 2c)

### 5.1 Scope

PRISM v0 Q-A, "who is this line for?", exactly as HORIZON_BUILD_STRATEGY §6 specifies, in **shadow**:

- one PRISM observer per agent, beside the existing lanes;
- recorded in each decision's cut and replayed from the journal;
- drawn on the L6 lane;
- **never in a prompt**, with live behaviour unchanged and journals and prompts byte-identical to main.

### 5.2 Built on

| Already there | Used for |
|---|---|
| A0 packets (no addressee; voice features; speech start and end) | The evidence |
| ECHO (voice, timing, direction), WAKE and CONTOUR (bodies, groups, audience), TRAIL's dialogue lane (names, handles, questions just asked) | PRISM's four evidence families |
| Evaluator truth (`addressee_id`, scenario labels) | Grading only, never an input |
| D-62 replay and parity | Replayed PRISM output must match the live output exactly |

### 5.3 New

- `contracts/hypothesis.schema.json` 1.1 (additive, §6.4 of the strategy): `question_id`, `candidate`, `contradicting_evidence`, `evidence_time_ms`, `revises_hypothesis_id`, `revision_cause`, `coverage`.
- `configs/horizon/prism_rules_v0.yaml`: versioned rules, one family each, a bounded weight, a lifetime (decay), checked by `validate_configs.py`.
- **Evaluator labels per utterance** (`configs/labels/*.yaml`, evaluator-only): intended recipient, bystanders, and a third class, **genuinely ambiguous**. Without that class, PRISM is punished for holding open exactly when it should.
- **An offline fixture corpus.** Synthetic, stepped, fake model; every one replayable:
  - a direct bid in front;
  - a rear repair ("Sorry, I'm over here");
  - an established partner;
  - a nearby group talking among itself;
  - overlapping voices;
  - a third-party aside;
  - applause or a cheer;
  - a name called across the hall;
  - a question to the group with Robot R in it.

  Each comes in at least two variants that differ only in one evidence family. Most labels come from the scripted scene; the ambiguous ones are written by hand.
- **SB-13, "Hey!" in three scenes** (strategy §7): the same recorded line at the same final moment after three different histories. It is the first scenario-shaped test of Q-A, run stepped with the fake model.

### 5.4 What it measures (your list, mapped)

| You asked for | Measured as | Note |
|---|---|---|
| Who an utterance is directed toward | Q-A's lead candidate against the label | |
| Competing interpretations | The candidate set and its alternatives at each cut | |
| Confidence and uncertainty | The published read: COMMIT, LEAN, HELD_OPEN, UNKNOWN. Plus, **offline only**, a reliability table: how often COMMIT was right, how often LEAN was, how often HELD_OPEN was a genuinely ambiguous case | D-10: no numeric confidence leaves PRISM. Internal support values stay in PRISM's debug trace. The reliability table is what gives the categories meaning. |
| Evidence accumulation and decay | Support per family over time, with each rule's lifetime; coverage when evidence is missing | Missing evidence lowers coverage, never support (strategy §6.2) |
| Changes in hypothesis strength | Revisions ("zero crossings") with cause (NEW_EVIDENCE, EXPIRY, CORRECTION, CONTEXT), event time and revision time | |
| False-positive and false-negative engagement | FP: COMMIT or LEAN `TO_ME` on a line not for Robot R (would have engaged wrongly). FN: a bid for Robot R read as `TO_OTHER` or `NOT_A_BID` at the time a reply was due (missed). Compared with A0's interim rules (D-139 to D-141) and with AO as the upper bound | |
| When clarification beats commitment | At each "reply due" moment with a HELD_OPEN read: **clarify** is graded appropriate when the label is ambiguous, or when committing to the lead would have been wrong; **unnecessary** when the lead was right and the label unambiguous | A grade, never an action, in v0 |

### 5.5 Acceptance for PRISM v0 (proposed numbers, decision S2-4; tuned on half the corpus, reported on the other half)

- On unambiguous lines: FN (missed bids) at most A0's interim-rule rate, and FP at most 5%.
- On ambiguous lines: HELD_OPEN or UNKNOWN in at least 70%.
- The cost limits of strategy §6.3: p95 ≤ 1 ms per update on a resolved clock; 0 model calls.
- Replay exact; journals and prompts byte-identical to main.

**After v0 passes:** PRISM's block in Robot R's prompt becomes a named condition (strategy §5, "≤ 0 net tokens"), measured live against A0 and AO. That is a later decision, not this sprint.

## 6. Embodiment and environment track (sprint 2e onward, independent of the cognitive work)

### 6.1 The reference sheets

The four new sheets (hand rig and pose catalog, humanoid walk cycle, quadruped trot, low-poly front and back with visor) are good **style and vocabulary** references. Their numbers should not be copied as specifications, because several do not add up:

| Sheet | Issue | What to use instead |
|---|---|---|
| Hand rig | "26 DOF per hand, 21 bones". Its own table gives 4 fingers × 3 + thumb 4 = 16 finger DOF; the wrist adds 3 axes (flex/extend, radial/ulnar, twist), so **19 DOF**. | 19 DOF with the sheet's per-joint ranges. Those ranges (MCP 0–100°, PIP 0–110°, DIP 0–90°, thumb CMC ±60°) are reasonable. |
| Humanoid walk | Stance bars are asymmetric (left about 70% stance, right about 50%). A walk has about 60% stance per foot with two double-support phases of about 10%. 1.2 m/s at 120 steps/min with 0.6–0.75 m steps is consistent. | The textbook 60/40 split, cadence from the body config |
| Quadruped trot | Labelled "FL + RR / FR + RL" diagonal pairs, but its phase chart puts FL and RR out of phase. Also 120 steps/min at 0.30–0.45 m gives 0.6–0.9 m/s, not the listed 1.2 m/s. | Diagonal pairs in phase, 50% duty factor; speed = cadence × step length from the body config |
| Low-poly front, back and visor | Consistent with ART_DIRECTION (faceted panels, dark visor, grey palette) | Use as the mesh target for the legged humanoid |

### 6.2 Phases

Each phase is a draft PR with its own checklist. The invariant is that **posing never changes the journal**, inherited from RIG_PLAN. Phases that change the world (doors, new gestures) say so, and every scenario without the new feature keeps main's journal.

| Phase | Contents | Interfaces with HORIZON | Acceptance (headless unless stated) |
|---|---|---|---|
| **E1 Gaits and foot IK** (RIG_PLAN step B) | Humanoid walk and quadruped trot driven by body speed, with foot IK on floor, ramp and stairs. The body config `rig` block gains cadence, step length and duty factor. Turning on the spot steps. | None in the journal (presentation). ANCHOR unchanged. | Each planted foot within 3 cm of the surface; no foot inside a step; cadence × step length within 10% of body speed; SB-05 unchanged |
| **E2 Wrists, hands, fingers** | A 19-DOF hand per arm on the humanoid skeletons. The catalog's 20 hand poses become named hand shapes, blended in 100–200 ms. Gestures name a hand shape (OPEN_PALM, POINT, THUMBS_UP, FIST_BUMP, WAVE...). No finger physics; grasp is a pose. | The GESTURE vocabulary grows (contract change, decision S2-7). A gesture's world event carries hand shape, palm direction and height as world state. | Joint limits never exceeded; each shape reached within its blend time; the posed fingertip within 2 cm of the shape's target; the journal identical with posing on or off |
| **E3 Gesture perception** | What others can see of a gesture, the A0 way: legible only within range, facing and light, and blurred by HAZE. An observer gets "open palm, raised, toward me, 3 m", never "means stop". | Feeds PRISM as a fifth evidence family (body signals). Never read from bones (RIG_PLAN rule). | Legibility tests by distance and angle; no meaning in any packet; the evaluator has the intended meaning |
| **E4 Enclosure and doors** | Walls around the presentation area. **Automatic sliding double doors:** a presence zone opens them; they open in about 1.2 s, hold while anyone is in the zone, and never close on a body. **A self-closing push/pull door:** opened by a body with an arm (push from one side, pull from the other), closing over about 3 s, so capability-gated like the stairs (D-31). Navigation links through doors, gated on door state. | **Sim change.** Journal events `DOOR_STATE`. ANCHOR: BLOCKED with reason `DOOR_CLOSED`. Sight occluded by closed doors; sound attenuated. CONTOUR: a doorway is a bottleneck where people queue. PRISM Q-C (waiting at the door or passing). BET: who goes first; holding the door. | Doors never close on a body; a quadruped without an arm can use the sliding doors but not the push/pull door; a scenario without doors keeps main's journal; new SB-15 at the door |
| **E5 Civilian visitors and staff** (RIG_PLAN step C) | Faceted mannequins on the humanoid skeleton, with breathing idle, the same gaits and hands. Staff are marked by an observable uniform silhouette. | Appearance never encodes intent (ART_DIRECTION §2); "staff" is an observable role, like a badge, not an inference | The same as E1/E2 for humans; a lineup screenshot |
| **E6 Visual fidelity** | The low-poly target of the sheet: faceted panels, a dark visor, one palette texture, lighting per the lighting atlas | None | ART_DIRECTION §7's render-tax test: frame p95 and VRAM within budget |
| **E7 Performance and scale** (continuous, gates every phase) | LOD tiers (full IK near the camera, cycle only at mid range, no skeleton update far away), animation LOD, MultiMesh crowds, a scale scenario (20, 50 and 100 bodies) | None | Rendering VRAM ≤ 1.5 GB; frame p95 ≤ 20 ms at 1080p while both models run; focal avatars 1–4K triangles, crowd 0.2–1K; numbers recorded per phase in the review package |

**Order:** E1 → E2 → E4 → E3 → E5 → E6, with E7 measured at every step. E2 before E3 because there is nothing to perceive without hands. E4 can move earlier if you want doors for CONTOUR sooner.

### 6.3 What the cognitive side gets from it

- **ANCHOR:** gait phase and foot contact are presentation, not state, so ANCHOR is unchanged by E1. A door blocking a path (E4) is a new BLOCKED reason.
- **CONTOUR:** doorways and walls give real bottlenecks and earshot boundaries.
- **PRISM:** E3 adds the body-signals family and the gesture question (§6.4).
- **BET:** E1 and E2 give it a vocabulary (orient, nod, open palm, step back, pause) for the fast acknowledgement of §4.5 and for "how" rather than "what".

### 6.4 The flagship integration scenario: an open palm (your second point)

**SB-16, "Open palm"**: the same gesture (raised open palm, toward Robot R) in five scenes, labelled by the evaluator:

1. **STOP:** Robot R approaching on a converging path at about 1 m/s, 3 m away.
2. **HELLO:** across the hall after mutual facing, the person stationary.
3. **WAIT A MOMENT:** mid-conversation, the person turns to answer someone else.
4. **HIGH FIVE:** after Robot R finishes a task for them, at shoulder height, approaching at walking pace.
5. **NOT FOR ROBOT R:** in a group, palm toward someone else.

PRISM gets a question **Q-G, "what is this gesture for?"**, with candidates `STOP`, `GREETING`, `WAIT`, `HIGH_FIVE`, `ATTENTION`, `NOT_FOR_ME` and `UNKNOWN`. Its evidence is the preceding interaction (TRAIL), trajectory and closing speed (WAKE), orientation and proximity (HALO), the group (CONTOUR) and the moment (task just finished).

Three rules hold:

- **Safety is never waited on.** In scene 1 the host already slows and yields on proximity. PRISM's read can add a polite response, but cannot delay the host.
- **No meaning in any packet.** The meaning is evaluator truth.
- **The reverse direction too:** BET chooses Robot R's own palm, nod or step back, and other agents read it through the same E3 legibility rules. That makes the scenario bidirectional.

It needs E1–E3 and PRISM Q-A passed. It is the integration milestone for sprint 3, not sprint 2.

## 7. The review workflow: checklists that Codex runs (sprint 2a, alongside R1–R6)

### 7.1 Design

- **Checklists become specs**: `docs/gates/<gate>_CHECKLIST.yaml`, one per gate, next to a short human-readable `.md` generated from it. Each item has:
  - `id`, `kind` (`AUTO` for a command plus criteria, `OWNER` for subjective or approval);
  - `preconditions` (clean git tree at the stated SHA, Godot found and imported, GPU baseline ≤ 1 GB, the models present, no other RANGE process);
  - the commands;
  - **acceptance criteria as expressions over `summary.json`** and the tool outputs (for example `integrity.valid == true`, `participant.stimuli.scenario.status in [PASS]`);
  - what to collect.
- **`tools/review_run.py CHECKLIST.yaml [--only ID] [--allow-load]`** runs every AUTO item in order and writes `review/<gate>_<sha>_<timestamp>/`:
  - `results.json`: one entry per item with status **PASS / FAIL / INCONCLUSIVE / BLOCKED / NOT RUN**, the reason, the criteria evaluated with their values, exit codes and durations;
  - `environment.json`: SHA, OS, GPU, driver, free VRAM before and after, other GPU processes (names only), Python, Godot and llama-server versions;
  - `evidence/`: the summaries, the `ab_runs.py` tables, integrity tables, screenshots where the item asks for them, and logs trimmed to their last lines.
  - **Nothing private:** no prompts, transcripts, speech text, track ids or `horizon/` (a privacy filter checks every file before it is packed);
  - `review_package.zip` of the above, and a `REVIEW.md` table generated from `results.json`.
- **BLOCKED** means a precondition failed: the step did not run and says why (for example "GPU baseline 2,962 MiB > 1,024").
- **Running under load is supported** (owner, 2026-12-19): `--allow-load` runs the step anyway and marks every timing result **PROVISIONAL**, with the baseline it ran against recorded. A reviewer can validate everything except a clean-machine timing verdict without anyone closing applications. Functional results (integrity, stimulus, replay, journals) are unaffected by load and keep their PASS or FAIL. This replaces the review's narrative "provisional because..." with a status.
- **Windowed items** run windowed with no human present; the takeover check (D-166) catches any accidental touch.
- **OWNER items** are listed at the end with exactly what to look at and a place for the mark: subjective feel, the 1080p look, approvals.
- **Re-runs are first-class:** `--only` re-runs failed items under a new batch name; results never overwrite.

### 7.2 For the independent reviewer

Codex runs `review_run.py`, reads `results.json`, and writes its judgement beside it. Its own probes go into `docs/gates/<gate>_review/` and into the suite, as this plan does with `G5b2_Edge_Check.py`. You only do the OWNER items, the architectural decisions and the approvals.

## 8. Sprint boundaries

| Sprint | Contents | Depends on | Observable change in the simulation |
|---|---|---|---|
| **2a: validation closed** (1 PR) | R1–R6; `review_run.py` and the first YAML checklist (it re-runs the G5b2 items) | — | None in behaviour. Runs report packet age and expected coverage. The escort has two scenarios; the guided one actually produces the rear cue. The viewer label fits. |
| **2b: inference diagnosis** (1 PR, measurement only) | §4.1 instrumentation, X1–X5 batches as checklist items, the results table | 2a (integrity v2, runner) | None by default. New named conditions (`--model-stream`, `--npc-policy demo`, `--deadline-probe`). Answers: where the 4 s go, per category. |
| **2c: PRISM v0 Q-A in shadow** (1–2 PRs) | §5: contract 1.1, rules, labels, corpus, the shadow observer, the L6 lane, scoring tool | 2a (R1, R2) | None live. The L6 lane shows candidates, reads and revisions. A per-scenario score table: FP, FN, hold-open on ambiguous lines, clarify opportunities. |
| **2d: BET-ACK** (1 PR, named condition) | §4.5 on AO, then on A0 with PRISM's read when 2c passes | 2b's first numbers; 2c for the A0 version | With `--bet-ack on`: Robot R turns, lights "listening" and nods within about 0.5 s of a bid, before it speaks |
| **2e: embodiment E1** (parallel track) | Gaits and foot IK | — (independent) | Robots and visitors walk with stepping feet on floor, ramp and stairs |
| **3:** E2–E4, PRISM Q-B to Q-D, SB-16 | | 2c passed, E1 | Hands, gestures read at a distance, doors, and the open-palm scenario |

2b, 2c and 2e can run at the same time once 2a merges. 2a should be small: about a day of work plus the owner's or Codex's run.

## 9. Decisions requiring your approval

Still PROPOSED from earlier work (not approved by this plan): **D-137 to D-149** (G5a), **D-150 to D-164** (sprint 1), **D-165 to D-170** (the G5b review fixes), and **D-114** (deferred).

New, to be numbered when written into DECISIONS.md:

| # | Decision | Recommendation |
|---|---|---|
| S2-1 | Integrity v2: expected coverage, packet age at receipt, a drain handshake at the end of every run (an additive link message, minor version) | **APPROVED** (owner, 2026-12-19) |
| S2-2 | The guided escort: Robot R's body follows a declared, journaled route in SB12_escort_guided while its mind stays the model. The scenario is marked "guided", so it never counts as Robot R choosing to lead. | **APPROVED** (owner, 2026-12-19) |
| S2-3 | Inference diagnosis conditions: streaming transport, Demo-policy NPCs, a deadline probe arm, GPU sampling. All measurement only. | **APPROVED** (owner, 2026-12-19), measurement only, with S2c's `stream_guard` |
| S2-4 | PRISM v0 Q-A in shadow: the hypothesis contract 1.1, the rules file, evaluator labels with an AMBIGUOUS class, the acceptance numbers in §5.5 | **APPROVED** (owner, 2026-12-22) for shadow implementation and evaluation only; built as D-196, first held-out result FAIL ([G5_S2_4_PRISM.md](G5_S2_4_PRISM.md)) |
| S2-5 | Reporting rules for timing (§4.4): no p95 when more than 5% time out; at least 150 decisions per arm for a default change; intervals by run (cluster bootstrap) | **APPROVED** (owner, 2026-12-19) |
| S2-6 | BET-ACK as a named condition; the fast acknowledgement made by rules, not the model | Approve the condition; whether it ever becomes a default is a later decision |
| S2-7 | The embodiment track: amend RIG_PLAN (D-54) with E2–E7; the GESTURE vocabulary and hand shapes (a contract change); doors as a world feature with capability gating | Approve the track and E1 now; E2's vocabulary when its PR is ready |
| S2-8 | Review workflow: YAML checklists, `review_run.py`, the BLOCKED status, PROVISIONAL under load, the privacy filter on the review package | **APPROVED** (owner, 2026-12-19) |
| S2-9 | D-87's approved target stays as it is: p95 under 4 s, fallback decisions at most 5% for Robot R alone and at most 10% with an NPC model. 2b explains the regression against it; nothing in sprint 2 changes it. | Keep; no change (an earlier draft wrongly gave the target as 8%, which was G3's measured result) |

Live defaults stay as they are throughout sprint 2: senses AO, tracks drop, the GPU guard off, Robot R's cap at 200, continuity off.

## 10. The owner's clarifications (2026-12-19)

### 10.1 Reference sheets are approximate

All concept images, rig diagrams, articulation specifications and walk-cycle sheets are approximate visual references: artistic direction, intended function, proportions and movement character. Degrees of freedom, bone hierarchy, joint limits, gait timing, cadence and stride, IK and foot placement are engineering choices, made for functional correctness, believable movement, expressive capability and cost, keeping the intended look. §6.1's corrections are applied on that basis, not as objections to the sheets.

### 10.2 Five times for every piece of evidence

HORIZON increasingly reasons about trajectories and changing evidence, so the build keeps these apart wherever practical:

| Time | Meaning | Where it lives (2a builds the first three's plumbing) |
|---|---|---|
| **Occurred** | When the event happened in the world (a speech onset, a gesture's start) | The world's event time: `started_at_ms` on speech (A0), the event's tick |
| **Sensed** | When the observer's senses registered it (after range, HAZE's lateness) | The packet's `sim_time_ms` and each observation's own time |
| **Available** | When the evidence reached the agent's mind | **New in 2a (R1):** the sidecar's receive time against the world's send time; packet age per packet |
| **Decided** | When a decision was formed from it | The decision record's cut time (TRAIL, D-156) and the deadline |
| **Executed** | When the resulting action took effect in the world | The ACTION_RESOLVED tick; an action's world duration |

The gaps between them are measured, not assumed: occurred-to-available is perception plus transport; available-to-decided is deliberation; decided-to-executed is the gate and the body. The owner's example (a high five that has been withdrawn by the time Robot R decides) is the case where each answer was right at its own time: HORIZON asks what happened and what has changed since; PRISM asks what it meant and whether that reading still holds; BET asks whether the response is still appropriate now. A correct response at the wrong time can become an incorrect response, so every later layer gets these times, not just the latest snapshot.

### 10.3 Gesture architecture: five things kept apart

| Concept | What it is | Who knows it |
|---|---|---|
| **Hand shape** | The configuration of the fingers (open palm, fist, point) | World state; observable within range and light |
| **Orientation** | Palm direction and wrist rotation | World state; observable from the right angles |
| **Movement** | Trajectory, velocity, repetition (a wave is a movement with a hand shape) | World state over time; observable as a sequence |
| **Context** | What came before, who is near, what the robot was doing | HORIZON's lanes (TRAIL, WAKE, CONTOUR) |
| **Meaning** | The communicative intention | **The actor's intent is evaluator truth only.** PRISM infers meaning from the four observable layers and keeps it HELD_OPEN or UNKNOWN when they do not decide it |

E2 builds shape and orientation, E3 makes shape, orientation and movement observable under honest sensing, and the gesture vocabulary (S2-7) names actions in these terms: a request to perform "OPEN_PALM, raised, toward X, held" rather than "STOP". The world event records the four physical layers; the scripted or model actor's intended meaning goes to the evaluator stream only.

### 10.4 Defaults and the track

The sprint structure stays as in §8; the embodiment track stays independently testable; live defaults stay as they are. D-137 to D-170 remain PROPOSED.

## 11. Sprint 2a results (2026-12-19, cloud session; draft PR)

Built as approved (S2-1, S2-2, S2-5, S2-8). Decisions **D-171 to D-174** record those four as APPROVED with this sprint's details; **D-175** (stimulus checks v3) and **D-176** (the measured CPU clock, the viewer's label) are PROPOSED. Field notes **FN-19** (the lost tail, lost sends) and **FN-20** (the escort fixture's early goodbye).

| Item | What changed | Kind of defect it closes | Evidence here |
|---|---|---|---|
| R1 integrity v2 (D-171) | Expected coverage per agent; `link.end` drain before quitting; packet age at receipt; refused sends retried and counted | Instrumentation and shutdown; one real transport bug (a refused send was lost silently) | The review's four integrity cases give the expected answers; stepped and LIVE SB-04 runs end ACKED with 900 of 900 (899 plus the pre-link head) per agent and packet age p95 2 to 8 ms |
| R2 stimulus v3 (D-175) | A raw move owns only its window; a stop is checked; a follow needs only the room it had; cue progress and motion judged as the controller judges them | Instrumentation | The review's three stimulus cases; the guided escort's input 25 of 25 PASS |
| R3 the clock (D-176) | The thread clock's step measured; all-zero samples INCONCLUSIVE | Instrumentation | Linux measures 0.35 us (RESOLVED); the review's all-zero and one-tick cases INCONCLUSIVE |
| R4 the escort split (D-172) | `SB12_ESCORT_GUIDED` walks Robot R from 8 s (`GUIDED_BY_SCENARIO` refuses its own locomotion); the natural escort measures the lead | Fixture (the goodbye at 21 s) | Six guided runs with the fake model, AO, A0 and A0 with continuity twice each: every cue PASS, the words in 0, 1 and 1 prompts, the route ran each time |
| R5 checklist and viewer (D-176) | `st.get('holds', 0)`; the age label sized from its width | Presentation | Godot test at UI scale 1 and 1.25 |
| R6 the review's edge check | In the suite as handed over | Test | 5 unexpected results on `57d0a06`, 0 now |
| S2-5 (D-173) | D-87's approved limits (5% alone, 10% with an NPC model), censored p95, intervals by run, the design effect | Reporting | `tests/test_ab_runs_complete.py` |
| S2-8 (D-174) | `tools/review_run.py` and `G5_S2A_CHECKLIST.yaml` | Workflow | A cloud trial: the edge check and HORIZON cost PASS, a real-model item BLOCKED with its reason, the package made with no private file |

**Two defects the full check found in this sprint's own work, both fixed before the PR:** the guided AO escort's cue came at 1.0 m of progress by the controller and 0.94 m by the packets, and in another run the A0 cue came as Robot R slowed into a corner. Both were the checker judging the moment more strictly than the controller that chose it (D-175). The geometry is marginal by construction: the cue fires the first moment its conditions hold, and the fake model keeps Robot R's head turned toward Visitor X (behind 1.93 to 3.04 rad against 2.0, with D-167's 0.25 rad sampling allowance).

**Not reproduced here:** the SB-04 possession tail loss (FN-19). Two LIVE runs under 8 busy processes were complete before the fix. Whether the sidecar falls behind under rendered load is now measured on every run (packet age); the checklist's `possession_tail` item reports it.

**The full check** (`uv run python tools/check.py --require-godot`, cloud, Godot 4.7.2): all checks passed. 31 contracts (101 valid and 193 invalid examples); Python 1,296 passed, 4 skipped (the parametrized context test skips agents that are not runtimes: two more with the new scenario); Godot 111 tests passed, 13,294 journal lines, packets, action results and link messages match the contracts; 55 scenario runs, every one with valid integrity and the end handshake. The guided escort: AO 0.94 m on, 3.04 rad off Robot R's head, 0 prompts; A0 1.18 m, 2.04 rad, 1 prompt; A0 with continuity 1.19 m, 1.93 rad, 1 prompt (kept 0, not kept 4). The natural escort: the fake model's Robot R first moved by itself at 2.2 s. HORIZON update p95 at most 497 us CPU (Linux, resolved), elapsed at most 494 us.

**Defaults:** unchanged. The 18 default setups (SB-04 demo, fake, `director_tour`, `show_me_stay`, A0; SB-05; SB-06 demo and fake; SB-07; SB-08; SB-09; SB-10; SB-11 demo, fake and `sign_booth_c`; SB-12 tape AO and A0) give journals byte-identical to main's, and the ten re-run here give identical `prompts.jsonl`. The SB-12 escort's scripted runs differ by design (new fixtures and scenario).

**For the reviewer:** `uv run python tools/review_run.py docs/gates/G5_S2A_CHECKLIST.yaml` (with `--allow-load` if the GPU is busy).

## 12. The Sprint 2a Windows review and its fixes (2026-12-19)

Codex ran the merged checklist on the owner's PC with `--allow-load` ([S2a_review/](S2a_review/SOMA_Sprint_2a_Windows_Review.md)). Its probe `S2a_Independent_Probes.py` reported **4 unexpected verdicts** on main `3c9a3d8`; all four reproduced in the cloud, and the probe now passes in the suite.

| Finding | Kind | Fix | Decision |
|---|---|---|---|
| 11 scripted lines and the Windows path in a package that passed the filter | Instrumentation (privacy) | Typed values only; logs and text local; the archive audited and refused on a leak | D-177, FN-21 |
| `test_horizon_cost_clock.py` asserted a step under 100 us on every host | Test | Asserts the classification matches the measured step | D-178 |
| A stop passed a 0.5 m excursion; a move after a stop passed | Instrumentation | Every sample after settling; ownership by request tick | D-178 |
| The cue's report gave its arming time; END receipt counted as the handshake | Instrumentation | `armed_at_s` and `fired_at_s`; `end_received` and `end_acked_by_world` | D-178 |
| 21/209 passed a 10% limit; a headline p95 printed while censored; timing PASS read as D-87 | Reporting | Exact counts; censored everywhere; a typed record with execution, performance, load and sample apart | D-179 |
| Robot R's 14 moves after arriving | Not settled | Measured: the escort's phases and every move by source | D-180, FN-22 |

**Where I differ from the review, or add:**
- **The frame target.** Frame p95 of 31.9 to 32.1 ms with a 60 FPS cap and v-sync is one missed v-sync in every 20 frames or more (33.3 ms frames), not a uniform slowdown. Candidates, each now measured beside the timings (sprint 2b): the window losing focus (`unfocused_share`), the GPU busy with both models (frame p95 inside against between Robot R's calls; `util_pct`), and the 3.2 GB of other programs. The review rightly says one loaded batch cannot attribute it.
- **The natural escort.** With the fake model the escort stalls 4 m out because the follower walks out of Robot R's sight and its track is dropped (FN-22). That may also explain F3's 14 later moves (a re-acquired visitor re-led), but it is a hypothesis until the owner's next run reports the escort events and the moves by source. I would not change the escort rule before that.
- **The faced-partner positive control for continuity.** Agreed, not yet built: it needs a scene where the partner speaks while Robot R faces them, a marker tied to one line through its event id, a later eligible decision, and a clearing boundary. I propose it with PRISM's corpus (2c), where the same scenes serve Q-A.

**Sprint 2b** (measurement only, built after these fixes): see `G5_S2B_CHECKLIST.yaml` and D-181.


## 13. Sprint 2c (2026-12-19)

The Sprint 2b Windows review, its reproduction, the fixes, the counterpoints and the follow-up designs are in [G5_S2C_PLAN.md](G5_S2C_PLAN.md). Sprint 2b had not reached main (FN-23). §5.5's proposed gates let an always-abstaining reader pass; S2-4 should add an abstention limit on clear positives (G5_S2C_PLAN §5). PRISM Q-A is not built until S2-4 is approved.
