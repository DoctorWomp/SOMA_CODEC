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
