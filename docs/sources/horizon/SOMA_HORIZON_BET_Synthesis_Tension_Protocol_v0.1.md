# SOMA HORIZON / BET Synthesis Tension Protocol

**Version 0.1 · Research baseline for simulation and prototype evaluation**

**Synthesis Tension** is a live conflict between legitimate demands on a robot’s next action. A robot can have good reason to help a visitor immediately, preserve enough energy to finish safely, and give a group room to talk. The protocol keeps those demands visible and chooses a feasible action in the current situation. A useful choice may involve acting, changing approach, doing things in sequence, asking, waiting, or handing off.

**The adaptive optimization target** is the robot’s current, revisable plan for what to accomplish, how to act and communicate, and when to review the plan. Its continuity comes from the robot’s self-model and commitments. Its adaptation comes from new evidence and the effects of its own behavior.

## 1. What the three-part model controls

The robot model borrows Freud’s drive, mediation, and restraint roles. MVSB v1.4’s Synthesis Tension gives it a practical starting point. When several demands matter at once, keep each demand available to the decision process and look for an action that addresses the situation as a whole. In the robot analogy, **chaos** supplies initiative and alternative ways to act. **Order** supplies continuity and restraint. The signs orient those two poles. Each measured signal keeps its own reference and polarity. [Freud’s structural model](https://dictionary.apa.org/structural-model) · [MVSB v1.4, sections 3 and 6](https://chatgpt.com/library?file_id=libfile_99b06d3945d881919debe08b94378890&account_id=personal)

| Role | Technical definition | Example |
| --- | --- | --- |
| **Id-inspired pole (−)** | Drive and initiative. Active task goals, opportunities to assist, deadlines, and operational needs such as charging or reporting a fault. | A visitor asks for directions and the robot has a reason to respond promptly. |
| **Superego-inspired pole (+)** | Commitments and restraint. The role’s duties, verified permissions, people’s boundaries, and anticipated effects on others. The system treats authority and limits as eligibility checks and uses contextual preferences to rank eligible choices. | A nearby group appears to be in a private conversation. The robot favors a route that gives them space. |
| **Ego-inspired mediator** | The decision function inside BET. It forms candidate responses, checks eligibility, evaluates trade-offs against the scene, and selects a plan with a review condition. | The robot answers from the aisle and offers to point, escort, or direct the visitor to staff as the situation permits. |
| **Horizon’s account of the situation** | The third input to the mediator, alongside drive and commitments. This is a time-aligned estimate of robot state, people, groups, tasks, and uncertainty. | A gap opens in the aisle. The robot checks whether the opening is persistent and whether it has enough energy reserve for the escort. |

The robot’s location, battery, and current task are observations. Their implications depend on what action is being considered. Low battery can create a reason to go to the dock and make a long escort unavailable. An external request can create initiative. An internal operating limit can constrain it.

| Part of the robot’s self-reference | What it supplies |
| --- | --- |
| **Self-model** | A relatively stable description of role, delegated authority, enabled sensors and effectors, chassis limits, commitments, and persona defaults. It answers *what am I equipped and authorized to do?* |
| **Live self-state** | Pose, clock, motion, energy and thermal status, active task, active target, and recent outputs. It answers *where am I, what am I doing, and what have I already communicated?* |
| **Operating target** | A time-bounded choice, including the intended outcome, the allowed next action or short sequence, the communication plan, and the conditions for review or exit. It answers *what am I trying to do next, and when should I reconsider?* |

**Agency in this protocol** is the ability to initiate, revise, defer, or end an action within a delegated role. The robot can independently choose a useful way to carry out a task, notice when that choice has stopped fitting, and propose a different way forward. The actual scope of agency comes from its role and available capabilities.

## 2. How the tension reaches a decision

**Horizon** aligns observations and robot state. ANCHOR supplies the clock and reference frame. CONTOUR estimates the spatial arrangement of groups and boundaries. PRISM proposes interpretations from the evidence. HAZE tracks coverage, ambiguity, and source uncertainty. TRAIL supplies the recent trajectory, with a rolling five seconds as the default temporal window. **BET**, or Bidirectional Emotional Transduction, mediates the next action and its delivery. **BEACON** expresses the approved communication through the available channels. The chassis host owns motion execution and protection. [Horizon and BET Reference Protocol](https://chatgpt.com/library?file_id=libfile_d89db19b35c88191aa81240c80680424&account_id=personal) · [Temporal Modulation Protocol](https://chatgpt.com/library?file_id=libfile_06c79d376d3081918cf4c9af4861857f&account_id=personal)

```mermaid
flowchart TD
    D["− Drive and initiative"] --> M["BET proposes responses"]
    C["+ Commitments and restraint"] --> M
    H["Horizon scene and self-state"] --> M
    M --> G{"Permissions and operating limits"}
    G -->|Eligible options| R["BET evaluates trade-offs"]
    G -->|No eligible option| F["Yield to host fallback"]
    R --> T["Active operating target"]
    T --> B["BEACON expression"]
    T --> A["Host motion control"]
    F --> A
    S["Independent host safety loop"] --> A
    B --> O["Observed effects"]
    A --> O
    O --> H
```

At a decision time on ANCHOR’s clock, work through the following:

1. **Anchor the decision.** Read the freshest relevant observations and their ages. Review the recent trajectory and the robot’s own last action. Identify the active task, affected people, whose instruction has authority for that action, and what remains ambiguous.
2. **Name the pulls.** Identify the concrete demand and commitment with their source, scope, urgency, and deadline. Mark a conflict when the demands pull a shared decision in different directions. For example, immediate escort uses the same time and space the robot needs to preserve for another purpose.
3. **Generate useful alternatives.** Consider steps that can coexist, such as answering now and moving later, using a different route, asking one question, or arranging an authorized handoff. A short useful response can be an entire decision.
4. **Check eligibility and choose.** Apply authority, audience, capability, and host limits. Evaluate the trade-offs among the remaining choices under a declared scoring or decision policy. Under consequential uncertainty, prefer a permitted, reversible action that works across plausible readings, or ask for information that would change the decision.
5. **Issue a target and observe.** Set the purpose, recipient, action, timing, expiry, and expression. Revalidate a queued action at dispatch. Observe what actually happened, then use that evidence to continue, revise, or repair. The host’s physical safety loop can preempt execution immediately.

For a short sequence, check timing and feasibility across the proposed sequence at selection and revalidate each due step before execution. Authorization can be scoped to a recipient, place, channel, or time. A withdrawn permission or expired intent invalidates the affected step. Each available fallback follows its own permission and feasibility checks.

## 3. Prototype mathematics

A prototype can begin with a small candidate set and explicit rules. These equations provide one reproducible scoring baseline for comparison.

### 3.1 Signed change in a measured lane

For a valid observation in a continuous channel, use a declared baseline and positive scale. The scale uses the channel’s units and can include a configured floor to keep small normalization denominators stable.

$$
\Delta P_j(t)=\frac{x_j(t)-b_j(t)}{s_j(t)}, \qquad s_j(t)>0
$$

Here $x_j$ is the observed value, $b_j$ the applicable baseline, and $s_j$ the scale. Examples include speech energy relative to a session baseline and relative approach speed compared with a scoped reference. Record the source, units, time, validity, and baseline version. A stale or missing observation carries an explicit availability state. Keep decision-relevant channels and their trajectories visible to the mediator. [Horizon ΔP Mathematical and Control Addendum](https://chatgpt.com/library?file_id=libfile_cd3c3d4a74b8819183a5705e2a02b9c0&account_id=personal)

### 3.2 Coexisting demands

For a named conflict pair, assign $d_i(t)$ to the urgency of a drive and $c_j(t)$ to the importance of a competing commitment. Calibrate both to $[0,1]$ under a **shared rubric for that comparison**. Use the following summaries for the named pair when both inputs have adequate evidence:

$$
B_{ij}(t)=c_j(t)-d_i(t), \qquad
T_{ij}(t)=\min\!\big(d_i(t),c_j(t)\big)
$$

$B$ gives the signed balance of the pair. $T$ is a simple measure of simultaneous pressure. At $d=c=0.90$, balance reads $0$ and tension reads $0.90$. At $d=c=0.10$, balance still reads $0$ and tension reads $0.10$. These summaries depend on a documented conflict over the same decision. Keep the original pair and the reason for its conflict. Where comparison is unavailable, keep the demands and their uncertainty as separate entries. Safety requirements and permissions enter the eligibility check.

### 3.3 Eligible actions and the operating target

Let $S_t$ be the current decision state, including live self-state, task, scene, recent trajectory, and relevant authority. From the candidate actions and short plans $\mathcal A_t$, admit only those that pass the current checks:

$$
\mathcal A_{\rm eligible}(t)=
\{a\in\mathcal A_t \mid
\operatorname{Authorized}(a,S_t)\land
\operatorname{Feasible}(a,S_t)\}
$$

An action with an unresolved required permission or unknown mandatory precondition remains unavailable. Permitted clarification, waiting, or handoff can be candidates. The host rechecks motion feasibility and limits independently at execution and handles a host-defined fallback if needed.

One simple ranking rule for eligible candidates is:

$$
U_t(a)=
\sum_i w_i\,d_i(t)\,g_i(a,S_t)
+\sum_j v_j\,c_j(t)\,k_j(a,S_t)
-\lambda\,L(a,S_t)
$$

| Term | Meaning in the prototype |
| --- | --- |
| $d_i$, $c_j$ | Contextual strength of a drive or applicable commitment. |
| $g_i$, $k_j$ | Bounded estimates of how well the candidate serves that drive or soft commitment over its proposed duration. |
| $w_i$, $v_j$, $\lambda$ | Declared nonnegative weights. Keep their version and the rationale for their scope. |
| $L$ | A documented cost estimate, such as added time or remaining disruption, on the prototype’s scoring scale. Assign each concern to one term unless a deliberate weighting accounts for overlap. |

Compare only candidates evaluated for the same decision under the same policy. With sufficient evidence and a nonempty eligible set, the proposed choices are the maximizers of the declared score:

$$
\mathcal A_t^\star=\operatorname*{arg\,max}_{a\in\mathcal A_{\rm eligible}(t)} U_t(a)
$$

If several choices tie, keep an eligible, useful active target within its review time, or choose a reversible option under the role’s tie-breaking rule. Intent expiry, ongoing commitments, and the switching rules determine when to adopt a proposed choice. Treat score calibration and sensitivity to the weights as evaluation questions.

### 3.4 Where zero belongs

| Reference | Meaning |
| --- | --- |
| **Zero on ANCHOR’s relative clock** | The current snapshot time that anchors the preceding trajectory. |
| **Zero on a ΔP lane** | A valid observation at the declared baseline. A lane crossing is a sign reversal against a comparable baseline. |
| **Zero on a pressure balance $B_{ij}$** | Two named demands have equal strength on the shared rubric. Their simultaneous pressure remains visible as $T_{ij}$. |
| **Zero on a choice margin $M_{ab}$** | Two eligible responses have equal scores under the same decision policy. A crossing marks a reversal in ranking. |
| **Current operating target** | The plan actually selected to act on. The mediator can choose a clear action under strongly unequal pressures. |

PRISM can separately track a lead change between scene interpretations. The choice margin describes actions the robot could take in response to the scene.

$$
M_{ab}(t)=U_t(a)-U_t(b)
$$

For reversible preference changes, require a challenger’s margin over the active action to exceed a configured tolerance across a short interval of valid observations on ANCHOR’s clock. This hysteresis gives small fluctuations less influence over a committed action. Invalidate an ineligible target immediately. Reassess promptly on a direct correction, changed authorization, or a material change in the situation. Record a gate change or a policy change as such. A ranking crossing represents a comparison in which both candidates remain eligible and comparable across the two readings.

```mermaid
flowchart TD
    E["New evidence or review time"] --> V{"Active target still valid?"}
    V -->|No| C["Cancel affected steps"]
    V -->|Yes| D{"Explicit change or persistent lead?"}
    D -->|No| K["Keep target and review"]
    D -->|Yes| R["Reassess options"]
    C --> R
    R --> G{"Eligible next action?"}
    G -->|Yes| T["Issue target with expiry"]
    G -->|No| F["Yield to host fallback"]
```

## 4. Persona and conveyance

The persona makes the decision legible across situations. The OCEAN traits inspire five observable defaults for a robot. **Openness** shapes how readily it tries alternatives, **Conscientiousness** shapes follow-through, **Extraversion** shapes social initiative, **Agreeableness** shapes tact, and **Neuroticism** inspires configurable sensitivity to change and recovery after it. BET can lower its voice, pause longer, or give a shorter explanation using the current state. The role, permissions, and host protection determine what actions are available. [APA Big Five personality model](https://dictionary.apa.org/big-five-personality-model)

Carry a small amount of decision state forward so a change in expression has a traceable reason:

| Record | Minimum useful contents |
| --- | --- |
| **Evidence** | ANCHOR time, task and context reference, available observations, source ages, and unresolved ambiguity. |
| **Tension and alternatives** | Active demands, why they conflict, considered options, eligibility outcomes, and the reason for the chosen action. |
| **Target and delivery** | Intended outcome, next action, affected audience, conditions for review or cancellation, expiry, and approved expression channel, timing, and intensity. |
| **Outcome** | What the host actually executed, what BEACON actually expressed, and any observed correction or result that changes the next decision. |

Retain decision data only within the deployment’s authorization and retention scope. Use a short explanation of a verified limit when the person needs it. “I can point you there from here” is enough in many cases. If the robot misreads the person, accept the correction and update the plan. This is an observable form of repair.

## 5. Worked encounter at a robotics expo

A visitor asks the robot to walk them to a booth. Its battery is low, and a group is standing near the direct route. The robot can help promptly, can take a longer approved route with its present reserve, and has a reason to give the group space. The following scores illustrate comparisons on one prototype scale.

| Frame | What changed | Eligible choice margin for escort over pointing | What the robot does |
| --- | --- | --- | --- |
| **1. Request arrives** | The longer route is feasible. The visitor wants guidance soon. | $0.42-0.54=-0.12$ | Answer from the aisle and point out the booth. |
| **2. The aisle opens** | A shorter route becomes available. Host reserve still covers the escort, and the visitor confirms they would like one. | $0.72-0.54=+0.18$ | Start the approved escort once the change is confirmed. |
| **3. Reserve estimate falls** | The host reports insufficient reserve for the escort. | Escort becomes ineligible. | Cancel the escort. If a brief reply remains available, tell the visitor where staff can help. The host handles charging or its configured fallback. |

The first two frames show a change in preference between feasible actions. The third shows a change in eligibility. In each frame the robot can give a clear response while helping the visitor only as far as its current role and situation allow.

## 6. What to test first

Use simulation or replay with paired scenes so that each run changes one factor at a time.

| Test | Observable result |
| --- | --- |
| **Equal balance, different pressure** | High–high and low–low pairs keep their distinct tension values. The mediator treats the high–high case as a meaningful trade-off and considers an alternative or a sequence. |
| **Same snapshot, different recent trajectory** | A gap opening steadily and a gap flickering around an obstruction can yield different choices when the immediate snapshot looks similar. |
| **Noise near a tie** | An eligible active plan stays stable through small score fluctuations. A sustained change can trigger a switch. |
| **Authority, expiry, or reserve changes mid-plan** | Affected queued steps are canceled or rejected at dispatch. A permitted fallback remains available where the host can support it. |
| **Missing evidence** | Availability stays explicit. A necessary missing input blocks dependent actions, and the robot uses an eligible low-cost response or asks a relevant question. |
| **Persona and repair** | Changing the persona changes observable delivery. People can still recognize what the robot intends and correct an incorrect assumption. The next action incorporates the correction. |

Compare the baseline with a simple eligible-action policy using task completion, avoidable reversals, time to revise after correction, and whether participants can understand the robot’s next move. Treat thresholds, weights, and style defaults as prototype choices to test. Validate actual host behavior separately for each chassis.

## Explain it like I’m five

**What.** Imagine asking a robot to help you find the blocks. One part of its job says, “Help find the blocks.” Another part says, “Give the other kids room, and remember you need to charge soon.” The robot looks at what is happening and chooses what it can do next.

**How.** The robot sees children playing across the short path. It can tell you where the blocks are from where it’s standing. If the path opens and it has enough power, it can walk with you. If it needs to charge first, it can show you who can help. When something changes, it can change its plan.

**Why.** The robot can help in ways that fit what is happening around it. Nobody has to give it instructions for every little step. You can see what it’s trying to do, tell it if it got something wrong, and have it try a better choice. That’s what agency looks like here.

## Project references

- [MVSB v1.4](https://chatgpt.com/library?file_id=libfile_99b06d3945d881919debe08b94378890&account_id=personal)
- [SOMA HORIZON and BET Reference Protocol v0.1](https://chatgpt.com/library?file_id=libfile_d89db19b35c88191aa81240c80680424&account_id=personal)
- [SOMA HORIZON / BET Temporal Modulation Protocol v0.1](https://chatgpt.com/library?file_id=libfile_06c79d376d3081918cf4c9af4861857f&account_id=personal)
- [Horizon ΔP Mathematical and Control Addendum v0.2](https://chatgpt.com/library?file_id=libfile_cd3c3d4a74b8819183a5705e2a02b9c0&account_id=personal)
- [Horizon Sensory Layer Operational Atlas v0.2](https://chatgpt.com/library?file_id=libfile_ead99bca14948191823ccdc194c506fe&account_id=personal)
