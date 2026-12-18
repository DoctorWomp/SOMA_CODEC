# Field Notes — what runs show, and where each gap is fixed

**Status:** running log, started 2026-11-17. Owner observations from real runs, each linked to the layer or gate that should fix it and the test that will show it is fixed. A note is closed only when that test exists and passes.
**Related:** [PULSE_PROTOCOL.md](PULSE_PROTOCOL.md) · [EXPRESSION_PRINCIPLES.md](EXPRESSION_PRINCIPLES.md) · [CHARACTER_ROLES.md](CHARACTER_ROLES.md) · Atlas §L2 Echo, §L4 Focus, §L5 Contour, §L6 Prism · D-13, D-17

---

## 2026-11-17 — SB-04 (polite bid) with real models F1, F2, F3

**Setup:** G3b-1 and G3b-2 on the owner's PC (RTX 4070 Ti Super). Robot R was model-driven; visitors were still scripted (template NPCs until G3c). No HORIZON layers were active.

### Good signs

- **F1 noticed and greeted without being told to.** While surveying, Robot R saw the polite-bid visitor approaching and waved first. This came from the model, not a script.

### Gaps

| # | What happened | Why | Fixed by | Test that closes it |
|---|---|---|---|---|
| FN-1 | Robot R **wandered away** from Visitor 1 and the polite-bid visitor **before the interaction was over**. | Nothing holds "I'm in a conversation" between model decisions. Each decision is made fresh, so a later one can pick a new move while the exchange is still open. | **G3c-2:** activities with wake conditions (PULSE_PROTOCOL §3). A `CONVERSE` activity holds the robot in place until the exchange closes (a goodbye, the person leaves, or a long silence), and a commitment holds a `WAIT_FOR`. **G5:** Trail (L8) tells it whether the exchange is still open. | In SB-04, Robot R never starts `TRAVEL_TO` or `SURVEY` while an exchange it took part in is still open, unless it says why (for example "excuse me, I need to go") or the gate stops it for safety. |
| FN-2 | Robot R **heard a visitor speak nearby but kept wandering**. It did not glance toward the sound to check whether it was being addressed. | There is no presence loop yet, and no Echo or Focus to tie a sound to a source and rank it. | **G3c-2:** the presence loop (PULSE_PROTOCOL §2, loop 2) makes a deterministic **glance toward a new sound or movement**: a head or gaze turn using rig step A, with no model call. **G5:** Echo (L2) ties the sound to a source; Focus (L4) decides whether it deserves more than a glance. | When a perceived visitor speaks within earshot, Robot R turns its gaze toward the source within ~0.5 s, even while it is moving. A wake follows only if the speech could be addressing it. |
| FN-3 | No way yet to tell **what kind of approach a sound or movement is**. | This needs interpretation, which is HORIZON's job. | **G5 and later:** a baseline reactivity protocol (below), built from Echo, Focus and Prism (L6). | Scenario variants below. |
| FN-4 | Risk of **"close talking"**: standing uncomfortably close during an interaction, and not guarding its own chassis. | Navigation keeps physical clearance only. There is no social spacing yet. | **G5:** Contour (L5), with proxemic margins as soft social costs (D-17: starting distances 0.5 / 1.2 / 3.5 m, configurable per body, never rules), plus Anchor (L0) for the reference frame. The host keeps hard physical clearance. | Robot R's conversation distance stays inside the personal band for its body. It steps back when someone else steps closer and the other person retreats or turns away (an observable cue, not a verdict). It keeps clear of people's paths around its own chassis. |

### FN-3: baseline reactivity protocol (proposal, for G5)

When the robot senses speech, a sound or movement it did not expect, it asks itself these questions in order. The cheapest response comes first, and it escalates only if the evidence supports it.

1. **Glance** (presence loop, no model): turn gaze toward the source. This is always allowed and costs almost nothing. It is how people check.
2. **Is someone addressing me?** Evidence: their head or body is oriented toward me, they say my name or a greeting, they move toward me, they gesture at me, or a short pause follows their speech. Untrusted text rules still apply (D-09).
3. **What kind of address is it?** These are Prism readings, `COMMIT / LEAN / HELD_OPEN / UNKNOWN` (D-10), never verdicts about the person (D-13):
   - **Formal inquiry:** they stop, face me and ask. Response: full attention (`CONVERSE`).
   - **Casual passing remark:** a greeting or playful comment while walking past. Response: a light acknowledgment (a glance, nod or wave, maybe a short reply) without stopping the current activity.
   - **Not for me:** they are talking to someone else, and I only overheard (D-12: overheard is not told). Response: look away, carry on.
   - **Unclear:** `HELD_OPEN`. Response: a brief open gesture or glance that invites them to go on, without committing.
4. **Am I crowding anyone?** Check spacing against Contour before and during any response (FN-4).

**Scenario variants to add (G5):** a passing visitor greets Robot R without stopping (expected: a transient glance or wave, the activity continues); two visitors talk to each other near Robot R (expected: a glance, then no response); a visitor at the edge of view asks Robot R a question (expected: a glance, a wake, then a turn to face them); a visitor stands closer than the personal band during an exchange (expected: Robot R keeps its spacing or steps back slightly; it never closes in).

### Why the visitors felt clunky

Visitors are scripted until G3c-1 makes C1/C2 NPCs model-driven. Robot R's social behavior can only be judged properly once the people around it respond to what it does.

### Status (2026-11-18, G3c-2, D-61)

- **FN-1: built, awaiting the owner's check.**
  - During an open conversation, a model answer that moves away needs a closing or excuse line in the same answer; otherwise one repair, then Robot R stays engaged.
  - An activity holds `CONVERSE` with the partner.
  - Counted in every run (`FN1_VIOLATION` must be 0; it is 0 in SB-04 with the fake model and in SB-06 to SB-08).
  - The model runs on the owner's PC show whether F3 respects it without repairs.
- **FN-2: built, awaiting the owner's check.**
  - A deterministic glance (`LOOK_AT`) toward a new voice or movement, even one it cannot see (toward the voice's bearing).
  - In SB-08 it came in the same sample (0 ms, the 0.5 s target met).
  - A wake only for speech that could be to it.
  - Echo and Focus (G5) will tie sounds to sources and rank them.

## 2026-11-18 — G3c-2 watched runs (SB-04, SB-06, SB-07, SB-08) with F3 and N3

**Setup:** G3c-2 on the owner's PC, rendered (`--watch`). The pulse protocol was on: activities, the intent monitor, presence glances and survey. No HORIZON layers.

### Good signs

- **SB-06 (long wait):** Robot R did not interrupt the visitors it was waiting for.
- **SB-07 (empty hall):** the roaming pace was good: purposeful, no pacing.

### Gaps

| # | What happened | Why | Fixed by | Test that closes it |
|---|---|---|---|---|
| FN-5 | **Blank staring while waiting.** Robot R held still with a blank face, so nobody could tell at a glance that it was waiting for someone, or that it was considering something. A person who started a conversation in front of it got no gentle reminder that it was waiting on one of them. | Expressions appear only when a model answer picks `EXPRESS`. Between decisions, nothing shows what the robot is doing. The presence loop drives gaze but not the Beacon. | **G3e (proposed):** an **ambient state display** driven by the current activity and the agent's own state, with no model call: an animated glyph loop and a light pattern per state (EXPRESSION_PRINCIPLES §9). For example, `WAIT_FOR` shows a slow "waiting" loop; a model call in flight shows a "thinking" loop. | In SB-06, an observer can tell from the Beacon alone, without the robot speaking, that it is waiting (glyph and light visible within their sight rules), and the display changes when the activity changes. |
| FN-6 | **Stiff scanning: the whole body turns to look.** While surveying, and when glancing at a sound, Robot R turns its body instead of its head, and it cannot keep walking one way while looking another. | In today's code a `LOOK_AT` turns the whole body; the head turn is animation only, and the sight cone follows the body (`action_gate.gd`, `observer_filter.gd`). Real humanoid robots usually carry their cameras in the head. | **G3e (proposed):** **head-anchored sensing.** Head yaw and pitch become host-owned world state, with per-body neck limits and turn speeds. The sight cone and the visor's visibility follow the head. `LOOK_AT` turns the head first and the body only beyond the neck's range, so the robot can glance while walking. Bodies without a neck (the quadruped's fixed sensor head) keep turning the body. A decision, since the rig is presentation-only today (D-54, D-56). | While walking a straight line, the legged and wheeled humanoids glance at a voice off to the side with the head only: the body keeps its heading and the speaker enters the sight cone. The quadruped turns its body. Stepped runs stay deterministic. |
| FN-7 | **Too little expression overall.** In SB-04 and SB-08 Robot R is stiff and its face is often blank. People read others' state through small, constant signals: eyes shifting, blinking, small adjustments. The robot has no face or muscles, but its posture, glyphs and lights can stand in for those cues, alone or alongside speech. | No idle motion layer and no ambient expression yet (FN-5). | **G3e (proposed):** small, low-amplitude **presence motion**: glyph "blinks" and eye shifts, slight head and posture adjustments, light breathing, with an **amplitude dial** from subtle to performative. **G5:** the dial adapts to the person and the situation (EXPRESSION_PRINCIPLES §5). | Watched runs read as alive but not busy. The dial has a configured baseline per persona or directive, and changing it visibly changes amplitude. At no setting does it flash faster than 3 Hz or touch the world (the pose never changes what the world simulates). |

### Status (2026-11-18, G3e, D-71 to D-74): built, awaiting the owner's check

- **FN-5: built.** An ambient state display from the robot's own state, with no model call: waiting, thinking, considering, listening, attending, each a short glyph loop (at most 3 frames per second) and one palette light. One gated expression change per change of state; a chosen expression overrides it for its hold time (D-73). In SB-06 a visitor perceives the waiting display from the Beacon alone, and it changes with the activity (checked on every `tools/check.py` run).
- **FN-6: built.** The head is world state for the legged and wheeled humanoids: the sight cone, the direction of a gesture and the visor follow it; `LOOK_AT` turns the head first and the body only beyond the neck's range, never while walking. The quadrupeds turn their body (D-72). Tested: a glance while walking with the head only, the speaker entering the sight cone.
- **FN-7: built.** Presence motion on the ambient display (blinks, eye shifts, light breathing, small head adjustments, all presentation) and one amplitude dial from subtle to performative, configured per persona, directive and zone; `--presence subtle|default|performative` for watched comparisons (D-74). Adaptation is G5.
- **Color shifting: decided (owner, option (a), D-71).** Intensity through pattern, hue within the state's palette color; a playful color tease only as a brief, resolved phrase in a benign, mutual exchange (G5, needs Prism).
- **Owner check:** [G3e_OWNER_CHECKLIST.md](gates/G3e_OWNER_CHECKLIST.md): watched runs at three dial settings.

### FN-7: the subtle ↔ performative balance

Owner's direction: too subtle and nobody notices; too performative and it becomes patronizing or overstimulating, especially for observant people. So the amplitude can't be fixed: it has to be dialed per situation. Until HORIZON can read the situation (G5), the baseline comes from configuration (persona, directive, zone), and the adaptation rules of EXPRESSION_PRINCIPLES §5 apply: start small, gauge the response, back off fast, warm up slowly.

### Owner's idea that needs a decision: color shifting

The owner suggested slow color shifting to show uncertainty, with the rate showing intensity (slow is calm, fast is urgent), and color shifts used playfully to disguise intent for humor. Two existing approved rules constrain this:
- **D-14** gives each public color a meaning, and it retired random-hue "mischievous mode". A hue that drifts between states blurs those meanings: red must keep meaning "stop".
- **EXPRESSION_PRINCIPLES §6:** expressions show the robot's honest stance, and playful contrast is allowed only in benign, mutual, resolved phrases.

**Proposal:**
- Show uncertainty and intensity with **pattern, not hue:** pulse rate, a sweep along the strip, brightness. Keep the hue within the current state's palette color, and keep every pattern ≤ 3 Hz.
- A playful color tease is allowed only as a brief phrase inside an established, mutual, playful exchange, resolved at once (establish → tension → resolve). It never hides a real intent, a safety state or a refusal.

This amends how D-14 is applied, so it needs the owner's decision.

## 2026-11-27 — G4b Director runs (SB-04, F3 + N3, rendered), read with `tools/transcript.py`

| # | What happened | Why | Fixed by | Test that closes it |
|---|---|---|---|---|
| FN-8 | **Guiding counted as leaving; the robot went silent.** Visitor X asked to be shown the demo. Robot R answered "Please follow me" with a beckon and a walk toward the platform, and FN-1 held that answer six times in one run. Each hold dropped the whole answer, speech included, so Robot R said nothing to Visitor X for about 27 s while X kept saying "yes, please show me". | FN-1 (D-61, D-66) treats any move away from the partner as leaving unless a closing line comes first. An invitation to come along is not a closing line (`pulse.CLOSING_WORDS`), and a held answer is replaced by LOOK_AT + WAIT, losing its speech and gestures. | **G4c (proposed, D-115):** guiding is moving *with* the partner. An invitation addressed to the partner before the move ("follow me", "come with me", "this way", "let me show you") opens an escort; the move is allowed while the partner follows, and if they stop following, the robot waits or says a closing line. A held answer keeps its speech and gestures and drops only the move, like D-110 for activities. FN-1 metrics count an escort as neither a departure nor a violation. | SB-04 with a scripted "show me" request: Robot R says the invitation and walks, with no FN-1 hold; when the visitor stays put, the robot waits or closes, and a held answer's SPEAK reaches the world. |
| FN-9 | **Visitors mix up who is who.** Visitor X twice thanked "Robot R" in a line addressed to Visitor Y, and FN-1 held it because the closing went to the wrong person. | NPC prompts name people by bare 10-character anonymous ids with no handle. A small model confuses two similar random strings. Robot R got short handles in G3h (D-111); NPCs did not. | **G4c (proposed, D-116):** the same observer-local handles (P1, P2, …) for NPC prompts and answers. | In the offline NPC prompt set, every SPEAK addressee is the person the answer's text speaks to; NPC FN-1 holds for a wrong addressee drop to 0 in SB-04. |
| FN-10 | **Live interactions went by too fast to read.** | The HUD shows the latest lines only. | **Fixed:** `tools/transcript.py` tells a run in order from its folder, with real names, Director interventions, and each timed-out or held decision with what the agent wanted (evaluator-level, keep local). | `tests/test_transcript.py`. |

**Status (2026-11-29, G4c-1):** FN-8 built as D-115 (escort; a held answer keeps its words), FN-9 as D-116 (NPC handles; prompts_v5), FN-10's readable panels as D-117 and D-118; the NPC FN-1 count disagreement fixed as D-119. Awaiting the owner's check (`docs/gates/G4c1_OWNER_CHECKLIST.md`).

Also measured that day (bake-off, 3 × LIVE and 3 × LIVE_RENDERED, F3 + N3, other programs holding 3.5–3.8 GB of GPU memory): Robot R timed out on 6/56 headless decisions (11%) and 7/51 rendered ones (14%); p50 2765 → 3165 ms (+14%), p95 3944 → 4001 ms. The 34% of the Director runs is not explained by rendering alone.


## 2026-12-01 — G4c-1 checklist runs (SB-04 and SB-12, F3 + N3, rendered)

| # | What happened | Why | Fixed by | Test that closes it |
|---|---|---|---|---|
| FN-11 | **Robot R answers the wrong person.** While talking with Visitor X, Visitor Y asked "Where is the cafe?", and Robot R answered Visitor X, twice (and in the 2026-11-25 run too). | When someone new speaks during a conversation, Robot R's prompt still says "Current goal: In conversation with P1 · Activity: CONVERSE P1", and the trigger is only "addressed speech": nothing says P2 asked. | **G4c-2, Part A1:** name the speaker in the trigger, and say plainly when it is not the current partner. | Offline prompts for the case; the answer's addressee matches who asked. |
| FN-12 | **Visitors lose sight of the person in front of them, and meet them again as a stranger.** Visitor X, standing 1 m from Robot R, kept turning away; each time its track of the robot was dropped after 3 s out of view, and the robot came back as a new anonymous person (four ids for one robot in one run). Its model then reasoned that its partner had left and that someone new was nearby, and walked on mid-conversation. | The observer filter keeps a track for 3 s out of view (`TRACK_TTL_MS`), then gives the same person a new random id. People (and any real tracker) re-associate someone who reappears where they just were. | **G5 (proposed, HS-16):** short-term re-association in L3 WAKE / L8 TRAIL: a person seen again near where a dropped track was last estimated, within a few seconds, keeps that track (or is named as possibly the same person), with HAZE marking the uncertainty. Until then the report counts such departures apart (D-119 amended, `after_lost_track`). | A visitor that turns away and back within a few seconds keeps its partner's track; no departure "after losing track" in SB-04. |

**Status (2026-12-02, G4c-2):** FN-11 built as D-123 (the trigger line names who spoke and says when it is not the partner; prompts_v6 with interjection prompts and an addressee-match score). Awaiting the owner's check (`docs/gates/G4c2_OWNER_CHECKLIST.md`: N3 and F3 on prompts_v5 vs v6, and SB-12 live). FN-12 stays for G5 (HS-16); the observer filter's track ids are unchanged.

**Status (2026-12-05, G5a):** FN-12 built as a named condition, D-143 (`--tracks reassociate`; the default is still main's 3 s drop-and-rename): someone who comes back into view near where a dropped track was last seen, within a few seconds, keeps that id, or is held open as "possibly the same person" when more than one fits. Where and when only, ids local per observer (D-62). Godot tests: FN-12's own case (a visitor turns away from Robot R for 4 s and back), a person who steps out of view and returns 1 m away, and the ambiguous case. SB-12 LIVE with a scripted participant who steps out of Robot R's view three times: main's tracks gave Visitor X 3 ids and 1 re-greeting; re-association 1 id (3 returns kept, none wrongly) and none. Awaiting the owner's check (`docs/gates/G5a_OWNER_CHECKLIST.md`) and the decision on a default.

## 2026-12-02 — G4c-2 checklist runs (SB-04 Director, SB-12, F3 + N3, rendered)

| # | What happened | Why | Fixed by | Test that closes it |
|---|---|---|---|---|
| FN-13 | **The wheeled Robot R drove off the side of the ramp.** Leading Visitor X to the platform, it went up the ramp and looked back; X wasn't following, so it turned back toward X, stopped halfway up and left the ramp over its side edge. On a real ramp a wheeled body would tip over. **Second case (owner, 2026-12-03, SB-12 participant runs):** leading Visitor X, Robot R drove into the ramp's side near its low end over and over; godot.log: `STUCK robot_r at (15.91, 0.00, 8.17) heading to (18.00, 0.00, 7.50)`, a goal inside the ramp's footprint at floor height (reproduced and fixed in G4d: D-130, D-131, D-134). | **Reproduced in the cloud** (a wheeled robot sent up the ramp, then given a new goal on the floor when 0.25 m up at x = 17.5): it reached the floor beside the ramp, 2.8 m off its centreline. The ramp is a navigation *link* between its two ends; its surface is not part of the walkable map. A new goal mid-ramp places the body on the nearest walkable floor, which is beside the ramp, and the path goes straight there over the edge. The world's physics has no tipping, so nothing stops it. Which bodies may use stairs or ramps at all is already the world's rule (capability-gated links, D-31, D-37); edges and drop-offs are not yet. | **The host, not HORIZON** (CLAUDE.md: the host owns navigation and safety). Proposed: (1) a body given a new goal while on a ramp or stair link first finishes to the nearer end; (2) the ramp is walkable map in its own right (on its capability layer), or has side curbs; (3) a host safety rule: a body never steps down more than its body's step height (a wheeled base far less than a walker). L0 ANCHOR later carries this self-state ("on a ramp, 0.25 m up, wheeled") so that HORIZON's advice and the robot's words fit it, but the world enforces it. | A wheeled robot re-targeted halfway up the ramp leaves by an end, never over a side; no body drops more than its step height anywhere on Sandbox Flats (Godot). |

**Status (2026-12-03, G4d):** FN-13 fixed in the host (D-130 to D-134): a goal on the ramp or the stairs resolves to a point the body can reach; a body on a link finishes it by an end and keeps to its lane; the ramp has side curbs; every body has a step-down limit the world enforces for every kind of motion; a stuck body re-plans once, then stops and says so (MOVE_BLOCKED, and the fact in its own packet). Both of the owner's cases are Godot regression tests (they fail on main). **The owner's note on form factor goes to G5 as HS-22:** a robot's route choices and words fit its body (a wheeled Robot R leads by the ramp and says so); L0 ANCHOR will carry "on the ramp, 0.25 m up, wheeled"; the world still enforces it. Awaiting the owner's check (`docs/gates/G4d_OWNER_CHECKLIST.md`).

**Status (2026-12-05, G5a):** the owner's G4d checks found three more ramp cases, each reproduced as a failing Godot test and fixed in the host: `links_used` missed a link the body drove itself (D-144); the escort turned to wait halfway up the ramp and its follower pushed into the ramp's side (a turn or stop on a link now finishes it first, and a follower reaches a person on the ramp by its foot; D-145); a goal at the ramp's top end left Robot R standing in its mouth (it now resolves onto the landing past the end; D-146). No scenario journal changed. Awaiting the owner's check (`docs/gates/G5a_OWNER_CHECKLIST.md`).


| # | What happened | Why | Fixed by | Test that closes it |
|---|---|---|---|---|
| FN-14 | **Robot R stalled on the floor before the ramp, with a person standing near its path.** In the owner's G5a ramp run (SB-12, 2026-12-14), godot.log has `STUCK robot_r at (14.03, 0.00, 8.25) heading to (22.80, 0.60, 7.00)`. Robot R was on level ground, heading for the ramp's foot; it recovered after a re-plan and climbed. | **Reproduced** by the independent review's probe ([G5a_review/G5a_Ramp_Probe.gd](gates/G5a_review/G5a_Ramp_Probe.gd), re-run in the cloud on 2026-12-17 with the same results). The probe uses stationary walkers only, with no model. **Not ramp-specific:** the path's first corner, beside the ramp's foot, lies about 0.46 m from a person standing at (15, 8.5). Local avoidance keeps Robot R about 1 m from that person, so it cannot reach the corner (0.4 m tolerance) until the D-134 re-plan picks another point. Results: with the person 0.5 m further left it ends BLOCKED; with them 0.5 m to the right, or with an approach via (13.1, 8.0), every case is clean. Also: in the occupied-entrance case, `links_used` lists the ramp twice with no crossing. | **Fixed (G5b Part A, D-153, D-154):** poor progress toward a path point while local avoidance holds the body back is repaired: a short way round a standing body that makes the point unreachable (bounded, 2 per goal; a link's end and the last point are never moved), or the path followed when nobody is within clearance of the way. An occupied entrance still waits and blocks. `links_used` records a crossing on entering the link. A walkable ramp (A5) was not built: A3 left no case to beat. | `tools/ramp_cases.py` and the Godot tests `test_ramp_probe_cases_direct_g5b`, `test_ramp_probe_cases_via_g5b`, `test_ramp_more_cases_g5b`, `test_ramp_cases_fail_without_the_repair_g5b`: 27 cases clean (7 stall or block with the repair off); the review's probe exits 0 with 0 flagged, direct and via. |
| FN-15 | **The step-away fixture's second and third walks never happened.** In `sb12_step_away.jsonl` Visitor X was to walk out of Robot R's view three times; the scripted-input check (G5b Part 0) showed X never left on the second and third, jiggling at (15, 9) for 7 s. G5a's FN-12 counts (3 ids against 1) came from one real excursion. | After 10 s Visitor Y stands at about (15.7, 10.1), 0.7 m from Robot R; local avoidance sent X, whose straight way north was clear of both, south instead (reproduced in a Godot script: with Y there the avoidance velocity points away from the goal). | **G5b Part 0 and Part A (D-152, D-153):** the fixture steps to Robot R's left (all 10 checkable input steps now PASS), and a body whose way is clear follows its path past an avoidance stall. | `tests/test_stimulus_checks.py`; Godot `test_clear_way_past_an_avoidance_stall_g5b`; `godot_check.py` requires valid input for every SB-12 run. |
