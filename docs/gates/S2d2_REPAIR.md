# Conversational repair, offline: what could the robot do while it is unsure?

**2026-12-22 · D-199 PROPOSED · evaluator only.** Nothing here reaches an agent, a prompt, a body or the world. BET-ACK is separate and
stays on the oracle arm.

The question: **can X notice Z while still listening to Y, then recover gracefully if it guessed wrong?** Two things are scored
apart: did X *read* the line well, and given that reading, was its *move* defensible?

## 1. How it works

Packets as X's senses deliver them → PRISM v2's read → a **view** (reads so far, who is heard to be mid-turn, plain words such as
"stop" or "not you", what X owes, what its body and host allow) → an arm's **proposal**. Only the scoring sees the script.

| Arm | What it does |
|---|---|
| `immediate` | Acts at once on any line it reads as its own, even in mid-sentence. The lower bound |
| `always_clarify` | Never acts on a read; asks at every gap. The control |
| `contextual` | Keeps Y's turn, shows Z it heard (a nod, or a look), answers what it owes first, waits on purpose with a time to look again, asks once, lets go when told |

Shared by all three, before any choosing: an explicit "stop" is honoured (HS-18), and body and host limits remove moves (HS-35).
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

## 3. Results: 27 public scripted episodes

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
  It kept Y's turn at Z's expense. Whether to break in politely is a real choice, and this test does not settle it.
- **A mistake, then a repair** (`d08/corrected`): it answers a line meant for Y, lets go 0.1 s after "Not you, I meant Dana.", and offers
  one short repair once they finish. The mistake stays on the record.
- **Its remaining wrong engagements come from the reading**, not from the choice of move. No etiquette fixes a misread line.

**On a recorded Godot run** (SB-15, honest senses; the run replays exactly first): `contextual` waits for each line to end, answers six
lines, and asks once. It also **nods and asks when somebody mutters "Hmm, where did I leave my ticket?"**: a question mark is a poor
sign of a question put to someone. And it answers the 56.1 s line, like every reader so far (FN-35).

## 4. What this found in the reader

"Robot, when you're free?" was held open whenever somebody else had just spoken (FN-39). No scored set had shown it. It is fixed in
v2 before any independent run. **Scoring the response, not only the reading, found a perception defect.** That is a good argument
for keeping both.

## 5. The instrument's own checks

`uv run python tools/repair_report.py --controls`

- Branches that share a beginning get the same reads and proposals until they part, for every arm.
- An arm deliberately shown the script is caught.
- A run cut short at any point had proposed exactly what the full run had by then: no hindsight.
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
2. The choice in `d07/named`: may X break in briefly during a very long turn? That is the owner's call about character.
3. Only after a reader passes: a named, opt-in condition on the oracle arm, next to BET-ACK. Nothing here asks for that now.
