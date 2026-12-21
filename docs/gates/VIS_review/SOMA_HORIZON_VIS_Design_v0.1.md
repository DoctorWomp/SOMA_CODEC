# SOMA CODEC  /  HORIZON VIS
## A director’s view of one robot’s perception

**Tactical design proposal · 19 December 2026 · v0.1**  
For RANGE, the layer viewer and the BET demonstration track. This is an opt-in visualization proposal. No runtime, default, decision or approval changes.

**Start now with one question. Can a spectator tell the difference between hearing a voice behind the robot, locating the speaker, and deciding the voice was addressed to it?** Use one guided escort to prove the distinction. Spend the first rendering budget on a legible bearing and an honest gap.

### See it in the study

Open the companion HTML locally in a browser. In **Atlas concept**, play the illustrated example, tap **Uncertainty**, then Solo FOCUS. Orbit the camera. In **Recorded escort**, select **Front voice → Track lost → Rear cue → Follow-up**. Turn VIS off for individual layers to see which marks are doing explanatory work.

The first mode is an authored proposal. The second is an observer-only diagram reconstructed from the guided A0 escort at `6976f02`. It includes 159 sampled poses from 0.2 to 16.0 s, visible or degraded track positions, two sound events and four decision snapshots. It omits transcripts, identifiers, private fields and evaluator truth. The robot model, sizes, look, fade durations and particle motion are illustrative. This is a browser study, separate from the Godot renderer.

| Run time | Evidence available | What should appear |
|---|---|---|
| 2.2–2.3 s | Placed sound with a visible track, then a shadow speech-onset proposal and tentative group | A pink pulse, position marker and a gold proposal at the appropriate sample. Do not backdate the proposal to the voice onset. |
| 9.6 s | Track becomes missing | Remove the current target immediately. Keep any explicitly historical mark separate and age it. |
| 11.4 s | Speech bearing −2.9334 rad relative to the body, approximately 168° right. No range or visible speaker. FOCUS proposes waking on speech. HALO has coverage in three of eight sectors. | A pink open arc and a dashed gold fan with a fixed display radius. No endpoint, identified speaker, listener, current target bracket or claim of understanding. |
| 13.7 s | No new FOCUS proposal. Previous sound ended at 13.3 s. | End the pulse and show the earlier event only as history. Scrubbing back must restore the earlier evidence. |

## 1 · Controls and display rules

Add **S · M · eye VIS** per HORIZON row. Keep the ablation control visually and functionally separate. Start with VIS off in Godot. Provide **Clear VIS**, a master opacity slider, quality control and a compact “Robot R · observer” badge that remains when the panel collapses.

- **VIS** selects a spatial drawing for that lane. The diagnostic timeline remains readable with VIS off. **Mute** hides the lane and drawing while preserving its VIS preference. **Solo** limits the view to a selected set. In the study, pressing Solo also previews that layer in space. Production should restore the previous VIS set on leaving a temporary solo preview.
- **Operator focus** identifies whose records are displayed. **L4 FOCUS** describes the robot’s attention proposals. Switching the operator’s target must never retarget the robot.
- Respect existing permissions for the particular seat, observer and diagnostic. Recheck at every lock change and mode change. On unlock, lost permission, absent feed or unresolved observer, clear the previous geometry and labels before the next draw. Never select another body silently.
- **Follow live** draws current packets and labels the age of each slower overlay. On a live scrub, keep old marks on a clearly timestamped inset or a frozen reconstruction. Never pin past estimates to current actors. **Replay** follows the recorded playhead and rebuilds effects on seek. Pausing freezes all visual aging.
- **Stage preset** uses ANCHOR, event-driven ECHO and a restrained FOCUS cue. **Analysis preset** adds coverage, motion, grouping and history as available. **Atlas preset** separates layers vertically for paused explanation or a prepared replay. Keep the full exploded stack out of routine live operation.

A solid mark means a current observation. A dashed mark means a proposal or estimate. Hatching means unknown coverage. A fading mark with age means history. Show an explicit **PASSIVE**, **SHADOW**, **PROPOSED**, **EXECUTED** or **UNAVAILABLE** label where it affects interpretation. Use shape and text in addition to color.

## 2 · Give each layer one visual job

| Layer | Primary graphic | Animation and evidence boundary |
|---|---|---|
| **L0 ANCHOR · mint** | Thin compass under the base, solid forward arrow and separate head tick | Rotate with measured body and head pose. Preserve the difference between a desired turn and one that happened. A ring is a reference mark, not a claim of omnidirectional vision. |
| **L1 HALO · blue** | Eight low segmented arcs, optionally a fine wire cage when isolated | Outline observed clear sectors, fill occupied sectors and hatch unknown ones. Never invent a continuous heat map or exact obstacle from a coarse sector. Use the real sector frame. |
| **L2 ECHO · coral** | Inward-facing wavefronts along the observed bearing | Fire once per heard onset. A known bearing with unknown range remains open. Without a bearing use a non-directional indicator. Typed speech has no measured waveform, pitch or decibels. |
| **L3 WAKE · amber** | Short ribbon joining recent valid, same-track position samples | Sample dots show the actual cadence. Break across gaps. Add dotted predictions only if published. No hidden skeleton or gesture truth from actor bones. |
| **L4 FOCUS · gold** | Open dashed fan for a directional proposal. A bounded lobe with brackets is reserved for an actual published target. | Ease brightness and width. Fade between competing targets instead of sweeping through uninvolved people. Emitter specks show direction. No invented attention share, lock or gaze. |
| **L5 CONTOUR · green** | Thin floor outlines around estimated groups, separate dashed queue spine | Draw reported centers and extents. A tentative group has a broken boundary. Keep suggested route costs separate from the path the host accepted. |
| **L6 PRISM · ice cyan** | Compact fork in the HUD connected to its evidence marker | Show alternatives, categorical strength and revision time. Highlight a change once. No confidence percentages from artwork, inferred private feelings or world labels. Wait for real shadow records. |
| **L7 HAZE · violet** | Localized broken edges or stipple on the affected evidence | Name the reason, such as missing, occluded, conflicting or stale. Do not turn the scene into fog. Missing coverage can be shown by its source lane even when L7 has no output. |
| **L8 TRAIL · magenta** | Dated beads along observed motion and a small event strip | Decay using the recorded window. Separate R’s own path from other tracks. Never connect across reassociation without evidence. Keep the spiral for a paused explanatory view. |

**BET belongs in a compact outcome strip.** Show a chain only as far as recorded evidence supports it, for example “Heard behind → attention proposed → no action recorded.” Give host acceptance, refusal and measured movement separate markers. A suggested gaze must never look like a verified turn. Use BET cues in the world only when the robot actually expressed them.

## 3 · Fit the existing architecture

The current [LayerViewer](https://github.com/DoctorWomp/SOMA_CODEC/blob/main/godot_app/scripts/ui/viewer/layer_viewer.gd) paints a cached 2D panel. It receives words per decision for HORIZON. [ViewerStore](https://github.com/DoctorWomp/SOMA_CODEC/blob/main/godot_app/scripts/ui/viewer/viewer_store.gd) reads a filtered live or replay feed. [F2 SenseView](https://github.com/DoctorWomp/SOMA_CODEC/blob/main/godot_app/scripts/ui/sense_view.gd) already draws pose, cone, tracks and bearings. Reuse its coordinate conventions and permission checks. Preserve F2 as the raw sensor comparison.

```mermaid
flowchart TD
  A["Selected observer and seat"] --> G["Authorize data for this observer"]
  B["Sight and hearing samples"] --> G
  C["Structured decision summaries"] --> G
  G --> T["Select records at playhead"]
  T --> V["VIS mask and age rules"]
  T --> L["Existing layer timeline"]
  V --> M["Director camera geometry"]
  V --> U["Director HUD and explanations"]
  M --> D["Spectator image"]
  U --> D
```

1. **Separate rates.** F2 has live packet data. The viewer polls files on a slower cadence and displays decision summaries. The study’s 100 ms pose interval does not imply that all HORIZON layers update at 10 Hz. Carry sample time, available time when known, decision time, render age and clock identity. For a replay constrained to what the director saw live, use recorded availability or mark it unavailable.
2. **Send geometry, never parse prose.** Add a small versioned, allowlisted projection for relevant lanes. Include observer scope, layer, source type, snapshot or event key, time, pose reference, validity, optional bearing, optional range, uncertainty reason and expiry. Include provenance for derived marks and deduplicate repeated event keys. Missing fields remain missing. The prototype derives a narrow numeric subset from archived data. Production must use the authorized feed rather than exposing raw cuts to a seat.
3. **Keep one-way access.** No overlay queries of private world state, hidden actor transforms, evaluator labels, skeletons or model prompts. No reverse route to sensing, inference, action dispatch, navigation, model context or physics. Use a dedicated render visibility layer restricted to the director camera, exclude sensor and capture cameras unless explicitly making a director recording, and test reflection, shadow and lighting leakage. Use a director-only 2D overlay for labels and projected alternatives.
4. **Keep the picture stable.** Draw snapshot marks from their event-time transform. Old positions must never chase real actors. Interpolate only presentation with a documented delay where applicable. In causal inspection mode use the last available sample. Remove current claims immediately on invalidation. Use the playhead as the visual clock and a stable per-event decoration pattern. No random consumption from the simulation.
5. **Default to ordinary depth occlusion.** A diagnostic through-wall mode, if later added, needs its own unmistakable warning and may still display only observer-authorized evidence. A sound behind a wall can have a bearing while its speaker remains unknown.

## 4 · Budget and rollout

**Prefer a handful of readable strokes over a cloud of glowing particles.** Pool a few meshes, line strips, marker instances and labels. Build a tapered wire lobe once, transform it, then animate a few flecks along existing edges. Use an unlit palette and a thin second line for a soft rim. Avoid overlapping transparent full-screen domes, additional lights, shadows, a second scene render and volumetric fog. Rebuild data only when it changes. Reuse buffers and share the existing timeline cache. Hide or release all drawing work when off.

| When | Build | Exit test |
|---|---|---|
| **Now, beside Sprint 2c** | Define time, observer, permission and display contracts. Start with replay, VIS off, L0 pose and raw hearing bearing. Add L1 sectors and the L4 proposal only when structured evidence is available. | Front voice and rear cue look different. Switching robots, losing lock and scrubbing cannot leak old marks. No PRISM dependency. |
| **After the renderer baseline is reliable** | Add sparse live marks, WAKE trails, CONTOUR outlines, TRAIL history and director presets. Compare F2 and VIS at the same event. | Viewer toggles leave deterministic packets, prompts, decisions and journals unchanged. No visual marks in agent-facing cameras. |
| **With approved shadow PRISM and later BET-ACK** | Add categorical forks and an outcome strip, uncertainty reasons as they become available, and a replay of a revised interpretation. | Observers can distinguish noticed, interpreted, proposed and performed. No fabricated HAZE or PRISM data on older runs. |
| **G6 or a dedicated presentation pass** | Add particles, subtle glow and an exploded atlas for replay. Keep the line-only option. | Show improved legibility in blind comparisons and pass the shared render budget on the actual PC. |

For a first profiling experiment, use one focused robot, three emphasized marks, at most two simultaneous lobes, a small reusable pool of about 64 decorative specks and a few prioritized labels. These are starting caps to tune. The most valuable toggle is **FX off with all information retained**.

Measure matched replay and live scenarios with **VIS off / lines / lines plus effects** in alternating order, at the same resolution, focus, camera, inputs, model pairing and comparable GPU load. Report incremental CPU and GPU frame time, p95 frame time, missed frames, VRAM, model throughput, first content latency, D-87 fallbacks and visual delay. Validate frame timestamps before attributing cost to model calls. Record loaded Windows results as provisional. The [art direction](https://github.com/DoctorWomp/SOMA_CODEC/blob/main/docs/ART_DIRECTION.md) proposes a 10% total rendering cost ceiling on focal throughput. VIS shares that allowance. It does not receive an extra 10%. A first **proposed** incremental target is ≤1 ms added p95 frame time for the line preset at 1080p. Measure before adopting it.

If over budget, drop flecks and glow first, then reduce mesh density and label count. Preserve all evidence states, uncertainty, current-versus-historical distinctions and observer identity.

### Demo acceptance

Show the same 16 seconds twice, first without VIS and then with the sparse preset. Pause at 11.4 s. Ask fresh viewers whether R heard anything, knew where the person was, knew who was addressed, and actually turned. Score each answer against the record. Prefer the least expensive design that improves comprehension without increasing false certainty.
