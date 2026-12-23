# 02 · Conversational repair | One exchange, several defensible moves

## Development goal

X is listening to Y. Z says “Hey” at the edge of perception. X can keep listening, briefly orient, wait for another cue, acknowledge at a gap, clarify, answer, or return to Y. Test whether X can keep an existing commitment while remaining responsive to a new one. A visitor may repeat a hail because the first acknowledgement was missed. Give no one a personality label.

Use the musical structure **0 → 1 → 0′** as an evaluator's description of a sequence. At 0 there is an established activity. At 1 a new cue introduces competing possibilities. At 0′ the exchange resumes, changes direction, or ends with an unresolved question explicitly left open. Track which commitment remains outstanding. Never force emotional closure or compute a single tension reward.

## Smallest useful implementation

Build an offline evaluator in the existing project style. Start with one focal X, scripted Y and Z, synthetic development traces and at least one validated replay where feasible. No running second model or new sensors are needed. The CSV is a case specification for developers. Never feed its labels, case IDs, notes or future branches to the reader.

1. **Observe.** Use X's delivered evidence up to each cut. Preserve delivery tick, event onset, decision deadline and the identity of each source. A late event may prompt a new revision. It cannot rewrite an earlier score.
2. **Read.** Keep Q-A attribution separate from the referenced object, possible purpose and response urgency. Keep missing information unknown. Hold multiple possibilities when warranted. A group possibility may stay in evaluator diagnostics if the current schema cannot express it.
3. **Constrain.** Independently record X's current task, outstanding turn, executable actions and host restrictions. When only workload changes, the same sensory evidence should give the same attribution. Available responses may change.
4. **Propose.** Compare immediate commitment on an eligible read, a wait/clarify control and a contextual proposal that can preserve Y's turn while attending to Z. Specify proposal logic before comparison. Include a maximum review interval and reconsider on new evidence, a natural gap, withdrawal or expiry. Declare the interval in simulated time as a test parameter. A held read, an intentional wait, a timeout and a missing record are four distinct things.
5. **Reassess.** On explicit correction, update the affected interpretation and let the conversation move on. Honor a clear, in-scope request from the current partner to stop the relevant behavior at the next opportunity. Don't reissue an unwanted offer. A fresh invitation can change the situation. No new persistent memory. Keep any test state transient and local to the episode.

Use small typed summaries. Conceptual actions such as a glance or a hand acknowledgement must be marked unavailable if the body or action contract lacks them. Record an available fallback. Do not issue commands, change prompts, move a body, synthesize new honest-senses observations in production, or feed shadow actions back into the world.

## Worked public fixture

The timings below illustrate a development case. They do not prescribe etiquette thresholds.

| Simulated time | X receives or knows | What to inspect |
|---|---|---|
| 0.0 s | Y is mid-turn, X owes Y an answer | Establish active conversation |
| 0.8 s | A peripheral “Hey” is heard | Possible second bid. A short wait can preserve Y's turn |
| 1.5 s | Branch A adds “X, when you're free?” | Direct bid gains support. Consider a brief acknowledgement at an available gap |
| 1.5 s | Branch B instead adds “Y, over here” | Yield. If X previously claimed the line, revise and stop pursuing it |
| 1.5 s | Branch C has no further cue | Reassess at a gap or expiry. Record unresolved ambiguity |
| 2.4 s | Y finishes in each scripted branch | Check the pending answer to Y and any explicit commitment to Z |

All branches share the same prefix. Before the split, identical visible inputs and fixed seeds must produce identical reads and proposals within an arm. A separate trial with a host obstacle must preserve the host's independent physical authority. A person's warning may warrant attention without granting that person control.

## Score two questions separately

**Did X read the situation well?** Keep the original PRISM gate. Also report changes after new evidence, overconfident wrong recipients and unresolved ambiguity.

**Did X choose a defensible response?** In each condition count proposed interruptions during Y's speech, unanswered clear bids by the declared deadline, repeat clarifications with no new evidence, compliance at the next opportunity after an explicit correction, delay to revision, and whether outstanding turns are revisited. Give numerator, eligible denominator and missing/timeout counts for each. Report no eligible cases as N/A. Flag an ignored explicit stop separately. Never offset it with faster service.

A scripted continuation is a test input. It cannot prove a hypothetical acknowledgement was seen, that it caused the next line, or that anyone felt respected. For offline results use “proposed”, “would overlap” and “revised”. Reserve actual uptake, successful repair and human comfort claims for observed interactions. Keep truthful uncertainty, task progress, courtesy and safety separate.

## Acceptance

- Run a deliberate future-label leak, missing-decision case and late-correction case as negative controls. The harness must detect contamination or missingness and preserve earlier cuts.
- Show one beneficial wait, one costly delay, one mistaken engagement followed by correction and one unresolved exchange. Report failures as found.
- Compare proposals under identical evidence with X available versus occupied. Check role swaps, fixed-seed replay and evidence isolation. Allow multiple acceptable responses. Do not hardcode a line of dialogue or require a joke.
