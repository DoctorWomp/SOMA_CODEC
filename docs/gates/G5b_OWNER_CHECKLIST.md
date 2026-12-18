# G5b owner checklist: the procedure, the ramp approach, ANCHOR and TRAIL, the lanes in shadow, continuity, timing

**Gate:** G5 sprint 1: G5b and G5c ([G5_PLAN.md](G5_PLAN.md) "G5b and G5c results"). **Decisions:** D-150 to D-164, all PROPOSED. D-137 to D-149 stay PROPOSED.
**Reviewed SHA:** `d4eff98` (the sprint's last code commit; main after this PR's merge contains it).

**What is new, and what is not:**
- **The test procedure (Part 0):** runs import the Godot project when it is stale (D-150); `ab_runs.py` names its runs and fails when an arm is incomplete (D-151); a scripted run says whether its input happened (D-152).
- **The ramp approach (Part A, FN-14):** a standing person near the path no longer stalls Robot R; an occupied entrance still waits and blocks (D-153); `links_used` lists a crossing once (D-154).
- **HORIZON L0 ANCHOR and L8 TRAIL, passive; L1 to L5 in shadow (Parts B and C):** recorded at every decision, replayable, drawn in the layer viewer. **They change nothing Robot R does.**
- **Continuity (Part D):** `--continuity partner` on A0, opt-in (D-164).
- **Defaults are unchanged:** senses AO, tracks drop, the GPU guard off, Robot R's answer cap 200. With the defaults every scenario journal is main's, byte for byte, except SB-06 (the ramp repair: Visitor Z walks round Robot R, G5_PLAN).

Mark every item **PASS**, **FAIL**, **INCONCLUSIVE** (the input or a precondition did not happen: say which) or **NOT RUN**. A missing stimulus is INCONCLUSIVE, never a FAIL.

> **Where to type:** only the `powershell` blocks go in PowerShell. Every run here is scripted or replayed; none needs you to type in the Godot window.

## 1. Preflight

```powershell
cd G:\SOMA_CODEC
```

```powershell
git checkout main
```

```powershell
git pull
```

```powershell
git rev-parse --short HEAD
```

```powershell
git merge-base --is-ancestor d4eff98 HEAD; echo $LASTEXITCODE
```

- [ ] The last line prints `0`: main contains the reviewed SHA. Note the short SHA `rev-parse` printed.

```powershell
uv sync --locked
```

```powershell
uv run python tools/godot_check.py --filter test_project_settings
```

- [ ] It prints `project imported with no errors` and `GDScript files compiled with no errors or warnings` (the import; every run also imports by itself when needed, D-150).

```powershell
nvidia-smi --query-gpu=memory.used,memory.free --format=csv
```

- [ ] Note used and free MiB with nothing of RANGE running. If more than 1 GB is used, close what holds it first ([OWNER_SETUP_WINDOWS.md](../OWNER_SETUP_WINDOWS.md) "Find what holds GPU memory").
- [ ] Expected arms: the default (AO, drop, guard off, cap 200), `--senses a0`, `--continuity partner`, `--foreground AVATAR`, and the `tail` arm in step 5. Nothing else.

## 2. Deterministic checks

```powershell
uv run python tools/check.py --require-godot
```

- [ ] Exit code 0. Note the Python count (passed, skipped), the Godot test count, and the scenario lines `PASS  G5a:`, `PASS  G5b:` and `PASS  G5c:`.

```powershell
uv run python tools/ramp_cases.py
```

- [ ] The last line is `RAMP_CASES_DONE cases=27 flagged=0 repair=true`; no row has a contact tick.

```powershell
uv run python tools/ramp_cases.py --no-repair
```

- [ ] `flagged=7`: main's behaviour, the stall the review found (X_only, both, X_left_0.5, X_near_mouth, X_repeat, north_corner, down_past_foot_corner).

The review's own probe, direct and via (it exited 3 with 5 flagged on main):

```powershell
& $env:GODOT_BIN --headless --path godot_app --fixed-fps 60 --script (Resolve-Path docs\gates\G5a_review\G5a_Ramp_Probe.gd)
```

```powershell
& $env:GODOT_BIN --headless --path godot_app --fixed-fps 60 --script (Resolve-Path docs\gates\G5a_review\G5a_Ramp_Probe.gd) -- --via
```

- [ ] Both print `RAMP_AUDIT_DONE cases=11 flagged=0`; `echo $LASTEXITCODE` gives 0 after each.

D-62 steps 1 and 2 on your PC (stepped, no model):

```powershell
uv run python tools/run_scenario.py SB14_THREE_OBSERVERS
```

```powershell
uv run python tools/horizon_replay.py latest --parity --perturb robot_quadruped --fixture tests\fixtures\horizon\sb14_three_observers.yaml
```

- [ ] Three `PASS` lines: the replay, the parity (alone and together identical; only the quadruped's own snapshots changed), and the fixture (legged never sees the visitor; wheeled and quadruped do; only the quadruped places the last line).

## 3. Local model trials (F3 + N3)

**3a. The SB-12 escort, scripted, A0 without and with continuity.** The script asks Robot R for the chairs, follows it, and from behind says "Sorry, wait, I'm over here" (`sb12_follow_over_here.jsonl`).

```powershell
uv run python tools/run_scenario.py SB12_HUMAN_VISITOR --seat participant --as visitor_x --watch --model llama --senses a0 --participant-script godot_app\tests\fixtures\participant\sb12_follow_over_here.jsonl
```

```powershell
uv run python tools/run_scenario.py SB12_HUMAN_VISITOR --seat participant --as visitor_x --watch --model llama --senses a0 --continuity partner --participant-script godot_app\tests\fixtures\participant\sb12_follow_over_here.jsonl
```

```powershell
uv run python -c "import json; from range_service.eval.run_paths import resolve_run; [print(n, d.name, json.load(open(d / 'summary.json'))['participant']['stimuli']['counts'], 'valid' if json.load(open(d / 'summary.json'))['participant']['stimuli']['valid'] else 'INVALID', '| prompts with the line:', sum('over here' in json.loads(x)['prompt'].lower() for x in open(d / 'sidecar' / 'prompts.jsonl', encoding='utf-8') if x.strip() and json.loads(x)['decision_id'].startswith('dec_robot_r_')), '| in memory:', 'over here' in open(d / 'sidecar' / 'agent_memory.json', encoding='utf-8').read().lower(), '| continuity:', json.load(open(d / 'summary.json')).get('continuity')) for n, d in (('off', resolve_run('latest-1')), ('partner', resolve_run('latest')))]"
```

- [ ] Both runs print `valid` (the input happened). If either says INVALID, both items below are INCONCLUSIVE: write down the reason it printed.
- [ ] Both: the line is in exactly **1** Robot R prompt and never in memory.
- [ ] With `partner`: note the continuity counts (KEEP, NOT_KEPT, CLEARED). Whether Robot R was actually leading when the line came is the model's timing: if it was not, say so (INCONCLUSIVE for "behind while leading").

**3b. D-62 step 3: rendered LIVE, the foreground role rotated.** One run per body, each about 25 s:

```powershell
uv run python tools/run_scenario.py SB14_THREE_OBSERVERS --mode live --watch --resolution 1920x1080 --render-preset v0 --model llama --foreground robot_legged
```

```powershell
uv run python tools/run_scenario.py SB14_THREE_OBSERVERS --mode live --watch --resolution 1920x1080 --render-preset v0 --model llama --foreground robot_wheeled
```

```powershell
uv run python tools/run_scenario.py SB14_THREE_OBSERVERS --mode live --watch --resolution 1920x1080 --render-preset v0 --model llama --foreground robot_quadruped
```

```powershell
uv run python -c "import json; from range_service.eval.run_paths import resolve_run; [print(d.name, '| shadow FOCUS', {a: (v['decisions'], v['agreed'], v['missed'], v['extra']) for a, v in s['horizon']['shadow_focus'].items()}, '| update p95 us', {a: v['p95_us'] for a, v in s['horizon']['cost'].items()}, '| response p95 ms', {a: r['response_latency_ms']['p95'] for a, r in s['report'].items()}, '| frames p95', (s['render']['frames'] or {}).get('p95_ms'), '| max packet gap ms', {a: max([b - x for x, b in zip(t, t[1:])] or [None]) for a in s['horizon']['cost'] for t in [[json.loads(l)['t'] for l in open(d / 'horizon' / 'inputs.jsonl') if json.loads(l)['agent_id'] == a and json.loads(l)['k'] == 'P']]}) for d in (resolve_run('latest-2'), resolve_run('latest-1'), resolve_run('latest')) for s in [json.load(open(d / 'summary.json'))]]"
```

```powershell
uv run python tools/horizon_replay.py latest --parity --perturb robot_wheeled
```

- [ ] Each run ends `OK`. Note per run: shadow FOCUS (decisions, agreed, missed, not followed) per observer, the update p95 (limit 1000 us), response p95, frame p95, and the largest packet gap per observer (100 ms expected).
- [ ] The replay and parity lines both `PASS` on the last run. (The fixture's expectations are for the stepped run only: in LIVE the bodies turn and talk on their own.)

**3c. Part E: timing, no default change.** Free GPU memory first (step 1). Two separate batches; each prints its run ids before it starts and exits 1 if any run failed:

```powershell
uv run python tools/ab_runs.py --arms default --runs 3 --batch g5b_standalone
```

```powershell
uv run python tools/ab_runs.py --arms default tail --runs 3 --batch g5b_pairs
```

- [ ] Both batches complete (no INCOMPLETE line, exit 0). An incomplete batch is INCONCLUSIVE: send its "Runs of batch" table.
- [ ] Note each D-87 row (p95 below 4000 ms and fallback decisions at most 10%): MET, NOT MET or BORDERLINE. The standalone batch is the baseline; the pairs batch compares `default` and `tail`. Keep the two tables apart.
- [ ] Any BORDERLINE row: run that batch again under a new name (`--batch g5b_pairs_2`) before anyone proposes a default change.
- [ ] From the big table: timeouts, cut at the cap (salvaged), what the cut answers lost, fallbacks, NPC timeouts and p95, free MiB after start and VRAM warnings.

## 4. A look: the layer viewer's new lanes near a group

```powershell
uv run python tools/run_scenario.py SB06_LONG_WAIT --watch --viewer open --model fake --mode live
```

Robot R waits while Visitors Y and Z talk beside it; at about 3 minutes Z walks out past them.
- [ ] The layer viewer on Robot R shows L0 Anchor, L1 Halo, L2 Echo, L3 Wake, L4 Focus, L5 Contour and L8 Trail filled in, labelled passive or shadow; L6 Prism and L7 Haze say "not built (G5)".
- [ ] L5 Contour says a group of 2 with Robot R a bystander while Y and Z talk.
- [ ] L4 Focus shows "shadow: ... · live: ..." at each decision. Note anything that looks wrong.

## 5. What to send back

Counts and timings only: the item marks, the short SHA, the check counts, the three ramp lines, the 3a lines (without the words), the 3b lines, the two `ab_runs.py` tables, and what you saw in step 4. Run folders, prompts, transcripts and `horizon/` hold words and track ids: keep them local.
