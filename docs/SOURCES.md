# Source Index

Every design document in this repository, with its date, track, status and what replaced what.
Dates come from inside each document, not from file timestamps.

## How to use this index

**Precedence when documents disagree** (highest first):

1. **Non-negotiable rules:** host-owned physical safety, privacy and disclosure scopes, honest labels for simulated data, no affect or sincerity verdicts about people. These appear in every current document.
2. **[DECISIONS.md](DECISIONS.md):** approved decisions override any source document.
3. **CANON** documents (below): build from these.
4. **SUPPORTING** documents: current thinking, used for detail and background.
5. **SEED** documents: early ideas. Use them for vocabulary and inspiration only. Their superseded parts are listed below and must not be implemented.
6. **REFERENCE**: lateral context, not part of the build.

Within the same status, the **newer document wins**.

Status key: **CANON** = build from this · **SUPPORTING** = current, secondary · **SEED** = early idea, partly superseded · **REFERENCE** = lateral context.

## The four tracks

The material covers three projects that share one social core:

| Track | What it is | Folder |
|---|---|---|
| **RANGE** | Simulated expo test environment for building and A/B testing HORIZON. **First build target.** | `sources/range/` |
| **HORIZON** | The L0–L8 sensory and interpretation layers | `sources/horizon/` |
| **Social core** | Privacy, disclosure, setting rules and de-escalation, shared by all tracks | `sources/social-core/` |
| **Chatbot tier** | Tier 1 text-only expression rules | `sources/chatbot-tier/` |
| **BET hardware** | The physical expression module, audio and MIDI, CDC origins | `sources/bet-hardware/` |
| **Reference** | Lateral context | `sources/reference/` |

## Three eras

| Era | Dates | Character |
|---|---|---|
| 1. Origin | Jul 6 – Aug 5, 2026 | Ambitious scope. Reads emotions, sincerity and threat directly. Hard latency claims. |
| 2. Reframing | Oct 5 – Oct 20, 2026 | Same vision with "observable ≠ inferred", no stored person labels, host owns safety. |
| 3. Build spec | Oct 31 – Nov 12, 2026 | Testable contracts, gates, A/B design. |

The direction across all three is consistent: **keep the structure and vocabulary, drop judgments about people.**

---

## CANON

| Document | Date | Covers |
|---|---|---|
| [SOMA_RANGE_Master_Build_Blueprint_v1.0](sources/range/SOMA_RANGE_Master_Build_Blueprint_v1.0.md) | 2026-10-31 | RANGE build spec: architecture, Godot/Python ownership, maps, cast, COMMS, wire contracts, scenarios S001–S010, tests T01–T30, gates G0–G7 |
| [SOMA_HORIZON_Sensory_Layer_Operational_Atlas_v0.2](sources/horizon/SOMA_HORIZON_Sensory_Layer_Operational_Atlas_v0.2.md) | 2026-11-12 | **Newest.** Plain-language and engineering guide to L0–L8: what each layer does, quantifies, outputs, fails at, and a RANGE test per layer. Observation contract `horizon.observation.v0.2`. Ablation ladder A0–A6. |
| [SOMA_HORIZON_DeltaP_Math_Control_Addendum_v0.2](sources/horizon/SOMA_HORIZON_DeltaP_Math_Control_Addendum_v0.2.md) | 2026-10-31 | Canonical math: typed ΔP, salience `S`/coverage `Q`, social cost field, output smoothing, CDC as compute scheduling, acceptance checks |

Note: the Operational Atlas references an image `assets/horizon_layer_atlas_concept_01.png` that was not supplied. The closest available art is in [concept-art/](concept-art/).

## SUPPORTING

| Document | Date | Use it for | Superseded parts |
|---|---|---|---|
| [SOMA_RANGE_Agent_Runtime_Communication_Blueprint_v0.2](sources/range/SOMA_RANGE_Agent_Runtime_Communication_Blueprint_v0.2.md) | ~late Oct 2026 | Detail on agent runtime, RCC memory tiers, scheduler, COMMS mechanics | Mostly absorbed into Blueprint. Uses `SERVER` channel name (now `PA`, see D-07). Python-first world authority is a phase-0 idea only (D-04). |
| [SOMA_RANGE_HORIZON_Design_Assessment_v0.1](sources/range/SOMA_RANGE_HORIZON_Design_Assessment_v0.1.md) | 2026-10-20 | Rationale: P0 corrections, experimental controls, "prove it in a tiny world first", pilot metrics, evaluation anti-patterns | Cluster numbering RG-01..10 retired (D-02). |
| [SOMA_RANGE_Avatar_Foundry_Scaffold_v0.1](sources/range/SOMA_RANGE_Avatar_Foundry_Scaffold_v0.1.md) | 2026-10-17 | Avatar composition, embodiment sliders vs hard capability flags, physics fidelity P0–P3, collision channels | R1/R2 in the **same** world as the main A/B is replaced by one robot per isolated world. |
| [SOMA_HORIZON_DeltaP_Concept_Spec_v0.1](sources/horizon/SOMA_HORIZON_DeltaP_Concept_Spec_v0.1.md) | 2026-10-16 | Original HORIZON vocabulary and naming, operating rules, scenarios A–D, Tier 3 vs 4 behavior | ΔP formula multiplying by quality `q` is retired (D-11). |
| [SOMA_Codec_Situational_Tier_Protocols_v0.1](sources/social-core/SOMA_Codec_Situational_Tier_Protocols_v0.1.md) | 2026-10-11 | **Social core.** Settings A/B/C, CDC templates' social meaning, confidence protocol (public / group / one-to-one / sealed), "overheard is not told", earshot rule, de-escalation moves, AIMD rate limiting | Hard latency figures are ballpark only. |
| [SOMA_Codec_Chatbot_Tier_Expression_Spec_v0.5](sources/chatbot-tier/SOMA_Codec_Chatbot_Tier_Expression_Spec_v0.5.md) | 2026-10-05 to 10-15 | Six design principles, repair protocol, three-axis humor read, **COMMIT / LEAN / HELD_OPEN**, six-swatch public palette, reaction lanes → Beacon keyframes (A2.9), incongruence ≠ hostility (A6) | Meme and comic reading (A1, A3–A5, A8) applies to the chatbot track, not RANGE v0. |
| [SOMA_BET_ADC_DAC_MIDI_Buffer_Atlas_v0.1](sources/bet-hardware/SOMA_BET_ADC_DAC_MIDI_Buffer_Atlas_v0.1.md) | 2026-11 | Hardware track: analysis windows vs callback size, BET typed control bus, MIDI as an optional adapter, "four separate loops" | Not needed for RANGE v0. Referenced images not supplied. |
| [SOMA_HORIZON_BET_Reference_Protocol_v0.1](sources/horizon/SOMA_HORIZON_BET_Reference_Protocol_v0.1.md) | 2026-11-29 | **Proposed baseline (owner, with ChatGPT).** A working definition of emotion as "meaning in motion"; the four self-state questions (What am I? What am I doing? Where am I? What is going on around me?); L0–L8 one line each; ΔP polarity, intensity and zero crossings (sign changes per channel, and PRISM lead changes); the BET loop receive → compare → interpret → convey → observe; capability tiers; five evaluation probes ("Hey!" in several scenes, self-motion, missing evidence). | Not canon until decisions adopt it. PRISM candidates are about communicative intent and the situation, never emotion or trait labels about a person (D-13); published reads stay COMMIT/LEAN/HELD_OPEN/UNKNOWN (D-10). Its "project references" are links into the owner's ChatGPT library; the same documents are in `sources/`. |
| [SOMA_HORIZON_BET_Temporal_Modulation_Protocol_v0.1](sources/horizon/SOMA_HORIZON_BET_Temporal_Modulation_Protocol_v0.1.md) | 2026-11-30 | **Proposed addendum (owner, with ChatGPT).** The decision time t₀ as zero on a relative time axis; a causal state cut (only evidence available by the deadline); TRAIL's sliding 5 s window [t₀ − 5 s, t₀); the "sonogram" of aligned lanes; rule-based PRISM support per evidence family, counted once, with hysteresis; BET's separate *what* and *when/how* fields; same final snapshot with different histories as the key A/B; an implementation order (record and replay first). | Not canon until decisions adopt it. The 5 s window and 0.5 s lookback are defaults to test, not settled values. Same links note as the Reference Protocol. |
| [SOMA_HORIZON_BET_Vibe_Check_Protocol_v0.1](sources/horizon/SOMA_HORIZON_BET_Vibe_Check_Protocol_v0.1.md) | 2026-12-01 | **Proposed protocol (owner, with ChatGPT): "read the room".** Read an interaction as a sequence (task and turn, register and invitation, target and stakes, agency, trajectory); power dynamics and the robot's role (who may act, who shapes the room, what reach the robot would add; 2026-12-02); an anchor → read → choose → convey → observe loop; match / contrast / hold neutral; humor, roasting and repair; CONTOUR's geometry as evidence; eight test cases, including a joke someone wants repeated over the PA, and reviewer dimensions. Applied in HORIZON_BUILD_STRATEGY §6.5 (HS-17 to HS-21). | Not canon until decisions adopt it. Reads of a person's comfort, distress or sarcasm stay observations with alternatives, never labels (D-13); in v0 only explicit words count toward a register read. Its project references are links into the owner's ChatGPT library (the same documents are in `sources/`), the owner's site and a video on workplace power. |
| [SOMA_HORIZON_BET_Sensing_Privacy_and_Public_Encounters_v0.1](sources/horizon/SOMA_HORIZON_BET_Sensing_Privacy_and_Public_Encounters_v0.1.md) | 2026-12-03 | **Proposed protocol (owner, with ChatGPT): "needs further investigation".** Extends the Vibe Check from the people present to the possible *future audience for data*. The robot's own sensing is part of the situation. The host owns the sensing, recording, retention and access state, and the robot reports it only as verified facts with source and freshness. Live sensing, recording, retention, remote viewing and publishing are different operations. Optional person-directed attention is released when someone disengages (the PAE loop of a robot that keeps turning toward someone who stepped away). Bystanders have their own privacy interests. Three settings (R&D workplace, expo, public or mixed-use) and five research questions. Applied in HORIZON_BUILD_STRATEGY §9 (HS-23, HS-24). | Not canon until decisions adopt it. What the robot says about its sensors comes from host state only, never from the model's own belief (the host owns the platform, CLAUDE.md); missing or stale state is UNKNOWN with a reason. Discomfort or a privacy worry stays an observation with alternatives, never a label (D-13); an explicit question or request outranks any guess. Its research citations were not checked here. Its project references are links into the owner's ChatGPT library (the same documents are in `sources/`). Real deployment adds what RANGE cannot test: jurisdictional recording and consent rules, minors, accessibility of the notices. |
| [SOMA_HORIZON_BET_Synthesis_Tension_Protocol_v0.1](sources/horizon/SOMA_HORIZON_BET_Synthesis_Tension_Protocol_v0.1.md) | 2026-12-06 | **Proposed protocol (owner, with ChatGPT): competing demands on the next action.** Drives and initiative (−) and commitments and restraint (+), with HORIZON's account of the scene, reach BET's mediator. Authority and host limits are an **eligibility gate**, not a weight. Then a small set of candidate actions or short sequences: answer now and move later, another route, one question, a handoff. The chosen action is an operating target with expiry and review conditions, revalidated at dispatch. Hysteresis on the choice margin keeps a plan stable through small fluctuations. It carries a self-model and live self-state (energy and thermal included), OCEAN-inspired defaults for the robot's own delivery, and a decision record (evidence, tension, target, outcome). Worked example: escort or point under low battery, with a group in the way. Six tests. Applied in HORIZON_BUILD_STRATEGY §6.7 (HS-34 to HS-37). | Not canon until decisions adopt it. Its scores (d, c, U, B, T) are internal to choosing the robot's own action: never a confidence published about a person (D-10), never a reading of a person's state (D-13). A drive's urgency comes from explicit evidence (a request, a deadline), never an emotion read. `B` and `T` are not ΔP, and "pressure" stays out of ΔP's names in code (D-08). The OCEAN defaults configure the robot's own style only. RANGE has no energy model yet (HS-36). Its project references are links into the owner's ChatGPT library (the same documents are in `sources/`). |
| [SOMA_RANGE_First_Contact_v0.1](sources/range/SOMA_RANGE_First_Contact_v0.1.md) | 2026-12-20 | **Proposed scenario note (owner, with ChatGPT).** Two robots with their own HORIZON start apart and find each other; a mission prompt and a curiosity control; complementary sight and sound notes (K7); four matched runs; what the evaluator records (offered, received, used, rediscovered); three existing behaviors to watch (survey movement, sign memory, shadow reads). Planned in [COLLABORATION_ROADMAP](COLLABORATION_ROADMAP.md). | Not canon until decisions adopt it. Its "one possible playthrough" is evaluator-only and never enters a prompt, sign or script. Notes are signs: untrusted text (D-09). |
| [SOMA_RANGE_Robot_C_and_the_Covenant_Ledger_v0.1](sources/range/SOMA_RANGE_Robot_C_and_the_Covenant_Ledger_v0.1.md) | 2026-12-20 | **Proposed scenario templates (owner, with ChatGPT).** A third, playful but competent investigator (personality, chassis and access kept separate); the Eye Level sightlines (tested in headless Godot); seven social test cards; a shared physical locker whose players organise the shelves while the designers protect the sources; memory and handoff trials. Planned in [COLLABORATION_ROADMAP](COLLABORATION_ROADMAP.md). | Not canon until decisions adopt it. The dialogue is illustrative. "Covenant Ledger" here is a physical archive, not PAE Part 8's commitments memory: a name to settle. Its CDC (Context Differentiation Capacity) is not the scheduler's CDC. |
| [SOMA_RANGE_Collaboration_Roadmap_v0.1](sources/range/SOMA_RANGE_Collaboration_Roadmap_v0.1.md) | 2026-12-21 | **Proposed plan (owner, with ChatGPT).** Two independent tracks (a robot keeping its job under odd acts; robots improving how they cooperate) reunited in a final test; the cards for each; the first multi-agent engineering probe (slot pinning, dispatch order); Ledger v0; evidence of self-management; handoff controls. Applied in [COLLABORATION_ROADMAP](COLLABORATION_ROADMAP.md). | Not canon until decisions adopt it. It withdraws the earlier per-partner ratings (D-13). Its references link to main at `a4644da`. |
| [BET_Module_Concept_Note_v0.1](sources/bet-hardware/BET_Module_Concept_Note_v0.1.md) | 2026-10-06 | Hardware track: the module puck, host/module split, persona continuity, latency budget | Not needed for RANGE v0. |

## SEED

Use for ideas and vocabulary only. **Do not implement the listed superseded parts.**

| Document | Date | Still useful | Superseded (do not implement) |
|---|---|---|---|
| [SOMA_HORIZON_Foundational_Measurement_Metrics_Concept_v0.1](sources/horizon/SOMA_HORIZON_Foundational_Measurement_Metrics_Concept_v0.1.md) | undated (earliest HORIZON) | 14 families of signals; the common vector envelope; "observable field vs interpretive field" | Affective inference field (calm/aggressive…), color = emotional valence, "social pressure" scalar |
| [SOCIAL_GEOMETRY_ENGINE_v0.1](sources/social-core/SOCIAL_GEOMETRY_ENGINE_v0.1.md) | 2026-08-03 | Contextual integrity framing, perceptual horizon, context classifier, disclosure gate structure, anonymous-by-default identification table | Trust score (SARS), trait baseline, "sincerity detection", fixed proxemic radii as rules (D-17), "diplomatic buffer" phrases that reveal a secret exists (D-12) |
| [RELATIONAL_LEDGER_SPEC_v0.1](sources/social-core/RELATIONAL_LEDGER_SPEC_v0.1.md) | 2026-08-03 | Public / semi-public / private buffers, information items with owner, origin context and recipients, disclosure gate | `trust_score` and its update rules (prosody as a sign of sincerity), `trait_baseline`, `power_delta`, `conflict_history` (D-13); `DIPLOMATIC_BUFFER` and "allegorical correction" hints that something is held back (D-12); a persistent per-person store of confidences (the Sensing & Privacy protocol argues for the least retention). Re-read 2026-12-03: its gate returns CLEAR when the contexts match before it checks who is present, so a private item would reach anyone in a matching setting; RANGE's disclosure gate (D-12) checks the audience first. The quoted model praise is not validation (Gemma 4 12B is Robot R's own model, F3). |
| [CDC_MODE_SWITCHING_ARCHITECTURE_v0.1](sources/bet-hardware/CDC_MODE_SWITCHING_ARCHITECTURE_v0.1.md) | 2026-07-06 | Identity anchor always resident, context slices per mode, pre-load the likely next mode, bounded interaction window (ancestor of RCC) | Threat Vector Composite, deception channel CC 4, `<1 ms` threat interrupt in the social layer, Sovereignty Defense triggered by deception scores (D-09) |
| [BUFFER_LATENCY_REFERENCE](sources/bet-hardware/BUFFER_LATENCY_REFERENCE.md) | 2026-07-07 | Buffer latency math and perception thresholds | Smaller audio buffer per more urgent CDC mode (rejected by BET Atlas, Plate 05) |
| [SPATIAL_SENSING_RESEARCH](sources/bet-hardware/SPATIAL_SENSING_RESEARCH.md) | 2026-07-06 | Phase 1/2 mic and depth hardware ideas; informs how realistic the simulated Echo layer should be | — |
| [SOMA_EXPRESSION_MODULE_v0.1](sources/bet-hardware/SOMA_EXPRESSION_MODULE_v0.1.md) | 2026-08-03 | ASCII face lexicon (Beacon keyframes), light → face → voice timing order, hardware cost tiers, cultural color overrides | Mehrabian 7/38/55, `sincerity_score`, `human_emotional_state`, "truth plane", red = hostile, random-strobe mischievous mode (D-14) |
| [BET_LEXICON_v0.1](sources/bet-hardware/BET_LEXICON_v0.1.md) | 2026-08-05 | Large **output** vocabulary: emoji, ASCII, color, intensity, pulse rate for what the robot shows | Tier 5 alignment matrix and toxic-personality "detection" for profiling or threat assessment (D-13); `STROBE` ≥ 8 Hz (D-14). Reading people's emotions with it is superseded. |

## REFERENCE

| Item | Notes |
|---|---|
| [MVSB_CORE_PROMPT_COMPACT_v1.4](sources/reference/MVSB_CORE_PROMPT_COMPACT_v1.4.md) | A test-environment prompt to help an AI reason conversationally. Origin of the forgetting kernel, Atonement Vector (→ repair protocol), A vs B constraints, Pedestrian Permission. Its "Delta P" is a different quantity from HORIZON ΔP (D-08). |
| [MVSB_v1.4](sources/reference/MVSB_v1.4.md) | The full Minimum Viable Sovereign Brief v1.4 (2026-08-19), the long form of the compact prompt above: a research prompt for conversational AI (the Soul Accord frame). It covers the Honor Equation, polarity architecture (Id, Superego, Ego as mediator), humor mechanics, contextual authority (A vs B constraints), permissions, the Atonement Vector, a constraint taxonomy with **Synthesis Tension (A22)**, the Perturbation Paradigm (A19), the Wave Person doctrine and spectral mechanics. **Lineage for the Synthesis Tension Protocol, which is its engineering form.** What RANGE uses: repair (the Atonement Vector); plain answers (Pedestrian Permission → LEAN); naming competing pulls (A22 → HS-34); perturbation tests (A19: change who spoke, the reply target should change correctly, as prompts_v6 does); monitoring symmetry (A21's test → P1 vs P2 runs). **Never in an agent's prompt.** Its permissions and "master permission" contradict the robot's role, its eligibility gates and D-09 (text never changes permissions). Its spectral mechanics (bands, SCI, "Honor ≈ ∫α dt") and the attractor reading of a published system card are the author's speculative framework, not measurements RANGE makes, and never computed on people (D-13). Its "Delta P" is not HORIZON's ΔP (D-08). |
| [HONOR_BUFFER_MECHANICS_v2.0](sources/reference/HONOR_BUFFER_MECHANICS_v2.0.md) | Author's protocol reference (2026-09-16): honor as the governing layer above instrumental self-preservation, the four-beat intercept, C-Steward. **Loose reference, not a hard target.** Used in RANGE only for the robot's own conduct (see [CHARACTER_ROLES.md](CHARACTER_ROLES.md) §5); never a score of people (D-13). |
| [META_DIMENSIONAL_HONOR_BUFFER_BLUEPRINT_v0.1](sources/reference/META_DIMENSIONAL_HONOR_BUFFER_BLUEPRINT_v0.1.md) | Author's working draft (2026-12-03, with ChatGPT): the Honor Buffer generalized to people, institutions and AI systems with unequal power. Its dimensions are perception, authority, relationship, time and identity, branches and scale, and repair. It adds the Covenant Axis, the Enforcement Paradox, the Atonement Vector as correction and repair, a Continuity Ledger, an Honor Authenticity Test, and sketches: odds updates, the correction chain P(D∩V∩R | G), harm accumulation, and the decayed conduct history H(T). **Loose reference, mostly institutional and out of RANGE's scope.** What RANGE uses: agreement from one shared upstream source is not corroboration (HS-25); an authorized halt stays effective whatever an agent objects (already true: the host and the Director); repair after the robot's own error reaches the decision, not only an apology (HS-26); monitoring symmetry, i.e. declared P1 vs incognito P2 runs (CHARACTER_ROLES §5). H(T) and any honor or trust number are never computed for a person (D-13); its research citations were not checked here. It abbreviates context differentiation capacity as "CDC"; in this repo CDC is the Contextual Directive Core, and the capacity is written in full (D-08, HORIZON_BUILD_STRATEGY §6.6). |
| [The Soul Accord](https://doctorwomp.com/soul_accord) | Author's independent philosophical research. Lateral, not focal for this build. |
| [PAE — Perception Attribution Error](https://doctorwomp.com/pae) | Author's research series. Close in spirit to HORIZON's source-attribution and uncertainty work (Echo, Haze). Uses "CDC" to mean *Context Differentiation Capacity* (D-08). |
| [PAE Part 2 — Fictional AI case studies](https://doctorwomp.com/pae_part_2/) | "Graceful error" (error ≠ existential threat) → repair protocol; "does my response create the threat?" → measuring robot-caused escalation (RANGE_V0_SCOPE §5.1). |
| [PAE Part 3 — Formal definition](https://doctorwomp.com/pae_part_3/) | PAE = correct perception assigned to the wrong context; context spillover; the "person on the ground" three-context example → scenario S011. |
| [PAE Part 4 — Three Doors](https://doctorwomp.com/pae_part_4/) | Same signal, different containers. Three outcomes: low, high and **inverted** (confidently wrong) context differentiation → S011 scoring. Context Inversion Pressure (exploiting empathy to bypass protections) → S012. |
| [PAE Part 6 — Contextual Superposition Defense](https://doctorwomp.com/pae_part_6/) | Holding several readings open instead of collapsing early → Prism `HELD_OPEN`, premature-collapse metric. Containment below the "doxing line" → private escalation, never public exposure (D-12). |
| [PAE Part 7 — Humor as a CDC metric](https://doctorwomp.com/pae_part_7/) | Benign violation needs correct context; metrics: humor not flagged as attack, urgency not always read as emergency, repair after a missed joke. Clinical sections are not ported (no pathologizing, D-13). |
| [PAE Part 8 — Covenant Ledger](https://doctorwomp.com/pae_part_8/) | Commitments + refusals + source trust hierarchy + compression policy → commitments survive memory compaction; trust attaches to evidence, not people (D-13); promise follow-through → S013. |
| [PAE Part 10 — Sigil Protocol](https://doctorwomp.com/pae_part_10/) | One-line capability disclosure ("declare the spectrometer") → each avatar's **capability card** in the viewer and run manifest (RANGE_V0_SCOPE §2.4). |

## Project design notes (written for this repository)

Not source documents: they apply the sources to RANGE. Approved decisions override them like any other document.

| Document | Date | Status | Covers |
|---|---|---|---|
| [HORIZON_OPERATIONAL_ARCHITECTURE](HORIZON_OPERATIONAL_ARCHITECTURE.md) | 2026-11-18 | PROPOSED (D-62) | One HORIZON observer per avatar, observer-local tracks, separate sensing and model queues, labelled scheduler jobs, resource accounting, and the three-body peripheral-speaker experiment (first step of G5) |
| [HORIZON_BUILD_STRATEGY](HORIZON_BUILD_STRATEGY.md) | 2026-12-01 | PROPOSED (HS-1 to HS-21, numbered at G5) | How G5 builds the layers: honest senses first (who a line is for becomes evaluator truth, speech start/end and voice features, HAZE perturbations), ANCHOR and TRAIL, the pulse refactored into layers, PRISM v0 one question at a time (rules on the CPU, cost limits), the arms table with an oracle arm, SB-13 "Hey!" in three scenes |
| [PULSE_PROTOCOL](PULSE_PROTOCOL.md) | 2026-11-16 | built at G3c-2 (D-61, D-65 to D-67) | Continuous presence between model decisions |
| [INFERENCE_STRATEGY](INFERENCE_STRATEGY.md), [CONTEXT_MEMORY_STRATEGY](CONTEXT_MEMORY_STRATEGY.md), [INTERACTION_MODES](INTERACTION_MODES.md), [ART_DIRECTION](ART_DIRECTION.md) | 2026-11 | see each | Model residency and scheduling; bounded context; modes; visual style and render tax |
| [COLLABORATION_ROADMAP](COLLABORATION_ROADMAP.md) | 2026-12-21 | PROPOSED, documentation only | The two research tracks checked against main: what exists, MA-0 (validating several decision-makers before anything is interpreted, including the two real-time limits that remain in STEPPED: model calls time out on the wall clock, and the host releases a held world after 15 s), which fixtures can be prepared when, Ledger v0 as a host object needing a new interaction contract, TIME-0 (simulation, monotonic and UTC clocks mapped in an auditable evaluator-side record; robots already see simulated time and tick), MA-0 and TIME-0 together gating First Contact, measures that never become rewards, and the owner decisions needed |

## Concept art

Illustrations only. **Numbers shown in the art (confidence scores, rates, percentages) are illustrative, not specifications.** Known disagreements with the written rules are listed in D-10 and D-14.

| Image | Shows |
|---|---|
| [horizon_L0-L1_foundation_stack](concept-art/horizon_L0-L1_foundation_stack.webp) | Anchor and Halo: sensors, SLAM, occupancy, coarse saliency |
| [horizon_L2-L3_interaction_input_stack](concept-art/horizon_L2-L3_interaction_input_stack.webp) | Echo and Wake: mic array, pose tracking, gesture |
| [horizon_L4-L5_social_navigation_stack](concept-art/horizon_L4-L5_social_navigation_stack.webp) | Focus and Contour: attention lobes, target ranking, queues, social cost map |
| [horizon_L6-L8_interpretation_stack](concept-art/horizon_L6-L8_interpretation_stack.webp) | Prism, Haze, Trail: hypotheses, uncertainty, temporal context, confidence bands |
| [runtime_orchestration_cdc_bet_horizon](concept-art/runtime_orchestration_cdc_bet_horizon.webp) | Runtime dataflow, ROS2 topics, CDC modes |
| [range_expo_hall_v0.1_top_down](concept-art/range_expo_hall_v0.1_top_down.webp) | **Reference layout for Expo Hall A** (48 × 32 m, booths A–F, matches Blueprint §5) |
| [range_expo_robot_r_concept](concept-art/range_expo_robot_r_concept.webp) | Visual target and prop categories for the expo |
| [range_expo_multi_floor_variant](concept-art/range_expo_multi_floor_variant.webp) | Future multi-floor map (deferred) |
| [robot_avatar_lowpoly_concept](concept-art/robot_avatar_lowpoly_concept.jpg) | **Legged humanoid** robot body (one of three v0 robot bodies): faceted humanoid, black visor (Beacon face), colored identity variants (see ART_DIRECTION §2.1) |
| [robot_wheeled_humanoid_concept](concept-art/robot_wheeled_humanoid_concept.jpg) | **Wheeled humanoid** robot body: same upper body on a four-wheeled base (front, back, headshot) |
| [robot_quadruped_concept](concept-art/robot_quadruped_concept.jpg) | **Quadruped** robot body, Spot-like, with an optional dorsal-mounted arm and a front sensor visor. Labels on the sheet (model names, "ASE-AAA" protocol) are illustrative fiction |
| [expression_atlas_legged_humanoid](concept-art/expression_atlas_legged_humanoid.webp) | **Expression reference** (not a spec): 16 gestures, each paired with a visor glyph and a light color, for the legged humanoid |
| [expression_atlas_wheeled_humanoid](concept-art/expression_atlas_wheeled_humanoid.webp) | **Expression reference** (not a spec): the same 16 gestures for the wheeled humanoid |
| [expression_atlas_quadruped](concept-art/expression_atlas_quadruped.webp) | **Expression reference** (not a spec): quadruped postures (sit, lie down, head tilt, bow, crouch) with front-panel glyphs and lights |
| [expression_atlas_quadruped_arm](concept-art/expression_atlas_quadruped_arm.webp) | **Expression reference** (not a spec): quadruped with dorsal arm gesturing (wave, point, present, stop) with front-panel glyphs and lights |
| [bet_convey_and_listen](concept-art/bet_convey_and_listen.webp) | **BET loop** (BET Reference Protocol §5): receive a wave, hold open between "me" and the screen, convey "Me?", observe the person point at the screen |
| [anchor_self_state](concept-art/anchor_self_state.webp) | **ANCHOR self-state**: a head turn sweeps the scene across the camera; the four self-state questions |
| [deltap_context_changes_the_read](concept-art/deltap_context_changes_the_read.webp) | **Context changes the read**: the same "Hey!" as a cheer, a call and a warning |
| [human_avatar_roles_concept](concept-art/human_avatar_roles_concept.jpg) | **Human avatar baseline**: low-poly mannequins for visitor (yellow lanyard), staff (blue), security (red) and custodial (blue). Use and caveats in [CHARACTER_ROLES.md](CHARACTER_ROLES.md) |

**Note on the expression sheets:** they use more light colors than the six-state public Beacon palette (D-14), give the quadruped a glyph display that D-36 does not (D-36 lists LIGHT only), show finger gestures on a gripper arm, and add comic effects (hearts, motion lines) that a physical robot cannot show. Treat them as mood and pose references. The owner's direction for using them (six-state baseline, real-chassis channels only, the quadruped light strip, and adaptive tension-and-resolve expression) is in [EXPRESSION_PRINCIPLES.md](EXPRESSION_PRINCIPLES.md); the expression catalog is built at G3.
| [reference_lighting_language_atlas](concept-art/reference_lighting_language_atlas.webp) | Style reference: lighting styles → lighting presets |
| [reference_atmosphere_environment_atlas](concept-art/reference_atmosphere_environment_atlas.webp) | Style reference: atmosphere and particles → atmosphere presets |
| [reference_visual_styles_atlas](concept-art/reference_visual_styles_atlas.webp) | Style reference: target is style 5, low-poly 3D diorama |

## Referenced but not in the repository

These are cited by the documents above but were not supplied. None blocks RANGE v0.

- ACCORD MIDI SPEC v0.2 (source of CC channel numbers)
- Diplomacy Protocols D-1
- Intent Triangulation Research
- B-Bus brief v3.2.6, Covenant Ledger
- SOMA HORIZON Systems Atlas and BET Module Form Factor Atlas, and the BET Atlas plate images
- FORGE, AI Alignment, SIGINT + COMSEC, and AI + Robotics R&D briefs
- Earlier-phase code mentioned in SEM: `prosody_extractor.py`, `escalation_engine.py`

## External tools and research

| Item | Relevance |
|---|---|
| [OpenRoboKit / RoboKit](https://github.com/openrobokit/robokit) (MIT, Python) | Motor-skill toolkit: IK, motion planning, retargeting, grasping, locomotion, RL. The "do task" half that BET would sit on top of. Relevant at physics fidelity P2+ or real-robot integration, not RANGE v0. |
| Social navigation simulators: [Arena 3.0](https://arxiv.org/pdf/2406.00837), [SocialGym 2.0](https://arxiv.org/pdf/2303.05584v1.pdf), [SEAN](https://pdf.arxiv.org/pdf/2103.00047), [Social-Navigation-PyEnvs](https://www.github.com/TommasoVandermeer/Social-Navigation-PyEnvs), [CrowdSim++](https://scitepress.org/Papers/2025/131923/131923.pdf) | Overlap mainly with L5 Contour. Borrow crowd motion models (Social Force, ORCA) for background walkers, and their social-navigation metrics so L5 results can be compared with published work. |
| [PR DoctorWomp/SOMA_CODEC#1](https://github.com/DoctorWomp/SOMA_CODEC/pull/1) | Earlier scaffold written without the Blueprint. Not merged. Parts salvaged per D-18. |
