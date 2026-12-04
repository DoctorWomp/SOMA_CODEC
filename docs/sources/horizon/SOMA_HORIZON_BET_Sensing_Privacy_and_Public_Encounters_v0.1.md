# Sensing, Privacy, and Public Encounters

**SOMA HORIZON / BET research protocol v0.1**  
**Status** · **Needs further investigation**  
**Date** · 2026-12-03  
**Scope** · Embodied systems operating around people who may choose to interact, decline, or simply pass through

## 1. Purpose

A robot’s cameras, microphones, and other sensors are part of the situation people are responding to. Someone may be comfortable with the people in front of them while worrying that a recording, transcript, or inferred label could reach an employer, an operator, or an online audience. The robot’s attention can itself feel like scrutiny, especially if it keeps looking toward someone who has stepped away.

This draft extends the **Vibe Check** from the immediate social audience to the possible **future audience for data**. It proposes how to make sensing legible, respect boundaries, and interrupt a Perception Attribution Error (PAE), where the robot or the person misattributes the meaning of the other’s behavior. It is a research baseline for simulation and early evaluation. The wider public deployment it anticipates remains an open planning scenario.

### In plain language

Imagine a robot rolls by and turns its head toward you. You might wonder if it’s just looking where it’s going or making a video someone can watch later. If you step away and it turns again, it can feel like it’s following you. A good robot can tell you what its sensors are actually doing, give you room, and let you keep going. You can ask for help without having to join a demo or agree to be filmed.

## 2. Research basis and open hypotheses

| Idea | How SOMA should use it |
| --- | --- |
| **Exclusion and social judgment** | Research on ostracism supports taking threats to belonging and control seriously. The evolutionary account is an explanatory lens for why exclusion may feel consequential. Measure how people experience a specific encounter and what real choices are available to them. [Williams, *Ostracism*](https://pubmed.ncbi.nlm.nih.gov/16968209/) |
| **A future audience changes the stakes** | Context collapse describes how material can reach multiple audiences that usually remain separate. A recording or summary may travel beyond the original setting and lose important context. Treat concern about reputation or unwanted exposure as a plausible explanation when evidence supports it. [Marwick and boyd, *Context Collapse and the Imagined Audience*](https://doi.org/10.1177/1461444810365313) |
| **Being observed may change participation** | Chilling effects have been studied in specific settings, including online information seeking. The proposed longer loop from exposure concerns to less social practice and increased social difficulty needs direct investigation in its own right. [Penney, *Chilling Effects: Online Surveillance and Wikipedia Use*](https://digitalcommons.schulichlaw.dal.ca/scholarly_works/1801/) |
| **Bystanders have their own privacy interests** | Someone in sensor range can be affected while taking no part in the robot’s task. Human–robot interaction research supports investigating safeguards and explanation channels for bystanders alongside those for direct users. [Dietrich et al., *Bystander Privacy Implications of Robots in Everyday Spaces*](https://doi.org/10.1145/3757279.3785586) |

**Deployment horizon.** Sidewalk delivery pilots, autonomous floor-care deployments, and public driverless ride-hailing offer present-day cases of incidental proximity to machines that sense their surroundings. Wider use of humanoids or other mobile form factors in pedestrian spaces over the next **five to ten years** is a scenario estimate. The pace, distribution, and public response are uncertain. Recursive self-improvement (RSI) and artificial superintelligence (ASI) are scenarios that could alter the pace of capability development. The research question also holds under gradual deployment. [University of Minnesota delivery pilot](https://www.cts.umn.edu/news-pubs/news/2024/december/food-delivery) · [Houston Airports floor-care robots](https://www.fly2houston.com/airport-business/newsroom/articles/item/iah-is-first-u-s-airport-to-deploy-taski-robotic-sweeper-scrubber-combination/) · [Waymo public ride-hailing](https://waymo.com/faq/)

## 3. Deployment contexts

Familiarity, willingness to interact, and permission to record are three separate variables. Site and role can inform expectations. A person’s choices and the applicable operating policy establish what may happen in the encounter.

| Setting | Working expectation to investigate | What the protocol should account for |
| --- | --- | --- |
| **Robotics or tech R&D workplace** | Staff working on the systems may be familiar with sensing, recording, and test routines. Other staff, contractors, and visitors may have different expectations. | Make testing and retention states visible. Provide a workable way to decline optional recording even when a supervisor is present. Verify whether access to a recording is authorized for the stated purpose, especially if it could affect an employee’s evaluation. |
| **Robotics expo or convention** | Many visitors expect to encounter demos. Staff are there to work, and passersby may only be crossing the venue. Interest in a demo varies across attendees. | Distinguish the demonstration, its recording area, and shared passage. Provide a way to watch, ask for directions, or pass through without assuming participation. Separate an individual’s demo participation from publicity or reuse of their image or voice. |
| **Public and mixed-use spaces** | Delivery, cleaning, or transport robots may share routes with people who did not seek the encounter and have little time or incentive to learn their controls. | Make ordinary passage uneventful. Favor task-relevant sensing and minimal unsolicited interaction. Provide short, recognizable indications of recording and access to fuller information without asking bystanders to approach the robot. Include people who cannot readily take another route. |

A person may see a robot as helpful equipment, a social participant, or a representative of an institution. Those views can coexist. Willingness to interact should remain a local choice. Criticism of the technology, declining an invitation, and contact or interference with the machine are different observable situations. Physical responses follow the host’s operating procedures and observed conditions.

For scenario design, the earlier discussion of civil-rights history raises questions about how institutions respond when social standing is contested. Those histories concern the rights of human beings. Fiction such as *Deus Ex: Human Revolution* can help explore how people in the same setting might welcome, distrust, or reject new technology. Treat these as prompts for designing varied encounters. A privacy question can come from technical familiarity, uncertainty, or a straightforward preference to keep the interaction private.

## 4. Establish what the system actually does

The operator and host platform own the data-handling policy and enforce it. HORIZON supplies situational evidence. BET uses that evidence to choose an appropriate social response and can communicate current verified facts about the platform. The language model receives a bounded view of these facts with source and freshness.

| State to verify | What it covers |
| --- | --- |
| **Active sensing and purpose** | Which sensors or feeds are active, what each serves, and whether sensing is needed for navigation, task execution, a demo, or an optional social feature. |
| **Processing and short-term buffers** | Where processing happens, what exists transiently, how long it stays, and whether an event can preserve a pre-event buffer. |
| **Retention and derivation** | Whether raw clips, transcripts, images, tracks, or identifiable summaries are stored. Include retention or expiry rules and whether logs contain personal data. |
| **Transmission and access** | Whether a human can view or listen live, what goes to a remote processor or operator, where retained material may go, and who is authorized to access or release it. |
| **Choices and accountability** | Which optional features can pause, whether a lower-data channel or human contact is available, and which operator can handle a question about access, retention, or a complaint. |

A recording light and an on-screen or spoken answer should reflect the same verified state. Live processing, remote viewing, saving raw media, keeping derived records, and publishing are different operations. Explain the operation the person is asking about and give enough context to answer the practical concern. When state is unavailable, acknowledge the specific gap and direct the question to the responsible operator if one is available. Recheck state after an operator mode change or before describing the outcome of a request to stop recording. [NIST Privacy Framework](https://www.nist.gov/privacy-framework) · [Designing Multi-Touchpoint Privacy Conversations for Service Robots](https://doi.org/10.1109/RO-MAN63969.2025.11217759)

For a research prototype, favor the minimum collection and retention that meet the stated task. Treat troubleshooting exports, model evaluation, training use, and promotional clips as purpose changes that need their own authorization. Apply those boundaries to derived data as well as raw sensor feeds. Clip review for a legitimate incident should preserve relevant provenance and uncertainty about what the sample captures. An interaction that is only transient can often be evaluated with non-identifying observations or scenarios using consenting participants.

## 5. Respond to the encounter

1. **Use the exposure context.** Establish the current task, who is addressed, who is incidentally in view or earshot, and what the robot itself is visibly doing. A phone pointed toward the group may indicate filming. Treat actual third-party recording as unresolved unless there is evidence to establish it.
2. **Keep competing readings open.** Describe what happened. Someone stepped back, declined a question, or asked about storage. Several explanations may fit. An explicit privacy question or request takes precedence over guesses about the person’s emotion, background, or attitude toward robots.
3. **Reduce pressure where feasible.** End optional invitations and directed social tracking when someone declines or disengages. Consider a less intrusive position or channel if the host permits it. Keep necessary physical sensing under host control. If there is no suitable path or alternative, let the host choose how to pause, reroute, or continue under its operating procedures.
4. **Answer with verified specifics.** Use a short explanation and an actionable choice. In an example mode where the host confirms these facts, the robot might say, “My depth sensor is active for navigation. Audio and video recording are off. You can also ask at the desk.” If live streaming or retained transcripts are relevant, state that separately. Acknowledge requests that the platform cannot fully honor and describe the control or contact actually available.
5. **Respect the next move.** Give the person room to leave, continue, or ask for more detail. Reconsider how the robot’s own orientation, speech, and motion may have contributed. Handle any interruption of the robot’s physical operation through the host using observable conduct and the applicable procedure.

**PAE example.** A visitor sees a camera and moves away. The robot interprets the movement as a possible bid for attention, turns toward the visitor, and keeps following them with its head. The visitor sees that as evidence they are being tracked and retreats further. The proposed response is to preserve the scene change as an observation, release optional focus, and leave a clear path. If the visitor asks about the camera, answer the question from verified platform state. Avoid turning the encounter into a test of whether the visitor can be persuaded to stay.

## 6. HORIZON and BET responsibilities

| Component | Role in the protocol |
| --- | --- |
| **Host and operator controls** | Enforce sensing, recording, access, and physical safety procedures. Supply current state and available choices. |
| **ANCHOR and FOCUS** | Track the robot’s own orientation, motion, and attention changes. FOCUS can release optional person-directed attention when the person disengages. |
| **CONTOUR** | Estimates who is nearby, who could be exposed to an output, and what space is available to give people room. Data access and downstream audiences come from host and operator state. |
| **PRISM and HAZE** | Maintain plausible explanations and identify uncertainty about participation, source, recording state, or visibility. Keep the supporting cues, their source, and their quality visible to the decision process. |
| **TRAIL** | Retains a bounded account of recent changes to help detect an interaction loop. Apply the retention rules for this data separately from durable incident records or relationship history. |
| **BET and BEACON** | Choose and convey a proportionate response through enabled channels. A direct answer, a quiet acknowledgement, a pause, an alternate service path, or a human handoff may be appropriate. |

## 7. Further investigation

Start with tabletop scenarios, simulation, and controlled mock-ups. Compare experienced R&D staff, expo participants and staff, and people who came for an unrelated task. Include workers and passersby whose ability to decline or change routes is limited. Broader field evaluation is a later research decision based on what the earlier work establishes.

| Question | Proposed test and observable outcome |
| --- | --- |
| **Can people tell what is happening?** | Compare a generic sign with a live mode indicator and optional access to more detail. Test whether people correctly distinguish live sensing, recording, retention, and human viewing. |
| **Can a person disengage easily?** | Simulate someone passing through, stepping back, verbally declining, or requesting a human. Measure whether invitations stop, optional focus is released, and the person keeps practical access to the route or service. |
| **Does the response reduce the risk of a PAE loop?** | Compare a robot that keeps reorienting with one that releases focus and gives space. Ask participants what they thought the robot was doing and whether they felt free to leave. |
| **Can policy promises be verified?** | Compare visible indicators and spoken reports against independently observed mode changes, retention, export, and remote-access behavior. Include a stale or unavailable status feed and an unsuccessful attempt to disable optional recording. |
| **Does the setting change the outcome?** | Reuse the same robot behavior in workplace, expo, and mixed-use scenarios. Compare responses when the person is a participant, an employee, or a passing bystander. Vary ability to decline separately from familiarity with robots. |

Success includes accurate understanding, low friction for declining, useful service where wanted, and appropriate physical operation. A person who chooses less engagement after learning what the device does can be exercising a well-informed choice. Measure that alongside unwanted interruptions, misleading answers, and changes in perceived scrutiny. Treat long-run effects on social willingness and skill, and changes in attitudes toward different robot form factors, as open questions for later work.

## SOMA project references

- [Read the Room / Vibe Check Protocol](https://chatgpt.com/library?file_id=libfile_be08f677e9d8819181af523b1013179d&account_id=personal)
- [Temporal Modulation Protocol](https://chatgpt.com/library?file_id=libfile_06c79d376d3081918cf4c9af4861857f&account_id=personal)
- [HORIZON Sensory Layer Operational Atlas](https://chatgpt.com/library?file_id=libfile_ead99bca14948191823ccdc194c506fe&account_id=personal)
