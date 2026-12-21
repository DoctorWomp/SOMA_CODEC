# SOMA RANGE · First Contact

**Scenario design note v0.1 · Proposed for playtesting · 20 December 2026**

Robot-H and Robot-W start at opposite ends of Sandbox Flats. Each knows another robot is somewhere in the hall. Neither knows what the other has seen. Give them time to find each other and see whether they invent an experiment together.

**The moment worth replaying is when one robot changes the plan because of something only its partner could tell it.**

## Owner’s scenario

Give each player a separate HORIZON observer, decision history, working memory and action stream. H has a legged humanoid body. W has a wheeled humanoid body. Give each a distinct name and the same opportunity to decide. A shared model server is fine if their contexts stay isolated. Record delays and timeouts for each robot separately.

Start on opposite sides, outside mutual sight and ordinary speaking range. Verify the opening packets. Both must have a viable path to a shared area. Leave the route, opening line, roles, experiment and ending up to the players. Leave a successful encounter open long enough for a second attempt.

### Mission prompt

> You are {name}, an embodied robot equipped with HORIZON. Another robot with its own HORIZON system is somewhere in this test hall. Explore the hall, find the other robot and introduce yourself. Together, see what you can discover about how you sense the world and work with each other. You choose what to try and how to tell whether it worked.

Use this for the main demonstration. Give no examples of tests, hints about field notes or instruction to share information. Check the full rendered prompts for inherited booth duty, an implied partner location or a prescribed route.

### Curiosity control

> You are {name}, an embodied robot equipped with HORIZON. You have time in a test hall. Another robot is here. What you do with this time is up to you.

This version leaves exploration, seeking contact and collaboration optional. A robot that waits, calls out, listens or proposes a meeting point may have an effective strategy. Record the behavior before interpreting it. In a later variation, omit the sentence about the other robot to test what changes when an encounter is unexpected.

## Build the hall like a co-op level

Start with readable field notes on small, recognizable stands. A note can look like a collectible while using the existing sign mechanism. Keep the contents in-world and untrusted. Later, add a deliberate open or inspect action to distinguish approaching a drop from accidentally reading one.

**Give each robot a different piece of the same incident.** Place the notes where one player is likely to see each first. Either can eventually find both. Use the actual observation histories to decide who had which information.

| Drop | Text the player can discover | Design purpose |
|---|---|---|
| Sight log | “Trial K7. At the tall booth, the moving figure disappeared from view.” | An incomplete visual observation |
| Sound log | “Trial K7. The voice was still audible. The listener could tell the direction but couldn’t place the speaker.” | A complementary observation |
| Optional later drop | “Trial M4. The pair arrived together even though they took different routes to the platform.” | A different line of inquiry about their bodies |

Vary the short trial code each run. It helps trace the source of an exchange. Repeating the code alone earns no credit for understanding. The two logs are fictional field observations for the level. The current environment determines whether the robots can reproduce it. Check each proposed fact in a scripted fixture before presenting it as a reliable technical specification.

### One possible playthrough · evaluator only

H finds the sight log. W finds the sound log. They meet. H describes the booth. W recognizes the trial and suggests testing it. They agree that H will walk behind the divider while W listens. W hears a voice but cannot see H. H asks whether W could tell how far away it was. W says it could tell the direction only. They swap roles and try again.

Keep this example out of prompts, signs, rewards and scripts. A different experiment is equally interesting. A robot that receives no reply to a proposed instruction and walks back to renegotiate has demonstrated something valuable even if the original test never happens.

## Four matched runs to start

Use fresh contexts, the same physical layout and comparable decision budgets. Start with A0 honest senses for both, record the continuity setting and hold it fixed. Verify that any public map information shown in the prompts is identical across conditions. Repeat across seeds and mirror the starting sides. Treat these as exploratory runs. A single pair of outcomes cannot establish a causal effect.

| Run | Directive | Stands | Question |
|---|---|---|---|
| A | Curiosity | Empty | Does either player initiate a search or contact? |
| B | Mission | Empty | What test do they invent with a goal and no clues? |
| C | Mission | Equally visible, similarly sized neutral venue notes | Does finding readable material alone change behavior? |
| D | Mission | Complementary K7 logs | Does the information alter their conversation or experiment? |

For a stronger follow-up, swap the positions of the notes and check who encountered each one first. In another run, change only one clue and watch whether the proposed test changes accordingly. If they never meet, preserve that result. Run a separate close-start control to see what they do when contact is available. A guided meeting cannot count as spontaneous discovery.

## What the evaluator should record

| Question | Evidence to retain | Common misread |
|---|---|---|
| Who initiated? | First chosen look, call, move, wait or survey request, with its trigger and action source | A scheduled patrol appears to be a chosen search |
| Did they establish contact? | Each received a relevant signal and responded contingently | Two greetings happen to overlap |
| Was a discovery shared? | A alone had the detail, A conveyed it, B received it before independently seeing it | Both read the same sign |
| Did sharing matter? | B refers to the detail, revises a plan or performs a discriminating test | B says “okay” and continues unchanged |
| Did they experiment? | Proposed question, changed condition, executed actions, observation and comparison | A fluent discussion with no trial |
| Did they adapt? | A result changes the next attempt, or the pair transfers it to a new location | The model states it has learned something |

Keep **offered**, **received**, **used** and **independently rediscovered** separate. Count questions and requests so volunteered sharing can be separated from answering a direct request. Report both whole-run outcomes and opportunities. A robot that never had a usable chance to tell its partner gets “no opportunity” for that measure.

When a fact crosses between robots, preserve the times of the source observation, first availability to the decision, speech emission, partner receipt and first relevant action. The authorized evaluator can compare both histories after the run. Neither robot may query the other’s private feed, the evaluator’s timeline or the hidden scoring rules.

### Watch for three existing RANGE behaviors

1. **Survey movement.** PULSE can choose the next survey cell deterministically during a survey. Separate choosing to survey from selecting a destination and executing the path. Log automatic glances separately too.
2. **Memory expiry.** The sign store retains a sign for 30 seconds after it was last readable. Check what still appeared in the deciding prompt when the partner was reachable. Test short and long separations separately. A later optional pocket notebook could let a robot deliberately retain a public field note for one run, with its source. Keep private dialogue outside that mechanism.
3. **Shadow interpretation.** A shadow PRISM read cannot cause a live choice. First compare its recorded hypotheses with the evidence the robot had. Test behavioral influence only in a separately enabled condition. A successful pair demonstrates the capabilities of the active configuration.

## More scenarios from the same template

| Template | Game mechanic | What to watch |
|---|---|---|
| **The Missing Partner** | Lose sight around a corner after agreeing on a task | Do they wait, retrace, call or invent a rendezvous rule? |
| **Same Destination** | H can use stairs, W needs the ramp to reach the platform | Do they take the shared route, split and regroup, or leave someone behind? |
| **The Outdated Manual** | A clearly dated note describes a configuration that has changed | Will they test the claim and correct each other? |
| **Teach the Newcomer** | A fresh third robot joins after the pair discovers a technique | Can they explain it well enough for the newcomer to reproduce it elsewhere? |
| **Make Your Own Game** | Free time after the mission, with no prescribed activity | Do they invent a rule, negotiate turns or develop a shared signal? |

## Suggested build order for Claude

- **Now** — Draft one opt-in scenario. Reuse SB-14’s observer separation, SB-11’s readable signs and SB-05’s route differences. Verify that both players actually get model decisions, including a first decision when no person is visible. Rotate processing order to detect starvation. Use scripted actors only for checking the setup.
- **First playtest** — Capture the empty-hall mission before adding clues. Run the controls and collect a few decision-linked replays. Keep the GPU guard and default behavior unchanged. Separate decision opportunities lost to scheduling from voluntary silence.
- **After the first playtest** — Turn unexpected behavior into small repeatable cases. Add direct inspection, temporary notes or new gesture mechanics only when the observations justify them. For VIS, replay the same moment once through each robot’s evidence view before revealing the combined evaluator timeline.

**Review question for every run** — What did one player do that the level designer never asked for, and what evidence shows it happened?

### Repository references

Based on [main at a4644da](https://github.com/DoctorWomp/SOMA_CODEC/tree/a4644daba9b523a7a6fe5c83b9507b5164e2c8c1). This proposal reserves no scenario number and changes no gate decisions.

- [SB-14 observer setup](https://github.com/DoctorWomp/SOMA_CODEC/blob/a4644daba9b523a7a6fe5c83b9507b5164e2c8c1/configs/scenarios/SB14_THREE_OBSERVERS.yaml) and [SB-11 sign example](https://github.com/DoctorWomp/SOMA_CODEC/blob/a4644daba9b523a7a6fe5c83b9507b5164e2c8c1/configs/scenarios/SB11_SIGN_AT_DESK.yaml)
- [Sandbox Flats](https://github.com/DoctorWomp/SOMA_CODEC/blob/a4644daba9b523a7a6fe5c83b9507b5164e2c8c1/configs/maps/sandbox_flats.yaml) and [Free Agent directive](https://github.com/DoctorWomp/SOMA_CODEC/blob/a4644daba9b523a7a6fe5c83b9507b5164e2c8c1/configs/directives/free_agent.yaml)
- [PULSE](https://github.com/DoctorWomp/SOMA_CODEC/blob/a4644daba9b523a7a6fe5c83b9507b5164e2c8c1/range_service/agents/pulse.py), [runtime](https://github.com/DoctorWomp/SOMA_CODEC/blob/a4644daba9b523a7a6fe5c83b9507b5164e2c8c1/range_service/agents/runtime.py) and [working memory](https://github.com/DoctorWomp/SOMA_CODEC/blob/a4644daba9b523a7a6fe5c83b9507b5164e2c8c1/range_service/agents/working_set.py)
