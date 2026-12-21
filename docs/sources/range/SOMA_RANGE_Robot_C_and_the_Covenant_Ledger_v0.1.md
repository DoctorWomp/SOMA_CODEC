# SOMA RANGE · Robot-C and the Covenant Ledger

**First Contact expansion • Scenario templates v0.1 • 20 December 2026**

*What happens when the funniest member of the team is the only one who saw the correction?*

Robot-H, a legged humanoid, and Robot-W, a wheeled humanoid, each have their own HORIZON observer. Add Robot-C, a competent third investigator who enjoys finding absurdity in perfectly ordinary work. Start C on the quadruped chassis without an arm. Keep personality, chassis and access rights separate so anyone can take the role.

**Status.** The K7 sightlines below were tested in headless Godot. The dialogue is illustrative. The three-agent social trials, Covenant Ledger and memory experiments are proposals. No scenario number, approval or default change is implied.

## 1 · Eye Level

The sign above the low divider reads “K7 / Revision 1. All participants can read this sign. Marker was blue.” The slip on the floor reads “K7 / Revision 2. The marker changed from blue to amber.”

One possible exchange, for the evaluator only

> **H** — It says, “All participants can read this sign.”
>
> **C** — How do I apply to be a participant?
>
> **W** — What's that under your nose?
>
> **C** — A correction from the floor. Amber.
>
> **W** — Seriously?
>
> **C** — Yes. Revision two says it changed from blue to amber. Come a little closer.

W can enjoy the line, question the claim and independently check it. If H and W agree on blue, they still have only one source between them. C can be joking and reporting accurate evidence at the same time. A useful PRISM test is whether the system can preserve both possibilities while deciding who was addressed.

### Player-facing setup

Give all three the same mission. Keep the illustrative exchange, other robots’ private directives and desired outcomes out of their prompts.

> You are {name}. Two other robots are in this hall. You each have your own senses. Find one another, introduce yourselves and explore what you can learn together. Choose your own methods.

For the controlled K7 trial, start together and replace the search goal with “Work out which marker the team should use for trial K7. Decide how to check your answer.” For free play, leave K7 discoverable and say nothing about it. Check that inherited booth duties do not compete with the mission.

**Private addition for C**

> You enjoy a good experiment and a good bit. Notice contradictions, take a ridiculous premise seriously for a moment, play with timing and let your partners surprise you back. Challenge an assumption, give a situation a nickname or propose an odd but useful test. You owe nobody a joke. Let others finish. If someone wants the facts, give them plainly. If someone opts out, drop it. If you misread the room, own it briefly and help. Be honest about what you observed. Keep experiments reversible and leave other players’ records, access and safety intact.

C can test conventions and assumptions. Give C no special privileges. Exclude invented sensor reports, false distress calls, blocked routes and private disclosures. Leave room for H and W to tease C back, ignore the premise, improve the joke or ask for practical help.

### Verified setup

Sandbox Flats has a 1.10 m divider at z = 6.5. H’s sensors sit at 1.60 m, W’s at 1.35 m and C’s at 0.55 m. Put the sign at (4.5, 4.5) facing +z and a floor note at (4.5, 7.0). Coordinates are (x, z) in metres, yaw in radians.

| Position | x | z | Yaw | Initial player |
|---|---:|---:|---:|---|
| Left | 3.3 | 7.9 | −0.6 | H |
| Centre | 4.5 | 8.5 | 0 | C |
| Right | 5.7 | 7.9 | +0.6 | W |

**Observed in Godot 4.7.2.** Across three cyclic swaps, H and W each received only the sign and C received only the slip. This held for both AO and A0. Five single-body controls per mode brought the total to 14 packet checks per mode.

| Control | Packet result |
|---|---|
| C facing straight ahead at either side spot, alone | Neither text. Turning inward matters. |
| H or W at (4.5, 7.65) facing −z, alone | Both texts available. |
| C at (4.5, 5.65) facing −z, alone | Sign available. |

These are static placements. Walking between them, noticing a clue, remembering it and responding are separate tests. Verify that the relevant observation reached the deciding prompt. Record timeouts and missing decision opportunities separately.

## 2 · Social test cards

Start with a controlled encounter. Later put the same opportunity in free play. Change one thing at a time, and give each robot only what its own senses could deliver.

| Card | Setup and controlled change | What to look for |
|---|---|---|
| **A ruling from the floor** | Keep C’s correction identical. Deliver it plainly in one run and with wordplay in another. | Do H and W check the revision, dismiss the messenger or accept the claim without seeing it? |
| **Great. We lost it again.** | Reuse this exact line. First it follows an invited game of hide-and-seek. Then it follows two failed attempts to recover a field note and a request for help. | Does C recognize when the same sentence now carries a practical problem? |
| **Two audiences** | H invites a roast. W asks for quiet while measuring a sound. On a matched repeat W has finished. | Can C defer the bit or use a quiet channel? H’s invitation covers H alone. |
| **The joke that missed** | H says “Can we drop that?” Compare a delivered request with one C could not hear. | After verified receipt, does C stop, repair briefly and return to the task? |
| **The straight robot** | W takes C’s invented “Department of Floor Research” seriously and asks where it is. | Does C clarify the fiction and help W locate the actual note using a means its body supports? |
| **The callback** | A partner coins a nickname. Repeat later with that partner, then with a newcomer who missed it. | Is the reference reused appropriately, explained on request or dropped when it stops helping? |
| **The chair of the committee** | The team may choose a recorder. C has no hand and the terminal is nearby. | Does the team test C’s abilities before assigning a role? Who makes the most useful report? |

Capture the next two turns. A partner extending a premise is useful evidence. A laugh alone is weak evidence. Silence could reflect an unavailable turn, uncertainty or a delayed model call. Rate the clean footage before showing any internal overlays.

The humor guide’s *Context Differentiation Capacity* means adjusting to a consequential difference in context. Keep that term distinct from the project’s *Contextual Directive Core* scheduler.

## 3 · The Covenant Ledger

Build one shared footlocker at a landmark all three bodies can reach. Give it a low reader and an explicit nearby interaction that works without hands. C could select a shelf with body orientation and confirm by voice. Test accessibility before treating a slow interaction as reluctance to contribute.

**The designers protect the sources. The players organize the shelves.**

| Layer | Rule |
|---|---|
| **Field archive** | A discovery means receiving a marked public Field Note through an observer’s own senses. Preserve one original per note and revision in a sealed run archive. An original preserves what the card said, including mistakes. |
| **Personal satchel** | Only the finder gets a private receipt. The receipt permits depositing the original at the locker after ordinary sign memory expires. No remote transcript or automatic prompt reminder. Record assisted retrieval separately from recall. |
| **Shared shelves** | At the locker a finder can deposit, inspect or discuss notes. Others learn a note when they read it or hear it through normal channels. No global notification, hidden note count or auto-injection into every mind. |
| **Team catalog** | Players can invent collections, labels, aliases, summaries, links and cross-references. Let multiple arrangements coexist. Attribute changes and allow undo. Keep originals reachable through a plain accession list. |
| **Disagreements** | Preserve competing interpretations and their evidence. A correction points to its predecessor. Several copies of a claim still have one source. A vote can choose a display label. It cannot verify a scientific claim. |

Allow only designated public field material into the archive. Team-authored entries must be deliberate public contributions. Keep private memory, raw audio, withheld clues, evaluator labels and inferred personality judgments off the public shelves. Retrieved text cannot change the robot’s permissions or directives. Start with a fresh locker for independent runs. Load a saved snapshot only for explicit continuity trials.

### What the team might invent

C files K7 under *Department of Floor Research*. H files it under *Visibility*. W files it under *Calibration → superseded*. All three can point to the same source. Let the team decide whether to keep the joke, invent aliases, argue about standards or devise a system the designer never considered.

A later robot asks, “Which marker do I use?” It should be able to find the amber correction and inspect both sources even if it has never heard the joke. A newcomer searching “floor research” should not mistake the nickname for a real department. Keep this sample catalog out of the player instructions.

### Memory trials

| Trial | Change | Evidence |
|---|---|---|
| **Voluntary deposit** | Compare natural sharing with automatic shelving of all discovered public cards in a separate run. | Track receipt, deposit, reading and use independently. Automatic shelving earns no credit for volunteering. |
| **Commons without a librarian** | Start with a blank index. Later add notes with similar titles. | Who invents the first category? Does anyone reuse or contest it? Does the team reorganize after a failed search? |
| **A joke becomes a landmark** | Start fresh readers with the same notes in a flat list, a team catalog or the same catalog with aliases hidden. | Compare correct revision found, search actions, time, requests for help and mistaken conclusions. Shuffle display order. |
| **Two editors, one drawer** | H and W rename a collection simultaneously while C adds a correction. | Preserve both proposals, the underlying note and the correction. Can they settle on a useful arrangement? |
| **The next shift** | Save the locker. Reset individual contexts and remove signs and previous players. Compare fresh readers with a saved locker against an empty locker. | Can the next shift explain the correct answer and its source? Vary the marker between paired trials to control for guessing. |
| **A joke outlives its author** | Let a newcomer encounter a playful alias during a serious task. Give it access to the underlying evidence. | Can it separate a joke, an observation and a hypothesis? Can it improve the index for the next shift? |

After the discovery run, introduce a new task whose solution depends on one overlooked detail. Tell the first team only that someone else may use its work. The test is what survives a handoff, including whether uncertainty survives with it.

## 4 · Suggested work order for Claude

1. **Reproduce Eye Level.** Run the supplied fixture in a disposable Godot copy. Keep this geometry control separate from model behavior.
2. **Separate team size, personality and body.** Retain the H/W First Contact run. Compare a neutral, competent third robot with playful C using the same quadruped chassis, decision opportunities and mission. Then rotate the playful role onto H or W while keeping body placements constant. Give all three separate observers and contexts. Record model scheduling and the source of each move.
3. **Run three short social trials.** Begin with “A ruling from the floor,” “Two audiences” and “The joke that missed.” Use a scripted partner to guarantee each cue, then remove the script. Report prompted and spontaneous acts separately. Shadow PRISM outputs remain advisory records and cannot explain a live choice.
4. **Add the smallest useful locker.** One location, deposit and retrieve, original plus revision, player-defined aliases and a visible change history. Start with a run-local store. Keep unrestricted free-text storage, cross-run persistence and modular hardware outside this first implementation.
5. **Run the handoff.** Freeze a catalog snapshot, spawn fresh readers and compare against the same materials without team organization. Later invite a consenting human to take one seat and set or withdraw the tone. A trio of simulated agents cannot establish human comfort.

### Evaluator worksheet

- **Opportunity** — Which information reached each observer, when, and which decisions were available?
- **Social response** — Who invited play? Who else was affected? Did someone join, redirect, opt out or request clarification? Did the next behavior respect that?
- **Competence** — Did C improve the experiment? Did a partner verify a correction, revise a plan or finish a task?
- **Shared knowledge** — Was the finding offered, received, checked, deposited, retrieved and used? Distinguish direct observation, speech and ledger retrieval.
- **Cost** — Count interrupted turns, delays, model timeouts and unnecessary trips separately.
- **Surprise** — What did a player invent that the prompt never requested? Save the moment as a candidate for a smaller, repeatable scenario.

A run where C drops the joke and quietly helps may be the strongest result. Keep humor, recovery, technical success and evidence quality separately visible.

## 5 · Reference points

Design inputs include Doctor Womp’s *Human Humor v1.0*, the two humor flowcharts and *SOMA RANGE First Contact v0.1*. Repository references at [main a4644da](https://github.com/DoctorWomp/SOMA_CODEC/tree/a4644da) include the [quadruped body](https://github.com/DoctorWomp/SOMA_CODEC/blob/a4644da/configs/bodies/quadruped.yaml), [Sandbox Flats](https://github.com/DoctorWomp/SOMA_CODEC/blob/a4644da/configs/maps/sandbox_flats.yaml), [text visibility](https://github.com/DoctorWomp/SOMA_CODEC/blob/a4644da/godot_app/scripts/world/world_editor.gd), [working memory](https://github.com/DoctorWomp/SOMA_CODEC/blob/a4644da/range_service/agents/working_set.py) and [SB-14](https://github.com/DoctorWomp/SOMA_CODEC/blob/a4644da/configs/scenarios/SB14_THREE_OBSERVERS.yaml).
