# Time, tension and tone: the plan for TEMP-0 and the BET protocols

**2026-12-22 · PROPOSED · documentation only.** It approves nothing, changes no default or code, and assigns no decision
or scenario numbers. Checked against main `2903260`. It is independent of the PRISM pull request (S2-4).

It builds on protocols already in `docs/sources/horizon/` (Temporal Modulation, Synthesis Tension, Vibe Check, Sensing &
Privacy) and on [HORIZON_BUILD_STRATEGY](HORIZON_BUILD_STRATEGY.md) §6.5 to §6.7. It adds experiments, an audit and an order.

## 1. TEMP-0: does the order of recent events help, or only more evidence?

One offline experiment, by replay. Same reader, same rules, same final moment. Only the **view** of the past changes.

| Arm | The reader sees | It isolates |
|---|---|---|
| **T0** | The current packet only, with every history-derived field removed (§2) | Baseline |
| **T1** | T0, plus the window's events as an unordered set: no times, revisions or sequence | More evidence: T1 − T0 |
| **T2** | T0, plus the same events in their true order and spacing | Order: T2 − T1 |
| **T3** | T2 with a declared fault: a gap, late delivery, a swapped source, or a true but misleading past | Harm: T3 − T2, and T3 − T0 |
| **T4** | T2, plus the robot's own earlier actions and outputs, in order | Self-awareness: T4 − T2 |

**Recommended change to the draft.** T3 is a fault, not a rung on the ladder. Apply it to T2 **and** T4, or T4's result
hides whether knowing its own actions protects the robot from a misleading past.

### 1.1 Pairs that make each claim testable

Averages across unrelated scenes cannot separate order from evidence. Matched pairs can. Each pair ends in an identical
final packet.

| Pair | What differs | Who can tell the two apart |
|---|---|---|
| **Evidence pair** | Which events happened | T1, T2, T4. Not T0 |
| **Order pair** | The same events in another order (approached then stopped; stopped then approached) | T2, T4. **T0 and T1 must give identical output** |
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
   positions are the truth, so nobody authors a label. Order must help here. If it does not, the instrument is broken.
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
| `track_id` in packets | That this is the same person as before | While tracked | Rename per packet |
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
| **New** | Decide on **facing** as honest, uncertain evidence. Without it, TEMP-0 and PRISM may both measure its absence |
| 3 TEMP-0 | Keep. Offline, so it can run beside the next row |
| **9 MA-0 and TIME-0** | **Move up to here.** Headless, independent of PRISM, and everything with two robots waits on them |
| 5 BET-ACK | On the oracle arm now, if approved. On honest senses only after PRISM passes |
| 4 VIS-0, 6 embodiment | Together. VIS-0 only when rendered appearance is the question |
| 8 Vibe Check | Split: **Repair** right after BET-ACK, the rest after PRISM passes |
| 7 Synthesis Tension | Shadow log of pulls first. The scored form waits for real conflicts and an energy model |
| 10 First Contact, 11 archive, 12 Robot-C | As drafted, after MA-0 and TIME-0 ([COLLABORATION_ROADMAP](COLLABORATION_ROADMAP.md) §9) |
| 13 Participants and privacy | Participants stay late. **The provisions in §6 start now** |
| 14 Offline learning, physical transfer | Last, as drafted |

## 9. Owner decisions (none implied)

| Decision | Recommendation |
|---|---|
| TEMP-0's arms and pairs, with T3 applied to T2 and T4 | Approve the design; build it after S2-4's review |
| Who writes the held-out pairs | The reviewer, not the rules' author |
| Facing as uncertain evidence | Decide before TEMP-0's second question |
| MA-0 and TIME-0 moved up | Approve |
| The §6 "Now" column as a rule for new records | Approve |
| A short-lived record of an explicit request (D's case) | Decide with "Same world"; it touches memory rules |
| Energy model (HS-37) | Defer |
