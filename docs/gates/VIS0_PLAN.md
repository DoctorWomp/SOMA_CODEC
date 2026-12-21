# VIS-0: one observer's evidence, drawn in replay (plan only)

**2026-12-20 · proposed (D-194) · nothing built here · a separate PR from the S2c fixes**

Inputs:
- the owner's HORIZON VIS design v0.1 ([VIS_review/](VIS_review/SOMA_HORIZON_VIS_Design_v0.1.md)) and its browser study
  ([S2c_review/SOMA_HORIZON_VIS_Prototype.html](S2c_review/SOMA_HORIZON_VIS_Prototype.html));
- Codex's S2c2 recheck §VIS-0 ([S2c2_review/](S2c2_review/SOMA_S2c2_Windows_VIS_Review.md));
- the recorded acceptance case [tests/fixtures/vis/vis0_recorded_case.json](../../tests/fixtures/vis/vis0_recorded_case.json).

## 1. The one question VIS-0 must answer

Can someone watching a replay tell apart three things?

- "Robot R heard a voice behind it."
- "Robot R knew where the speaker was."
- "Robot R decided the voice was meant for it."

The guided A0 escort at 11.4 s has all three apart in the record:
- a voice at −2.9334 rad (about 168° to the right), with no range;
- a visual track missing since 9.5 s, whose stale record still holds a distance of 3.4166 m;
- a FOCUS shadow proposal to look;
- three of eight HALO sectors covered.

VIS-0 succeeds when that moment reads as **heard, not located, not interpreted**, and a seek back and forth gives the same
picture as playing through.

## 2. Scope

| In VIS-0 | Not in VIS-0 |
|---|---|
| Replay only (`tools/view_run.py`), one observer at a time | Any live drawing; anything in a model run's frame budget |
| A body-centred 2D inset in the existing replay viewer (it has no 3D world: `main.gd::_run_replay` starts the dispatcher with a null world) | A 3D reconstruction of the scene, through-wall views, particles, glow, an exploded atlas |
| L0 ANCHOR pose and head, L1 HALO sectors, L2 ECHO arcs, L4 FOCUS shadow proposals, the visual track as observed / degraded / missing | WAKE trails, CONTOUR outlines, TRAIL history (VIS-1); PRISM, HAZE, BET marks (VIS-2, once they have real records) |
| A typed geometry projection built on demand from a run folder | A new live writer, or any change to packets, prompts, journals or decisions |
| A new capability scoped to Director and Evaluator | Any widening of existing grants |
| Optional: the same projection exported to a local HTML page (the browser study's renderer) | Sharing exported pages: they hold an observer's evidence and stay local |

## 3. The geometry projection (`vis_geometry`, version 1)

Built by `range_service/viewer/vis.py` from a run folder:
- the observer's delivered packets (`OBSERVATION_DELIVERED` in the journal);
- its HORIZON cuts (`horizon/cuts.jsonl`).

It is not parsed from `layer_summary` text. Each mark has these fields, and every one that is missing stays missing:

| Field | Meaning |
|---|---|
| `observer` | the one observer the projection is for (anonymous track ids for everyone else, D-62) |
| `lane` | ANCHOR, HALO, ECHO, FOCUS, TRACK |
| `kind` | POSE, SECTORS, ARC, PROPOSAL, POSITION |
| `state` | OBSERVED, DEGRADED, MISSING, UNKNOWN_SOURCE, SHADOW (a proposal, never an action) |
| `source_ms` | when the evidence occurred (a speech onset, the last sighting) |
| `sample_ms` | the packet's sample time; for a cut, its snapshot time |
| `expires_ms` | when the record says it lapses (expiry is not an end: a speech end is its own mark) |
| `frame` | BODY_RELATIVE (forward zero, positive left; HALO from the front, 45° steps left) |
| `bearing_rad` | optional |
| `range_m` | optional: **null when unknown, never filled from another record** |
| `provenance` | which packet or cut, and the event key; a FOCUS proposal names the onset that triggered it (one piece of evidence, not two) |

Rules the builder and its tests enforce:

1. **Eligibility by time.** A packet's marks become eligible at its sample time; a cut's at its snapshot. A proposal is
   never backdated to its trigger: at 2.2 s the front voice shows, and the proposal only from 2.3 s.
2. **A missing track supplies no current position.** Its last sighting can appear as history, with its age. It is never
   joined to an audio arc.
3. **The negative control.** Mutating the stale track's distance and bearing at 11.4 s must leave the audio arc
   byte-identical (a test). This is also a PRISM equivalence test (G5_S2C_PLAN §10.3).
4. **Deterministic replay.** The projection at time t depends only on records with eligible time ≤ t. A seek gives the
   same marks as linear playback (a test over every fixture time).

## 4. Permissions

- **New capability `VIEW_VIS_GEOMETRY`** in `configs/permissions.yaml`, granted to DIRECTOR and EVALUATOR only, for one
  observer at a time.
- Spectator and Participant keep VIEW_LAYERS as it is: today a Participant can see layers for its own avatar, and VIS
  must not inherit that.
- The check runs in three places: the builder, the replay loader, and the exporter.
- On a lock change, an observer change or a lost permission, every cached mark, label and effect is cleared before the
  next draw. Another body is never selected silently.
- Never included: evaluator truth, private goals, speech text, prompts, stable person ids.
- Agents sense through the observer filter, not cameras, so VIS cannot leak to an agent through pixels. The leak paths
  that matter are seats and files, and those are what the tests cover.

## 5. The inset and its controls

- **Per lane:** S, M and an eye VIS button, beside the existing lanes. VIS starts off.
  - Mute keeps the VIS selection.
  - A solo preview restores the earlier set when it ends.
- **For the panel:**
  - Clear VIS;
  - a master opacity slider;
  - an FX toggle: FX off keeps every evidence distinction, and is the default;
  - an "Robot R · observer" badge that stays when the panel collapses.
- **Colours** (the design's): mint ANCHOR, blue HALO, coral ECHO, dashed gold FOCUS; magenta reserved for TRAIL and
  violet for HAZE.
- **Line styles:**
  - solid: observed;
  - dashed: proposed or estimated;
  - hatched: unknown;
  - fading, with its age: history.

  Shape and text are used as well as colour.
- **Labels:** SHADOW, PROPOSED or UNAVAILABLE wherever the reading depends on it. No target brackets in recorded mode
  unless a target was published.
- **Clocks:** the operator's lock and Robot R's L4 FOCUS are separate. The playhead is the only visual clock, and pausing
  freezes all ageing.

## 6. Acceptance (from the recorded case)

| Replay time | Expected |
|---|---|
| 2.199 s | No front sound yet |
| 2.200 s | Front sound with bearing 0 and range 1.4 m; no proposal yet |
| 2.300 s | The SPEECH_ONSET shadow proposal; seeking back to 2.2 s removes it |
| 9.500 → 9.600 s | Last degraded sighting, then missing: the current target is gone at 9.6 s |
| 11.400 s | An open arc at −2.9334 rad, no range, no endpoint, no name or addressee; a dashed gold SHADOW proposal; three of eight sectors covered; the stale 3.4166 m never on the arc |
| 12.501 s | Both raw marks expired; no end inferred from expiry |
| 13.300 → 13.700 s | The speech end, then a snapshot with no new proposal; no active pulse |

Every row becomes a Python test on the projection, plus one Godot test that the inset draws the expected marks: the
lane, the state, and whether the arc has an endpoint. The fixture's `invariants` become tests as well.

## 7. Evaluation: two studies, kept apart

1. **BET-ACK, blind.** Clean footage with VIS and all diagnostics hidden. Raters say whether the robot noticed, seemed to
   agree, or actually turned. These ratings are locked first. An overlay gives the answer away, so no VIS footage may
   reach these raters.
2. **VIS comprehension.** Fresh raters, or counterbalanced equivalent clips. The same 16 s are shown without and with
   the inset, paused at 11.4 s. Each rater answers: did Robot R hear anything; did it know where the person was; did it
   know who was addressed; did it turn. Answers are scored against the record. The design is preferred only if it
   improves comprehension without adding false certainty.

The same recordings serve both studies, never the same raters at the same stage.

## 8. Cost and when live VIS can come

VIS-0 has no cost inside a model run: it reads a finished run folder.

VIS-1 (live) waits for two things:
- the budget comparison;
- a render-tax A/B of VIS off / lines / lines plus FX, with the same camera, focus and load, measured with Godot's own
  per-frame CPU and GPU times. Frame intervals under v-sync cannot show a 1 ms change.

It shares the existing 10% render allowance; it does not add to it. The ≤ 1 ms p95 increment stays experimental until
measured.

## 9. Build order for the VIS-0 PR (once approved)

1. `range_service/viewer/vis.py`: the projection; tests from the fixture, the negative control, and seek equals play.
2. `configs/permissions.yaml`: `VIEW_VIS_GEOMETRY`; permission tests for every seat, plus a lock change and a lost
   permission.
3. The Godot inset in the replay viewer, and its controls; Godot tests on the fixture's times.
4. Optional: `tools/vis_export.py RUN --observer robot_r` writes a local HTML page from the same projection.
5. Checks: the full check, and the default journals and prompts identical to main (nothing in a run changes).
6. An owner checklist of three items: open the guided escort's replay, the three-way distinction at 11.4 s, and seek
   back and forth.

## 10. Decision

**D-194 (proposed):** VIS-0 as above. Replay only, one observer, the typed projection, a Director/Evaluator capability,
the controls, the two separate studies. Live VIS waits for the budget comparison and its own render-tax A/B.

## 11. Amendments from the S2c3 review (2026-12-20)

Codex's S2c3 review ([S2c3_review/](S2c3_review/SOMA_S2c3_Windows_Review.md)) found that §3's field table omits data
that §6's acceptance needs. It also found that the existing diagnostic map cannot simply be reused.

**A typed payload per mark kind** (`vis_geometry` v1; there is no free text anywhere):

| Kind | Payload |
|---|---|
| POSE | body yaw and head yaw, both from the sample; position; sample time |
| SECTORS | the eight sector states in their stated order (from the front, 45° steps to the left), plus the frame they are in |
| ARC | bearing; range or null; the frame, which is the body as it was sampled, not as it is now; validity; an observer-local event reference |
| ONSET / END | speech onset and speech end as their own marks, with the same event reference. An end is never inferred from expiry |
| PROPOSAL SET | the full set of shadow proposals at a snapshot, which may be empty; a newer set supersedes the older one |
| POSITION | a track's observed or degraded point; a missing track publishes no current position. Its last sighting is a separate history mark, with its age |

**Two more acceptance rows:**

| Replay time | Expected |
|---|---|
| 11.400 → 11.600 s | Body yaw stays at 2.3173 rad while head yaw moves from −0.8203 to −1.1345 rad. The arc, sampled body-relative at 11.4 s, must not swing with the head |
| 13.700 s | The cut publishes an **empty** proposal set, and the earlier proposal is gone |

Seeking is tested in both directions, at every fixture time.

**Keep the existing map apart.** `layer_viewer.gd::_draw_map` has two problems for VIS-0:
- It draws three seconds of hearing (line 586) with speech snippets and AO's "(to me)" tag. At 12.501 s it still shows
  the 11.4 s audio.
- It turns old bearings by the **current** body forward, so a past arc rotates with the body.

VIS-0 therefore gets its own drawing code, with its own time rules (eligibility, expiry, the sampled frame) and its own
permission check. The existing map stays as the diagnostic view.

**A layout warning.** The headless logs carry Godot's "size overridden under unequal anchors" warning from `_repaint`
(line 227). No visible defect has been shown, but the eye button's layout must not add to it. The Godot test for the
inset checks that the warning count does not grow.

**S2-6 order.** Test the neutral cue first with the base stationary or continuing its current route. Take and lock the
blind judgements of notice, agreement and actual turning on clean footage before anyone is shown VIS.

## 12. The S2c4 review's pose controls (2026-12-21; still a plan, nothing built)

Codex's S2c4 review ([S2c4_review/](S2c4_review/SOMA_S2c4_Windows_Review.md)) found the recorded fixture has no yaw
samples at 11.6 s, which §11's head-motion row needs. Its supplement is committed as
`tests/fixtures/vis/vis0_pose_controls.json`. The supplement has 11 samples from the same guided A0 run (`6976f02`),
the 11.4 s arc, its end and the proposal sets. `tests/test_vis0_fixtures.py` checks that it agrees with
`vis0_recorded_case.json` and that its derived angles follow from the samples. The VIS-0 implementation uses both
fixtures:

| Replay time | Expected |
|---|---|
| 11.400 → 11.600 s | Head yaw moves from −0.8203 to −1.1345 rad and body yaw stays at 2.3173 rad: the sampled bearing is unchanged. Head rotation and body rotation are tested separately |
| 11.900 → 12.300 s | Body yaw moves to 2.2173, then 2.1747 rad. The sampled world direction stays at −0.6161 rad. A current-body-up inset shows −2.8334, then −2.7908 rad. A frozen-sample view shows −2.9334 rad throughout. No new physical location is ever estimated |
| 12.501 → 13.300 → 13.700 s | Expiry, the explicit end and the empty proposal set stay three separate events. Nothing implies that Robot R answered or turned because of a proposal |

The fixture's `event_ref` is an observer-local alias, not a journal event id. The implementation also keeps:
- the Director's lock separate from FOCUS;
- the opacity and FX controls;
- the clean blind footage for BET-ACK and S2-6, which never shows VIS.
