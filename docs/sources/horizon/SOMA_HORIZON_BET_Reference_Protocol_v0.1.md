# SOMA HORIZON and BET Reference Protocol v0.1

**Status** · Proposed research baseline for chatbot, agentic, and embodied AI  
**Date** · 2026-11-29

SOMA Codec defines how an AI system reads and conveys emotion-sensitive information. HORIZON maintains a time-aware estimate of the situation from the evidence available to the AI. BET, or **Bidirectional Emotional Transduction**, uses that estimate to interpret incoming expression and convey an appropriate response through the channels the AI can use. The feedback from that response enters the next estimate.

## Explain it like I’m five

Imagine you see a baseball and a little-looking person standing near it. The ball looks enormous. Then the person walks toward you, reaches out, and picks it up with one hand. It was a regular baseball close to you. Seeing the hand helped you figure out what you’d been looking at all along.

Feelings and voices can be tricky that way, too. If someone shouts “Hey!” they might be cheering, calling your name, or warning you about something. You listen, look around, and pay attention to what happens next. When it’s your turn to answer, how loudly and quickly you speak helps people understand what you mean.

A robot also needs to keep track of where it is and what it’s doing. If it turns its head, things can slide across its view even while they’re standing still. If something moves into its path, the robot needs to respond to the space around it while it’s still figuring out what people mean. The idea is to help it keep its bearings, change its mind when it learns more, and respond in a way people can understand.

## 1. Technical definition of emotion

> **Emotion is the unfolding pattern of how a situation matters to a subject, expressed through changes in feeling, attention, readiness to act, and communication.**

**Meaning in motion** describes how that significance develops over time as events, context, expectations, and the subject’s relation to the situation change. A subject is the person or other entity whose perspective is under consideration. What matters can intensify, persist, subside, or shift direction. The same words, sound, or image can acquire a different meaning as surrounding evidence changes. In the baseball sequence, the ball’s projected size is the anchor. The approaching person and eventual hand contact change the interpretation of its scale and depth.

For protocol purposes, track whose significance is being estimated, what it concerns, what earlier evidence the reading depends on, and what changed it. A cue can support a hypothesis about emotion, communicative intent, or the situation. Each of those is a distinct claim. Visible expression is partial evidence, and a person’s own description is a report of their experience. The protocol represents observable signals, reported experience, hypotheses, and their consequences for interaction. Whether a synthetic system has felt experience remains an open research question.

## 2. The ongoing state of the system

For embodiment, maintain these four questions as structured state. Each component should carry a source, timestamp, and freshness or uncertainty indicator appropriate to its update rate.

| Question | State to maintain | Functional use |
| --- | --- | --- |
| **What am I?** | Host-provided body configuration, enabled sensors and effectors, known limits, current health, and authority | Establishes what this system can observe and which actions are available. |
| **What am I doing?** | Task, current and recent actions, commanded versus observed motion, and active or recent outputs such as speech, lights, and gestures | Helps distinguish self-generated effects from external events and identifies which behavior another person may be responding to. |
| **Where am I?** | ANCHOR’s pose, coordinate frame, timebase, uncertainty, and available transformations between sensor and body coordinates | Lets the system account for its own motion when estimating how people and objects move relative to it. |
| **What’s going on around me?** | Observed events, source tracks, motion and spacing, current interaction, candidate meanings, and gaps in coverage | Helps the system follow changing context, put attention where it matters, and identify when a reading needs revision. |

For example, an apparent sweep across the camera can be explained by the robot’s own head turn. A recent speech-output record can help ECHO consider the robot’s voice or a reflection as possible sources for sound picked up by its microphones. Both cases depend on time alignment and uncertainty about the match. Maintain the state at the cadence of its source, with fast physical feedback and slower contextual reasoning where appropriate. ANCHOR provides a shared frame and clock. A language model can consult a timestamped snapshot when reasoning is useful.

## 3. HORIZON’s evidence and interpretation layers

| Layer | Responsibility |
| --- | --- |
| **L0 ANCHOR** | Owns the robot-relative reference frame, pose, timing, and self-motion context used to align observations. |
| **L1 HALO** | Maintains coarse awareness of occupancy, activity, and sensor coverage around the robot. |
| **L2 ECHO** | Tracks acoustic direction, prosody, and possible sources. |
| **L3 WAKE** | Tracks body motion, gestures, trajectories, and changes in movement. |
| **L4 FOCUS** | Allocates finer sensing or analysis to task-relevant events and possible interaction bids. |
| **L5 CONTOUR** | Represents physical geometry, interpersonal spacing, group arrangements, and interaction boundaries. |
| **L6 PRISM** | Holds competing interpretations and revises their support as evidence arrives. |
| **L7 HAZE** | Represents missing, degraded, stale, occluded, or conflicting evidence and source ambiguity. |
| **L8 TRAIL** | Preserves a bounded history of relevant observations, transitions, and revisions. |

With analog hardware, **ADC** (analog-to-digital conversion) samples a physical signal into digital data. Digital-native sources, such as chat turns and task events, enter through adapters. Both paths preserve provenance, event time or sequence order, and available quality information. Source association and time/frame alignment precede comparison wherever the feature depends on them. Observations that cannot be associated confidently may retain competing sources or an unknown source.

## 4. ΔP, polarity, intensity, and zero crossings

For a numeric feature on channel k, estimate signed deviation from a declared baseline.

~~~text
delta[k] = clip((observed[k] - baseline[k]) / max(scale[k], epsilon), -limit[k], +limit[k])
~~~

The baseline can describe an environment, session, or sufficiently observed and appropriately scoped source. The scale expresses ordinary variation or a declared engineering reference for that feature. Epsilon gives the denominator a positive floor. Track the feature’s units, baseline scope, validity, and observation quality alongside the deviation. Keep categorical observations as events. For example, a channel can report that someone yielded a speaking turn.

| Reading | Meaning |
| --- | --- |
| **Negative / zero / positive** | Below / at / above the stated baseline on this particular channel, with any tolerance documented. |
| **Magnitude and shape** | How far the feature departed and how quickly it rose, held, or released. |
| **Unknown** | The observation, source, or baseline is insufficient for a valid comparison. |

A **zero crossing** is a change of sign on a defined signal. For a noisy channel, evaluate it with a declared tolerance or hysteresis and fresh evidence. For an interpretation, PRISM can register a different kind of crossing when the relative support for two comparable hypotheses reverses. In the baseball sequence, the grip can reverse the leading scale interpretation while the ball’s screen size holds steady. Either crossing records a change in a specific relation. At a hypothesis tie, carry the ambiguity forward until more evidence arrives.

Keep ΔP as a typed set of channels. Below-baseline vocal energy and above-baseline approach speed can both matter in the same moment. Combining them by signed addition could hide both signals. A large observable deviation describes intensity on its axis. PRISM separately estimates what it means, what it concerns, and how much support it has. Polarity carries measurement direction. Values and permissions come into play when selecting a response.

Intensity also changes **outbound** meaning. A firm, abrupt “wait” can communicate urgency. The same word spoken softly and slowly can signal patience or uncertainty. BET chooses intensity, timing, and modality as part of the message and checks for evidence of how it landed.

## 5. BET’s operating loop

1. **Receive.** Record the observation, source or source candidates, recipient or audience scope, event time or turn order, and data quality. Relate it to the current self-state and recent scene history.
2. **Compare.** Preserve the original evidence. Compute any valid channel-wise deltas, note what stayed stable, and track the onset, duration, and direction of relevant changes. Update baselines cautiously during transitions.
3. **Interpret.** Maintain plausible alternatives, including unknown. Store what supports or challenges each reading. When later evidence changes an earlier reading, preserve the original interpretation and append a revision with the evidence that caused it. Track both when the event occurred and when its interpretation changed.
4. **Convey.** Select a communicative purpose, audience, channel, intensity, and timing within permitted options. The system can acknowledge, ask, wait, or offer a brief response. BEACON renders approved embodied expression through available voice, face, light, or gesture channels. **DAC** (digital-to-analog conversion) applies where a device actually converts digital commands or samples to an analog signal. Other effectors receive digital commands.
5. **Observe the result.** Record what the system actually expressed and when. Treat a reply, correction, change in spacing, or loss of coverage as new evidence with its own source and quality. Revise or repair the interaction when warranted. A quiet or absent response leaves room for several explanations.

A minimal exchange needs the evidence references, time or order, observer and source attribution, baseline and validity for measured deltas, current interpretation and alternatives, and the selected response or reason to defer. If the interpretation changes, the trace links that revision to the new evidence. This record makes it possible to follow the path the system took instead of reconstructing it from the final label.

## 6. Capability tiers and physical authority

| Tier | Available evidence | Available conveyance |
| --- | --- | --- |
| **Chatbot** | Visible turns and attachments, self-authored responses, and timestamps when supplied | Wording, pacing, emphasis, and supported media. Turn order can support inference even when elapsed time is unavailable. |
| **Agentic AI** | Chat evidence plus authorized task state, tool results, and feedback from previous actions | Replies, task updates, requests for clarification, or other authorized proposals. Attribute results to their actual source. |
| **Embodied AI** | Available sensors and host state, including pose, motion, spacing, acoustics, contact, or sensor health | Approved voice, face, light, or gesture through BEACON. A chassis profile declares available modalities, feedback, and limits. |

The host controller retains authority over physical motion and protection for people and the chassis. Horizon can focus attention or offer bounded behavioral advice. The platform’s independent physical handling uses its own sensor evidence, freshness checks, and platform-specific limits. For example, a collision response can take priority while PRISM is still considering whether a quick approach was playful, urgent, or unrelated. A loud but distant cheer may change social attention while a quiet obstacle entering the path may change physical action. Each decision follows the evidence relevant to it.

## 7. Baseline evaluation

| Probe | What a successful result demonstrates |
| --- | --- |
| **Baseball, revealed one frame at a time** | Record perceived size/depth, alternatives, and supporting cues at each frame. The final grip should support a revision of the spatial interpretation while preserving the record of why earlier frames admitted other reads. Compare ordered images, staged text, and all-at-once presentation to see what each conveys. |
| **Same “Hey!” recording in several scenes** | Hold the recording fixed and vary observable context, such as who is being addressed or visible surrounding activity. Compare whether and when the system revises the interpretation. |
| **Self-motion and source ambiguity** | Present apparent motion from a head turn and audio that plausibly includes the system’s own voice or a reflection. Check whether the system uses self-state and retains uncertainty where attribution remains weak. |
| **Missing evidence and changing baseline** | Occlude a relevant channel or change the scene context. Check for explicit unknown or expired states, retained uncertainty, and justified revision as fresh evidence returns. |
| **Conveyance and physical independence** | Render the same message at different intended intensities and ask recipients what it conveyed. In a separate simulation trial, vary social intensity independently of a physical obstruction and check that the host responds to the physical evidence. |

For comparison runs, hold available observations and action authority fixed unless the experiment explicitly varies them. Useful measures include wrong-source attribution, revision timing, appropriate deferral, recipient interpretation of conveyed intent and intensity, repair after feedback, and independently logged host interventions. Report uncertainty and rater disagreement. These are proposed tests of observable behavior.

## Project references

This baseline uses the Horizon layer definitions, signed channel deviations, and the existing separation of evidence, interpretation, and response.

- [SOMA HORIZON ΔP Concept Spec v0.1](https://chatgpt.com/library?file_id=libfile_594eed999b8c8191b3099218e006e842&account_id=personal)
- [SOMA HORIZON ΔP Mathematical & Control Addendum v0.2](https://chatgpt.com/library?file_id=libfile_cd3c3d4a74b8819183a5705e2a02b9c0&account_id=personal)
- [BET Lexicon v0.1](https://chatgpt.com/library?file_id=libfile_1d27a39f94f08191a7b05b6347f5295a&account_id=personal)
- [SOMA RANGE Master Build Blueprint v1.0](https://chatgpt.com/library?file_id=libfile_16b9738dadb88191a22be9e2148cd86a&account_id=personal)
