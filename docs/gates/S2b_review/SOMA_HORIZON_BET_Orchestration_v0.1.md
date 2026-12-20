# SOMA CODEC  /  HORIZON × BET
## Who noticed, who decides, and when should movement be visible?

**Tactical design survey · 19 December 2026 · v0.1 · For owner and engineering review**  
Scope is the RANGE simulation. The proposal leaves runtime defaults, decision approvals and movement authority unchanged. The atlas sheets illustrate intent. Their rates, sensors and confidence bands are examples.

> **Design recommendation**  
> Let the robot show that it noticed something before it commits to an interpretation. Let it prepare for an agreed moment before that moment arrives. Give the body final authority over what can still be done smoothly.

The useful distinction is between **latency to the first visible cue** and **error relative to a shared moment**. A visitor saying “wait” values a prompt visible response. A partner counting “shoot” values a response that lands together. Acting earlier helps the first case and can spoil the second. Both use the same motion primitives.

### Reading guide

1. **Evidence map** — the nine layers, their dependencies and what PRISM may conclude.
2. **Authority map** — how BET can advise movement while a robot is already busy.
3. **Timing chart** — how to synchronize without racing the other person or waiting for a language model.
4. **Build order** — falsifiable tests and a short handoff for Claude.

## 1  /  Evidence map

**Current reference point** — the Sprint 2b review snapshot `6976f02`. ANCHOR and TRAIL record state and history. HALO through CONTOUR run in shadow. A0 limits what each observer receives. The complete HAZE service and PRISM interpretation below describe the intended architecture. The downstream response paths are proposals for named experiments.

### Chart A · One observer, one decision time

```mermaid
flowchart TD
    A["L0 ANCHOR · body, clock, task"] --> H["L1 HALO · space"]
    A --> E["L2 ECHO · sound"]
    A --> W["L3 WAKE · motion"]
    H --> V["Aligned observations"]
    E --> V
    W --> V
    V --> F["L4 FOCUS · salience"]
    V --> C["L5 CONTOUR · groups"]
    V --> K["Evidence available at t"]
    F --> K
    C --> K
    Z["L7 HAZE · gaps and age"] --> K
    T["L8 TRAIL · prior events"] --> K
    K --> P["L6 PRISM · competing readings"]
    P -.->|"next observation"| F
    P --> B["BET · response advice"]
    F -.->|"notice only"| B
    C -.->|"space preference"| B
    classDef green fill:#12392f,stroke:#52e4ad,color:#f3fff9
    classDef cyan fill:#10354a,stroke:#4ad8ff,color:#edfbff
    classDef red fill:#442136,stroke:#ff7b95,color:#fff4f6
    classDef amber fill:#452d15,stroke:#ffa654,color:#fff4df
    classDef yellow fill:#393519,stroke:#fbd452,color:#fffade
    classDef purple fill:#302449,stroke:#bb99ff,color:#f8f4ff
    classDef pink fill:#431d42,stroke:#f18bdf,color:#fff4fe
    class A,C green
    class H,P cyan
    class E red
    class W amber
    class F yellow
    class Z purple
    class T pink
```

The numbered layers are responsibilities. L1–L3 observe in parallel. L4 and L5 summarize shared evidence. L7 annotates all of it and L8 supplies the recent trajectory. Their arrows meet at a **cut**, the frozen set of evidence actually available to this robot at decision time. The graph shows dependencies. An update need only revisit what changed, including expiry.

| Layer | Question and output | How it advises the others |
|---|---|---|
| **00 ANCHOR** | Where am I, what am I doing, what actually moved? Body frame, capability, task, clock, measured progress. | Align other tracks to self-motion. Distinguish my turn from someone else's approach. Carry executed motion back into the next cut. |
| **01 HALO** | What space can I account for? Occupancy, range, coverage gaps. | Give FOCUS nearby events and CONTOUR geometry. A blind sector is unknown. The host keeps independent collision sensing. |
| **02 ECHO** | What was audible, from where and when? Onset, bearing, candidate sources, permitted words. | Feed FOCUS and PRISM. Later, supply beat onsets if actually sensed. A bearing alone cannot identify the speaker. |
| **03 WAKE** | What moved, in which direction, over what interval? Track changes, later visible joint or hand motion. | Supply approach, departure and possible beat landmarks. Separate observed form from inferred intent. WAKE is distinct from waking an agent. |
| **04 FOCUS** | What merits attention now? Ranked targets, observation requests, possible wake. | Propose a brief orienting cue and direct the next sample. Keep peripheral monitoring. An attention ranking adds no independent evidence of intent. |
| **05 CONTOUR** | Who appears together, and where would movement intrude? Groups, queues, aisles and soft costs. | Supply alternatives to PRISM and route preferences to BET. A group may explain speech nearby. Proximity alone cannot establish membership. |
| **06 PRISM** | Which reading best explains this particular event? Alternatives, support and conflict, expiry, revision. | Tell BET what is plausible and what would disambiguate it. Ask FOCUS for a later observation. Keep inferred meaning separate from sensed events. |
| **07 HAZE** | What cannot be relied on? Missing, old, occluded, conflicting or poorly timed evidence. | Qualify each source before fusion and each later use. Timing quality and confidence about the recipient can disagree. |
| **08 TRAIL** | How did we get here? Time-bounded observations, prior commitments and outcomes, with their provenance. | Show onset, trend, pause, reversal and decay. Preserve the original cut for replay. Expire transient context and respect each observer's privacy boundary. |

**What exists today matters.** In the reviewed configuration, A0 packets arrive nominally every 100 ms. HALO uses eight sectors. ECHO can have several sources. CONTOUR v0 lacks reliable facing for stationary people. TRAIL defaults to a 5 s window and eight revisions per key. The simulated atlas cannot supply continuous audio, exact finger timing or 360° certainty by illustration alone. Start with timestamped simulated events.

### Keep PRISM narrow

Open one question per event. For Sprint 2c it is **“Who is this utterance for?”** Retain the alternative recipient track where available. Later questions about the conversational floor, approach or warning can consume the same evidence with their own expiry.

| Keep these fields separate | Example |
|---|---|
| Candidate reading | `TO_ME`, `TO_OTHER(track)`, `NOT_A_BID` or `UNKNOWN` |
| Strength of the published read | `COMMIT`, `LEAN`, `HELD_OPEN` or `UNKNOWN`. Even COMMIT here is a judgment about interpretation. Only the host can authorize an action. |
| Basis and revision | Observer-local event references, support and contradiction by family, unavailable observations, valid-until time, superseded revision and what might resolve it |
| Prediction | A testable expectation with a time window, such as “a fourth beat might occur around 1.5 s.” Keep it distinct from anything actually sensed. |
| Response options | BET can propose orienting, yielding, waiting, asking or abstaining. The agent and host arbitrate these. |

Count **voice and timing**, **body and space**, **explicit dialogue**, and **task context** once per independent source of support. If a motion track drives a FOCUS spike and a CONTOUR group change, all three share provenance. Replaying them as three votes rewards the robot for agreeing with itself. A hypothesis may prioritize a future observation. It cannot become a fresh observation. Revisions append to the record and never rewrite an earlier decision.

**BET's social and emotional role.** Adapt the robot's own pace, amplitude, spacing and conversational timing to the changing interaction. A speaker backing away while pausing can justify more space and a quieter response. “They are afraid” would overstate the evidence. Keep readings situational, temporary and local. Track the effects of the robot's last action so that a person making room for it does not automatically count as an invitation to follow.

## 2  /  Authority map

### Chart B · Who may move the robot?

```mermaid
flowchart TD
    F["FOCUS · possible bid"] --> O["Reversible attention"]
    P["PRISM · current read"] --> B["BET · style, timing, spacing"]
    C["CONTOUR · soft costs"] --> B
    O --> B
    B --> G["Agent policy and host action gate"]
    D["Task goal or withdrawal"] --> G
    G -->|"accepted, channel reserved"| Q["Host motion scheduler"]
    R["Agreed rhythm · beat forecast"] -->|"timing inside grant"| Q
    Q --> M["Body controller · feasible primitives"]
    S["Independent host protection"] ==>|"constrain or interrupt"| M
    M --> Y["Measured motion and refusal reasons"]
    Y --> A["ANCHOR and TRAIL · next cut"]
    classDef advisory fill:#10354a,stroke:#4ad8ff,color:#edfbff
    classDef control fill:#12392f,stroke:#52e4ad,color:#f3fff9
    classDef alert fill:#442136,stroke:#ff7b95,color:#fff4f6
    class F,P,B,C,O,R advisory
    class G,Q,M,Y,A control
    class S alert
```

**Authority.** HORIZON provides evidence and interpretations. BET proposes how, when and how strongly to convey a response. The agent's pulse and policy choose the task and the host checks permissions, capability, conflicts and feasibility. The Contextual Directive Core (CDC) can allocate resources when introduced. Extra compute confers no movement permission. Physical protection remains available on every motor update even if the social loop stalls.

| Response path | Entry and effect | Exit or failure |
|---|---|---|
| **Protection** | Host detects a physical constraint. It may immediately limit motion or override any scheduled action. | Only the host clears the constraint. Social smoothing never delays a protective response. |
| **Notice** | A salient, recent, plausibly directed cue earns a small, reversible signal if local policy allows. Prefer a neutral listening indicator or a bounded glance. | Fade on expiry or contradiction. A nod can imply agreement, so reserve it for an appropriate read. |
| **Deliberate** | PRISM supplies a reading and BET suggests a response. The host may accept a turn, yield, pause, utterance or route adjustment. | Recheck target, relevance, channel and space before execution. A late answer never revives an expired request. |
| **Synchronized** | An accepted joint activity grants a particular channel and limited duration. A local scheduler aligns a rehearsed primitive with a predicted landmark. | Withdrawal, loss of timing, missed deadline, channel conflict or hazard cancels the pending accent. Settle safely and reacquire if invited. |

### A practical interface between BET and the body

A proposed advisory carries an event and revision ID, observer-local target, reason, suggested primitive, permitted channels, strength, earliest start, desired visible landmark, latest useful time, cancellation conditions and evidence references. Specify the clock for each timestamp. A missing landmark means “as soon as comfortably feasible.” No joint angles or direct velocity commands cross this boundary.

The host returns **accepted, modified, deferred, declined, cancelled or completed**, plus the actual channel, timing and reason. An acknowledgement of receipt does not establish that a head turned. Feed measured execution and any observed partner response into the next cut. Keep speech, private choices, global person IDs and identifying paths out of exported metrics.

### Feather the response while already moving

1. **Coalesce repeats.** Merge duplicate pings by event, target and channel. Give renewed evidence a new revision. Keep one owner per channel and coordinate coupled channels such as torso and stance. An already occupied hand cannot volunteer for a game.
2. **Spend the smallest useful motion first.** If supported, shift gaze or light, then head, then torso. Modify the base only when warranted. A cue should truthfully signal “I noticed” or “I am yielding.” Never signal a yield the body cannot execute.
3. **Retarget from achieved motion.** Start from measured pose, velocity and acceleration. Bound ordinary acceleration, jerk and yaw changes. For wheels, blend speed and curvature without resetting the path. For legs, preserve planted feet and choose an admissible support phase for a turn. For a stationary body, suppress tiny target oscillations.
4. **Stabilize the change of action.** Require a sustained advantage before switching between equally plausible social targets. Use separate enter and release thresholds. Apply this restraint to ordinary movement switches. New evidence still updates immediately. Withdrawal cancels pending participation immediately and the body handles safe settling.
5. **Close the loop.** Check task progress, actual stop distance and target visibility. Prevent a glance from silently ending an escort. Completion of the destination goal must be recorded separately so a new cue cannot restart a finished route.

**Example · “Sorry, wait, I’m over here.”** Robot R is rolling. ECHO places a voice behind it. HALO cannot see that sector. TRAIL contains an active escort. FOCUS can request attention while PRISM considers the follower and another nearby speaker. A neutral indicator can acknowledge the sound. If the task's established pause policy accepts “wait,” start a feasible slowdown while resolving identity. Once stopped or at a safe turn point, look back if possible. If the line resolves to a neighboring group, keep the existing destination. A shrinking physical gap is handled independently. A headless wheeled body should never swivel its whole base merely to emulate a glance.

**Counterexample · silent palm or withdrawn high five.** Shape, orientation, motion and context inform a hypothesis about meaning. A hand retracting invalidates a pending high five, even if the original reading was correct. Proximity protection remains independent of whether the palm meant “stop,” “hello” or “high five.”

## 3  /  Shared rhythm

### Chart C · Aim for the moment the partner can read

```mermaid
sequenceDiagram
    participant U as Partner
    participant H as HORIZON
    participant B as BET and policy
    participant M as Host and body
    U->>H: Invite and agree on count and reveal
    H->>B: Joint activity is plausible
    B->>M: Request one hand for one round
    M-->>B: Grant if feasible
    B->>M: Fix a private independent choice before count
    U->>H: One and two
    H->>M: Provisional beat times with uncertainty
    M-->>U: Shared neutral count motion
    U->>H: Three
    H->>M: Update forecast for four
    alt Timing and authority still valid
        M->>M: Schedule feasible preparation
        M-->>U: Four · first readable reveal
        U-->>H: Observed partner reveal
        M-->>H: Actual onset, reveal and completion
    else Withdrawn, too late or uncertain
        M-->>U: Settle and offer a restart
        M-->>H: Record cancellation reason
    end
```

**Social inference selects the activity. Timing prediction coordinates it.** Agree on who leads, the count pattern, what “on four” means and how to stop. PRISM can later assess whether this is a joint activity. For an early timing experiment, script the agreement explicitly. Q-A alone cannot infer a whole game. Use the same timing mechanism for a simultaneous nod, handoff or shared count.

**Track a shared rhythm only for the granted channel.** Start in ordinary interaction → acquire reliable onsets → predict a near-future beat → prepare → recheck → execute → release. ECHO and WAKE supply time-stamped partner cues. TRAIL preserves recent intervals. HAZE describes timing uncertainty, source ambiguity and drift. Reject self-generated beats, unrelated music and duplicate audio/visual detections. Agree on a leader or limit corrections so two partners adapting to each other do not chase every timing error.

A simple initial predictor uses the median of recent **accepted** inter-beat intervals. Predict the next beat from the last onset and this interval. Bound phase corrections during a gesture. During a brief dropout only neutral motion may coast. Lost lock cancels a consequential reveal. No fresh language-model inference is needed on each beat. This is a temporary scheduling policy within the host, with no tenth HORIZON layer.

### A numerical example, with illustrative values

At 120 beats/min, the beat period is 500 ms. “Rock” begins at 0, “paper” at 500, “scissors” at 1,000 and “shoot” is expected at 1,500 ms. Suppose the third onset becomes usable at 1,100 ms. An illustrative primitive needs 140 ms from launch to its readable landmark. Reserve 40 ms for scheduling variability.

| Quantity | Calculation | Meaning |
|---|---|---|
| Target landmark | 1,000 + 500 = **1,500 ms** | When the partner should read the result |
| Planned launch | 1,500 − 140 = **1,360 ms** | When the controller would begin the calibrated motion |
| Latest scheduling decision | 1,360 − 40 = **1,320 ms** | Deadline for placing that launch on the local clock |
| Remaining slack | 1,320 − 1,100 = **220 ms** | Time left once evidence is available. Sensing delay has already been charged. |

The 40 ms reserve protects submission. It does not advance the reveal. If the cue arrives at 1,350 ms the scheduler has missed its conservative deadline. Skip the reveal and resynchronize. Never squeeze a 140 ms movement into a shorter interval to win the beat. A local controller can schedule between packets. Its clock cannot recover timing information that a coarse sensor never recorded.

### The fairness trap

In ordinary conversation, advance movement can make intent legible. In rock-paper-scissors, it can give away the answer. **Telegraph the shared count and conceal the private choice.** Record three distinct landmarks — first motion, first choice-specific tell, first reliably readable pose. A full pose arriving on four can still leak its meaning on three.

- Choose independently before the count. Keep the choice fixed and hidden from the partner, observer inference and evaluator until scoring. Changing only the partner's later hand must never change the robot's committed choice.
- Use a common, choice-neutral preparation. A fist that stays still can reveal rock while the other shapes start opening. Check for early leakage with blinded observers or a held-out classifier on balanced, truncated clips. Chance is one in three. Compare uncertainty across choices and views.
- If the geometry cannot hide the choice while reaching a readable shape at the beat, agree on **onset on four** and score onset, or use a common physical reveal boundary. Do not silently switch scoring rules. Log aborted rounds and reasons. No selective redraws after seeing the other hand.

The same principle applies to a handoff. Approach and present the object smoothly. Coordinate the transfer window. Require the host's independent support and contact checks before release. A beat alone never establishes that the other person has a grip.

## 4  /  What would convince us?

Preserve the five existing times **occurred → sensed → available → decided → executed**. Keep simulation and wall clocks distinct. Add the requested landmark, actual first visible change, first informative tell where relevant, and observed partner landmark. Use rendered frames or calibrated pose events for visibility. A socket receipt or an action result alone cannot establish what a person saw. Record measurement resolution and clock uncertainty. Report inconclusive results when it is too coarse to support the claim.

| Experiment | Compare and measure | Falsifying result |
|---|---|---|
| **Recipient, in shadow** | Hold out entire scenes. Include a clear bid from behind, speech to another track, an announcement, genuine ambiguity, and a positive faced-partner continuity case with expiry. Score at reply-due time. | Correct-looking scores depend on privileged labels, counting one cue twice or future revisions. |
| **Reactive escort** | Identical onsets with no cue, a neutral cue, and a cue plus feasible slowdown. Vary side, noise, duplicate pings and alternating speakers. Count route changes, reversals, peak jerk, foot slip, visibility loss, task completion and post-arrival moves by source. | A glance restarts a route, repeats a stop, breaks a planted step or increases post-arrival wandering. |
| **Readable motion** | Blind observers see short muted clips from the visitor's perspective. Ask “Did it notice?”, “Will it let you pass?” and “Did it agree?” Compare with what the host actually accepted. | A cue implies agreement or right of way the robot never granted. More motion alone earns no credit. |
| **Rhythm bench** | Compare waiting for beat four with scheduling from prior beats. Sweep 80, 120 and 160 beats/min, jitter, tempo drift, dropped cues, unrelated voices and slow inference. Score mean signed error, p95 absolute error, partner offset, misses and aborts over all offered rounds. | The robot is consistently late, matches the metronome but misses its partner, or improves its score by silently dropping hard rounds. |
| **Revocation and capability** | Withdraw immediately before launch, interrupt during movement, introduce a proximity constraint, occupy the hand, try an unsupported body, replay a stale request. | A cancelled action fires, a social cue delays protection, or an unavailable hand causes an unrelated base turn. |

**Measure both clocks of success.** Signed timing error = robot landmark minus agreed target. Partner offset = robot landmark minus observed partner landmark. A perfect score on one can conceal a poor score on the other. In an ordinary interaction, measure latency from event to first visible response separately from time to useful content. Include counts and uncertainty by scenario, body, load and visibility.

### Recommended sequence

1. **Sprint 2c · protect the question.** Review the evaluator before tuning PRISM. In the reviewed helper a missing `addressee_id` maps to `NOT_A_BID`. A rear “wait” cue can have no explicit recipient field while still being directed at Robot R. Author intended recipient separately from *observer ambiguity*. Leave missing intent unlabelled and report coverage. Keep evaluator truth outside A0, prompts and live features.
2. **Run Q-A in shadow.** Preserve exact replay, unchanged prompts and journals, zero PRISM model calls, and the proposed limits of four open questions, four candidates plus unknown and eight fully tracked people per observer. The plan proposes p95 ≤1 ms CPU per update on a resolved clock, false engagement ≤5% on unambiguous negatives, misses no worse than interim A0 and ≥70% held open or unknown on ambiguous lines. Also report abstentions on clear positives so a system that always abstains cannot look successful. These are proposed gates, pending owner review.
3. **Sprint 2d · isolate acknowledgement.** Use a named condition, first on AO and then A0 after Q-A passes. Compare a neutral cue with any nod or turn. Treat the plan's roughly half-second first cue as an experiment. Measure the actual visible result, including the loaded Windows condition. Keep escort completion logic independently testable.
4. **Separate timing prototype.** Use a dummy light or marker and synthetic time-stamped counts. Compare reactive and predictive scheduling under identical inputs. Verify cancellations, clock precision and replay before using rigged hands. Later test observer-visible gestures, joint activities and the open-palm scenes. Full dancing and a general mode scheduler can wait.

### Suggested handoff to Claude

> Keep Sprint 2c focused on PRISM Q-A in shadow. Before tuning, separate intended addressee, missing annotation and genuine observer ambiguity. Include the rear cue, an unrelated bystander and a positive continuity control. Preserve the evidence available at each cut, track revisions, and count shared sources once. Report wrong engagement, misses, abstention, ambiguity handling, replay, cost and parity.
>
> For 2d, propose a reversible attention cue that can occur without steering the base or implying agreement. Give each advisory an expiry, channel, desired visible moment and cancellation rule. Return what the host actually did. Keep protective control independent. Prototype beat prediction separately with a dummy marker and no model call per beat. Test late cues, drift, withdrawal and early tells before building a game. Treat this as a design proposal. Leave live defaults and decision approvals untouched.

### Reference snapshot

- [HORIZON build strategy, especially §§4–6](https://github.com/DoctorWomp/SOMA_CODEC/blob/6976f02af91f48a299f1a8175d4165fee660bb41/docs/HORIZON_BUILD_STRATEGY.md) and [operational architecture](https://github.com/DoctorWomp/SOMA_CODEC/blob/6976f02af91f48a299f1a8175d4165fee660bb41/docs/HORIZON_OPERATIONAL_ARCHITECTURE.md)
- [Sprint 2 plan, especially §§4.5, 5, 6 and 10](https://github.com/DoctorWomp/SOMA_CODEC/blob/6976f02af91f48a299f1a8175d4165fee660bb41/docs/gates/G5_SPRINT2_PLAN.md), [configuration](https://github.com/DoctorWomp/SOMA_CODEC/blob/6976f02af91f48a299f1a8175d4165fee660bb41/configs/horizon.yaml) and [utterance evaluator](https://github.com/DoctorWomp/SOMA_CODEC/blob/6976f02af91f48a299f1a8175d4165fee660bb41/range_service/eval/utterance_labels.py)
- [BET systems and prosodic vector reference sheets · draft PR #65](https://github.com/DoctorWomp/SOMA_CODEC/pull/65). The sheets provide visual references. This document is an independent proposal.
