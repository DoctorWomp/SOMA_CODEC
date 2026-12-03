# G4d owner checklist: the ramp (FN-13) and Robot R on time with two model-driven NPCs

**Gate:** G4d ([G4_PLAN.md](G4_PLAN.md) "G4d plan" and "G4d results"). **Decisions:** D-130 to D-135 (PROPOSED).
**What is new:** a goal on the ramp or the stairs resolves to a point the body can reach (D-130); a body on the ramp finishes it by an end and keeps to its lane (D-131); the ramp has side curbs (D-132); every body has a step-down limit the world enforces (D-133); a stuck body re-plans once, then stops and says so (D-134); `bakeoff.py diagnose latest` and `tools/ab_runs.py` for Robot R's timing (D-135).

**Journals:** every scenario's journal is the same as on main except SB-06 (G4_PLAN "G4d results": its scripted visitor's goal was inside the ramp's footprint).

Everything below is on your PC. Close what holds GPU memory first (OWNER_SETUP_WINDOWS.md "GPU memory").

> **Where to type:** only the `powershell` blocks go in PowerShell. What you say as Visitor X goes in the **speech log's chat line inside the Godot window** (press Enter to get there). Nothing below needs a folder name: `latest` and `latest-N` find the runs.

## 1. Update and check

```powershell
cd G:\SOMA_CODEC
```

```powershell
git fetch origin && git checkout claude/happy-einstein-qhaxez && git pull
```

```powershell
uv sync --locked
```

```powershell
uv run python tools/check.py
```

Expected: everything passes, including six new Godot lines: `test_fn13_beside_the_ramp_never_stays_stuck_d130`, `test_goal_in_a_link_footprint_resolves_d130`, `test_new_goal_mid_ramp_leaves_by_an_end_d131`, `test_escort_up_the_ramp_with_a_close_follower_d131`, `test_no_body_drops_beyond_its_step_down_d133`, `test_squeezed_body_replans_then_stops_d134`.

## 2. Led up the ramp (SB-12, F3 + N3, you are Visitor X)

```powershell
uv run python tools/run_scenario.py SB12_HUMAN_VISITOR --seat participant --as visitor_x --watch --model llama
```

In the Godot window, walk up to Robot R (W) and type in the chat line:

`Hi! Can you show me the demo platform, please?`

Follow it closely (stay half a step behind it, on one side). Then, when it is partway up the ramp, stop following: walk back down and stand beside the ramp's low end, and type:

`Sorry, wait, I'm over here.`

- [ ] The ramp has **two low grey curbs** along its sides.
- [ ] Robot R goes to the platform **by the ramp** (never the stairs) and says so if it says how.
- [ ] Robot R **never leaves the ramp over its side**: when it turns back to you it drives down to the ramp's foot first.
- [ ] Robot R **never keeps pushing into the ramp's side** for more than a few seconds. If it cannot get somewhere, it stops (that is D-134 working, not a fault).

```powershell
uv run python -c "from range_service.eval.run_paths import resolve_run; p = resolve_run('latest') / 'godot.log'; print(''.join(l for l in open(p, encoding='utf-8', errors='replace') if 'STUCK' in l or 'BLOCKED' in l) or 'no STUCK or BLOCKED line')"
```

- [ ] No `STUCK` line, or a `STUCK` line followed by a `BLOCKED` line (it stopped). Send any lines it prints.

```powershell
uv run python tools/transcript.py latest
```

- [ ] Read what Robot R said about the way up: a wheeled robot should not offer the stairs. Write down any line that does (that is HS-22, for G5).

## 3. The platform's edge (you are Visitor X again)

```powershell
uv run python tools/run_scenario.py SB12_HUMAN_VISITOR --seat participant --as visitor_x --watch --model llama
```

Walk up the ramp onto the platform, then walk (W) straight at the platform's edge, at a place with no ramp or stairs (its far side, or its long side facing the hall). Try backing off it too (S), and sidestepping off it (A, D).

- [ ] **You never drop off the edge.** Each key press asks the world to walk 1.5 m ahead; a point on the floor below is reached the way the world allows, so your body either stops at the edge or walks along it to the ramp or the stairs and down them. It never steps off the 0.6 m edge, walking, backing or sidestepping.
- [ ] Walk down the ramp: it lets you down normally. Walk down the stairs: it lets you down normally.

## 4. Robot R on time: the A/B (about 10 minutes, the window opens six times)

```powershell
uv run python tools/ab_runs.py --runs 3
```

It runs SB-04 rendered (F3 + N3), the default and the GPU guard (cap 0, hold DECISIONS) in turn, three runs each, and prints one row per arm: Robot R's timeouts and their share (D-87's target: at most 10%), its p95, the NPCs' timeouts and p95 against their deadlines, and the GPU memory other programs held.

```powershell
uv run python tools/bakeoff.py diagnose --last 6
```

- [ ] Send the table `ab_runs.py` printed (it is also in `results\ab\`) and the summary table at the top of `diagnose` (it is also `results\bakeoff\diagnosis.md`). Both are counts and timings only.
- [ ] Note whether the VRAM warning ("below the 2048 MiB reserve") appeared, and what else was open on the GPU.

No default changes from this run: if the guard brings Robot R under 10% at an acceptable cost to the NPCs, it becomes a proposal for you to approve.

## 5. What to send back

- Whether Robot R ever left the ramp over its side or kept pushing into it (step 2), the `STUCK`/`BLOCKED` lines, and any line where it offered the stairs.
- Whether you ever dropped off the platform's edge, walking, backing or sidestepping (step 3), and whether being walked round to the ramp or stairs felt wrong.
- The `ab_runs.py` table and the `diagnose` summary (step 4).
- `summary.json` files are safe to share; run folders and transcripts hold the words said: keep them local unless you choose otherwise.
