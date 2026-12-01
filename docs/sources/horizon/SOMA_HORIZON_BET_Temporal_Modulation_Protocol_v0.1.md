# SOMA HORIZON / BET Temporal Modulation Protocol v0.1

**Status** · Proposed operational addendum for simulation and replay  
**Date** · 2026-11-30

HORIZON maintains a current, robot-relative snapshot and a rolling account of how the scene arrived there. PRISM uses both to update plausible interpretations. BET uses those interpretations to choose a response and shape when and how to convey it. The host retains independent authority over physical motion and protection.

## 1. The live reference and its trajectory

At each decision, define a current reference time **t₀** on ANCHOR’s clock. Treat this as **zero on the relative time axis**. The state cut at t₀ includes every relevant lane at the freshest available valid reading, with source, age, and availability attached. TRAIL supplies the preceding **five seconds of event time** by default. The window slides with each update. A system can respond with partial history during startup or sensor recovery and mark the reduced coverage.

| Term | Operational meaning | Example |
| --- | --- | --- |
| **Zero-time snapshot** | A typed view of the scene at t₀, with each lane’s capture time and quality visible. | The visitor is looking this way, the robot is speaking, and the latest range reading is older than the latest audio. |
| **Channel zero crossing** | A meaningful sign reversal in one feature’s ΔP relative to its own declared baseline. | Vocal energy passes from below to above the same baseline, beyond the declared tolerance on each side. A baseline change is recorded separately. |
| **PRISM lead change** | A supported interpretation overtakes a comparable alternative under the same scoring policy. | A second wave at the robot after a turn ends makes a bid for attention more plausible than watching the exhibit. |

The **sonogram analogy** describes the display and data structure. Stack aligned lanes against a common time axis, with the live snapshot at the right edge. Keep each lane’s units and validity. An audio lane can show pitch, onset, or energy. A spatial lane can show range or relative motion. Turn completion and pointing can remain discrete events. Convergence means that attributed cues support the same explanation in an appropriate temporal order. Quieter speech and faster approach can remain simultaneously meaningful even if their signed deviations would cancel in a sum.

## 2. Capture, align, and preserve the recent past

1. **Maintain self-state.** Include body capabilities and limits, pose and clock, active task and actual or commanded motion, current outputs, and nearby tracks with uncertainty. Correct spatial measurements for known ego-motion before comparing them. Mark recent robot-generated speech, lights, or gestures as possible causes of later observations.
2. **Preserve timestamps.** Record feature capture start and end, arrival time, source track or source candidates, reference frame, validity, quality, and an evidence ID. Use a shared monotonic timebase where possible. If clock alignment is uncertain, carry that uncertainty into cross-lane association.
3. **Build a causal snapshot.** For a decision made at time d, include only evidence that was available by d and whose capture ended at or before t₀. Each lane has an age limit suitable for that feature and action. Carry an older last-seen reading only with its age and validity. Missing, stale, occluded, and unknown-source readings retain distinct states and can expire independently.
4. **Read the trajectory.** Use the half-open interval [t₀ − 5 s, t₀) for historical events and time-ordered features. Give the observation at t₀ its own position. Mark gaps, future-dated samples, and partial windows explicitly. Do not join a trajectory across an unresolved source switch. Any late evidence can inform a new decision with a traceable revision. The original decision still records the evidence that was available at its deadline.
5. **Extract just enough motion.** Start with recent onset or offset, duration, direction of change, persistence, reversals, and order of events. Compute rate or range features only when supported by the sampling and coverage. A short near-term lookback, such as 0.5 s in an initial replay profile, can distinguish a fresh onset from a sustained trend. Declare its duration and compare alternatives experimentally.

Use per-source feature buffers at native or appropriate derived rates. An audio analysis window, the hop between estimates, the five-second context window, and the decision deadline are separate settings. For example, an acoustic onset can be published before enough evidence exists to estimate cadence. Source-stamped synchronization can align asynchronous features within justified tolerances. Preserve uncertain ordering when the tolerance is too wide to tell which event came first. [ROS 2 timestamp synchronization policies](https://github.com/ros2/message_filters/blob/rolling/doc/index.rst)

## 3. PRISM updates support and HAZE tracks uncertainty

At every relevant decision, PRISM combines the snapshot, the trajectory, and the live task or interaction context. In a bounded initial candidate set, keep an open or unknown outcome. Apply the following rules.

| Question | Evidence to preserve |
| --- | --- |
| **Which reading leads?** | Candidate interpretations with source-linked support and contradiction. A leading candidate can coexist with a credible alternative. |
| **How complete is the evidence?** | Relevant channel coverage, age, quality, synchronization, and source association from HAZE. Strong cues can coexist with substantial gaps. |
| **What changed the read?** | New evidence refs, event time, revision time, and whether the change came from new evidence, expiry, a correction, or changed context. |
| **What can the system justify doing?** | Response cost, reversibility, recipient and permissions, and the validity deadline. A tentative acknowledgement and a firm directive require different evidence. |

For a prototype, use versioned rules that assign bounded support to each candidate by evidence family. Evidence families can include voice and timing, body motion and spatial relation, explicit dialogue, and task context. Count the same cue once within a family. An onset may appear in both the live view and the window summary. Several observations from one camera can describe the same gesture. Where the same evidence underlies multiple features or lanes, retain those dependencies. Missing evidence adds no support and can reduce coverage.

Publish the read as **HELD_OPEN**, **LEAN**, or **COMMIT** under versioned thresholds for coverage, support, and separation between candidates. Internal rank scores can update continuously. They represent the ranking policy until measured calibration supports a probability interpretation. A small margin or weak source attribution favors a reversible response or deferral. Hysteresis can prevent repeated social-mode switching on noisy cues. Fresh explicit clarification can trigger an immediate revision. Independently logged physical responses do not wait on that dwell policy. [Calibration curves](https://scikit-learn.org/stable/modules/calibration.html)

## 4. Turn the interpretation into a timed response

BET selects **what to do** and **how to do it** in separate fields. A candidate may fit the situation while the right moment to express it is still approaching.

| Field | Examples |
| --- | --- |
| **Purpose and audience** | Acknowledge a possible request, ask a brief clarifying question, wait for a speaker to finish, or respond directly to a confirmed recipient. |
| **Onset and deadline** | Express at an observed turn boundary, or promptly if a clear request warrants it. Expire a queued response when the opportunity closes or the source changes. |
| **Pacing and intensity** | Use a short pause, a steady voice, a concise phrase, or a restrained nonverbal cue. Choose a bounded rise and release for controllable output. |
| **Coordination** | Schedule enabled voice, face, light, or authorized gesture outputs so they support the same purpose. Preserve uncertainty about how the recipient interpreted them. |

CDC allocates processing by event relevance, uncertainty, and deadlines. The MIDI-style bus carries typed parameter updates and events. BEACON renders available expression channels and records what actually ran and when. The audio stream stays on its audio path. Apply profile limits, coalesce redundant modulation, and recheck pending commands against the active interaction before they execute. If new evidence invalidates a pending cue, cancel it or return to a supported neutral state. Observe the recipient’s next response as new evidence. Use it to revise timing or clarify the interaction.

The goal of “going with the flow” is functional. The robot should adapt to the interaction’s timing and intensity, including allowing silence, yielding a turn, declining to mirror escalation, or shifting from a warm response to a brief direct one. Social interpretation and expressive controls remain advisory to the host. The host handles physical events using its own authority and evidence.

## 5. Worked case with the same final snapshot

In both cases, a stationary expo robot hears the same recorded “Hey!” The speaker is within plausible interaction distance, arms are now at rest, and the same caption and visible orientation appear at t₀. The differing cues occur before that moment.

| TRAIL over the prior five seconds | PRISM at t₀ | BET choice |
| --- | --- | --- |
| The person watched a demo, moved with the crowd, and vocalized around the demo’s applause. No clear bid was observed. | A cheer is plausible. Whether it is addressed to the robot remains open. | Keep the existing interaction rhythm. If useful, glance or wait for a clearer cue. |
| The person slowed near the robot, oriented toward it during a gap, and raised a hand briefly before speaking. | A bid for the robot’s attention gains support. | Briefly acknowledge at the next available turn or ask a short clarification if recipient attribution remains weak. |

A later “I meant the presenter” changes the recipient interpretation and gives BET a chance to repair. The system can distinguish a sensible tentative response from a confident misattribution by examining the trace.

## 6. Suggested implementation order and evaluation

1. **Record and replay.** Implement the state cut and per-track feature buffers before tuning interpretation. Replaying a recorded trace should reproduce the same available evidence, coverage flags, and revision order for each cut with the same configuration.
2. **Start with simple policies.** Implement rule-based PRISM updates on meaningful events and a low-rate refresh for expiry. Bound active tracks, buffer size, and candidate count. Keep lightweight onset or turn events responsive. Schedule costly interpretation only when it could change the response. Avoid repeatedly processing full raw streams or sending five seconds of raw multimodal input to a language model for every decision.
3. **A/B the temporal contribution.** Compare a snapshot-only policy with snapshot plus five-second TRAIL using the same observations up to each decision deadline and the same action authority. Use identical latest snapshots preceded by different histories, dropout, delayed evidence, source swaps, explicit corrections, and cases where history misleads. Sweep window lengths and compute budgets under matched runs. Try longer task or relationship context through its authorized interface where the episode exceeds a short buffer.
4. **Measure timing, quality, and cost.** Compare onset-to-response latency, false interruptions, missed bids, wrong recipients, revisions on new evidence, stale output cancellation, rate of contradictory mode flips, and human-rated appropriateness of timing and intensity. Record CPU/GPU use, memory, queue time, dropped updates, and coverage. Keep physical host interventions separately traceable. If later publishing probabilities, check calibration on held-out episodes with a defined observable target.

Promote the five-second default only for situations where it improves the interaction under the available compute and deadline budget. Use bounded retention appropriate to the interaction. Long-term commitments and authorized relationship history have their own lifetime and privacy scope.

## References

- [SOMA HORIZON and BET Reference Protocol v0.1](https://chatgpt.com/library?file_id=libfile_d89db19b35c88191aa81240c80680424&account_id=personal)
- [HORIZON ΔP Mathematical & Control Addendum v0.2](https://chatgpt.com/library?file_id=libfile_cd3c3d4a74b8819183a5705e2a02b9c0&account_id=personal)
- [HORIZON Sensory Layer Operational Atlas v0.2](https://chatgpt.com/library?file_id=libfile_ead99bca14948191823ccdc194c506fe&account_id=personal)
- [BET ADC / DAC / MIDI Buffer Atlas v0.1](https://chatgpt.com/library?file_id=libfile_0132ae7da66c8191890fffb20d3587c8&account_id=personal)
- [ROS 2 message_filters synchronization policies](https://github.com/ros2/message_filters/blob/rolling/doc/index.rst)
- [Calibration curves and predictive probability evaluation](https://scikit-learn.org/stable/modules/calibration.html)
