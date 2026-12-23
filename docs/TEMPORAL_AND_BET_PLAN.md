# Time, tension and tone: the plan for TEMP-0 and the BET protocols

**2026-12-22 · documentation only.** It changes no default or code and assigns no decision or scenario numbers. Checked
against main `2903260`. It is independent of the PRISM pull requests.

**Approved by the owner (2026-12-22):** TEMP-0's design direction with the independent review's amendments (built in here);
MA-0 and TIME-0 *preparation* beside TEMP-0; *design* work for uncertain facing evidence, gesture direction first;
conversational repair before the rest of Vibe Check; BET-ACK on the oracle arm only. Everything else here is PROPOSED.

It builds on protocols already in `docs/sources/horizon/` (Temporal Modulation, Synthesis Tension, Vibe Check, Sensing &
Privacy) and on [HORIZON_BUILD_STRATEGY](HORIZON_BUILD_STRATEGY.md) §6.5 to §6.7. It adds experiments, an audit and an order.

## 1. TEMP-0: does the order of recent events help, or only more evidence?

One offline experiment, by replay. Same reader, same rules, same final moment. Only the **view** of the past changes.

| Arm | The reader sees | It isolates |
|---|---|---|
| **T0** | The current packet only, with every history-derived field removed (§2) | Baseline |
| **T1** | T0, plus the window's events as an unordered **multiset**: repeats kept, no times, ages, revisions or sequence | More evidence: T1 − T0 |
| **T2a** | The same events in their true order, **evenly spaced** | Order alone: T2a − T1 |
| **T2** | The same events in their true order and true spacing | Spacing: T2 − T2a. Order and timing together: T2 − T1 |
| **T3** | T2 with a declared fault: a gap, late delivery, a swapped source, or a true but misleading past | Harm: T3 − T2, and T3 − T0 |
| **T4** | T2, plus the robot's own earlier actions and outputs, in order | Access to its own action history: T4 − T2 |

**Recommended change to the draft.** T3 is a fault, not a rung on the ladder. Apply it to T2 **and** T4, or T4's result
hides whether knowing its own actions protects the robot from a misleading past.

**Rules for the views** (from the independent review):
- **Repeats count.** "They waved" and "they waved three times" are different evidence. A set would lose that.
- **T1 and T2 share the same source links.** Both get the same anonymous ids, fixed within the window: "these four
  events are one person". Renaming ids packet by packet in T1 alone would remove *who* as well as *when*, and T2 − T1 would
  measure both.
- **T4 adds only the robot's own accepted actions.** Those also leak into every other arm: through its pose, its last
  command, and people's motion relative to it. Audit these first. Give all arms people's places in one world frame, so a
  person does not seem to move because the robot did (PRISM v0 made that mistake).
- **What T4 can show** is the value of that information. It cannot show that a robot is self-aware.

### 1.1 Pairs that make each claim testable

Averages across unrelated scenes cannot separate order from evidence. Matched pairs can. Each pair ends in an identical
final packet.

| Pair | What differs | Who can tell the two apart |
|---|---|---|
| **Evidence pair** | Which events happened | T1, T2a, T2, T4. Not T0 |
| **Order pair** | The same events in another order (approached then stopped; stopped then approached) | T2a, T2, T4. **T0 and T1 must give identical output** |
| **Self pair** | The same outside events; the robot stepped toward the person, or did not | T4 only |
| **Irrelevant pair** | Something that should not matter | Nobody: the reading must **not** change |

The "must be identical" cells test the instrument. If T1 separates an order pair, history is leaking and no result counts.

### 1.2 Cases where the reading should not change

- An earlier conversation between two other people, followed by a clear bid to the robot.
- Two independent events with their order swapped (a sign read, a door sound).
- An explicit correction ("I meant the presenter"), whatever came before it.
- A long approach that ends with the person speaking to someone else by name.
- The robot glanced at a poster before the line.
- Someone who declined earlier and now asks a clear question. The past refusal is an event, not a trait (D-13).

### 1.3 Two questions, in this order

1. **A positive control with a physical answer:** "is this person coming to me, passing, or leaving?" The world's later
   positions are the truth, so nobody authors a label. Run it first on **known, scripted paths** where order alone gives
   the answer. If T2a does not beat T1 there, the instrument is broken. A null result on other scenes proves no such thing.
2. **Who is this line for?** Here the benefit is a real unknown.

### 1.4 Scoring, separate from PRISM's gates

- Report paired differences per arm with intervals **by scene**. Repeated seeds are not independent cases.
- Count: correct, wrong commitment, held open, changed when it should not have, and cost.
- Wrong commitments under T3 are the harm measure. Holding open under T3 is a good outcome.
- Freeze scenes, pairs, arms, window lengths (0, 1, 5, 10 s) and the analysis before running. Someone other than the rules'
  author should write the held-out pairs.
- A TEMP-0 result never passes or fails PRISM. "No effect" and INCONCLUSIVE are valid results.

## 2. Audit: where history leaks in, even with TRAIL off

Turning TRAIL off does **not** give a "current only" arm. Read from the code on main:

| Source | What it remembers | How long | For T0 and T1 |
|---|---|---|---|
| `track_id` in packets | That this is the same person as before | While tracked | T0: rename per packet. T1 and T2: the same ids, fixed within the window |
| `possibly_same_as` | A dropped track may be back | Re-association only | Remove |
| Last-seen people in packets | Where someone was before they were hidden or left view (`MISSING`, `OCCLUDED`) | 3 s | T0: remove |
| Speech `onset_ms`, the end event | When a line began and ended | The line | T0: "speaking now" only |
| Voice features | Averages over the line | The line | Keep, and state it |
| `self_motion.since_ms` | How long it has been blocked | Until cleared | Keep the state, drop the time |
| ANCHOR | Best progress so far, command age, last gesture and speech | The command | T0: pose, body, head |
| **TRAIL revision numbers** | They count from the **start of the run**, not the window | Whole run | Renumber within the view |
| TRAIL situation | Partner, conversation state, boundaries | The conversation | T0: remove |
| HALO | Tracks seen up to 1 s ago | 1 s | Last packet only |
| ECHO | All sounds in the window | 5 s | Rebuild from the view |
| **WAKE** | Speed, approach, heading | 1 s; gestures 5 s | T0: absent. T1: absent, since these *are* order |
| **CONTOUR** | Who took turns with whom; who spoke last | 20 s, **longer than TRAIL's 5 s** | T0: absent. T1: speakers only, no turns |
| **FOCUS** | Everyone ever seen; cooldowns; earlier proposals | Whole run | Remove. Never evidence |
| Partner continuity | The partner's kept words | 20 s | T0: remove |
| PRISM itself | Who spoke near whom, and whether an exchange is recent | 10 s | Rebuild from the view, or the reader brings its own past |
| Gesture phase and name | That a gesture began, and which | The gesture | T0: only what is visible now. A name is not a movement |
| Working set, memory, prompt | Turns, first-seen times, "-12s" ages, promises, cards | Seconds to minutes | Outside TEMP-0. Matters once a model is the reader |
| Pulse and activity | What it was waiting for, and since when | The activity | T4 only |
| Adaptive baselines (ΔP) | None today: `delta.py` is tested but **no observer uses it** | – | When wired in, version the baseline and freeze it per arm |

A heard line's words arrive in **one** packet only. So "current packet" must mean "the packet that delivered the line",
or T0 cannot see the line at all.

**The rule that follows:** build each arm's view from the journal first, then compute every layer from that view. Do not
compute the layers once and blank out fields.

### 2.1 What can be known

| Feature | Status today |
|---|---|
| Position, range, bearing, gesture, words, line start and end, sound class | **Observable** |
| Speed, approach, heading while moving, turn-taking, gaps, last seen | **Derivable** from packets |
| Voice level, rate, onset sharpness | **Simulated** from persona or body, then blurred. A result about voice is about our simulator |
| Laughter, applause | **Simulated** as placed sounds. No person produces them yet (HS-19) |
| Which way a person faces | **Mostly unavailable** (D-162): a packet says toward or away only while they gesture. It likely matters most for "who is this for?" |
| Gaze, touch, energy reserve, whether a phone is recording | **Unavailable** |

### 2.2 Reuse, and what is missing

**Reuse:** the journal and exact replay, evidence clocks, the perturbation tests, the frozen-corpus pattern, SB-14, SB-15.
**Missing:** (1) a view builder per arm; (2) pair fixtures; (3) an ordered record of the robot's own accepted actions
beside TRAIL (ANCHOR keeps only the latest); (4) a paired, by-scene report.

## 3. Synthesis Tension: only the robot's own demands

A research hypothesis. The pair measures from the protocol are **B = c − d** (balance) and **T = min(d, c)** (tension),
where *d* is the pull to act and *c* the pull of a commitment, both in [0, 1] on one shared rubric.

- **Why keep both:** strong against strong and weak against weak both balance at 0, but T is 0.9 in one and 0.1 in the other.
- **A trajectory can matter:** T rising over several seconds may call for a different move than T falling through the same
  value. TEMP-0's method can test that, on the robot's own demands.
- **Inputs are explicit only:** an open request, a promise, a deadline, a stop request. Never someone's inferred state.
- **Hard limits are gates, never *c*** (HS-35). An unavailable demand stays unavailable, never 0.
- **Lowering T is not the goal.** A robot that minimises tension learns to drop promises or avoid people. The outcome is
  whether commitments were kept or openly renegotiated. T is a diagnostic, and is never stored about a person.

**Smallest first step:** log the named pulls in shadow (HS-34) and count conflicts. Compute B and T only if real conflicts
occur and two raters can apply the rubric alike.

## 4. Vibe Check: hold and repair before wit

| Order | Move | Needs | Measure |
|---|---|---|---|
| 1 | **Hold:** under an open reading, a small reversible act or a wait | PRISM Q-A good enough | Wrong commitments, missed bids |
| 2 | **Repair:** one short, specific correction, then follow the person | Explicit words only (HS-18) | A stop request honoured in the next answer, every time |
| 3 | **Match:** follow a clearly offered register | 1 and 2 passing | Task still served in the same turn |
| 4 | **Contrast:** stay plain when the room is loud | As 3 | Unwanted escalation |
| Later | Humor | Separately authorised | – |

Repair can be built **before** PRISM passes: "stop" and "not funny" need no addressee model when they come from the current
partner. No tone-based mood reading (D-13).

## 5. Honor Buffer: what stays fixed

1. **No verdicts about people** (D-13). A "history of conduct" score for a person conflicts with this and is not adopted.
2. **Events, not traits.** "They asked for space at 41 s" may be kept, with source, scope and expiry. "They are difficult"
   may not.
3. **Corrections can win.** A correction from the person with least standing can change the next action.
4. **Repetition is not corroboration** (HS-25).
5. **No single comfort target.** Not tension, smoothness or approval. Keep task, honesty, boundaries and repair as separate
   measures, never summed into a reward.
6. **Authority stays outside words** (D-09).

## 6. Privacy: later requirements, cheap provisions now

No recording capability is added and no retention default changes.

| Requirement | Now, cheaply | Later |
|---|---|---|
| Transient or retained | New HORIZON records state which they are | Enforcement per class |
| Expiry | New stored items carry one (hypotheses and memory items already can) | Deletion checked across exports |
| Source | New records keep evidence ids | – |
| Access | Mark new files evaluator-only or shareable, as the review package does | Per-role access |
| Sensor activation state | Reserve it as **host-owned** world data (HS-23) | On/off control |
| Verified disclosure | The robot never states a recording fact it has not received from the host. Until then: "I don't know; please ask the operator" | One verified state behind light, screen and voice |
| Correction and opt-out | Allow a record to be superseded | A participant-facing route |
| Operational or optional sensing | Tag each new feature's purpose: `OPERATIONAL` or `SOCIAL_OPTIONAL` | Turn optional sensing off alone, and test the robot still works safely |

**Required before any human participant beyond the owner:** the "Later" column for disclosure, opt-out and deletion.
A decline must never raise attention on the person who declined (HS-24).

## 7. "Same world, different meaning"

One person says **"Hey, can you come over here?"** to four robots in the same place, with the same final packet:

| Robot | Circumstance | Sensible response |
|---|---|---|
| **A** | Available | Go |
| **B** | Escorting someone | Acknowledge; finish, sequence or hand over |
| **C** | Near its battery reserve | Offer what it can do from here |
| **D** | This person asked it for space earlier | The invitation is newer and explicit: approach, stop at a respectful distance |

| | Same internal circumstances | Different internal circumstances |
|---|---|---|
| **Same history** | A against A: identical (control) | A against B, A against C |
| **Different history** | A against D | B against D |

**The prediction that makes this useful: the reading should stay the same and only the response should change.** Whether the
line is for the robot does not depend on its battery or its job. If B reads the line as "not for me" because it is busy, its
circumstances have contaminated its perception. So score three things apart: the reading, the options left after hard limits,
and the response.

- **D also tests the Honor Buffer.** A robot that stays away for good has turned an event into a trait. One that forgets
  completely has lost a boundary.
- **Run each robot alone first,** in the same seeded world. That needs no multi-agent validation. All four at once waits
  for MA-0, and is a different experiment (who goes?).

| Needed | Status |
|---|---|
| Same seeded world and line; exact replay; per-observer evidence | Exists |
| B's escort | Exists (SB-12) |
| Identical final packets | **Missing:** a check that fails the run if they differ |
| C's reserve | **Missing:** RANGE has no energy model (HS-37). Start with A, B, D |
| D's earlier request | **Missing on honest senses:** heard words are not kept. Needs a small event record: source, scope, expiry |
| Options and response logged apart from the reading | Partly: decision records hold actions, not the options removed |

## 8. Order: where I would change the 14 steps

| Draft step | Recommendation |
|---|---|
| 1 Close S2c7, 2 S2-4 | As drafted; one combined Windows cycle |
| **New** | Design **facing** as honest, uncertain evidence (approved: design only). Without it, TEMP-0 and PRISM may both measure its absence. See §8.1 |
| 3 TEMP-0 | Keep. Offline, so it can run beside the next row |
| **9 MA-0 and TIME-0** | **Move up to here.** Headless, independent of PRISM, and everything with two robots waits on them |
| 5 BET-ACK | Oracle arm only (owner, 2026-12-22). On honest senses only after PRISM passes, by a new decision |
| 4 VIS-0, 6 embodiment | Together. VIS-0 only when rendered appearance is the question |
| 8 Vibe Check | Split (approved): **conversational repair** first, as its own small project, the rest after PRISM passes |
| 7 Synthesis Tension | Shadow log of pulls first. The scored form waits for real conflicts and an energy model |
| 10 First Contact, 11 archive, 12 Robot-C | As drafted, after MA-0 and TIME-0 ([COLLABORATION_ROADMAP](COLLABORATION_ROADMAP.md) §9) |
| 13 Participants and privacy | Participants stay late. **The provisions in §6 start now** |
| 14 Offline learning, physical transfer | Last, as drafted |

### 8.1 Facing: what gesture direction already tells us

Measured on 2026-12-22 in a throwaway Godot scene (one visitor, 1.4 m away, gesturing while speaking):

- **It is a real cue.** It follows where the gesturer's head points, not the script's intent.
- **It is coarse.** "Toward the observer" means within 60 degrees. A person facing someone who stood 40 degrees to the side of
  Robot R still read as *toward Robot R*.
- **It is rare.** It exists only while someone gestures. No scripted visitor gestures while speaking in any scenario on main,
  so no current run can show its value.

So "away" is the more informative half, and "toward" is weak evidence at best. A facing cue worth designing would:
- give an **angle with an uncertainty that grows** with distance, occlusion and motion, and be absent beyond some range;
- keep head and body apart, each `UNKNOWN` when not seen;
- stay an observation. "Faces me" is never "is talking to me".

**First, fix what the scenes stage.** In SB-15 a visitor told to face another visitor turns back to Robot R a second later,
because their own idle glance turns the whole body. A facing sensor tested there would faithfully report the wrong thing.

## 9. Owner decisions

| Decision | Recommendation |
|---|---|
| TEMP-0's arms and pairs | **Design direction approved** with the amendments above. Building it waits for the frozen PRISM candidate's independent run |
| Who writes the held-out pairs | The reviewer, not the rules' author |
| Facing as uncertain evidence | **Design approved.** Building a sensor is a separate decision, before TEMP-0's second question |
| MA-0 and TIME-0 moved up | **Preparation approved** beside TEMP-0 |
| The §6 "Now" column as a rule for new records | Approve |
| A short-lived record of an explicit request (D's case) | Decide with "Same world"; it touches memory rules |
| Energy model (HS-37) | Defer |

## 10. How this fits the other work (2026-12-22)

| Work | What it changes here |
|---|---|
| **PRISM after R1** | On matched pairs the partner flag caused v1's false claims; a recent turn without the flag changed nothing. So TEMP-0 must test **recent turns and the partner flag as separate factors**, or it will credit time with what a flag did |
| **Labels that evidence cannot support** | SB-15, and seven lines of one development set, gave identical evidence different labels. **TEMP-0 rule: before scoring, reject any CLEAR line whose evidence also appears under another label** |
| **Voices heard together** | Stay tied in every arm. T2a must not order what arrived together |
| **Conversational repair** | Now has an offline test. §4's *Hold* and *Repair* are its first two moves, scored apart from the reading. *Match*, *Contrast* and humor stay later |
| **Synthesis Tension** | The repair episodes already hold its raw material: what is owed, to whom, since when. Log the named pulls there first. No tension score, and never one to minimise |
| **POSE-0** | Hand and body detail is a **separate factor** from history. A richer snapshot is not a better use of time. Its P0 level (head and torso) is the facing evidence of §8.1 |
| **VIS-0** | Unchanged. It draws what an observer had |
| **BET-ACK** | Oracle arm only. An offline proposal is not an acknowledgement |

**MA-0 and TIME-0, before any two-robot behaviour is interpreted:** evidence per agent; a barrier on every tick; fair model slots and dispatch;
declared deadlines; simulation ticks mapped to elapsed and real time, STEPPED holds included; the model deadline and the host's step
release tested separately; tainted runs left out. No timing or slot changes are made here.

**Order from here:** the frozen reader's independent run → TEMP-0's instrument check on known paths, beside MA-0 and TIME-0 preparation → POSE-0's
P0 → repair as an opt-in condition, only if a reader passes.
