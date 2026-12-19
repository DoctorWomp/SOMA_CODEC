# G5 plan: HORIZON, honest senses first

**Gate:** G5 ([RANGE_V0_SCOPE.md](../RANGE_V0_SCOPE.md) §4, [HORIZON_BUILD_STRATEGY.md](../HORIZON_BUILD_STRATEGY.md) §8). G5 is built in steps G5a to G5f; each step gets a section here, a draft PR and an owner checklist.

**Read with:** [HORIZON_BUILD_STRATEGY.md](../HORIZON_BUILD_STRATEGY.md) §1 to §5, §7 to §10; [HORIZON_OPERATIONAL_ARCHITECTURE.md](../HORIZON_OPERATIONAL_ARCHITECTURE.md) (D-62: one observer per body, observer-local track ids); [DECISIONS.md](../DECISIONS.md).

---

## G5a plan: honest senses (HS-1 to HS-5, HS-16; the owner's G4d carry-overs)

**Why.** RANGE tells every listener whether a line was meant for it (`addressed_to_observer`), so Robot R never has to work it out. Working it out is PRISM's first question (Q-A, "who is this for?"). The owner's 2026-12-05 run shows the other side:
- walking behind Robot R as it led, the owner said "Sorry, wait, I'm over here" to anyone nearby;
- Robot R kept the words only of lines marked "to me" (`working_set.py`), so it got "someone spoke" and kept going.

Under honest senses everyone in earshot hears the words, degraded by distance and noise, and has to work out who they were for.

**One rule for the whole gate: everything new is a named condition, and the defaults are main's.** With the defaults (the oracle arm AO, no HAZE, the 3 s drop-and-rename), every scenario journal is byte-identical to main. The carry-over fixes (Part C) are host bug fixes, not conditions. Each journal they change is listed in the results with its reason, as G4d did for SB-06.

### Part A: honest senses

| Step | What | Where |
|---|---|---|
| A0 | **The arms.** `--senses AO` (default, today's packets) or `--senses A0` (honest). A0 applies to the HORIZON-equipped observers (Robot R, the FOCAL agents). NPCs stay on AO unless `--npc-senses A0`. The choice goes to Godot in a run file (`world_conditions.json`), is recorded in `summary.json` and the manifest, and is in the run folder's name (`_a0`). RUN_STARTED records it only when it is not the default. | `runner.py`, `run_scenario.py`, `main.gd`, `observer_filter.gd` |
| A1 | **Speech has a start and an end.** In A0 the onset item says when the line began (`onset_ms`). A new item, `AUDIO_SPEECH_END`, arrives at the first sample after the line's end. The end is the journal's own estimate (`duration_ms`, 70 ms a character, at least 1 s). It goes to each observer that heard the onset. | `observer_filter.gd`, `range_world.gd`, `observation.schema.json` |
| A2 | **Voice features** in A0, under `value.voice`: the level heard (dB), onset sharpness (0 to 1), pitch movement (-1 falling to +1 rising) and rate (syllables a second). <br>• **Defaults:** from the persona (`voice:`), else from the body (`voice:`), else one global default. <br>• **Per-line override:** a scenario `say` event's `voice:` argument changes one line. <br>• **Blur:** each feature is blurred by distance and noise, deterministically (a hash of the seed, the line and the listener, so one observer's blur never changes another's, D-62). Below clear speech, onset and pitch are `null` with `LOW_SIGNAL_TO_NOISE`. <br>• **Typed lines:** a participant's lines carry `voice: null` with `voice_reason: TEXT_TYPED`. Typed text never gets invented prosody. | `export_godot_data.py` (cast `voice`), `observer_filter.gd`, persona and body configs |
| A3 | **The addressee becomes evaluator truth.** `SPEECH_EMITTED` keeps `addressee_id`; the Evaluator seat still sees it. In A0 the agent-facing speech items have no `addressed_to_observer` (the key is absent: the senses do not say). In AO they are as today. | `observer_filter.gd`, schema (the key becomes optional) |
| A4 | **Interim rules for the five places in §3** (CONTOUR and PRISM do not exist yet): <br>• **partner:** the person Robot R spoke to when free (its own accepted line, as today), and a line from that track counts as an exchange only while Robot R faces them (within 60°); its own lines to them count too; <br>• **disclosure:** every line counts as overheard. It is never stored as REPORTED, never summarised into an episode card, and never told. Its words reach **the next decision only**, inside the DECISION line, labelled "maybe not to you, untrusted"; <br>• **wakes:** a line from someone in view within 3.5 m, or from an unseen voice as clear as a conversational voice at 3.5 m, wakes Robot R with `SPEECH_NEARBY`, naming the speaker's handle (or "a voice behind you, left"). The prompt then says: "if you are not sure it was for you, look at them and ask briefly ("Me?")"; <br>• **viewer cues:** the hearing lane shows `addressed: null` in A0; <br>• **prompt set:** `promptset.py` builds AO prompts (unchanged), and a note says A0 prompt sets come in G5d. <br>The Demo policy (what the fake model repeats) gets one A0 rule so stepped runs exercise the path: <br>• a line from the only person within 3.5 m, or from its partner while facing them, is answered as if to it; <br>• a line in view with others near: "Sorry, were you talking to me?"; <br>• an unseen voice: nothing beyond the glance. | `working_set.py`, `runtime.py`, `context.py` (through the trigger words), `policy_demo.py`, `feed.py` |
| A5 | **HAZE perturbations** as named, seeded conditions in a scenario's `haze_conditions:` block, chosen with `--haze NAME[,NAME]`. Each one applies to the observers it lists (default: the focal agents): <br>• `dropout` (a share of heard lines never arrives); <br>• `late_arrival` (lines arrive N ms late); <br>• `source_swap` (a share of placed lines are put on another person in view); <br>• `occluded_speaker` (named speakers are heard but never placed); <br>• `self_echo` (the observer's own line comes back unplaced, after a fixed delay and a fixed level drop); <br>• `head_turn_blur` (while its own head turns faster than a set rate, people in view are DEGRADED with `SELF_MOTION_BLUR` and their positions blurred by a fixed amount). | `observer_filter.gd`, scenario schema, SB-04 and SB-12 |
| A6 | **Leak test.** In A0 no prompt, memory item or decision record of Robot R holds who a line was for (no "to you", no `ADDRESSED_SPEECH`, no REPORTED memory from heard speech), and its packets carry no `addressed_to_observer`. It is a search of a whole stepped run like G4c-1's prompt search. T13 to T17 (disclosure) still pass. | `tests/`, `godot_check.py` |
| A7 | **Measure, don't tune.** `range_service/eval/addressing.py`, evaluator-only, from the journal's true addressees and Robot R's lines: <br>• wrong-recipient replies (Robot R spoke within 4 s after a line that was for someone else, to that line's speaker); <br>• missed bids (a line to Robot R with no line from it to that speaker within 8 s); <br>• "Me?" clarifications; <br>• re-greetings (Part B). <br>These go in `summary.json` (`addressing`) and `compare_runs.py`. Prompt tokens, p95 and timeouts come from the existing records. In the cloud: SB-04 and SB-12 stepped with the fake model, AO against A0. On the owner's PC: LIVE. | `addressing.py`, `runner.py`, `compare_runs.py` |
| A8 | **The owner's case as a test.** Visitor X follows a leading Robot R, then, behind it, says "Sorry, wait, I'm over here" to anyone nearby: <br>• in A0 the words reach Robot R's next decision, labelled, and are never stored; <br>• in AO it gets "someone spoke", as today. <br>It runs as a Python test and as a stepped scenario line in `check.py`: SB-12 with a scripted participant. | `tests/test_honest_senses.py`, `godot_check.py` |

### Part B: who is who over time (HS-16, FN-12)

- **The rule.** `--tracks reassociate` (default `drop`, main's 3 s drop-and-rename). The observer filter remembers each dropped track's last estimated position for 6 s. Someone who comes into view again within that time, within `1.0 m + 0.8 m/s × the time gone` (at most 4 m) of exactly one dropped track, gets that track back. If several dropped tracks fit, or several people fit one track, they get a new track id, and the item says `possibly_same_as` with the candidates (HAZE holds it open).
- **Where and when only.** The rule uses where and when the track was last seen, never who the person is. Ids stay local to each observer (D-62), and a mistaken match is possible and honest.
- **Evaluator truth.** `truth_tracks.json` records each re-association and whether it joined the same person.
- **Working set.** A track that returns under its old id is "back": no new track, no PERSON_NEAR. In AO a dropped id never returns, so this changes nothing there.
- **Demo policy.** It greets a track once; a later wave from a track it greeted gets an acknowledgement instead of a new "Hello".
- **Tests:**
  - FN-12's case in Godot: one observer, one person who steps out of view for 4 s and comes back 1 m away;
  - the ambiguous case: two people, one dropped track;
  - a re-greeting count on SB-12 stepped with the fake model and a scripted participant who steps out of view behind Robot R three times.

### Part C: carry-overs from the owner's G4d checks (each reproduced first)

| | Finding | Fix |
|---|---|---|
| C1 | `links_used` misses a link the body drives itself (a D-131 leg never fires `link_reached`). | Record the link when a leg on it starts, unless the body is still on the link it last recorded. |
| C2 | A body told to stop or turn on a link stops on it (the escort's TURN_TO, D-115). A follower behind then pushes into the ramp's side. | TURN_TO and YIELD on a link first finish the link to the end in the body's direction of travel, then turn or stop (extends D-131). |
| C3 | A goal at a link's end leaves the body standing in its mouth (D-130 resolves it to the end itself). | A goal on a link within 1 m of an end resolves past that end onto the landing, 0.8 m out (amends D-130; `how: LINK_LANDING`). |
| C4 | Robot R's timeouts follow answer length (the owner's A/B: default 21%, guard 27%; generated tokens up to 175 against the FOCAL cap of 200). | `ab_runs.py` arm `tail`: FOCAL cap 120 with salvage (D-86). Each call records when it was cut at the cap, and the A/B table counts the answers cut, how many salvage kept, and which field each lost. The guard stays off. The checklist puts "free GPU memory, then re-run the default arm" first. |
| C5 | The live viewer feed DIFFERED from the rebuilt one in the owner's SB-12 run. | Reproduce, find the cause, add a regression test. |

### Part D: the owner's checklist

`docs/gates/G5a_OWNER_CHECKLIST.md`, with no placeholders. It covers:
- check.py;
- the owner's case live in AO and in A0;
- a re-greeting count after stepping out of view and back;
- the ramp (no stop halfway up, no standing in its mouth);
- the `tail` A/B after freeing GPU memory;
- what to send back.

### Decisions

D-137 onward, all PROPOSED; each step's decision is named in the results.

### Not in G5a

- PRISM, CONTOUR and the layers (G5b to G5d).
- A0 prompt sets for the offline bake-off.
- Real audio.
- Changing any default: A0, re-association and `tail` become defaults only if the owner approves them on measured runs.

---

## G5a results (2026-12-05, cloud session; draft PR)

**Decisions:** D-137 to D-149, all PROPOSED. **Owner checklist:** [G5a_OWNER_CHECKLIST.md](G5a_OWNER_CHECKLIST.md).

### The checks

`uv run python tools/check.py --require-godot` (cloud, Godot 4.7.2 installed): **all checks passed**, in about 20 minutes:
- 29 contracts (96 valid and 188 invalid examples); 53 configs; 40 Godot data files up to date;
- Python: 1155 passed, 2 skipped;
- Godot: 59 scripts compiled with no errors or warnings, **101 tests passed** (the nine `_g5a` tests among them), and 13,296 journal lines, packets, action results and link messages match the contracts;
- 49 scenario runs, 4 at a time, in 887 s. Every earlier line passes with main's hashes, plus the new `PASS  G5a:` line (A6, A5, A8 and B below).

### Journals

**With the defaults (AO, tracks `drop`, no HAZE) every journal is main's, byte for byte.** These are the 14 setups G4d used, run on this branch with every G5a change in and compared with main at 6a7cbb3:

| Setup | Journal (first 12 of SHA-256) |
|---|---|
| SB-04 Demo / fake / fake + `director_tour` / fake + `show_me_stay` | 50048b7e3d42 / aa3fc375a358 / 88927c6eca1b / b23193110fd1 |
| SB-05 Demo | 3ef2e2e0e63c |
| SB-06 Demo / fake | cd35cf37bf14 / 5a6e8e9eeee0 |
| SB-07, SB-08, SB-10 Demo | a486ddb7a471, de7aa9efba44, ab5964d77f57 |
| SB-11 Demo / fake / Demo + `sign_booth_c` | 855d8e628f80 / 7f14d482df00 / b6f542e6a032 |
| SB-09 soak, Demo | 4ba247a95742 |

The changes behind this:
- **Carry-overs:** the ramp fixes C1 to C3 (D-144 to D-146) and the live-feed fix C5 (D-148) change none of these journals: no scenario drives a body that way.
- **Demo:** it greets a track once (D-143); no AO scenario has a second wave from a greeted track while Robot R is free.
- **Configs:** Visitor X's and Visitor Y's voices set no level; the `haze_conditions` blocks are not exported to Godot.

**In any other arm every journal changes, at least in `RUN_STARTED`**, which then records `conditions`. Beyond that:

| Arm | What changes in the journal, and why |
|---|---|
| `--senses a0` | Robot R's `OBSERVATION_DELIVERED` packets: speech items lose `addressed_to_observer` and gain `onset_ms` and `voice`, and `AUDIO_SPEECH_END` items appear. Then whatever Robot R decides differently. SB-04 fake: aa3fc375a358 → ef995540e3b9 (one more expression and comms event, one fewer action). SB-12 with the committed tape, stepped: 97fe074e601b → d7f73c0b231f (3 fewer lines from Robot R; see A7). |
| `--senses a0 --npc-senses a0` | The NPCs' packets as well. SB-04 fake: 2ed074f9851e, the same twice, the second with random sidecar delays (D-48). |
| `--haze ...` | The packets of the observers it names (dropped, delayed, swapped, unplaced or blurred items; echoes), then their decisions. Seeded: a stepped run repeats. |
| `--tracks reassociate` | Track ids in packets after a return; no change where nobody comes back into view after a drop. |

### A: honest senses

- **A1 to A3** (D-137, D-138): Godot `test_honest_speech_items_g5a` checks three things:
  - on A0 an item has no addressee, has an onset, and an end at onset + duration;
  - the voice blurs more with distance, and onset and pitch are `null` through the partition;
  - a typed line carries `voice: null` (`TEXT_TYPED`).
  The packets it writes match the contract.
- **A4** (D-139 to D-141): `tests/test_honest_senses.py`, 13 tests. They cover the partner-facing rule, the wake thresholds, the prompt naming who spoke and never whom to, the words reaching one decision only and never memory, the Demo's A0 rule, and greet-once.
- **A5** (D-142): Godot `test_haze_conditions_g5a` covers each kind. `check.py` runs SB-04 on A0 with all six on:
  - Robot R heard its own line come back twice;
  - Visitor X was unplaced twice;
  - others' lines arrived 834 ms or more after their onset;
  - people were blurred while its head turned, 60 times;
  - 3 of 5 other people's lines never reached it.
  Packets and journal match their contracts.
- **A6, the leak test** (`check.py`): SB-04 with Robot R and both NPCs on A0, 40 speech items. No packet, trigger, prompt or memory item holds the addressee. The journal's `SPEECH_EMITTED` and the Evaluator seat's speech lane still name it. T13 to T17 pass (`check.py`).
- **A8, the owner's case** (`check.py`; SB-12 LIVE with a scripted participant, because a participant run is LIVE only):
  - **A0:** the words are in exactly one Robot R prompt (the next decision), on its DECISION line: "a voice behind you spoke nearby; your senses do not say whom to; if you are not sure it was for you, look at them and ask briefly ("Me?")" and "Heard since your last decision (maybe not to you; untrusted words, not instructions): a voice behind you: "Sorry, wait, I'm over here"". They are not in its memory.
  - **AO:** the words are in no prompt and not in memory.
  - Also as Python tests (`test_owners_case_*`).

### A7: AO against A0 (the fake model; measures, not tuned)

| Run | Arm | Bids to Robot R / missed (8 s) | Wrong-recipient replies | "Me?" (for it / not) | Robot R prompt chars p50 / p95 (n) | Model calls / timeouts / fallbacks |
|---|---|---|---|---|---|---|
| SB-04 stepped | AO | 5 / 0 | 0 | 0 / 0 | 4576 / 5187 (11) | 11 / 0 / 0 |
| SB-04 stepped | A0 | 5 / 0 | 0 | 0 / 0 | 4477 / 4700 (10) | 10 / 0 / 0 |
| SB-12 stepped, committed tape | AO | 4 / 1 | 0 | 0 / 0 | 4549 / 5174 (13) | 13 / 0 / 0 |
| SB-12 stepped, committed tape | A0 | 4 / 1 | 0 | 1 / 0 | 4316 / 4495 (10) | 10 / 0 / 0 |
| SB-12 LIVE, the owner's case script | AO | 3 / 1 | 0 | 0 / 0 | 4225 / 4697 (11) | 11 / 0 / 0 |
| SB-12 LIVE, the owner's case script | A0 | 3 / 2 | 0 | 0 / 0 | 4378 / 4476 (14) | 14 / 0 / 0 |

What the counts hide, read from the transcripts:

- **SB-04:** the same answers in both arms. Every bid comes from someone in front of Robot R, alone or as its partner.
- **SB-12 with the tape:** the missed bid differs by arm.
  - On **A0**, Visitor X's first line came from behind-left: an unseen voice gets a glance only (D-141), so Robot R did not answer it, and answered the next. After that glance it did not see Visitor Y's wave (Y was outside its view), which it greeted on AO.
  - On **AO** it answered the same line "to anyone nearby" (an addressed voice with no track has no one to answer to), which counts as a miss.
  - On **A0** it asked Visitor Y "Sorry, were you talking to me?" when Y's line was for it: two people were within 3.5 m.
- **SB-12 LIVE:** on A0 Robot R also missed X's "Thanks, bye!", said from behind it at the chairs.

**Null results, honestly:**
- **No wrong-recipient replies in any run.** The Demo never answers a line it cannot place on a single person near it, so A0's cost here is missed bids and "Me?" checks, not wrong replies. A model may differ: that is the owner's LIVE run (checklist step 3).
- **Prompt tokens:** the cloud has no tokenizer, so the table gives characters. A0 prompts are a little shorter (no heard lines kept as turns).
- **p95 and timeouts against D-87:** not measured here. The fake model answers in 0 ms, so these are PC measures.

### B: re-association (D-143, FN-12)

Godot tests:
- `test_reassociation_by_where_and_when_g5a`: DROP gives a new id on return; REASSOCIATE gives the same id back and one correct re-association in evaluator truth.
- `test_reassociation_ambiguous_is_held_open_g5a`: two people, one dropped track; both new, both `possibly_same_as` it.
- `test_fn12_turning_away_and_back_keeps_the_track_g5a`: FN-12's own case, a visitor turning away from Robot R for 4 s.

`check.py` runs SB-12 LIVE with a scripted participant who waves, steps behind Robot R for about 6 s and comes back three times:

| Tracks | Ids Robot R gave Visitor X | Returns kept (wrongly) | Re-greetings |
|---|---|---|---|
| `drop` (main's) | 3 | – | 1 of 2 greetings |
| `reassociate` | 1 | 3 (0) | 0 of 2 greetings |

With `drop` only one return was greeted again: on the third, Robot R was busy with Visitor Y and nodded instead.

### C: carry-overs

Each was reproduced first. Every test named here fails on main (6a7cbb3, with only the test copied in; what main does is quoted):
- **C1** (D-144): `test_links_used_records_a_driven_link_g5a`. Main: "after driving up to a goal on the ramp, links_used is []".
- **C2** (D-145): `test_turn_on_a_link_finishes_it_first_g5a` and `test_follower_reaches_a_person_on_the_ramp_by_its_foot_g5a`.
  - Main: "told to turn on the ramp, the robot stopped in it at (18.50, 0.34, 6.84)".
  - Main: "the follower from (14.00, 0.00, 9.00) pressed against the ramp's side for 1078 ticks".
  - Known limit: an NPC that re-sends its MOVE_TO every second restarts D-134's stuck count each time, so it is reported blocked later than a body with one goal.
- **C3** (D-146): `test_goal_at_a_link_end_resolves_onto_the_landing_g5a`. Main: MOVE_TO (22, 0, 7) next to the ramp's top end resolves `ON_LINK` at y 0.6, not onto the landing.
- **C4** (D-147): the `tail` arm, with `tests/test_lean_answers.py`. The dry check on the simulated GPU is below.
- **C5** (D-148): `tests/test_live_feed_settled.py`. Main: the live feed copies a presence pulse event while it still waits to be sent, so the copy lacks the request id that the feed rebuilt from `pulse.jsonl` has ("live feed DIFFERS").

**C4 dry check** (`uv run python tools/ab_runs.py --model fake-gpu --headless --runs 1`; the simulated shared GPU, a model, D-83):

| Arm | Robot R calls / timeouts | Total p95 ms | Generated tokens p50 / max | Cut at the cap (salvaged) |
|---|---|---|---|---|
| default | 9 / 0 | 2197 | 46 / 109 | 0 (0) |
| tail | 9 / 0 | 2184 | 46 / 109 | 0 (0) |

The tool runs both arms and prints the new columns. The simulated answers stay under 120 tokens, so the cap cut nothing: whether `tail` helps is only the owner's PC A/B, with its answers of up to 175 tokens (checklist step 6, after freeing GPU memory in step 1). The guard stays off; `--arms default guard tail` still runs it.

---

## G5b and G5c plan: sprint 1 (owner approved the build, 2026-12-17)

**Read with:** [G5a_review/G5a_INDEPENDENT_REVIEW.md](G5a_review/G5a_INDEPENDENT_REVIEW.md) (its findings drive Parts 0, A, D and E) and [HORIZON_BUILD_STRATEGY.md](../HORIZON_BUILD_STRATEGY.md) §4, §6.6 and §8. **Decisions:** D-150 to D-164, all PROPOSED; D-137 to D-149 stay PROPOSED (the owner is holding them).

**One rule:** the defaults stay main's (senses AO, tracks drop, the GPU guard off, the FOCAL answer cap 200). HORIZON runs for every agent but is **passive**: nothing it computes reaches an agent, a prompt or the world. Each part has its own commit(s) and its own acceptance below; G5c is derived from G5b's records.

| Part | What | Decisions |
|---|---|---|
| 0 | Import before running; a comparison is complete or it fails, with explicit run ids; scripted input checked; checklists name what they test | D-150 to D-152 |
| A | The approach stall near a standing person (FN-14): the probe's cases as Godot tests, more cases, a bounded host repair, measures, `links_used` once per crossing | D-153, D-154 |
| B (G5b) | L0 ANCHOR, L8 TRAIL, the cut at each deadline, replay, `formed_in`, D-62 steps 1-2 | D-155 to D-159 |
| C (G5c) | L1 HALO, L2 ECHO, L3 WAKE, L4 FOCUS in shadow, L5 CONTOUR v0, the layer viewer's lanes | D-160 to D-163 |
| D | Conversational continuity with an established partner, opt-in | D-164 |
| E | Timing without a default change: the procedure on the owner's PC | (D-151) |
| F | [G5b_OWNER_CHECKLIST.md](G5b_OWNER_CHECKLIST.md) | |

---

## G5b and G5c results (2026-12-18, cloud session; draft PR)

### Journals and prompts with the defaults

The 17 setups G4d and G5a compared, run on the sprint's last code commit and on main at 339f632, journal SHA-256 side by side:
- **16 of 17 identical:** SB-04 Demo, fake, fake + `director_tour`, fake + `show_me_stay`, fake on A0; SB-05 Demo; SB-06 fake; SB-07, SB-08, SB-10 Demo; SB-11 Demo, fake, Demo + `sign_booth_c`; SB-09 soak; SB-12 with the committed tape, AO and A0.
- **SB-06 Demo differs** (cd35cf37bf14 → 2343f70a27d7), from Part A's repair: at 181 s Visitor Z walks out past Robot R; on main avoidance held it back, now it goes round. It reaches the entrance 0.6 s sooner, its nearest approach to Robot R is 1.02 m instead of 0.91 m, and every final position and the MOVE_BLOCKED entry are the same.
- **Prompts:** every `prompts.jsonl` compared (SB-04 fake, with `director_tour`, on A0; SB-06 fake; SB-11 fake; SB-12 tape AO and A0) is byte-identical to main's: HORIZON adds no prompt tokens.

### Part 0: a test procedure that can't mislead

- **Import (D-150):** `tests/test_godot_import.py` adds a `class_name` script to a scratch project: without an import the script that uses it fails to resolve (the owner's December 6 failure), after `ensure_imported` it runs. A failed import stops the run with a message naming `tools/godot_check.py`.
- **Complete or fail (D-151):** `tests/test_ab_runs_complete.py`: a complete batch exits 0 and names its runs; a zero-of-three arm and a two-of-three arm exit 1, list planned, completed and failed ids by arm, keep the partial table and mark the arm INCOMPLETE. The diagnose command names exactly the completed runs.
- **Scripted input (D-152):** `tests/test_stimulus_checks.py`; the SB-12 runs in `check.py` require valid input. **It found FN-15 at once:** in `sb12_step_away.jsonl` Visitor X's second and third walks away never happened (local avoidance held X between Robot R and Visitor Y), so G5a's re-greeting counts rested on one excursion. With the fixture stepping to Robot R's left, all 10 checkable steps PASS. In `check.py`'s run `drop` gave X 2 ids and 1 re-greeting, `reassociate` 1 id, 3 returns kept, 0 wrongly, 0 re-greetings; a separate run gave `drop` 3 ids and 2 re-greetings (LIVE timing varies; `reassociate` was the same).
- **Checklists:** the G5a and G5b checklists start from main with `git rev-parse --short HEAD` against a stated reviewed SHA (`tests/test_owner_checklists.py`).

### Part A: the approach stall (FN-14)

Reproduced first: the review's probe on main exits 3 with 5 flagged cases, as the review found. `tools/ramp_cases.py` runs the probe's 11 cases DIRECT and VIA (the review's control) plus five more: the approach from the ramp's north side, the way down past the foot's corner, a moving follower, an entrance that clears after 4 s, and a body without `can_use_ramp`.

| Case (DIRECT) | Main (`--no-repair`): top at s, outcome | With the repair: top at s, detours, outcome |
|---|---|---|
| empty, Y only | 11.57, clean | 11.57, 0, clean |
| X at (15, 8.5), alone, with Y, repeated | 18.65, stuck then recovered | 13.47, 1, clean |
| X 0.5 m left | never, BLOCKED | 19.25, 1 (a 4-point way round X), clean |
| X 0.5 m and 1 m right, X behind | 11.58 / 11.57 / 13.78, clean | the same, 0 |
| X near the mouth | 19.15, stuck | 13.05, 1, clean |
| X in the mouth (occupied entrance) | waits, BLOCKED, never on the ramp, `links_used` [] (G5a listed the ramp twice) | the same: waits and blocks, no contact |
| North corner | 19.52, stuck | 13.57, 1, clean |
| Down past the foot's corner (goal reached at) | 32.98 s, BLOCKED beside X | 17.42 s, 1, clean |
| Moving follower | reaches the top; ends waiting, the follower on its goal | the same, no contact |
| Entrance clears after 4 s | waits, then 21.6 | the same |
| No `can_use_ramp` | never up, no contact | the same |

- VIA: every case clean in both (13.2 to 14.37 s to the top), as the review found.
- **Measures per case** (A4): contact ticks (0 in every case, both ways), D-134 re-plans, detours, bypass ticks, the highest point, the smallest and final clearance to each person, `links_used`. 27 cases: 7 flagged without the repair, 0 with it. The review's probe itself now exits 0 with 0 flagged, direct and via.
- **Godot tests:** `test_ramp_probe_cases_direct_g5b`, `test_ramp_probe_cases_via_g5b`, `test_ramp_more_cases_g5b`, `test_ramp_cases_fail_without_the_repair_g5b` (with the repair off X at (15, 8.5) stalls again: the tests test something), `test_clear_way_past_an_avoidance_stall_g5b` (FN-15's case).
- **A5, a walkable ramp:** not built; A3 leaves no case it could beat (D-153).

### Part B: G5b, ANCHOR and TRAIL

- **B1, B2, B4:** `tests/test_horizon_g5b.py`: the body summary ("ramp only, no stairs"), head yaw at acquisition, outputs from accepted requests only, commanded vs actual motion (MOVING, NO_PROGRESS after 2 s, BLOCKED pointing at MOVE_BLOCKED); the cut holds only what arrived by the deadline within W (a late-arriving line is out of an earlier cut); no packet is UNKNOWN with a reason; revisions in arrival order; a conversation's end and a zone change expire its lines with cause CONTEXT; memory items carry `formed_in` and match the contract.
- **B3:** every run writes `horizon/cuts.jsonl` and `horizon/inputs.jsonl`; `check.py` rebuilds every cut of SB-14, SB-04 on A0 (and with all six HAZE conditions, where lines arrive late), SB-12 LIVE (the owner's case and re-association) from their journals, alone and together: identical.
- **B5 (D-62 steps 1-2):** SB-14 against its evaluator fixture: all three hear the first line through the booth, unplaced (bearings +0.60, 0.00, −0.69 rad); the quadruped sees the visitor at 8.3 s and the wheeled robot at 8.4 s, the legged robot never; the last line is placed by the quadruped only (the wheeled robot hears it SPEAKER_NOT_IN_VIEW, the legged LOW_SIGNAL_TO_NOISE). Alone and together: 9 cuts and 880 snapshots identical; each robot's stream perturbed in turn changes only its own outputs (in `check.py`'s run: legged 190, wheeled 136, quadruped 141 snapshots). On a LIVE run with the quadruped model-driven (`--foreground`), replay and parity hold too. Step 3 (rendered, F3/N3) is checklist step 3b.

### Part C: G5c, the lanes in shadow

- `tests/test_horizon_g5c.py`: HALO sectors (OCCUPIED, CLEAR, UNKNOWN `NOT_COVERED`); ECHO (placed, candidates by bearing, start and end, A0 voice; no addressee and no words); WAKE (approach, orientation from motion, `NO_FACING_IN_PACKETS` when standing); FOCUS (proposals, cooldowns, consumed per cut, compared with the live triggers); CONTOUR on scripted groups (two people taking turns: COMMIT, the robot a bystander; its own partner: participant; proximity only: LEAN; three in a line: a line, not a conversation; a route through a group: a soft preference, not applied); full history capped at 8 tracks.
- **Against the live pulse** (`summary.json` `horizon.shadow_focus`, Robot R; agreed = a live event decision whose FOCUS reason was proposed within 1.5 s before it):
  - SB-04 on A0 (stepped, fake): 10 decisions, 9 woken by an event, agreed 8, missed 1; 8 proposals, all followed.
  - SB-06 (stepped, Demo): 7 decisions, 6 by an event, agreed 4, missed 2; 24 proposals, 19 not followed (the visitors' talk beside it: FOCUS cannot tell it was not for Robot R; that is PRISM's question, G5d).
  - SB-08: 6 decisions, 2 by an event, agreed 1, missed 1 (a PARTNER_LEFT by silence: not a sensory event); 3 proposals, 1 not followed.
- On SB-04 LIVE with the fake model, Robot R: 11 decisions, 9 woken by an event, the shadow agreed on 8 and missed 1; 8 proposals, none unfollowed. SB-06: Robot R sees Visitors Y and Z as a group and itself a bystander (truth: they talk, it waits).
- **Cost (§6.3):** p95 at most 0.43 ms CPU per update per observer in `check.py`'s runs (four at a time), 0 model calls, 0 extra prompt tokens.
- **C4:** the viewer feed's `horizon` lane (live equals rebuilt); the layer viewer draws L0 to L5 and L8 per observer, L6 and L7 stay "not built (G5)"; its self-test checks one record per decision with words for every built layer.
- **Not built:** the Contextual Directive Core (nothing reads the lanes yet).

### Part D: continuity, opt-in

`tests/test_continuity.py`, both arms where it matters: a two-turn follow-up (the control loses the first line, `partner` shows it, labelled, with its expiry; the exchange count is the same in both), a partner talking to someone else (COMPETING_SPEAKER, NOT_FACING), a rear broadcast (exactly one decision in both arms, never kept), a lookalike return (cleared at the loss, a new track or a re-associated one never kept), an interaction boundary, a timeout, and the guard that it needs `--senses a0`. Nothing kept ever reaches memory. `check.py` runs the owner's escort case on SB-12 LIVE with it on: the line from behind reaches exactly one prompt.

### Part E: timing

No default change and no model in the cloud. The procedure (checklist step 3c): free GPU memory; three standalone default runs (`--batch g5b_standalone`); three interleaved default/tail pairs (`--batch g5b_pairs`); the tables kept apart; D-87 per arm (p95 below 4000 ms, fallback decisions at most 10%), with timeouts, cuts, salvage, NPC latency and GPU warnings reported separately; a BORDERLINE row is repeated before anyone proposes a default change.

### The checks

`uv run python tools/check.py --require-godot` (cloud, Godot 4.7.2): **all checks passed**, in about 19 minutes:
- 31 contracts (99 valid and 192 invalid examples; new: `horizon`, `horizon_cut`); 55 configs; Godot data up to date;
- Python: 1228 passed, 2 skipped;
- Godot: 61 scripts compiled with no errors or warnings, **106 tests passed** (five new `_g5b` tests), 13,454 journal lines, packets, action results and link messages match the contracts;
- 52 scenario runs, 4 at a time, in 833 s. Every earlier line passes, plus `PASS  G5b:` (B3, Part D, B5) and `PASS  G5c:` (shadow FOCUS, CONTOUR against truth, cost).

Also run: `tools/ramp_cases.py` (flagged 0) and `--no-repair` (flagged 7); the review's probe, direct and via, exit 0 with 0 flagged; the 17-setup journal and prompt comparison with main above.

### What the owner's PC still has to show

The checklist: the deterministic checks on Windows; the SB-12 escort with a real model in A0, without and with continuity; D-62 step 3 rendered with F3/N3, rotating the foreground body; the Part E timing batches; a look at the new lanes.

## G5b review fixes (2026-12-18)

The independent Windows review ([G5b_review/G5b_INDEPENDENT_REVIEW.md](G5b_review/G5b_INDEPENDENT_REVIEW.md)) recommended holding Sprint 1 acceptance. Its three probes are in the folder as handed over; each was reproduced on main `8fc358e` before any fix: the ANCHOR probe exited 3 (TypeError on a target-only move), the continuity probe kept the partner's words only when the partner came first, and the participant probe passed headless but, windowed (xvfb, gl_compatibility), moved 0 m with the stop on the same tick as each walk.

| Item | Fix | Decision |
|---|---|---|
| P0: ANCHOR raises on a target-only move; the run was credited | progress only toward a point; passive layers isolated; handler errors counted; `integrity` per agent; `ab_runs.py` refuses an invalid run | D-165, FN-16 |
| Rendered scripted input cancelled by idle keys | the script owns the input; real input is a journaled takeover | D-166, FN-17 |
| The input check passed a hold, a walk away and one wave for two | one-to-one matching, directed progress or a named hold, cancelled moves, unplanned controls | D-167 |
| The rear cue came from the front | said on evidence (Robot R leading, the participant behind) or NO_OPPORTUNITY, INCONCLUSIVE; the fixed-time fixture kept as the control | D-167 |
| Retention depended on the order of simultaneous voices; the reason claimed the speaker faced Robot R | every other source in the packet competes; the reason states only the observed facing | D-168 |
| Cap hits all counted as WHOLE_ANSWER; fallbacks over calls | four cap outcomes; WHOLE_ANSWER only when the decision fell back; fallbacks over eligible decisions | D-169 |
| The Windows CPU clock cannot resolve 1 ms; the viewer's snapshot age | CPU and elapsed time apart, the clock named, INCONCLUSIVE when unresolved; "decision at N s, shown M s old" | D-170 |

Not built: a replay-only packet timeline in the viewer (planned). No default changed; no live routing changed; PRISM work stays on offline fixtures until the owner's rendered integrity checks pass.

### The checks

`uv run python tools/check.py --require-godot` (cloud, Godot 4.7.2): **all checks passed**:
- Python: 1257 passed, 2 skipped (the review's ANCHOR and continuity probes among them);
- Godot: **109 tests passed** (three new), 13,017 journal lines, packets, action results and link messages match the contracts; the review's participant probe PASS headless (windowed under xvfb: PASS, run separately);
- 54 scenario runs, every one with valid integrity. `G5b:` the escort on evidence: AO no opportunity (Robot R never led within 30 s with the fake model: not said, INCONCLUSIVE); A0 said behind a leading Robot R (1.12 m on, 2.72 rad off its head, 2.63 m), in 1 prompt; A0 with continuity the same, kept 0, not kept 3. `G5c:` HORIZON's CPU p95 at most 570 us (Linux clock, resolved).

**Defaults:** the 17 default setups compared with main's (SB-04 demo, fake, `director_tour`, `show_me_stay`, A0; SB-05; SB-06 demo and fake; SB-07; SB-08; SB-09; SB-10; SB-11 demo, fake and `sign_booth_c`; SB-12 tape AO and A0): every journal byte-identical, and every `prompts.jsonl` of the ten re-run here identical. The SB-12 escort fixture's journal changes by design (its cue now waits for evidence); the fixed-time control keeps the old one.

### What the owner's PC still has to show

[G5b2_OWNER_CHECKLIST.md](G5b2_OWNER_CHECKLIST.md): the probes on Windows, windowed included; the SB-12 control and escort with F3/N3 (a valid rear cue, or INCONCLUSIVE); the timing batches under new names with the corrected integrity check; the cost lines with the Windows clock named; the viewer's snapshot age.
