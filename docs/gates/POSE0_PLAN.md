# POSE-0: what can one body see of another, and does it help? (design only)

**2026-12-22 · PROPOSED · nothing built.** It approves nothing and changes no code, contract, sensor, rig or decision number.
Checked against main `2903260`. It joins E2 and E3 ([G5_SPRINT2_PLAN](G5_SPRINT2_PLAN.md) §6, §10.3), [VIS0_PLAN](VIS0_PLAN.md), SB-16 and
the temporal plan (#76). **Level P0, head and torso, is worked out in [POSE0_P0_HEAD_TORSO.md](POSE0_P0_HEAD_TORSO.md)** (2026-12-23). It works inside D-54 (pose is presentation), D-56 and D-72 (the head is world state).

## 1. In one paragraph

Before building hands, find out which body signals change a reading. POSE-0 records the same movements once, shows an observer more and
more of them, and measures what each step buys. **The first step is where the head and torso point, not fingers.** The addressee reader's
main gap is facing, and facing can be seen from much farther away than a finger. Hands come next, for purpose and pointing.

## 2. What the code does today (checked, and where it surprises)

| Fact | Consequence |
|---|---|
| **Visitors have no skeleton.** `RigSpec.for_body` returns nothing for humans (rig step C) | The people whose gestures matter most have no wrists to observe. This comes first |
| A pose is computed inside the rendered model (`poser.gd` uses its nodes and bones), and may be switched off | It cannot feed a sense: D-54 forbids it, and headless runs would differ |
| **The gesture's name arrives before its motion.** In a Godot probe an observer had `WAVE` 34 ms after it began, when the posed arm has done about 2% of its attack | Any experiment on motion that leaves the name in the packet measures the name |
| **A gesture never aims.** `perform_gesture` takes no target; `POINT` holds the hand 0.45 m ahead of the body | "Point at the display while talking to X" cannot be performed yet, let alone seen |
| The visible `HAND` is one fixed point for the whole gesture | No rise, stroke, hold or withdrawal reaches an observer |
| `direction` is the head's, within 60 degrees, only during a gesture | Coarse, rare, and about the head rather than the hand |
| Arm gestures use the right arm only. Fingers are two groups; the wrist has two axes | E2's 19-DOF hand is new work, not a setting |
| **ANCHOR assumes 1.5 s for every gesture.** The world makes it 1 to 3 s by tempo: at half tempo ANCHOR says the gesture has ended when it is only half done | Its account of its own body is wrong exactly when prosody is used |
| ANCHOR does not see gestures made through `EXPRESS` (a nod in "acknowledge") | A robot that nods does not know it nodded |
| Packets come at 10 Hz. A small wave at full tempo is 3 Hz; hand shapes would blend in 100 to 200 ms | Waves are just resolvable. A hand-shape change can fall between two packets |

The two ANCHOR defects are ordinary bugs in a passive layer. I recommend a small separate fix, using the duration the world already
computes. They are not fixed here.

## 3. The shape of it: two interfaces for one body

```
request → action gate → EXECUTED POSE (host, per tick) ─┬─→ evaluator: full geometry and intended meaning
                                                         ├─→ ANCHOR: what my own body did, against what I asked
                                                         ├─→ the renderer: draws it (presentation only)
                                                         └─→ per observer: VISIBLE LANDMARKS → WAKE, TRAIL → PRISM
```

**One calculation, used by all.** A pure function from the body's configuration, the gesture's phase and world state to landmark
positions. No scene tree, no nodes, no bones: it runs headless, for every body, people included. The animation may later be driven by
the same function. Nothing ever flows back from the picture.

| Interface | Holds | Never holds |
|---|---|---|
| **Host, evaluator** | Executed landmarks per tick, after joint limits and interruption; the intended meaning (evaluator stream only) | – |
| **ANCHOR** | Requested, accepted, in progress (phase), completed, cut short, clamped | Whether anybody saw it |
| **Observer packet** | The landmarks visible to *this* observer, each with position, sample time, validity, uncertainty and reason | The gesture's name, clip, target, phase, or any meaning |
| **WAKE, TRAIL** | Wrist relative to shoulder, direction, dwell, repeats, withdrawal, with the observer's own motion removed | A join across a gap |
| **PRISM** | Rival hypotheses about audience, referent and request | A verdict from one landmark |
| **BET, BEACON** (later) | Purpose first, then effector, size, timing, hold and release | Authority over the host |

**The rules that matter most**
- A hidden wrist is `MISSING`, never "at rest". A hand that leaves view has not been lowered.
- Head, torso, palm and pointing direction are four signals, and may disagree. None of them is "talking to me".
- A person's sideways step or an observer's own turn must not look like a reach.

## 4. The landmark set, in the order it should earn its place

| Level | Landmarks | Expected use |
|---|---|---|
| **P0** | Base, head and torso **heading** | Who somebody attends to. The addressee question |
| **P1** | Shoulders, elbows, wrists | Reach, raise, wave, withdraw; trajectories |
| **P2** | Palm normal, hand open or closed | Stop, offer, wait |
| **P3** | Index direction, thumb | Pointing, thumbs up |
| **P4** | Separate digits | Only if P3 leaves a real question open |

**How far each can be seen.** An illustration, not a measurement: a camera with 1,920 pixels across 120 degrees has 16 pixels per degree.
A 10 cm palm covers about 23 pixels at 4 m; a 2 cm finger about 5. So digits are close to unreadable beyond roughly 4 m, while a head's
or torso's direction is not. RANGE has no sensor resolution today, only a 12 m limit for all gestures. One number per sensor (pixels per
degree) would give each landmark its own honest range.

**Sensed detail is not joint count.** A hand may move with 19 degrees of freedom and be seen as "open, raised, facing left". E2 decides how
it moves, POSE-0 what is worth seeing. I would hold E2's individual fingers until P3 shows a need.

**Bodies with fewer effectors.** A quadruped has no arms and no neck: it orients its whole body, tilts, or uses its voice and light. Every
purpose needs a route on every body, chosen by what the body has.

## 5. The experiment

Replay only. Record executed poses once, then compute what each observer would see at each level. No renderer.

**Arms:** legacy (today's named gesture) · P0 · P0–P1 · P0–P2 · P0–P3 · and an upper bound with the full executed skeleton (evaluator only).
The legacy name is absent from every geometry arm. **A label-swap control must pass first:** rename every gesture, and no geometry arm
may change.

| Question | Matched pairs | What must hold |
|---|---|---|
| Whom does the speaker address? (P0) | Same words and places, torso and head toward X or toward Y; also head one way, torso the other | This is the test for SB-15's identical lines, **in a new scene whose turn holds** |
| Same palm, different purpose? (P2) | SB-16's stop, hello, wait, high five and "not for X", by approach, hold and release | No scene decided by the palm alone |
| Does motion add to pose? (P1) | Same final wrist, rising or falling | A single packet and an unordered view must give the same answer for both |
| Recipient or referent? (P3) | Speaks to Y, points at a display; a second display beside it; nothing there | Two separate answers. With no target, "none" is allowed |
| Is it the observer who moved? | A still person, an observer turning or walking | No reach appears |
| What survives bad viewing? | Occluded fingers, angle, distance, late packets | Falls to unknown, never to a wrong commitment |
| Who saw it? | X gestures; Y can see, Z cannot | Intended, executed, visible, delivered, interpreted, answered: evidence for each step, and none assumed |

**Scored** as TEMP-0 is: paired differences by scene, wrong commitments apart from open readings, cost. Written and frozen before any rule
reads a landmark. The held-out pairs should be the reviewer's.

**It succeeds** if it tells us which level to stop at. "P0 is enough for the addressee, P2 adds nothing beyond 4 m" would be an
excellent result.

**What it cannot show:** that real people move like this. Synthetic poses test the interface and the hypotheses, nothing about humans.

## 6. A phrase, later

"The stage is over *there*": the stroke of the point lands with the word, holds for a moment, then releases. If the visitor still
looks around, ask. The robot may also say nothing and simply turn. **Gesture is one channel among several, chosen after the purpose.**
That is why conversational repair comes first: it decides *when* and *why*. Its evaluator already treats a move as "acknowledge",
with whatever effector the body has, so an articulated hand becomes one more option rather than a new behaviour.

## 7. How it fits the rest

| Track | Link |
|---|---|
| **E1, E2, E3** | E1 is unaffected. The shared kinematic function is the common base of E2 and E3. **POSE-0 belongs before E2's fingers and is E3's test bed** |
| **Rig step C** (visitors) | Only its kinematics are needed here, not its mesh. Worth splitting |
| **VIS-0** | Unchanged and still first for drawing evidence. Landmarks become one more kind of mark later, by the same rule: draw what the observer had, never what was there |
| **TEMP-0** | Same view builder, two separate factors: history, and hand detail. A richer snapshot is not a better use of time. Gesture phase joins its list of leaks |
| **PRISM** | A new evidence family, in a new rules version, only after its own test. Not in v2 |
| **BET-ACK** | Unchanged: oracle arm only |
| **MA-0, TIME-0** | Required before two robots reading each other's gestures is interpreted |

## 8. Order, each a separate approval

1. Fix ANCHOR's gesture timing (two small bugs; passive layer). *Draft open, D-203.*
2. A scene whose staged turn holds, with a check from the speaker's own pose. *Draft open, D-204 (SB-17).*
3. The kinematic function for every body, with its evaluator record. No sensor.
4. **P0 as an observation**, behind an opt-in condition: heading with an uncertainty that grows with distance and occlusion. This is the
   facing evidence whose design was approved.
5. The replay experiment for P0 and P1, then P2 and P3.
6. Aimed pointing, and hand shapes only as far as the results justify.

Steps 3 and 4 change contracts (an evaluator record; observation fields), so each needs a decision first.

## 9. Where I differ from the brief

- **Facing before fingers.** The brief starts from base, head, torso, shoulders, elbows and wrists together. I split head and torso off as
  their own level: it is cheaper, visible farther away, and aimed at the failure we have measured.
- **Visitors first.** The brief reads as if a skeleton exists to observe. For people it does not.
- **"Drives the animation" is optional and last.** Sharing the calculation is worth it. Rewiring a working renderer is not needed to learn
  anything.

## 10. Owner decisions

| Decision | Recommendation |
|---|---|
| POSE-0's design, with P0 (head and torso) first | Approve the design |
| The ANCHOR timing fix | Approve: small and passive |
| A new scene with a held turn; SB-15 stays as it is | Approve |
| The kinematic function and evaluator record (a contract addition) | Decide when its PR is ready |
| P0 as opt-in honest evidence | Decide after step 3 |
| E2's 19-DOF hand | Hold until P3's results |
