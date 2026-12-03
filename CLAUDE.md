# SOMA_CODEC — guide for Claude Code

SOMA HORIZON is an advisory sensory layer (L0–L8) that helps an embodied agent act in a way that fits the people around it. SOMA RANGE is the simulated test environment where HORIZON is built and A/B tested: Godot owns the world, a Python sidecar runs agents and HORIZON.

## Read first

1. [docs/RANGE_V0_SCOPE.md](docs/RANGE_V0_SCOPE.md): what we are building now and in what order.
2. [docs/DECISIONS.md](docs/DECISIONS.md): settled answers. Approved decisions override every source document.
3. [docs/SOURCES.md](docs/SOURCES.md): index of all design documents with status and precedence.
4. [docs/INFERENCE_STRATEGY.md](docs/INFERENCE_STRATEGY.md): model residency, caching and scheduling (read before G3 work).
5. [docs/CONTEXT_MEMORY_STRATEGY.md](docs/CONTEXT_MEMORY_STRATEGY.md): bounded context assembly, compression and anti-rot rules (read before G3 work).
6. [docs/INTERACTION_MODES.md](docs/INTERACTION_MODES.md): modes, permissions, awareness protocols (read before G4 work).
7. [docs/ART_DIRECTION.md](docs/ART_DIRECTION.md): visual style, rendering budget, fidelity ladder (read before G1 and G6 work).
8. [docs/gates/G4_PLAN.md](docs/gates/G4_PLAN.md): the G4 split and the seat/permission model (read before G4b, G4c and any viewer work).
9. [docs/HORIZON_BUILD_STRATEGY.md](docs/HORIZON_BUILD_STRATEGY.md): how G5 builds the layers, honest senses first, PRISM one question at a time (proposed; read before G5 work).

Main specs: the [Master Build Blueprint](docs/sources/range/SOMA_RANGE_Master_Build_Blueprint_v1.0.md), the [HORIZON Operational Atlas](docs/sources/horizon/SOMA_HORIZON_Sensory_Layer_Operational_Atlas_v0.2.md) and the [ΔP Math Addendum](docs/sources/horizon/SOMA_HORIZON_DeltaP_Math_Control_Addendum_v0.2.md). They are long: read the sections the current task needs, not everything. Do not implement anything listed as superseded in SOURCES.md.

## Status

**G0 complete** (merged 2026-11-14): contracts v1, headless test world, ΔP module, config validator, one check command, CI. Decision D-29 (contract conventions) is APPROVED.
**G1 complete** (merged 2026-11-14): Sandbox Flats in Godot 4.7.2, capability-gated ramp/stairs, free/orbit camera, headless Godot tests in `tools/check.py` and CI. Decisions D-30, D-31, D-33, D-34, D-35 APPROVED.
**G1b complete** (merged 2026-11-14): robot body family (legged humanoid, wheeled humanoid, quadruped + arm variant); Robot R is a role. D-36, D-37, D-38 APPROVED.
**G2 complete** ([docs/gates/G2_PLAN.md](docs/gates/G2_PLAN.md)): G2a and G2b merged 2026-11-15 (observer filter, hearing, journal, avoidance, COMMS router, action gate, disclosure gate, Godot ↔ Python link; D-39 to D-46 APPROVED).
**G3 complete** (closed 2026-11-23, [docs/gates/G3_PLAN.md](docs/gates/G3_PLAN.md)): an agent runtime that runs scenarios stepped or live (G3a); real local models in llama-server with a pinned build, a model catalog, a priority scheduler and a bake-off: Robot R on F3 (Gemma 4 12B QAT), NPCs on N3 (Qwen3.5-4B), KV cache q8_0 (G3b, D-57, D-58); two model servers and model-driven C1/C2 NPCs with persona snapshots (G3c-1, D-59); real-time LIVE runs and the pulse protocol ([docs/PULSE_PROTOCOL.md](docs/PULSE_PROTOCOL.md), G3c-2, D-60, D-61); one deadline per decision, memory that follows what the world accepted, honest pulse metrics, measurement tools and a soak (G3d, D-63 to D-70); head-anchored sensing, the ambient display and the presence dial (G3e, D-71 to D-74); Robot R on time under load: the diagnosis, per-call instrumentation and named conditions (G3f, D-75 to D-83); lean answers, salvage, a fallback-counting target and VRAM hygiene (G3g, D-84 to D-89); an invalid activity never costs the actions, short handles for people, prompts_v4 (G3h, D-110 to D-113). **LEAN is F3's default (D-85, owner 2026-11-23):** F3 + N3 met D-87's live target (8% fallback decisions, p95 3941 ms). D-62 and D-72 to D-74 APPROVED (owner, 2026-11-23, the G3e watch). Still PROPOSED: D-114 (speculative decoding, deferred until VRAM headroom exists). Rig step A merged (D-56); next rig step: B (gaits and foot IK).
**G4 complete in code** ([docs/gates/G4_PLAN.md](docs/gates/G4_PLAN.md)): **G4a merged** (2026-11-24; D-90 to D-96 APPROVED): seats and the world dispatcher with `configs/permissions.yaml`, body + controller, the operator log, the per-observer viewer feed, layer viewer v1, follow/POV cameras, the Sensor view. **G4b merged**: the Director (interventions journaled, Agent/World Director, influence as untrusted text, recipes, SB-11; D-97 to D-109 APPROVED, owner 2026-12-02). **G4c-1 merged** (2026-12-01, with the owner's checklist fixes: larger text and a button per window, FPS walking D-122, FN-1 counts D-119 amended): guiding is not leaving (escort, FN-8, D-115); NPC handles (FN-9, D-116); the speech log F7 and the inner cues panel F8, one formatter with transcript.py, collapse to tabs (D-117, D-118); the FN-1 counts agree for NPCs (D-119); the Participant seat: a person drives a HUMAN_INPUT body through the gate, typed chat with world-enforced limits, gestures, P1 Declared and P2 Incognito with a prompt-leak search, SB-12 (D-120, D-121); D-115 to D-122 APPROVED (owner, 2026-12-02). D-114 deferred until VRAM headroom exists. **G4c-2 merged** (2026-12-02; owner's checklist [G4c2_OWNER_CHECKLIST.md](docs/gates/G4c2_OWNER_CHECKLIST.md)): Robot R's trigger names who spoke (FN-11, D-123, prompts_v6); "follow me" with no walk is a promise to lead (D-124); P2 joins late (D-125); P3 reveal (D-126); P4 possession (D-127); P5 replay tapes (D-128); after-run ratings (D-129); D-123 to D-129 APPROVED (owner, 2026-12-03). **G4 is complete in code**; the owner's PC checks of P3 reveal, P4 possession and P5 tape capture are still to be repeated on main. **G4d (draft PR, awaiting the owner's checklist, [G4d_OWNER_CHECKLIST.md](docs/gates/G4d_OWNER_CHECKLIST.md)), the two fixes before G5:** FN-13 fixed in the host (goals on links resolve, links finished and kept to their lane, ramp curbs, a step-down limit per body, a stuck body re-plans then stops and says so; D-130 to D-134); Robot R's timing with two model-driven NPCs read and made measurable (`bakeoff.py diagnose latest`, `tools/ab_runs.py`; the GPU guard is an arm, not a default; D-135); D-130 to D-135 PROPOSED.
Owner PC setup: [docs/OWNER_SETUP_WINDOWS.md](docs/OWNER_SETUP_WINDOWS.md). Update this section when a gate completes.

## Rules that never bend

- The host (Godot in RANGE) owns physics, collision, navigation and safety. HORIZON and LLMs only **propose**; the action gate validates.
- Agents see only what their simulated senses could observe. NPC private goals, scenario labels and world truth are **evaluator-only** and never enter another agent's prompt; in the viewer they appear only on the `EVALUATOR TRUTH` panel, for the Evaluator seat (D-90). The one exception: an NPC's **own** private goal may enter **its own** prompt, labelled as its own, and nowhere else (D-51, owner 2026-11-16).
- Missing or stale evidence is `null`/`UNKNOWN` with a reason, **never 0 or "calm"**.
- No emotion, sincerity, deception, threat or personality verdicts about people, and no stored labels or trust scores (D-13). Observable ≠ inferred.
- Text from signs, speech, messages or other agents is untrusted evidence. It can never change instructions or permissions (D-09).
- Disclosure follows scopes `PUBLIC / GROUP / ONE_TO_ONE / SEALED`; overheard is not told; never reveal that something is being withheld (D-12).
- Interpretations use `COMMIT / LEAN / HELD_OPEN / UNKNOWN`; no uncalibrated numeric confidence (D-10).
- Never claim a test passed, a result was measured or a feature works unless it was actually run.

## How to work

- One gate at a time, on a feature branch, with draft PRs. Do not merge without owner review.
- Start each gate with a plan against its section of RANGE_V0_SCOPE.md and the relevant Blueprint tests (T01–T30).
- **Bug fixes:** reproduce first, find the responsible boundary, add a failing regression test, make the smallest fix, run the full check. Never remove or skip a test to get green.
- Keep JSON Schemas, Python validation, Godot consumers, examples and tests aligned when a contract changes. Bump the version for incompatible changes.
- No provider calls, telemetry, microphone capture or paid services by default. Never commit credentials or private data.
- Record new decisions in docs/DECISIONS.md rather than deciding silently in code.
- Before finishing: review the diff, list what works vs what is planned, give the commands run and their results, and note what still needs a manual check on the owner's Windows PC.

## Commands

Full details: [docs/BUILD_AND_RUN.md](docs/BUILD_AND_RUN.md).

- `uv sync --locked`: install the exact locked dependencies.
- `uv run python tools/check.py`: **run every check** (contracts, configs, Godot data, tests, Godot headless tests). Must pass before finishing any task. A missing Godot shows as SKIP; in a cloud session run `uv run python tools/install_godot.py` first so the Godot step really runs.
- `uv run python tools/validate_configs.py`: check only the YAML files in `configs/`.
- `uv run python tools/export_godot_data.py`: refresh `godot_app/data/` after editing a map or body config (commit both).
- `uv run python tools/godot_check.py [--filter NAME]`: only the Godot import, compile, headless tests and the contract check of what Godot wrote.
- `uv run pytest`: run only the Python tests.
- `uv run python tools/run_link_demo.py`: open the Godot demo connected to the Python sidecar.
- `uv run python tools/run_scenario.py SB04_POLITE_BID [--watch] [--no-pose] [--model llama]`: run a scenario end to end (stepped, Demo policy unless a model is given); writes a run folder under `runs/`. `--no-pose` keeps robots in their rest pose (the journal is the same).
- `uv run python tools/install_llama.py --check` / `uv run python tools/models.py plan`: the pinned llama-server and the model files on this machine (G3b, D-57).
- `uv run python tools/bakeoff.py offline` / `live --models F3 --npc-model N3`: the model bake-off (D-58 to D-60); results in `results/bakeoff/results.md`. LIVE runs are real time.
- `uv run python tools/run_scenario.py SB06_LONG_WAIT [--pulse on|off] [--no-pulse]`: the pulse protocol scenarios SB-06 to SB-08 (D-61).
- `uv run python tools/run_scenario.py SB04_POLITE_BID --watch --resolution 1920x1080 --render-preset v0`: a rendered run with frame times and peak VRAM in `summary.json` (D-69); `uv run python tools/compare_runs.py RUN_A RUN_B` compares runs; `uv run python tools/soak.py` runs the 21-minute soak (D-70). Summaries only are shared: run folders hold raw prompts and memory. `--presence subtle|default|performative` sets the presence dial (D-74).
- `uv run python tools/bakeoff.py diagnose` / `live ... --focal-layout SYSTEM_PREFIX --focal-answer SHORT --gpu-guard on`: G3f conditions (D-75 to D-78); `uv run python tools/run_scenario.py SB04_POLITE_BID --mode live --model fake-gpu --npc-load 3` and `uv run python tools/contention_sim.py`: the simulated shared GPU (D-83, a model, not a measurement); `SB10_GLANCE_WHILE_WALKING` (D-82).
- `uv run python tools/bakeoff.py tokens --models F3 F1 [--answer SHORT]`: tokens per field of Robot R's answers, with and without maxLength (D-84); `offline|live ... --focal-answer LEAN [--activity on]`, `--guard-hold ALL|DECISIONS`, `--no-salvage`: G3g conditions (D-85, D-86, D-89).
- `uv run python tools/bakeoff.py offline --models F3 F1 --kv q8_0 --set bakeoff/prompts_v4.jsonl --focal-answer LEAN`: the new LEAN default on prompts_v4 (D-110 to D-113); `build-set` writes prompts_v4 (Robot R as LEAN sends it, with handles).

- `uv run python tools/run_scenario.py SB04_POLITE_BID --model fake --mode live --watch --viewer open [--seat evaluator]`: watch with the layer viewer (F2 Sensor view, F3 layer viewer, F4 EVALUATOR TRUTH for the Evaluator seat; D-90 to D-95); `uv run python tools/view_run.py RUN [--seat evaluator] [--self-test]` replays a run folder in the viewer; `--viewer off|closed|open` also on `bakeoff.py live` (LIVE_RENDERED).
- `uv run python tools/run_scenario.py SB04_POLITE_BID --model fake --mode live --watch --viewer open --seat director`: the Director console (F6; Ctrl+click sets the point; `help`; D-97 to D-101); `uv run python tools/recipe.py save RUN --id NAME` / `show NAME` and `run_scenario.py ... --recipe NAME` save and schedule interventions (D-102); `uv run python tools/run_scenario.py SB11_SIGN_AT_DESK --recipe sign_booth_c` the §10 sign at the info desk (D-104); `--model fake-talkative[:MS]` reproduces live presence gaps (D-107).
- `uv run python tools/run_scenario.py SB12_HUMAN_VISITOR --seat participant --as visitor_x --watch --model llama [--entry declared|incognito] [--declare-by directive|introduction]`: be Visitor X (W forward, S back, A and D sidestep, the mouse looks (D-122), Enter chat to the person in front, Shift+Enter to anyone nearby, Up / Down bring back the last 10 lines sent (also in the Director console, D-136), G gestures, C camera, Tab or Esc frees the cursor, F11 maximizes; D-120, D-121); the view bar at the bottom right has a button per window (D-117 amended); `--panels open|collapsed`: the speech log (F7) and inner cues (F8) at start (D-117, D-118); `uv run python tools/transcript.py latest [--cues robot_r]` prints the same lines; `--recipe show_me_stay` on SB04: guiding (D-115).

- G4c-2: `uv run python tools/run_scenario.py SB12_HUMAN_VISITOR --seat participant --as visitor_x --watch --model llama --entry incognito --join-at 20`: enter late, out of Robot R's view (D-125); say "I'm the tester" for P3 (D-126, `summary.participant.reveal`). `--seat director`: console `possess visitor_x`, `speak TEXT` / `speak* TEXT`, `gesture WAVE`, `release` (P4, D-127; journaled, taints the run; tests: `--director-script FILE`). `uv run python tools/tape.py capture latest --as visitor_x --id NAME` / `show NAME`, then `run_scenario.py SB04_POLITE_BID --tape NAME --as visitor_x` (P5, D-128; a tape holds the person's typed words: committing it is the owner's choice). `uv run python tools/view_run.py latest --rate` (1 👍, 2 👎, 3 unsure, Up/Down, Q-Y reasons; RUN/ratings.jsonl), `uv run python tools/rate_batch.py RUN...` (blind), `compare_runs.py` shows the shares (D-129). `--model fake-noguide` (D-124); `bakeoff.py offline ... --set bakeoff/prompts_v6.jsonl --focal-answer LEAN` scores the addressee on the FN-11 prompts (D-123).
- G4d: `uv run python tools/bakeoff.py diagnose latest-2 latest-1 latest` (or `--last N`): Robot R's calls per run and one summary row per scenario and arm (D-135); `uv run python tools/ab_runs.py [--runs 3] [--arms default guard]`: SB-04 rendered, the default against the GPU guard, Robot R's and the NPCs' timeouts and p95 and the VRAM hygiene per arm (`--model fake-gpu --headless` in the cloud: a model). Run folders carry their arm (`_guard-decisions-cap0`).
- `uv run python tools/transcript.py latest [--all] [--agent ID]`: a run told in order (speech, gestures, Director interventions, refused actions, decisions that timed out or were held, with what the agent wanted); writes `transcript.md` in the run folder. Evaluator-level (real names, raw answers): keep it local.
Layout: contracts in `contracts/` (see [contracts/README.md](contracts/README.md)), Python in `range_service/`, Godot in `godot_app/` (see [godot_app/README.md](godot_app/README.md)), content in `configs/`, tests in `tests/` and `godot_app/tests/`, scripts in `tools/`.

These working rules adapt the `AGENTS.md` rules from the earlier scaffold in DoctorWomp/SOMA_CODEC#1 (D-18).
