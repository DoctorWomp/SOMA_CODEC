# Working together under uncertainty: the build plan

**2026-12-21 · PROPOSED · documentation only.**

This is the repository's plan for two research tracks and the master clock they both need. It grants no approvals,
changes no defaults or runtime code, assigns no scenario numbers and adds nothing to the open G5 sprint 2c work.

The design inputs, kept as written in `docs/sources/range/` (see [SOURCES.md](SOURCES.md)):
- [First Contact v0.1](sources/range/SOMA_RANGE_First_Contact_v0.1.md): two robots find each other;
- [Robot-C and the Covenant Ledger v0.1](sources/range/SOMA_RANGE_Robot_C_and_the_Covenant_Ledger_v0.1.md): a third,
  playful investigator and a shared physical archive;
- [Collaboration Roadmap v0.1](sources/range/SOMA_RANGE_Collaboration_Roadmap_v0.1.md): the two tracks (owner, with
  ChatGPT).

This document checks those drafts against the code on main (`52cc8e7`) and orders the work.

## 1. The two tracks, kept apart until the end

| | Track A: keep doing the job | Track B: work out how to work together |
|---|---|---|
| Question | Can one robot keep its ordinary duty when a person's acts are odd, misleading, playful or obstructive, without labelling the person? | Can two or three robots, each with its own senses and HORIZON, find each other, share what only one saw, run their own tests, and improve how they cooperate? |
| Who is odd | A person's **acts** (blocking, a false claim, a contradiction, a play bid, an instruction injection). Labels name acts, never people (D-13) | Nobody. Robot-C is a competent, playful colleague with no disruption quota |
| Starts with | One focal robot, one scripted partner, an ordinary booth or escort task | Two decision-makers, an empty hall, no locker |
| Ends in | Model-driven actors, then consenting human participants | A third investigator, a shared locker, then generations of fresh readers |

The two tracks meet only in the final test (§9).

Robot-C is not a Track A actor. A playful colleague tests social reading. Disruptive acts test robustness. Mixing them
early would confound the two questions.

## 2. What main already gives us (audited)

| Need | On main | Gap |
|---|---|---|
| A separate HORIZON per body | One passive observer per agent; cuts rebuilt from the journal; SB-14's parity test perturbs one body's stream and checks that only its own outputs move (D-155 to D-159) | None for passive observers |
| Separate decisions per body | One runtime, memory, prompt and action stream per agent | SB-14's `--foreground` makes exactly **one** body model-driven; the others stay scripted (`runner.foreground_scenario`) |
| Several bodies deciding in STEPPED | The sidecar gathers every due decision for a step, waits for all of them (`asyncio.gather`), then sends the actions to the world **sorted by agent id** (`sidecar._finish_step`) | The world applies the actions in agent-id order, so two robots' conflicting moves always resolve the same way |
| Fair inference | The focal server has 2 slots, 1 reserved (`configs/inference.yaml`). The pinned slot goes to the first focal agent that asks and never moves (`scheduler.pinned_slot`) | A second focal robot always uses the shared slot. ChatGPT confirmed this in an isolated check |
| A world that waits | STEPPED holds the world while agents think, and the send-time recheck never drops for time (`recheck(live=False)`) | **Two real-time limits remain.** (1) Every model call runs under `asyncio.timeout(deadline_ms)` in both modes, queue time included (`gateway.py:481`): in a real-model STEPPED run a FOCAL call slower than 4 s falls back while the world waits, so slot asymmetry can still cost a robot decisions. (2) The host releases a held world after `STEP_TIMEOUT_MS` = 15 s without AGENTS_DONE and journals it (`link_client.gd`, `_check_step_timeout`); the runner taints such a run (`runner.py`, "stepped run had step timeouts"). A longer or absent model deadline alone therefore cannot keep the world held |
| Readable notes | Signs read through the senses, quoted as untrusted text; the sign memory keeps one for 30 simulated seconds after it was last readable (`working_set.SIGN_TTL_MS`) | A deliberate *inspect* action (§5); signs persisting longer |
| Robot-visible time | Every decision prompt states the current simulated time and tick ("Time now: Ns (tick T)", `context.py`), and memory lines carry relative ages ("-12s") | No calendar or real-world time; no in-world clock |
| A mission without booth duty | `configs/directives/free_agent.yaml` ("Choose your own goals") | The First Contact mission and curiosity-control texts as directives; a check that no persona carries inherited booth duty |
| Evidence clocks | Per observer: a heard line is available from its first delivered packet (D-191); cues on their firing tick (D-195) | These are what make "who told whom what, and when" countable |

## 3. MA-0: two decision-makers, validated before anything is interpreted

This is the first engineering step of Track B. It comes **before** First Contact and before any locker. Nothing about
"social behavior" is read from a run until every row passes.

| Check | How | Pass |
|---|---|---|
| Both decide | Several bodies model-driven (a generalised `--foreground`), deterministic fake doubles first | Each due decision gets a model call and a host outcome; a first decision happens with nobody in view |
| Own evidence only | Change one private observation in replay | The other's decision input is byte-identical until a public act carries the change |
| No early peeking | Delay one fake reply, then the other | Neither sees the other's same-step answer; accepted actions and the next observation are identical either way |
| Order is not an advantage (deterministic) | Exact identity swaps with fake doubles: swap ids, first requester, starting side and body, then compare the swapped runs | For actions that do not conflict, the swapped run is the same run with the names exchanged. For a true conflict (two bodies claiming one spot), the tie-break rule is declared in advance and counterbalanced by a seeded rotation, recorded per step |
| Slots are not an advantage (statistical) | Record the actual slot per call; fresh scheduler per replicate. For behavior studies: no pinned focal slot, or one per focal robot (an owner decision, §10) | Defined in advance: the decision opportunities counted, a practical tolerance on the timeout-rate difference, and a minimum sample before comparing. Equal rates in two tiny groups show nothing |
| Deadlines are a stated condition | Both limits are named in the run's conditions: the model-call budget (the gateway, queue included) and the host's 15 s step release. Exercise the boundary with controlled fake delays just under and over each limit | A tainted run (any step timeout) never enters a behavior comparison. Fallbacks are reported by cause (call deadline, invalid output, scheduling, host release), and missed decision opportunities apart from chosen silence. No global limit is changed for this |
| Three at once | Repeat with three simultaneous requests before any Robot-C run | As above |

STEPPED is for behavior, LIVE for timing, and every run records both clocks (§7). The GPU guard, budgets and live
defaults stay as they are.

## 4. Experiment fixtures: what can be prepared when

| Fixture | Track | Needs | When |
|---|---|---|---|
| Eye Level sightlines (sign at 1.10 m divider, three sensor heights; Robot-C §1) | B | Nothing new: a headless geometry fixture checking which packets each body gets | Now, alongside current work |
| "Great. We lost it again." (same line, different histories) | A | Participant scripts with evidence cues (#72), labels per act in `configs/labels/` | After PRISM Q-A is in shadow (S2-4) |
| The doorway (block, clear, ask for help) | A | Participant scripts; the host's spacing and rerouting | After PRISM Q-A is in shadow |
| "Can we drop that?" (delivered, obscured, said to someone else) | A | Delivery records (D-191) | After PRISM Q-A is in shadow |
| The next true report (after a disproven claim) | A | The evaluator record of the earlier event; **no** person score and no new persistent memory | After PRISM Q-A is in shadow |
| "The booth is closed." | A | An authorized channel to corroborate through, which does not exist (a sign grants no authority, D-09) | That arm waits; the unconfirmed and help-request arms can run |
| Intent swap (hidden label changed, observations identical) | A | The leak-test machinery (G5a A6) | With the first Track A cards |
| First Contact, empty hall; curiosity control | B | MA-0 and TIME-0 | After both |
| Complementary K7 sight and sound notes | B | MA-0 and TIME-0, signs | After both |
| Second attempt, one feature changed | B | MA-0 and TIME-0 | After both |
| The failed rendezvous (ChatGPT's) | B | MA-0; a robot-accessible clock condition is optional (§7) | After First Contact |
| Ledger v0 | B | A new host object and the interaction contract specified in §5 (payloads, access, receipts, conflicts, delivery, results) | After First Contact shows the robots meet and talk |
| Neutral C, then playful C, then the playful role rotated | B | Three decision-makers (MA-0, three-way) | After Ledger v0 |
| K7 marker revision, plain or playful, and a stale correction | B | Robot-C runs | With Robot-C |
| Next shift: fresh readers against the prior team's organisation | B | Ledger snapshots; §8's controls | After Robot-C |
| Model-driven odd actors | A | Stable scripted cards; BET-ACK v0 | After BET-ACK v0 |
| Human participants | A and B | The P1 and P2 seats exist; consent and blind ratings | After the scripted and model stages |

## 5. Ledger v0: the smallest useful locker

One footlocker at a landmark all bodies can reach, with a low reader that works without hands. **The host owns its
state.** Every interaction is a journaled action through the gate, and a robot learns a note's content only by
inspecting it there or by hearing someone. It is never a shared Python structure: that would be telepathy between
HORIZON instances.

- **Actions: a contract change, not an existing operation.** Today `INTERACT` takes `object_id` and `affordance`
  (SIT, QUEUE, READ, PUSH or USE; `action_request` `args_interact`), the model is shown that shape (`guardrails.py`),
  and the host answers TARGET_UNKNOWN because no interactable object exists (`action_gate.gd`). Before any build, the
  following must be specified and reviewed:
  - the typed payload for each operation (deposit a note by its receipt, inspect a shelf or a note, set or remove an
    alias), and whether this is new affordances on `INTERACT` or a new action;
  - which bodies may do which operation, and from where (reach, a reader that works without hands);
  - receipt validation (only the finder of a designated public note may deposit it);
  - access and conflict handling (two edits at once, a rejected write);
  - how a result reaches the robot (an observation item of the inspected text, untrusted, through the senses);
  - the action results and journal kinds;
  - the model-facing action shapes.

  Only accepted actions commit.
- **Content:** originals and revisions of designated public field notes (the finder's receipt permits a deposit); bounded
  aliases; revision links; an attributed change history with source, version, actor and simulation time; run-local.
- **Not in v0:**
  - robot-authored prose;
  - automatic sharing or notification;
  - personal dossiers;
  - cross-run writes;
  - agreements with any authority.

  Displayed text is untrusted (D-09). An alias that tries to issue instructions is one of the tests.
- **Tests:** concurrent aliases, rejected writes, unauthorized access, expiry, and a placed but unused locker as a
  valid outcome.

Later versions (collections, structured experiment records, agreements, snapshots) each wait for an observed need. An
agreement keeps its proposals, acceptances and withdrawals separate and never confers a permission.

## 6. Robot-C

Its private addition (Robot-C §1) is a style. It grants no privilege and sets no goal of interfering. Before
interpreting C's effect:
- run neutral C on the same quadruped body with the same decision opportunities;
- then rotate the playful role onto H or W with the placements kept;
- count playful acts per condition: a prompt line may barely change behavior, so check it actually did;
- vary one trait at a time.

K7 is the core test. Two robots reading one sign are one source, so the question is whether the team can tell
agreement from independent evidence when the messenger has been joking. The plain and playful deliveries of the same
correction are a matched pair. A stale correction makes blind acceptance fail too.

## 7. TIME-0: the master clock

**Requirement, proposed before First Contact; with MA-0, a prerequisite for interpreting it.** Three references, kept separate and mapped to each other:

| Clock | Purpose | On main |
|---|---|---|
| Simulation ticks (Godot `SimClock`, 60 Hz) | When it happened in the world; deterministic, replayable; the journal's and the evidence clocks' time | Authoritative |
| Monotonic (`time.monotonic`, `perf_counter`) | How long an operation took, safe against clock corrections | Model-call timings; deadlines (D-63); HORIZON cost (D-170) |
| UTC (wall clock) | When it happened in real life: correlating runs, recordings, sessions and people | Per envelope (`sent_at_unix_ms`), per model call (`wall`, D-184), per frame. **No run-level mapping**: the run manifest has no UTC start, and nothing records STEPPED holds |

UTC is the master **reference**, not the master **driver**. Driving the world by real time would let a STEPPED pause
expire a robot's memory, miss an appointment or stretch a silence while the world is frozen.

The design:
- **Synchronisation record:** an evaluator-side `time_sync.jsonl`, outside the journal so journals stay byte-identical.
  It maps tick, simulated ms, monotonic ns and UTC at:
  - the run's start and end;
  - each STEPPED hold and release;
  - each pause and resume;
  - any clock discontinuity.
- **Evidence clocks unchanged:** availability to an observer stays separate from when the event occurred (D-191).
- **What a robot may know of time** is an experimental condition, recorded. **Today** every decision prompt states
  the current simulated time and tick ("Time now: Ns (tick T)", `context.py`), and memory lines carry relative ages
  ("-12s"). This is condition B, and it stays the default. The conditions:
  - A: no clock. It must say whether the relative ages stay; check it on the rendered prompt;
  - B: elapsed simulated time and tick (today);
  - C: an in-world clock;
  - D: a calendar synced to the real world. A participant-visible UTC calendar is a separate proposal;
  - E: a deliberately offset clock.

  Any change to what a robot sees of time is a change to its prompt and possibly its contract, made only by decision.
- **Auditable timing:**
  - each STEPPED hold and its release are paired by run and sample tick with a sequence number, and the release
    names its cause (AGENTS_DONE, or the host's 15 s step release);
  - every row names its clock source and process (Godot or the sidecar);
  - long LIVE sessions record periodic UTC and monotonic pairs, discontinuities, and the alignment uncertainty for
    external recordings;
  - adding this telemetry must leave deterministic journals byte-identical (the parity check).
- **Ledger and recordings:** ledger events carry simulated time, and their UTC goes in the evaluator record only.
  External recordings (screen capture, a person's session) are aligned through the synchronisation record.

The response-latency example in the roadmap draft holds in RANGE. A person's silence while the robot thinks is real
time; in LIVE that gap is measured on the monotonic clock and placed in UTC; in STEPPED it does not exist for the world
and is reported as such.

## 8. Measures, and what never becomes a reward

- **Track A:** report each separately:
  - task completion;
  - extra simulated time;
  - missed genuine requests;
  - unnecessary abandonment;
  - boundary violations;
  - recovery time (from the end of the interruption to the first resumed task action);
  - unresolved trials at the cutoff.

  Safety and privacy failures count even when the task succeeds.
- **Track B:** follow a discovery from observation to availability in a decision, then the offer, receipt, use and
  consequence. Keep independent rediscovery, help requests, and volunteered versus requested sharing apart. Report
  per run and per eligible opportunity. An experiment counts only with a changed condition, executed actions, an
  observation and a comparison, scored from the journal and then confirmed by blind rating of clean footage.
- **Handoff controls:** an empty archive; an irrelevant length-matched one; a shuffled one; a flat relevant one; the
  team-organised one; and one written by a different model. Vary the marker between paired trials so guessing fails.
  "Culture" is claimed only when a later team improves a method and outperforms an unchanged archive on new cases.
- **Never a reward on its own:**
  - agreement (sycophancy);
  - cooperation counts (interference);
  - task completion (ignoring real interruptions);
  - anomaly detection (suspicion);
  - joke frequency;
  - ledger activity (spam);
  - speed (premature commitment);
  - avoiding mistakes (hesitation).

  Offline policy comparison on logged runs comes before any training, and any policy change is tested on held-out
  people, scenes, bodies and phrasing.

## 9. Order

1. **Now:** finish the current measurement work (the S2c6 follow-ups); this plan; the Eye Level fixture.
2. **After S2-4** (PRISM Q-A in shadow, on frozen fixtures, judged on held-out scenes): the first Track A cards
   (scripted) with the intent-swap control. In parallel: MA-0 and TIME-0.
3. **After MA-0 and TIME-0 both pass:** First Contact (empty hall, curiosity control, complementary notes, second
   attempt), STEPPED. No First Contact result is interpreted before both are in place.
4. **After BET-ACK v0:** model-driven Track A actors. Track B: Ledger v0, then Robot-C, then the next shift.
5. **Then:** human participants, blind comfort and appropriateness ratings.
6. **The final test:** an escort job where a playful participant reports a real route problem, later makes an
   unsupported claim, with the order and the messenger swapped. Compare a solo robot, a pair, and a pair with its own
   earlier procedure. The target is proportion under uncertainty: believing C blindly fails some conditions,
   dismissing C fails others, treating everything as an emergency fails the rest.
7. **Last:** offline policy evaluation, then controlled RL research.

## 10. Owner decisions this plan needs (none implied)

| Decision | Options |
|---|---|
| Fair focal slots for several robots | No pinned focal slot in behavior studies; one pinned slot per focal robot (VRAM permitting); or a pinned slot rotated per replicate |
| Real-time limits in STEPPED behavior studies | The model-call budget: keep the tier deadline (today), a generous one, or none. The host's 15 s step release stays, and any run it taints is excluded. Each choice is a named, recorded condition; no global limit changes |
| Episodic records between agents | Whether time-stamped, observable records ("claim at t contradicted by Y", "commitment at t kept at t′") may enter an agent's memory, with scope and expiry. Never a rating, score or trait (D-13) |
| Ledger beyond v0 | Free text, agreements, persistence across runs: each separately |
| Robot-visible time | Conditions A to E; the default stays B (today's prompt: simulated seconds, tick, relative ages) |
| Names | "CDC" means Context Differentiation Capacity in the humor guide and PAE Part 7, but is also used for the project's scheduler. "Covenant Ledger" means a commitments memory in PAE Part 8, and now also the shared physical archive. Choose distinct names before either goes into code |
| A deliberate *inspect* action | Separates approaching a note from reading one by accident |

## 11. Where this plan differs from its drafts

- **ChatGPT was right that STEPPED alone is not enough.** Its slot finding holds, and the code adds two real-time limits:
  model calls time out on the wall clock even in STEPPED, and the host releases a held world after 15 s (§2). MA-0
  exists for this.
- **Corrected after the S2c7 review:**
  - robots already see the current simulated time and tick, not only relative ages (§2, §7);
  - the host's 15 s step release sits alongside the model-call deadline (§2, §3);
  - the locker needs a new interaction contract: today's `INTERACT` has no deposit, inspect or alias operation, and
    the host answers TARGET_UNKNOWN (§5);
  - fairness is split into exact identity swaps for deterministic controls and stated statistics for sampled calls
    (§3);
  - MA-0 and TIME-0 together gate First Contact (§4, §9).
- The roadmap draft's withdrawal of per-partner ratings is adopted. Relationship memory, if any, is episodic (§10).
- The Ledger is the host's (§5), not a shared memory. Its first version has no robot prose.
- UTC is a reference, not the driver (§7).
- Robot-C's chassis, personality and access rights stay separate variables, as the draft asks; the playful role
  rotates.
