# S2-4: PRISM Q-A in shadow, "who is this line for?"

**2026-12-22 · S2-4 approved by the owner for shadow implementation and evaluation only (2026-12-22) · D-196 PROPOSED ·
FN-31.** Base: main `2903260`.

**First held-out verdict: FAIL.** The reader wrongly engaged on 4 of 72 clear negatives (5.6%, 95% bound 12.3%; the limit
is 5%). Every other gate passed. The rules were not tuned afterwards. PRISM stays in shadow.

**Speech condition: `LEGACY_FULL_TEXT` (FN-44, noted 2026-12-23).** Every line's whole text arrived with its first sound, here and in the live runs. The results stand as recorded. A comparison with speech that unfolds has to name both conditions.

## 1. What it is

`range_service/horizon/prism.py`, one per observer, fed only its packets and its conversation partner. Each heard line opens
a question. Rules in `configs/horizon.yaml` support `TO_ME`, `TO_OTHER` (which track), `NOT_A_BID` or nothing, and it
publishes `COMMIT`, `LEAN`, `HELD_OPEN` or `UNKNOWN`. A change is a new revision; earlier ones are never rewritten.

| Kept apart | Where |
|---|---|
| Observation | The packet. A record refers to its ids only |
| Interpretation | `hypothesis` (contract extended; optional fields, version unchanged): candidate, read, basis, evidence for and against, unavailable families, revision and cause, expiry, what would settle it |
| Prediction, proposed response, authorised action | **Absent.** PRISM makes none. The contract has no live mode |

- **One vote per observation.** Within a family (dialogue, body and space, voice timing, context) the strongest item counts;
  items on the same observations count once.
- **Not inputs:** voice level, ids as values, FOCUS proposals, earlier reads, the oracle's addressee, a partnership formed
  after the line.
- **Missing evidence** lowers coverage and is listed. It never counts against a reading.
- **An unseen voice** never leads: it stays `HELD_OPEN` with `SEE_THE_SPEAKER`.
- **Cost:** 21 µs p95 per update with a question open (limit 1 ms). 0 model calls.

## 2. The evaluation, frozen first

Commit `c22d2c3` holds the corpus, policy, gates and equivalence checks. The reader came after it.

- 13 scene templates; voice level, range and orientation vary independently. Dev, held-out and **sealed** share no scene,
  phrasing or parameter combination. Fingerprints: `tests/fixtures/prism/frozen_v1.json`.
- Scorer `reads_v6` and its gates are unchanged. A0's baseline is its own interim rule (D-139), joined on the same evidence.
- Reads must not move with labels, ids, item order, voice level alone, the clock's origin, or later packets.
- **The sealed split has not been scored.** The code refuses without `--allow-sealed`.

## 3. First results (`tests/fixtures/prism/v0_first.json`)

| | Dev | Held-out | Gate |
|---|---|---|---|
| Verdict | PASS | **FAIL** | |
| Clear bids / clear negatives / ambiguous lines | 30 / 72 / 54 | 26 / 72 / 58 | ≥ 10 each, ≥ 3 scenes |
| Coverage | 100% | 100% | 100% |
| False engagement (95% bound) | 0% (4.1%) | **5.6% (12.3%)** | ≤ 5%, bound included |
| Clear bids left open | 0% | 0% | ≤ 20% |
| Ambiguous held open | 100% | 100% | ≥ 70% |
| Effective miss (A0's) | 0% (60%) | 0% (54%) | ≤ A0 |

**The failure.** All four errors are one scene, two seeds and two lines each: two people 2.19 m apart, 7 m away, talking to
each other. The reader calls people "together" up to 2.0 m, so it saw one person alone asking "did you get one?" and leaned
`TO_ME`. The turn-taking rule used the same cut-off, so the reply did not rescue it.

**A proposed v1 rule, not built:** someone is in company when another person is nearer to them than Robot R is. It must be
judged on fresh scenes, since these are now seen.

## 4. Real Godot scenes: worse than the corpus suggests

Fake model, A0 unless noted. These lines mostly lack an ambiguity label, so they are read, not gated.

| Scene | Lines meant for Robot R | A0's rule took | PRISM engaged | PRISM left open |
|---|---|---|---|---|
| SB-04 | 5 | 4 | 2 | 3 |
| SB-15 | 5 | 3 | 4 | 1 |
| Guided escort | 4 | 0 | 1 | 3 (one is the ambiguous rear line) |

- **In company it holds clear bids open.** With a second person beside a partner, "to me" and "to them" tie. On SB-04 it is
  worse than A0.
- **It avoided A0's false engagement on SB-15.** Visitor X says "Could you help me with something?" to Robot R, then to
  Visitor Y. A0 claimed both; only the second is a false engagement. PRISM held both open.
- **Those two SB-15 lines are labelled CLEAR, and Robot R cannot tell them apart.** Its packets differ only in loudness and
  onset sharpness (S2c §10.3). No honest reader can get both right. The label is unchanged; whether it should be AMBIGUOUS
  is the owner's call.
- **What is missing is facing.** Packets do not say which way a standing person faces (D-162). That, more than better rules,
  limits Q-A. One honest cue exists and v0 does not use it: a visible gesture says whether it was made toward the observer.

**FN-31, found here.** A line read `LEAN`; its agent engaged and made the speaker its partner; 100 ms later that partnership
raised the same line to `COMMIT`. The reader now uses the partner from before the line. No corpus read changed. The table
above was measured again after the fix: the same counts, and first lines now stop at `LEAN`.

## 5. Shadow evidence

- 10 default setups against main: every journal **and** every prompt identical.
- Every cut and every PRISM revision rebuilds from the journal. Runs recorded before PRISM still replay.
- The guided escort on A0: main and this branch give the same journal (`3f9d97d0a915`, two runs each). One earlier run of
  this branch differed: the first tick's two agent messages were journaled in the other order and one pair of times moved by
  a tick. It has not recurred and its cause is not established. The order of simultaneous first requests belongs to MA-0.
- No code outside HORIZON and the evaluator touches it (a syntax-tree test). The scenario suite searches every journal,
  prompt and sent message for it.
- On AO, the partner itself comes from the oracle, so PRISM's reads there are not honest-arm evidence.

## 6. Limits

- One author wrote the scenes, their words and the rules. "Held-out" means unscored before the rules were committed, not
  unknown to their author. **A reviewer-written set would be stronger.**
- The scenes are synthetic. Two seeds of a scene repeat its geometry, so 72 lines are far fewer independent cases, and the
  95% bound is optimistic.
- Unseen voices are labelled ambiguous and the reader holds them open by rule, so part of "100% held open" is by design.
- English word patterns only. No real-model or rendered run was made: shadow changes neither.
- PRISM is on in shadow by default, as the lanes are. `mode: OFF` removes it.

## 7. The independent Windows review (S2d, 2026-12-22)

Codex reproduced the frozen evaluation, both results and the cost on Windows at `175559b`. Its probes reproduced here with
identical output.

| Finding | Where it is handled |
|---|---|
| A missing PRISM log replays as a match | Fixed here (FN-32) |
| One event twice in a packet opens two questions | Fixed here (FN-33) |
| The local-socket check stalls past its limit on Windows | Fixed here (FN-34); needs a Windows run to confirm |
| Turn-taking compares bearings from before and after the robot turns | Next candidate |
| A person last seen 1.5 s ago counts like one in view | Next candidate |
| `COMMIT` names one of two equally likely listeners | Next candidate |
| Company flips the read between 1.99 m and 2.01 m | Next candidate |

After these fixes v0's results reproduce exactly (`--expect tests/fixtures/prism/v0_first.json`). The three reading defects
stay in v0 on purpose: it is the baseline.

**The bound, restated.** One error in 72 lines still gives an upper bound of 6.4%, so removing one error cannot pass this
gate; it takes none. The bound treats lines as independent, which they are not.

**Owner, 2026-12-22:** the FAIL is accepted as the original result, and a next shadow candidate is authorised. Codex holds an
independent bank of 120 opportunities, unseen here. The sealed split stays untouched.
