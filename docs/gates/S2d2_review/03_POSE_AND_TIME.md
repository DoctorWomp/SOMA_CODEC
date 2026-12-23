# 03 · POSE-0 and temporal controls | Design only

## Two interfaces for one body

Draft a short design linked to G5 Sprint 2 E2/E3, VIS-0, #76 and SB-16. Confirm each assumption against the current code. Work within D-54/D-56 and flag any contract change before implementation. No additional HORIZON layer is needed.

| Interface | What belongs there |
|---|---|
| Host and evaluator | Deterministic executed pose at simulation ticks, after joint limits, interruption and any IK. Full geometry and intended meaning stay restricted to their authorized roles |
| ANCHOR | Own accepted action, actual progress, limits, completion or cancellation. Distinguish what X requested from what its body achieved |
| Each observer | Only visible projections of landmarks, based on its own sensor pose, range, resolution, field of view and occlusion. Include sample and delivery times, coordinate frame, validity, uncertainty and source links |
| WAKE and TRAIL | Wrist relative to shoulder, hand trajectory, extension, dwell, repetition and withdrawal. Compensate observer motion using ANCHOR. Preserve event order and gaps |
| HAZE, FOCUS and CONTOUR | Uncertainty, secondary attention and social geometry. A lost hand stays unknown. A focus proposal supplies no independent evidence |
| PRISM | Competing hypotheses about audience, referent and requested response. Head direction, torso heading, palm normal and pointing direction may diverge |
| BET and BEACON | Later, choose purpose, available effector, amplitude, timing, hold and release. Preserve interruption and the ability to switch channels |

A shared deterministic kinematic calculation could drive animation and provide a sensor proxy after approval. Keep rendered bones presentation-only. Do not read a scene tree into sensors. A future camera estimator could supply the same observer interface. Treat synthetic results as validation of the interface and hypotheses only.

Inspect `godot_app/scripts/rig/poser.gd`, `rig_spec.gd`, `scripts/senses/sense_model.gd` and `observer_filter.gd` under the Godot app, and the ANCHOR and WAKE implementations. Verify variable-tempo gesture duration against ANCHOR's current time window and inspect earliest visible motion versus the named event. Today's coarse toward/away flag follows the head during a gesture. It is weak evidence about the recipient. A named VISUAL_GESTURE, an animation clip ID or a target handle could give away the answer in a skeletal experiment. Isolate the legacy arm from the geometry-only arm.

## Stick-figure experiment

Use identical executed movements viewed with the following information available in turn.

1. Base, head, torso, shoulders, elbows and wrists.
2. Add palm orientation and hand opening.
3. Add index direction and thumb configuration.
4. Add independent digits only where resolution supports them.

Test what additional observations buy before deciding how many joints to implement. Keep physical degrees of freedom separate from sensed dimensions. Reconcile the existing E2 proposal with the illustrative hand sheet. Keep fewer-effectors bodies viable through head, base or voice options.

Propose a replay-only evaluator comparison of executed skeleton, X-visible skeleton, wrist trails and uncertainty. Keep observer and evaluator access separate. No renderer dependency for headless work. Future controls should include the following.

- Same open palm, different approach, hold and release. Extend SB-16's stop, hello, wait, high-five and other-recipient conditions.
- Same terminal pose with rising versus falling wrist. Include observer turns with a stationary subject, occluded fingers, viewing angle, distance loss and simulated delay.
- X addresses Y while pointing to a display. Test recipient and referent separately. Include a second plausible target and a no-target case.
- X gestures while Z cannot see. Distinguish intended, executed, visible, delivered, interpreted and responded to. Require evidence for each transition. Do not infer that another robot understood.
- For a future expressive phrase, line up the stroke with “there”, hold briefly, and consider clarification if the visitor keeps searching. The robot can also choose silence. Keep the host in control of physical constraints.

## TEMP-0 and later multi-agent work

Keep #76 independent. Start eventual TEMP-0 with known scripted paths and identical final packets. Build views from delivered packets before rebuilding layers. T0 sees current evidence only. T1 adds an unordered multiset with repeats. T2a adds order at even intervals. T2 adds actual spacing. T4 adds accepted self-actions. Apply T3 faults to T2 and T4. Keep anonymous source links consistent across history arms and simultaneous events tied. Window lengths follow #76. For speech, anchor on the packet that delivered the words.

Test the instrument first. For an order-only pair T0 and T1 must be invariant. Check that T2a improves on T1 on the designed positive control. Audit leakage through persisted partner state, IDs, ages, revisions, last-seen data, WAKE velocity, CONTOUR turns, FOCUS and gesture phase. Later, compare history with and without hand detail as separate factors. Do not confuse a richer snapshot with a better use of time.

For First Contact, require MA-0 and TIME-0 before interpreting independent robot behavior. Use per-agent evidence, same-tick barriers, fair slots and dispatch, and declared deadlines. Map simulation ticks to monotonic elapsed time and UTC, including STEPPED holds. Test the configured model deadline and host release independently. Exclude tainted runs from behavioral comparison. No timing or slot changes here.
