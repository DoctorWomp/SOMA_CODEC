# Build and run

Exact commands to set up the project, run every check and open the Godot world (G1).

## One-time setup

You need **uv** (it installs the right Python for you). On Windows, see [OWNER_SETUP_WINDOWS.md](OWNER_SETUP_WINDOWS.md). On Linux/macOS:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

uv uses the Python version in `.python-version` (3.14; D-35) and downloads it if needed.
Then, in the repository folder, install the exact dependency versions from the lockfile:

```bash
uv sync --locked
```

## Run every check

This is the one command that must pass before any change is merged. CI runs it on Python 3.12, 3.13 and 3.14 for every push and pull request, with Godot required.

```bash
uv run python tools/check.py
```

It runs five steps and prints a summary:

1. **Contracts**: every schema in `contracts/` is valid, every valid example passes and every invalid example fails for its stated reason.
2. **Configs**: every file in `configs/` matches its contract, and everything it refers to exists.
3. **Godot data**: the JSON copies in `godot_app/data/` match `configs/` (D-30).
4. **Tests**: the full `pytest` suite.
5. **Godot**: imports the Godot project, compiles every GDScript file (a GDScript warning counts as an error, D-38), runs the headless tests with three test Python sidecars, checks every journal line, packet, action result, link message and agent decision record against the contracts, scans every agent context for private text, and runs SB-04 (twice, to prove it is deterministic) and SB-05 end to end (needs Godot; see below).

`All checks passed.` and exit code 0 means green. If Godot is not found, step 5 shows **SKIP** (never PASS) and the summary says so. CI uses `--require-godot`, which turns a missing Godot into a failure.

## Godot (G1 onwards)

The checks need **Godot 4.7.2 stable** (D-06). Tell them where it is with the `GODOT_BIN` environment variable. On Windows, use the **console** executable, so its output reaches the checks. In PowerShell (once; then open a new PowerShell window):

```powershell
setx GODOT_BIN "G:\Godot\Godot_v4.7.2-stable_win64_console.exe"
```

Or let the project download its own verified copy into `.tools/godot/` (Linux and Windows; used by CI and cloud sessions):

```bash
uv run python tools/install_godot.py
```

Run only the Godot checks, or only some Godot tests:

```bash
uv run python tools/godot_check.py
```

```bash
uv run python tools/godot_check.py --filter sb05
```

### Open and run the world

1. Start Godot, choose **Import**, and pick `godot_app/project.godot` in the repository folder.
2. Press **F5** (or the ▶ button) to run Sandbox Flats. The world is built when it runs; the editor's 3D view of `main.tscn` is empty on purpose.
3. To see every robot body side by side, open `scenes/robot_lineup.tscn` and press **F6** (Run Current Scene).

Keys: `C` camera mode (free / orbit) · `[` `]` select avatar · hold right mouse to look or orbit · wheel to zoom · `W A S D` move · `Q` `E` down / up · `Shift` faster · `Space` pause · `R` restart the demo · `H` hide the panel · `F2` show what the selected avatar sees and hears.

Each run of the main scene writes an event journal (one JSON line per event, D-41) to `user://journals/`; on Windows that is `%APPDATA%\Godot\app_userdata\SOMA RANGE\journals`. The newest 10 are kept.

From a terminal instead of the editor:

```bash
godot --path godot_app
```

### The demo connected to Python (G2b)

```bash
uv run python tools/run_link_demo.py
```

This starts the Python sidecar on 127.0.0.1 with a fresh session token and opens the Godot demo connected to it. Robot_legged and robot_quadruped are then driven by scripted Python agents: when the visitor below the platform waves at them, they wave back and say hello (the quadruped's wave is refused: it has no arm). The panel shows `Python link: CONNECTED`. Close the Godot window to finish; a summary of what crossed the link is printed. To run the sidecar on its own: `RANGE_SESSION_TOKEN=<16+ characters> uv run python -m range_service.link --agent robot_legged=greeter`.

### Run a scenario (G3a)

```bash
uv run python tools/run_scenario.py SB04_POLITE_BID
```

Runs the scenario from its file, end to end: the Python agent runtimes (Demo policy, no model) and Godot (headless) connected through the link, in **stepped** mode (exactly repeatable, D-48). It prints a summary and writes a run folder under `runs/` with the journal, the run manifest, every decision record and what each agent was shown. Useful variants:

```bash
uv run python tools/run_scenario.py SB04_POLITE_BID --watch
```

```bash
uv run python tools/run_scenario.py SB05_RAMP_VS_STAIRS --watch
```

```bash
uv run python tools/run_scenario.py SB04_POLITE_BID --body robot_r=quadruped
```

```bash
uv run python tools/run_scenario.py SB04_POLITE_BID --model fake --mode live --watch
```

`--watch` opens the Godot window (it closes by itself when the scenario ends). `--model` takes `none` (Demo policy), `fake`, `fake-slow:MS`, `fake-malformed` or `replay:<run folder>/sidecar/decision_records.jsonl`; no real model is called before G3b. `--mode live` never holds the world (not repeatable).

### Watch a run: seats, cameras and the layer viewer (G4a)

```bash
uv run python tools/run_scenario.py SB04_POLITE_BID --model fake --mode live --watch --viewer open
```

Opens the run in the **Spectator** seat with the layer viewer open (D-90 to D-95). In the window: `C` cycles the cameras (free, orbit, follow, the avatar's POV), `[` `]` select the avatar, F2 its **Sensor view** (what its packets held), F3 the **layer viewer** for that avatar (lanes, decision pins, the capability card; click a pin or press N / P to see why it decided; `,` `.` scrub, Shift for 10 s; L follows live again; `-` `=` zoom). Bypass is shown but disabled until G5. A watched run writes its viewer feed live (`--viewer closed` is the default with `--watch`; `--viewer off` writes none).

```bash
uv run python tools/run_scenario.py SB04_POLITE_BID --model fake --mode live --watch --seat evaluator
```

The **Evaluator** seat adds the `EVALUATOR TRUTH` panel (F4): which avatar each track was, scenario labels, private goals, the selected decision's prompt and raw answer. No other seat can open it.

```bash
uv run python tools/view_run.py runs/<run folder>
```

Replays a finished run in the layer viewer (`--seat evaluator`, `--observer visitor_y`; `[` `]` change observer). Every run writes its feed at the end (`viewer/`); older folders are rebuilt from their logs. `--self-test` scrubs to every decision headless and checks the panels.

### Direct a run: the Director seat and recipes (G4b)

```bash
uv run python tools/run_scenario.py SB04_POLITE_BID --model fake --mode live --watch --viewer open --seat director
```

The **Director** seat adds the Director console (F6; D-97 to D-101). Ctrl + left click on the floor sets the point where props go; `help` lists the commands: `inspect robot_r`, `directive robot_r <text>`, `goal`, `slider`; `sign <text>`, `note <text>`, `barrier [yaw°]`, `cone`, `crate`, `sound <class> [dB] [s]`, `move <prop_id>`, `remove <prop_id>`; `pa <text>`; `say <npc> [@<avatar>] <text>`; `event <type> <actor> [<target>]`. Every attempt the seat may make is journaled (`INTERVENTION`, applied or refused with a reason), and an unscheduled change taints the run (`MID_RUN_INTERVENTION`). Guardrails, permissions, physics and tools are never editable. Signs and sounds reach agents only through their senses; their text is untrusted evidence.

```bash
uv run python tools/recipe.py save runs/<run folder> --id my_recipe
```

```bash
uv run python tools/run_scenario.py SB04_POLITE_BID --recipe my_recipe
```

Saves a run's applied interventions as `configs/recipes/my_recipe.yaml` (checked by `tools/validate_configs.py`) and schedules them again at the same scenario ticks (`operator: recipe:<id>`, not tainted; D-102). `tools/recipe.py show ID` lists one. Checked-in recipes: `director_tour` (SB-04, one of each kind) and `sign_booth_c` (SB-11, a sign at the info desk; D-104): `uv run python tools/run_scenario.py SB11_SIGN_AT_DESK --recipe sign_booth_c --watch --viewer open`.

### Be a visitor: the Participant seat (G4c-1)

```bash
uv run python tools/run_scenario.py SB12_HUMAN_VISITOR --seat participant --as visitor_x --watch --model llama
```

You are Visitor X in SB-12 (SB-04 with a person in X's body; D-120). In the window: W A S D walk, the mouse looks (Tab frees the cursor for buttons, Tab again captures it), C switches first and third person, Enter puts the cursor in the speech log's chat line (Enter sends; tick "to: front" or hold Shift to address the person in front; Esc leaves the line), G then 1–9 makes a gesture. Everything goes through the action gate with your body's limits; the world caps a line at 200 characters and one line per 1.5 s. You see only your own avatar's views: every other view is refused and written to `operator.jsonl`. A participant run is LIVE, exploratory and unrepeatable (`run_manifest.json` `participant`); it replays in `tools/view_run.py` and `tools/transcript.py`.

`--entry declared` (P1, the default): you start beside Robot R, and R is told a tester is present by one line in its directive (`--declare-by introduction`: by nothing; say it yourself). `--entry incognito` (P2): you start out of R's view and R gets no operator metadata at all (D-121).

### The speech log and the inner cues (G4c-1)

In any watched run (the viewer feed on, the default with `--watch`) and in `tools/view_run.py`: **F7** the speech log (bottom right: GLOBAL, everything said; LOCAL, what the focused avatar heard), **F8** the inner cues of the avatar the camera follows (its evidence and decisions in words). Names are bold, each in its own color, picked at random when the window opens. The "–" in a title bar collapses a panel to a tab at the bottom-right edge, which counts new lines and restores it. `--panels open|collapsed` sets them at start; otherwise they open as you left them (a local preference). `uv run python tools/transcript.py latest` prints the same speech lines, `--cues robot_r` the same cues (D-117, D-118).

### Join late, reveal, possess, tape, rate (G4c-2)

```bash
uv run python tools/run_scenario.py SB12_HUMAN_VISITOR --seat participant --as visitor_x --watch --model llama --entry incognito --join-at 20
```

P2 entering 20 s after the start, out of Robot R's view (D-125). Saying "I'm the tester" in the chat is P3: Robot R learns it only from your words; `summary.json` `participant.reveal` has the repair latency (D-126).

```bash
uv run python tools/run_scenario.py SB04_POLITE_BID --mode live --model llama --watch --seat director
```

P4 (D-127): in the Director console (F6) `possess visitor_x`, then W A S D and the mouse drive it, `speak <text>` (to the person in front), `speak* <text>` (anyone nearby), `gesture WAVE`; `release` hands it back. Journaled; the run is tainted; `tools/transcript.py latest` lists Robot R's lines to that body before, during and after, and flags any that read like an accusation.

```bash
uv run python tools/tape.py capture latest --as visitor_x --id my_visit
```

```bash
uv run python tools/run_scenario.py SB04_POLITE_BID --tape my_visit --as visitor_x
```

P5 (D-128): a Participant run as a replay tape (`configs/tapes/`, contract `replay_tape`; it holds your typed words, so committing it is your choice), replayed in any scenario through the action gate; a stepped replay is repeatable.

```bash
uv run python tools/view_run.py latest --rate
```

After-run ratings (D-129): in the speech log, Up/Down choose Robot R's lines, 1 👍, 2 👎, 3 unsure, then Q W E R T Y for a reason (too early, too late, wrong person, wrong words, too much, too little); saved to `RUN/ratings.jsonl`. `tools/rate_batch.py RUN...` rates runs blind; `tools/compare_runs.py` shows the shares.

### Robot R's timing with two model-driven NPCs (G4d)

```bash
uv run python tools/bakeoff.py diagnose latest-2 latest-1 latest
```

Robot R's calls in those runs (also `--last N`, or run folders), with one summary row per scenario and arm: timeouts and their share (D-87's target: at most 10%), p95, generated tokens, the NPC server's busy share overall and among Robot R's timeouts, the NPCs' calls by tier against their deadlines, runs with a VRAM warning. Counts only; written to `results/bakeoff/diagnosis.md` (D-135).

```bash
uv run python tools/ab_runs.py --runs 3
```

SB-04 rendered (F3 + N3), the default and the GPU guard (cap 0, hold DECISIONS) in turn, N runs each: per arm, Robot R's and the NPCs' timeouts and p95 and the VRAM hygiene (`results/ab/`). No default changes from it. `--model fake-gpu --headless` runs it on the simulated GPU (a model, D-83). A run's folder name carries its non-default conditions (`_guard-decisions-cap0`).

The ramp (FN-13, D-130 to D-134): a goal on the ramp or the stairs resolves to a point the body can reach (the action result says so), a body on the ramp finishes it by an end, the ramp has side curbs, every body has a step-down limit (`motion.max_step_down_m`), and a stuck body re-plans once then stops (`MOVE_BLOCKED` in the journal, `BLOCKED` in godot.log, the fact in its own packet).

### Honest senses, HAZE, re-association and the `tail` arm (G5a)

```bash
uv run python tools/run_scenario.py SB04_POLITE_BID --model fake --senses a0
```

Robot R on the honest arm A0: no speech item says whom a line was for (the journal and the Evaluator seat still do), a line has a start (`onset_ms`) and an end (`AUDIO_SPEECH_END`) and voice features, a heard line's words reach Robot R's next decision only, labelled "maybe not to you", and "Me?" is how it checks (D-137 to D-141). The default is `--senses ao`, main's packets, and with it every journal is main's, byte for byte. `--npc-senses a0` puts the NPCs on A0 as well.

```bash
uv run python tools/run_scenario.py SB04_POLITE_BID --model fake --senses a0 --haze echo,late
```

HAZE by name from the scenario's `haze_conditions` (SB-04 and SB-12: `dropout`, `late`, `swap`, `occluded_x`, `echo`, `turn_blur`; D-142). Seeded: a run repeats exactly. `--tracks reassociate` keeps a person's track id when they come back near where they were lost within a few seconds (FN-12, D-143); `viewer/reassociations.json` (evaluator only) says whether each return was the same person.

```bash
uv run python tools/compare_runs.py latest-1 latest
```

Gains rows for the arms, Robot R's prompt size in characters, bids to it and missed within 8 s, wrong-recipient replies, "Me?" checks, re-greetings and ids per person (`summary.json` `addressing` and `identities`, from the journal's true addressees; D-149).

```bash
uv run python tools/ab_runs.py --runs 3
```

Now the default against `tail` (Robot R's answers capped at 120 tokens instead of 200, salvage on, the guard off; D-147): per arm also the generated tokens, the answers cut at the cap, how many salvage kept and what each lost. `--arms default guard tail` runs all three.

### The procedure, the ramp approach, HORIZON in shadow and continuity (G5b, G5c)

Every run imports the Godot project first when a `class_name` script is new (D-150). `ab_runs.py` prints its planned run ids (`--batch NAME` names the batch), keeps going past a failed run and exits 1 when any arm is incomplete, with a D-87 verdict per arm (D-151). A `--participant-script` run prints whether its input happened (`scripted input: N PASS ...; valid`, D-152).

```bash
uv run python tools/ramp_cases.py               # FN-14: 27 approach cases; --no-repair for main's behaviour
```

Robot R's approach to the ramp near standing people, one row per case: outcome, time, contact, re-plans, detours, ascent, clearance, `links_used` (D-153, D-154).

```bash
uv run python tools/run_scenario.py SB14_THREE_OBSERVERS
uv run python tools/horizon_replay.py latest --parity --perturb robot_quadruped --fixture tests/fixtures/horizon/sb14_three_observers.yaml
```

Every run writes `horizon/cuts.jsonl` (each decision's L0 ANCHOR, L8 TRAIL and, from G5c, L1 to L5 in shadow) and `horizon/inputs.jsonl`; `horizon_replay.py` rebuilds every cut from the journal, alone or `--concurrent`, and runs D-62's steps 1 and 2 (D-155 to D-163). Nothing in `horizon/` reaches an agent: the journals and prompts are main's. `summary.json` `horizon` has FOCUS's shadow wakes against the live triggers and the cost per update. `--foreground robot_wheeled` makes one SB-14 body model-driven (D-62 step 3). The layer viewer draws the lanes.

**The G5b review fixes (D-165 to D-170).** Every run's `summary.json` has `integrity`: per agent the packets the world delivered against those received, HORIZON errors and sidecar handler errors; an INVALID run makes `run_scenario.py` exit non-zero and `ab_runs.py` exit 1. A participant script owns the input: touching the keyboard or mouse in its window is a takeover (journaled; the input is invalid). A script step with `when` is said on evidence or journaled NO_OPPORTUNITY (INCONCLUSIVE). `horizon.cost` reports the CPU clock and the elapsed time apart (`cpu_status` INCONCLUSIVE when the clock cannot resolve, as on Windows). The review's probes run as handed over:

```bash
uv run python docs/gates/G5b_review/G5b_Anchor_Probe.py
uv run python docs/gates/G5b_review/G5b_Continuity_Order_Probe.py
"$GODOT_BIN" --headless --path godot_app --fixed-fps 60 --script "$PWD/docs/gates/G5b_review/G5b_Participant_Probe.gd"
```

**G5 sprint 2a (D-171 to D-176).** A reviewer runs a whole checklist with one command, and gets a package to send:

```bash
uv run python tools/review_run.py docs/gates/G5_S2A_CHECKLIST.yaml --dry-run      # preconditions only
uv run python tools/review_run.py docs/gates/G5_S2A_CHECKLIST.yaml                # every AUTO item
uv run python tools/review_run.py docs/gates/G5_S2A_CHECKLIST.yaml --allow-load   # GPU busy: timing PROVISIONAL
```

Each item ends PASS, FAIL, INCONCLUSIVE, BLOCKED (with the precondition that failed) or NOT RUN; `review/` (git-ignored) holds `results.json`, `REVIEW.md` and `review_package.zip`, which carries counts, codes and timings, never prompts, speech or track ids. Every run now ends with the world draining the link (`link.end`), and `summary.json` `integrity` reports expected coverage and each agent's packet age at receipt. The guided escort is `SB12_ESCORT_GUIDED` with `sb12_escort_guided.jsonl`; the natural one is `SB12_HUMAN_VISITOR` with `sb12_escort_natural.jsonl`.


```bash
uv run python tools/run_scenario.py SB12_HUMAN_VISITOR --seat participant --as visitor_x --model fake --senses a0 --continuity partner --participant-script godot_app/tests/fixtures/participant/sb12_follow_over_here.jsonl
```

`--continuity partner` (A0 only) keeps an established partner's words for a short while; `off` is the control (D-164). `sidecar/continuity.jsonl` says why each line was kept or not.

### Repeat the determinism checks under CPU load

```bash
uv run python tools/godot_check.py --filter determinis --repeat 5 --cpu-load 4
```

CI runs this on every push (D-47).

### After editing a map, body, expression or scenario file

Godot reads JSON copies of `configs/maps/`, `configs/bodies/`, `configs/expressions/` and a world-only view of `configs/scenarios/` (D-30, D-48). Body files follow body contract 2.0 (D-37); `tools/validate_configs.py` explains any problem, including contradictions such as a gesture that needs an arm on a body without one. After changing one of those YAML files, refresh the copies and commit both:

```bash
uv run python tools/export_godot_data.py
```

`tools/check.py` fails with a clear message if you forget.

### Screenshots in a cloud session (no GPU)

Render under a virtual display with the Compatibility renderer:

```bash
xvfb-run -a -s "-screen 0 1600x900x24" .tools/godot/Godot_v4.7.2-stable_linux.x86_64 --path godot_app --rendering-method gl_compatibility --rendering-driver opengl3 --fixed-fps 60 --resolution 1600x900 res://dev/capture.tscn -- --out=$PWD/docs/gates/G1_screenshots
```

The Beacon (G3a) has its own capture scene:

```bash
xvfb-run -a -s "-screen 0 1600x900x24" .tools/godot/Godot_v4.7.2-stable_linux.x86_64 --path godot_app --rendering-method gl_compatibility --rendering-driver opengl3 --fixed-fps 60 --resolution 1600x900 res://dev/beacon_capture.tscn -- --out=$PWD/docs/gates/G3a_screenshots
```

Rig step A (D-56): every gesture, the four robots side by side at the gesture's peak, plus gaze:

```bash
xvfb-run -a -s "-screen 0 1600x900x24" .tools/godot/Godot_v4.7.2-stable_linux.x86_64 --path godot_app --rendering-method gl_compatibility --rendering-driver opengl3 --fixed-fps 60 --resolution 1600x900 res://dev/gesture_capture.tscn -- --out=$PWD/docs/gates/RIG_A_screenshots
```

## Real models (G3b, D-57)

Everything runs on 127.0.0.1. Nothing downloads without your "yes". Owner steps: [gates/G3b_OWNER_CHECKLIST.md](gates/G3b_OWNER_CHECKLIST.md).

```bash
uv run python tools/install_llama.py --check            # pinned llama.cpp b12443, NVIDIA driver check
uv run python tools/install_llama.py --record-hashes    # Windows: CUDA 12 build (compare the checksums once)
uv run python tools/install_llama.py --from-source      # Linux / cloud: static CPU build of the pinned commit
uv run python tools/models.py scan <folder>             # register .gguf files in place (models/registry.local.yaml)
uv run python tools/models.py plan                      # core set: found, missing, download size
uv run python tools/models.py download F3 N1            # only what you name; SHA-256 checked
uv run python tools/run_scenario.py SB04_POLITE_BID --model llama          # configs/inference.yaml
uv run python tools/run_scenario.py SB04_POLITE_BID --model llama:F3       # another catalog model
uv run python tools/run_scenario.py SB04_POLITE_BID --model llama --npc-model none   # NPCs on templates (Option B)
uv run python tools/bakeoff.py offline                  # bake-off on bakeoff/prompts_v3.jsonl (D-58 to D-60)
uv run python tools/bakeoff.py live --models F3 F1 --npc-model N3   # Option C: Robot R under NPC load, promotions, VRAM
```

**Measurements (G3d, D-69, D-70):**

```bash
uv run python tools/run_scenario.py SB04_POLITE_BID --mode live --model llama --watch --resolution 1920x1080 --render-preset v0
uv run python tools/run_scenario.py SB06_LONG_WAIT --no-pulse
uv run python tools/compare_runs.py runs/<run A> runs/<run B>
uv run python tools/bakeoff.py live --models F3 --npc-model N3 --modes LIVE LIVE_RENDERED --resolution 1920x1080
uv run python tools/soak.py
```

A rendered run (`--watch`) records frame times and peak VRAM in `summary.json` (`render`); every run has a per-agent `report` (offered vs accepted actions, response latency, timeouts, fallbacks, model calls, glances, FN-1). `compare_runs.py` prints two or more runs side by side. `soak.py` runs SB-09 (21 simulated minutes) and writes `soak_summary.json`. Summaries hold counts only; run folders hold raw prompts and memories and stay under the git-ignored `runs/` and `results/`. `tools/check.py` runs its scenario runs side by side (`RANGE_CHECK_JOBS=N` to change how many at once, D-68).

**The new LEAN default (G3h, D-110 to D-114):**

```bash
uv run python tools/bakeoff.py offline --models F3 F1 --kv q8_0 --set bakeoff/prompts_v4.jsonl --focal-answer LEAN
uv run python tools/bakeoff.py live --models F3 --npc-model N3 --modes LIVE LIVE_LOAD --focal-answer LEAN
uv run python tools/bakeoff.py build-set
```

Under LEAN, Robot R's prompts and answers name people by handle (P1, P2, ...; mapped back to the anonymous ids before anything leaves) and leave out defaults (SPEAK's channel when LOCAL, ids that would be null). An activity that breaks a rule is dropped and the actions kept (`activity_dropped` on the model call, `ACTIVITY_DROPPED` in the pulse log); decisions held by FN-1 are counted apart. `build-set` writes `bakeoff/prompts_v4.jsonl` (Robot R as LEAN sends it, the pulse on); prompts_v4 runs with `--focal-answer LEAN` only. The target table judges LIVE and reports LIVE_LOAD as a stress test.

**Lean answers (G3g, D-84 to D-89):**

```bash
uv run python tools/bakeoff.py tokens --models F3 F1
uv run python tools/bakeoff.py offline --models F3 F1 --kv q8_0 --focal-answer LEAN --activity on
uv run python tools/bakeoff.py live --models F3 --npc-model N3 --modes LIVE LIVE_LOAD --focal-answer LEAN --gpu-guard on --npc-cap 1 --guard-hold DECISIONS
uv run python tools/soak.py --model llama --mode live --focal-answer LEAN
```

`tokens` sends Robot R's prompts with and without `maxLength` in the grammar and counts the generated tokens per field (`--answer SHORT` for the limit that binds); it writes `results/bakeoff/tokens.md`. `--focal-answer LEAN` drops `reason_summary`, offers a compact activity and keeps text limits out of the grammar; `--activity on` offers the offline prompts an activity as a live run does. A cut-off answer whose actions are complete is used (salvage, on by default; `--no-salvage` to compare). `--guard-hold DECISIONS` lets NPC calls run during Robot R's pulse reviews. Every run's `summary.json` records the GPU memory other programs held before the servers started (`vram_hygiene`); see [OWNER_SETUP_WINDOWS.md](OWNER_SETUP_WINDOWS.md) "GPU memory".

**Robot R on time under load (G3f, D-75 to D-83):**

```bash
uv run python tools/bakeoff.py diagnose
uv run python tools/bakeoff.py live --models F3 --npc-model N3 --modes LIVE LIVE_LOAD --focal-layout SYSTEM_PREFIX --focal-answer SHORT --gpu-guard on
uv run python tools/run_scenario.py SB04_POLITE_BID --mode live --model fake-gpu --npc-load 3 --gpu-guard on
uv run python tools/contention_sim.py
uv run python tools/run_scenario.py SB10_GLANCE_WHILE_WALKING --watch
```

`diagnose` breaks Robot R's calls in existing bake-off run folders down by outcome and cost (folders the pre-G3f harness reused are split run by run). The live and offline bake-off take three named conditions: `--focal-layout SYSTEM_PREFIX` (Robot R's persona prefix as a system message), `--focal-answer SHORT` (shorter reason and speech), `--gpu-guard on [--npc-cap N]` (the NPC server holds new calls while a Robot R call is in flight); defaults are in `configs/inference.yaml` (`focal`, `gpu_guard`). `--model fake-gpu` runs Robot R (F3 speeds) and NPCs (N3) on a simulated shared GPU; `contention_sim.py` runs the condition matrix on it faster than real time: a model of the mechanism, not a measurement. SB-10 shows a glance while walking. `--model fake-talkative[:MS]` (G4b, D-107) is the Demo policy with each spoken line lengthened to about F3's length and MS ms per call (default 1500): it reproduces live presence gaps without a GPU (`--mode live`).

**Presence and expression (G3e, D-72 to D-74):** `uv run python tools/run_scenario.py SB06_LONG_WAIT --watch --presence subtle` (or `default`, `performative`, or a number from 0 to 1) sets the presence dial for every robot. The humanoids' head is world state now: they glance with the head while walking, and their sight cone follows it.

**The pulse (G3c-2, D-61):** SB-06, SB-07 and SB-08 run the pulse protocol (robots that stay visibly present between decisions): `uv run python tools/run_scenario.py SB06_LONG_WAIT --watch`. It is on whenever a scenario asks for it or a model drives Robot R; `--pulse on|off` overrides. A run folder adds `pulse.jsonl` and a `pulse` section in `summary.json`; settings are in `configs/pulse.yaml`. LIVE runs now run in real time (one SB-04 is 90 s).

**Two servers (G3c-1, D-59):** `--model llama` starts Robot R's server and the NPC server from `configs/inference.yaml` (Option C). Visitors promoted to C1/C2 decide through the NPC model; `--npc-model` chooses it (`auto` follows `--model`; `none` keeps the templates; `fake` and `replay:` drive NPCs without a model). If the NPC server cannot start or would not fit the VRAM budget, the run uses one server (Option B) and says why. A run folder adds `inference_events.jsonl`, `promotions.jsonl` and `slot_snapshots/`.

`--model llama-attach:PORT` uses a llama-server you started yourself (key in `RANGE_LLAMA_API_KEY`). Tests never need a model: `range_service/agents/standin.py` plays the server.

## Smaller commands

Check only the content files (useful after editing a YAML file):

```bash
uv run python tools/validate_configs.py
```

Run only the tests, or one test file:

```bash
uv run pytest
```

```bash
uv run pytest tests/test_delta.py -v
```

Run the checks on a specific Python version (uv downloads it if needed):

```bash
uv run --python 3.12 python tools/check.py
```

## Adding or changing a dependency

Dependencies are kept minimal (`jsonschema`, `pyyaml`, `pytest`). If one is truly needed, add it with uv so the lockfile updates, and commit both files:

```bash
uv add <package>
```

## Speech in progress (offline, D-205 to D-207)

No model, no Godot and no sound needed.

```
uv run python tools/speech_timeline.py latest --words --html timeline.html      # what Robot R heard and did in a run you have
uv run python tools/speech_replay.py                                            # the scripted cases of a robot stopping itself
uv run python tools/speech_replay.py --replay --html replay.html                # a short conversation as a page that plays
uv run python tools/gc01_report.py                                              # words as they are said against words in batches
uv run python tools/gc01_report.py --first-difference --html gc01.html          # the two side by side
```

A page made from a run with `--words` holds what was said in it: keep it on your own PC.
