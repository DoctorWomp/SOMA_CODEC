# Conversational repair, offline: what could the robot do while it is unsure?

**2026-12-22 · D-199 PROPOSED · evaluator only.** Nothing here reaches an agent, a prompt, a body or the world. BET-ACK is separate and
stays on the oracle arm.

**Corrected after Codex's R2 review (2026-12-23, D-201): §8. A new experiment about what a costly answer needs (D-202): §9.** The seven corrections
change none of the numbers in §3; they decide cases these episodes did not contain.

The question: **can X notice Z while still listening to Y, then recover gracefully if it guessed wrong?** Two things are scored
apart: did X *read* the line well, and given that reading, was its *move* defensible?

**Speech condition: `LEGACY_FULL_TEXT` (FN-44, noted 2026-12-23).** Every line's whole text arrived with its first sound, here and in the live runs. The results stand as recorded. A comparison with speech that unfolds has to name both conditions.

## 1. How it works

Packets as X's senses deliver them → PRISM v2's read → a **view** (reads so far, who is heard to be mid-turn, plain words such as
"stop" or "not you", what X owes, what its body and host allow) → an arm's **proposal**. Only the scoring sees the script.

| Arm | What it does |
|---|---|
| `immediate` | Acts at once on any line it reads as its own, even in mid-sentence. The lower bound |
| `always_clarify` | Never acts on a read; asks at every gap. The control |
| `contextual` | Keeps Y's turn, shows Z it heard (a nod, or a look), answers what it owes first, waits on purpose with a time to look again, asks once, lets go when told |
| `breaks_in` | `contextual`, and it may break into a long turn (§3.1). **The owner's choice, 2026-12-22** |

Shared by all, before any choosing: an explicit "stop" is honoured (HS-18), and body and host limits remove moves (HS-35).
A removed move is recorded with its reason and the fallback used.

**Kept apart:** a read held open, a wait somebody chose, a timeout, and a missing record. A missing record makes an episode invalid.

## 2. The worked example (`hey/A`)

`uv run python tools/repair_report.py --trace hey/A`

| Time | What happens | Kind |
|---|---|---|
| 1.0 s | Y, to X: "So my badge worked this morning and now the door stays shut, can you check why?" | script |
| 1.9 s | "Hey", from Z at the edge of view: read `HELD_OPEN` | observed |
| 1.9 s | Keep listening; look again at 3.9 s | proposed |
| 2.6 s | "Robot, when you're free?": read `TO_ME LEAN` | observed |
| 2.6 s | Nod to Z. Y still has the floor | proposed |
| 3.8 s | Y has finished: answer Y, whose turn was owed | proposed |
| 5.3 s | Answer Z | proposed |

If Z says "Dana, over here!" instead (`hey/B`), it lets go and never turns to Z. If nothing follows (`hey/C`), it asks once at a gap,
then closes the question as **left open**.

## 3. First results: 27 public scripted episodes

| | `immediate` | `always_clarify` | `contextual` |
|---|---|---|---|
| Spoken moves that would overlap somebody | 16 of 33 | 0 of 44 | **0 of 43** |
| Clear bids unanswered in time | 1 of 30 | 13 of 30 | **2 of 30** |
| Clear bids given no sign at all | 1 of 30 | 1 of 30 | **0 of 30** |
| Engaged on a line for somebody else | 5 of 14 | 6 of 14 | 4 of 14 |
| Went on after being told | 0 of 5 | 0 of 5 | 0 of 5 |
| Owed turn given | 17 of 17 | 17 of 17 | 17 of 17 |

There is deliberately no total. A fast answer cannot pay for an interruption.

- **A wait that paid** (`paid/trailing`): Z asks "Could you show me how this works?" and adds "Dana, are you listening?".
  `immediate` has already answered. `contextual` let them finish, and never engaged.
- **A wait that cost** (`d07/named`): Y talks for 7 s. `contextual` nods to Z at once but answers 6 s after they finished asking, past the 4 s limit.
  It kept Y's turn at Z's expense. The owner has since chosen (§3.1).
- **A mistake, then a repair** (`d08/corrected`): it answers a line meant for Y, lets go 0.1 s after "Not you, I meant Dana.", and offers
  one short repair once they finish. The mistake stays on the record.
- **Its remaining wrong engagements come from the reading**, not from the choice of move. No etiquette fixes a misread line.

**On a recorded Godot run** (SB-15, honest senses; the run replays exactly first): `contextual` waits for each line to end, answers six
lines, and asks once. It also **nods and asks when somebody mutters "Hmm, where did I leave my ticket?"**: a question mark is a poor
sign of a question put to someone. And it answers the 56.1 s line, like every reader so far (FN-35).

### 3.1 Breaking in briefly (the owner's choice, 2026-12-22)

When somebody talks for a long time, the robot may briefly break in to answer a second person. All of these must hold:

- the second person's line is **read as the robot's** (`LEAN` or `COMMIT`), never merely open;
- the first person has been talking for at least 5 s;
- the second finished asking 3 s ago, so the answer is about to be late (the limit is 4 s);
- the robot has not already broken into this turn.

It has usually nodded by then. That is preferred, not required: a body that cannot nod just then (a quadruped whose motion is held) may still
break in, and the record says no sign came first. The first person's turn is still owed, and is given when they finish. The numbers are declared test parameters.

Seven episodes were added for it. All 34:

| | `contextual` (nods and waits) | `breaks_in` |
|---|---|---|
| Clear bids unanswered in time | 5 of 42 | **2 of 42** |
| Spoken moves that would overlap somebody | **0 of 55** | 4 of 56 |
| Broke in for somebody who had not called it | – | 1 of 4 |
| Owed turn given | 24 of 24 | 24 of 24 |

- **The price is on the table.** A chosen interruption is still counted as an interruption.
- **The wrong one** (`long/other_robot`): Z calls "Robot", meaning another robot. It interrupts Y for nothing. A misreading costs more when the
  robot may break in, which is one more reason this waits for a reader that passes its gate.
- **The two it still answers late:** a second request inside the same turn, and a voice it cannot see.
- It does not touch ordinary turns: the worked example is unchanged.
- The first 27 episodes give the same results as before for the first three arms (a test holds them).

## 4. What this found in the reader

"Robot, when you're free?" was held open whenever somebody else had just spoken (FN-39). No scored set had shown it. It is fixed in
v2 before any independent run. **Scoring the response, not only the reading, found a perception defect.** That is a good argument
for keeping both.

## 5. The instrument's own checks

`uv run python tools/repair_report.py --controls`

- Branches that share a beginning get the same reads and proposals until they part, for every arm.
- An arm deliberately shown the script is caught.
- A run cut short at any point had proposed exactly what the full run had by then: no hindsight. The packets, X's own acts and the host's
  limits are all cut (D-201; the first version cut only the packets, and missed a leak).
- Swapping whom every line was for, with the packets unchanged, changes no proposal. Nor does mirroring the scene.
- Workload and host limits change what X can do, never what it reads.

## 6. What it cannot show

- That anybody saw the nod, that it caused the next line, or that anyone felt respected. The next line was already written.
- That these timings are good manners. Gap 0.3 s, look again after 2 s, give up after 6 s, answer within 4 s: declared test
  parameters, nothing more.
- That it generalises. One author wrote the episodes and the arms, and `contextual` was adjusted on them.
- `immediate` is a lower bound, not a fair rival: a real agent does not answer mid-sentence by design.
- What the robot would say. A proposal names a kind of move, never words.

## 7. Next, if the owner agrees

1. Independent episodes, written by someone else, before any of this is tuned further.
2. ~~May X break in briefly during a very long turn?~~ **Yes** (owner, 2026-12-22): §3.1. How long is "long", and how it should sound, are open.
   Codex's grid finds no difference between 4 and 6 s; the numbers stay as declared.
3. Only after a reader passes: a named, opt-in condition on the oracle arm, next to BET-ACK. Nothing here asks for that now.

## 8. Corrections after the R2 review (D-201)

Codex's probes all reproduced exactly. Each finding became a test that failed first (`tests/test_repair_r2.py`).

| Finding | What was wrong | Now |
|---|---|---|
| **The future leaked in** | X's own acts were collapsed to the latest one *before* being cut at the present, so an act at 8 s changed a move at 3.1 s. The hindsight check cut only the packets and passed | Cut first, then the latest. The check cuts every input that varies with time, and a planted leak must be caught |
| **Two callers at once** | Two directed nods at the same instant, and the packet's order chose whom to interrupt for | One nod toward nobody in particular, for both. No interruption for either: **a tie stays open**. At the next gap both are served, the smaller turn first; two in mirrored places are asked, once |
| **Credit by speaker** | One answer counted for two requests by the same person, and for any voice X could not place | An answer counts for the line it is about, and for others only if the arm says it covers them |
| **"Where is the bus stop?"** | Read as a request to stop, and the scorer used the same rule, so the bid vanished from the count | The scorer reads the evaluator's label. The arm's rule needs a request, not the word |
| **"Never mind"** | X let go, then answered it anyway | The obligation goes with it, and leaves the denominator. Other people's obligations stay |
| **One timeout** | It silenced everything else in the same packet, a stop included | It is that line's only |
| **A second person's stop** | X dropped the matter and was scored as ignoring it | Going on, and letting go without a sign, are two counts |

Also now reported: who began each overlap and for how long, whether X's senses had the other voice in time to yield, avoidable
interruptions, and requests meant for X whether or not the evidence settled them.

**None of this changes one number on the original 34 episodes** (`tests/fixtures/repair/corrections_v3.json` has each step's effect;
`results_v1.json` and `results_v2.json` are kept). That says the old numbers stand. It also says those episodes were too tidy to find any of it.

**What the tie rule costs:** when two people call at once during a long turn, both are now answered late, where one used to be served by an
interruption that the packet's order had picked.

**Left as found:** an arm still answers only the latest of two requests by one person. The scorer now shows it as a miss.

## 9. What makes a costly answer justified? (D-202)

`uv run python tools/repair_report.py --series`

Two bodies stand by while Y talks for 9 s. Z calls "Robot, can you help me?". Nothing yet says which robot. Every branch shares that
beginning and parts at 4.6 s. The arms get identical reads.

A third arm, **`earns_it`**: a tentative read is enough for a nod. An interruption also needs an open question, nobody else taking it up,
**and one thing the read did not rest on**: X's own name, or the caller asking again after X's nod. X's own nod never counts as evidence.

| What happens after the call | Nods and waits | Breaks in | Has to earn it |
|---|---|---|---|
| "Robot R, can you help me?" | lets go (wrong) | lets go (wrong) | **interrupts, by name** |
| "Robot B, I mean you." | lets go | lets go | lets go |
| The other one says "Yes, how can I help you?" | answers later | **interrupts (wrong)** | asks later whether they were helped |
| "Not you, the other robot." or "Never mind." | lets go | lets go | lets go |
| "Robot, hello?" (either robot meant: same evidence) | answers later | interrupts | interrupts |
| Nothing more (either robot meant: same evidence) | answers later | interrupts | answers later |
| "This is taking forever." (an aside) | drops the call | drops the call | keeps the call |

| 14 episodes | Nods and waits | Breaks in | Has to earn it |
|---|---|---|---|
| Interruptions, and how many were avoidable | 0 | 6, 3 avoidable | 5, 1 avoidable |
| Settled requests answered late | 3 of 17 | 3 of 17 | 0 of 17 |
| Requests meant for X answered late, settled or not | 14 of 28 | 11 of 28 | 10 of 28 |
| Owed turns given | 14 of 14 | 14 of 14 | 14 of 14 |

| The original 34 episodes | Nods and waits | Breaks in | Has to earn it |
|---|---|---|---|
| Interruptions, and how many for the wrong robot | 0 | 4, 1 wrong | 1, 0 wrong |
| Clear requests answered late | 5 of 42 | **2 of 42** | 5 of 42 |

**What I take from it**

- **On the original episodes, earning it costs exactly the benefit.** `long/called` has a single call and nothing after it. No arm can both
  serve that caller and spare Y in `long/other_robot`: the evidence is the same. That is a question of character, and the owner has answered it
  for this experiment: break in.
- **Where evidence does arrive, using it is better on both sides.** Fewer avoidable interruptions and fewer late answers.
- **A second generic call tells X that somebody still waits, not which robot they want.** I let it earn an interruption. It is the one avoidable
  interruption left.
- **Strength of read and cost of move are different things.** All four interruptions `breaks_in` makes on the original episodes rest on a
  LEAN read, so a COMMIT-only rule would remove the useful ones too.

**Caution:** I wrote this arm and this series together, and fixed two faults in the arm on the series before recording it (it dropped a call after an
aside, and answered a call somebody else had taken). The timing numbers are unchanged. Nothing here is a verdict. It needs episodes by
somebody else.

**A packet cannot say that a body is a robot.** The contract has no such field, so the series tells the two robots apart only by what X
hears. Facing would be the natural next cue, once POSE-0 supplies it.

**Found on the way (FN-41): v1 and v2 read the robot's own name as somebody else's.** "Robot, can you help me?" is for X. "Robot R, can you help
me?" is for another. No reader is told its own name. v2 is frozen, so this is recorded for the next candidate, and the first row above shows
what it costs.
