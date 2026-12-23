# POSE-0, first level: where a person's torso and head point

**2026-12-23 · PROPOSED · design only, nothing built.** The owner asked for this design after Codex's R2 review. It fills in level P0 of
[POSE0_PLAN.md](POSE0_PLAN.md) (§4, §8 steps 3 to 5). No code, contract, sensor or default changes here. Building it needs its own approval.

## 1. In one paragraph

Robot R cannot see which way anybody faces. In SB-17 the same words are said to it and to Visitor Y, and what reaches it is identical. P0 gives
an observer two separate, uncertain observations of each person: **where the torso points, and where the head points**. Neither is "talking to me".
They may disagree, either may be missing, and both get worse with distance. The first question is modest: does this let a reader separate lines
that are the same without it, and how close together can two listeners stand before it stops helping?

## 2. What it can and cannot settle

If a heading is seen with an error of σ, and two possible listeners stand some angle apart as seen from the speaker, the nearer one to the seen
heading is the wrong one this often (heading alone, unbiased error, speaker facing exactly one of them):

| Error σ | 20° apart | 30° | 45° | 60° | 95° (SB-17) | Apart needed for 5% |
|---|---|---|---|---|---|---|
| 5° | 2.3% | 0.1% | 0% | 0% | 0% | 16° |
| 10° | 15.9% | 6.7% | 1.2% | 0.1% | 0% | 33° |
| 15° | 25.2% | 15.9% | 6.7% | 2.3% | 0.1% | 49° |
| 20° | 30.9% | 22.7% | 13.0% | 6.7% | 0.9% | 66° |

- **SB-17 is easy on purpose.** Passing it shows that the channel works, not that it is useful. The useful scenes put listeners 20° to 60° apart.
- **People do not always face whom they address.** That is a limit of the signal, not of the sensor. It must cost certainty, never be assumed away.
- **Self-talk stays open.** Alone and facing the robot, somebody may still be thinking aloud. All nine of v2's false claims in R2 are of that kind.
  P0 may even make them worse, so that case has its own count.

## 3. The observation (proposed shape)

For each person in view, two independent entries beside today's place and visible parts:

| Field | Meaning |
|---|---|
| `yaw_rad` | Heading in the same world frame as positions, or null |
| `sigma_rad` | How uncertain, as this observer saw it. Null with a null heading |
| `sampled_at_ms` | When it was seen |
| `validity`, `validity_reason` | `OBSERVED`, `DEGRADED` or `MISSING`, and why: `OCCLUDED`, `TOO_FAR`, `OUT_OF_VIEW`, `MOVES_WITH_TORSO` |

**Rules**

- **Two signals, never one.** No "facing", no "toward observer", no angle to anybody: those are readings, and belong to a reader.
- **A fixed head is not a second witness.** For a body whose head cannot turn, the head entry is `MISSING`, `MOVES_WITH_TORSO`. Two agreeing
  numbers from one joint would count the same evidence twice. Today's visitors are such bodies.
- **The error is the sensor's and it lasts.** It is seeded, and drawn slowly over time (about half a second). Fresh noise ten times a second would
  average away and make the sensor better than it says.
- **It grows with distance and with what is hidden.** The torso needs the torso in sight, the head needs the head. Hidden is `MISSING`, never the
  last heading carried on.
- **The observer's own turning must not turn anybody else.** Its pose at the same moment is used, and a test turns it with everybody still.
- **Never in it:** a gaze target, a hold time, a commanded turn, whom a line is for, a joint value beyond these two, any label.

σ by distance is a declared test parameter, in three settings (5°, 10°, 20° at 3 m), not a claim about a camera. The result is a curve, not
one number.

**Contract cost:** optional fields on `VISUAL_PRESENCE`, present only under a named, opt-in condition. With it off, every packet, journal and
prompt is today's, byte for byte.

## 4. The experiment

**Offline first**, on generated packets like the matched pairs. Then SB-17, live.

| Arm | Sees |
|---|---|
| none | Today's packets |
| torso | Torso heading only |
| head | Head heading only |
| both | Both |
| both, swapped | Both, with head and torso exchanged: must do worse where they disagree, or the two are not being told apart |
| exact | Both with no error (upper bound, evaluator only) |

| Cases | What must hold |
|---|---|
| **Standing still**: the same words and places, turned to X or to Y, at 20° to 95° | `none` cannot separate them. The others may, and the curve against §2 is the result |
| **A glance away**: the torso stays, the head turns to Y and back in mid-line; and the reverse | One glance does not hand the line to somebody else. Where head and torso disagree, open is a good answer |
| **The observer moves**: it turns or walks, nobody else does | No reading changes because of it |
| **Late to turn**: the words begin before the turn ends (a visitor takes about a second to turn 95°) | Only headings seen by the deadline count. Nothing is read back into the first words |
| **Hidden**: the torso behind a desk, the head behind somebody, both | Down to what is left, then to open. Never a carried-over heading |
| **Facing one, naming another**: "Dana, over here!" toward the robot | The name wins |
| **Alone with its partner, thinking aloud**, facing the robot and facing away | Counted apart, as the known weakness |
| **Nobody where they look** | "None of the visible people" is allowed |

**Controls that come first:** swap whom every line is for, with the packets unchanged, and no reading changes. Mirror the room, and nothing
changes. Rename and reorder people, and nothing changes. Remove the new fields, and every arm equals `none`.

**Counted:** paired differences per scene between arms: false claims, clear bids left open, ambiguous lines held open, wrong listener named, each
with its own denominator, by separation and by σ. "Clear" means *settled by the evidence that arm had*, so each arm has its own labels for that, and
the intent labels are shared.

**Decided before anything is built:** the scenes, labels, arms and this list are committed before a rule reads a heading. **Stop at the torso** if
the head adds nothing that a paired count can show. **Stop at P0** if no arm beats `none` at 45° with σ at 10°. I would expect that to be a sign of
a fault in the reader or the scenes, and would look there before asking for more landmarks.

**Not claimed from it:** a pass at PRISM's gate. That takes a new candidate and somebody else's scenes. At a true rate of 3%, the registered bound
needs about 680 independent lines to pass four times in five.

## 5. Where the code stands

- **SB-17 exists** (draft, D-204): its turns hold, measured from the bodies' poses. It is the first live test.
- **The head cases need a body with a neck.** Visitors have none, and changing them would change every scene. Use generated packets for those,
  and a robot body as the speaker if a live one is wanted.
- **ANCHOR now reports its own gestures as they ran** (draft, D-203), so an observer's own nod can be told from somebody else's movement.
- **One leak to close.** Today a gesture carries `TOWARD_OBSERVER` or `AWAY_FROM_OBSERVER`, computed from the true head heading with no error. In every P0
  arm it is withheld, or `none` already sees facing whenever somebody waves.

## 6. Order

1. Commit scenes, labels, arms and controls (offline; no contract).
2. A reader version that can use a heading, chosen by `rules_version`, never v2. Offline arms, results, stop or go.
3. Only then the opt-in observation in the world, and SB-17 with and without it.

Each step is its own draft. Steps 1 and 2 touch nothing that runs.

## 7. Where I differ from the review

I agree with its first level and its cases. Three additions: **a fixed head must not count as a second witness**; **the error must persist over
time**; and **`TOWARD_OBSERVER` has to go from the comparison**, since it already leaks what P0 is meant to test.

## 8. For the owner

| Decision | My recommendation |
|---|---|
| This design for torso and head | Approve |
| Steps 1 and 2 (offline only) | Approve after conversational repair's next round, which stays first |
| Step 3 (new optional packet fields, opt-in) | Decide on the offline results |
| Visitors with a neck | Not needed yet |
