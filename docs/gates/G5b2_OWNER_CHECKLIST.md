# G5b review fixes: owner checklist

**Gate:** G5 sprint 1, the fixes the independent Windows review asked for ([G5b_review/G5b_INDEPENDENT_REVIEW.md](G5b_review/G5b_INDEPENDENT_REVIEW.md); [G5_PLAN.md](G5_PLAN.md) "G5b review fixes"). **Decisions:** D-165 to D-170, all PROPOSED. D-137 to D-164 stay PROPOSED. This checklist replaces [G5b_OWNER_CHECKLIST.md](G5b_OWNER_CHECKLIST.md) steps 3a and 3c, whose results the review showed could not be trusted.
**Reviewed SHA:** `acf6e60` (the last code commit of the fixes; main after this PR's merge contains it).

**What is new, and what is not:**
- **ANCHOR no longer raises on a target-only move (FN-16).** A passive observer's error is recorded, stops that observer only, and makes the run INVALID (D-165). A run whose agents lost traffic, or whose sidecar handler failed, is INVALID, and `ab_runs.py` exits 1 on it.
- **A participant script owns the input (FN-17, D-166).** Idle keys no longer cancel its walks in a window; real input takes over, is journaled and makes the input invalid.
- **The escort cue is said on evidence (D-167):** when Robot R has made progress, is still moving and you are behind it; otherwise NO_OPPORTUNITY, which is INCONCLUSIVE, never a pass. The old fixed-time fixture stays as the control.
- **Continuity no longer depends on the order of simultaneous voices (FN-18, D-168).**
- **Reports:** cap hits split by outcome, fallback share per decision (D-169); HORIZON's cost with both clocks and the CPU clock named, INCONCLUSIVE when it cannot resolve (D-170); the layer viewer says how old its HORIZON snapshot is.
- **Defaults are unchanged:** senses AO, tracks drop, the GPU guard off, Robot R's answer cap 200, continuity off. Every scenario journal is the same as main's.

Mark every item **PASS**, **FAIL**, **INCONCLUSIVE** (the input or a precondition did not happen: say which) or **NOT RUN**.

> **Where to type:** only the `powershell` blocks go in PowerShell. Every run here is scripted or replayed; none needs you to type in the Godot window. **Do not touch the keyboard or mouse in a scripted run's window:** that is now a takeover and makes the run's input invalid.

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
git merge-base --is-ancestor acf6e60 HEAD; echo $LASTEXITCODE
```

- [ ] The last line prints `0`: main contains the reviewed SHA. Note the short SHA `rev-parse` printed.

```powershell
uv sync --locked
```

```powershell
nvidia-smi --query-gpu=memory.used,memory.free --format=csv
```

- [ ] Note used and free MiB with nothing of RANGE running. If more than 1 GB is used, close what holds it first, or mark step 4 "under load".

## 2. Deterministic checks

```powershell
uv run python tools/check.py --require-godot
```

- [ ] Exit code 0. Note the Python count (passed, skipped) and the Godot test count. The lines `PASS  review probe G5b_Participant_Probe.gd (headless)` and `(windowed)` both appear (on Windows there is no `DISPLAY` variable, so only headless runs here: the windowed run is the next item).

The review's three probes, as handed over (each exits 3 on its defect; all three did on main `8fc358e`):

```powershell
uv run python docs\gates\G5b_review\G5b_Anchor_Probe.py; echo $LASTEXITCODE
```

```powershell
uv run python docs\gates\G5b_review\G5b_Continuity_Order_Probe.py; echo $LASTEXITCODE
```

```powershell
& $env:GODOT_BIN --headless --path godot_app --fixed-fps 60 --script (Resolve-Path docs\gates\G5b_review\G5b_Participant_Probe.gd); echo $LASTEXITCODE
```

```powershell
& $env:GODOT_BIN --path godot_app --fixed-fps 60 --resolution 640x360 --script (Resolve-Path docs\gates\G5b_review\G5b_Participant_Probe.gd); echo $LASTEXITCODE
```

- [ ] All four print `0`. The last one opens a small window: do not touch it. Both participant runs move the same distance.

## 3. The SB-12 escort, scripted (F3 + N3)

The control first: the fixed-time fixture (the line at 10 s whatever Robot R is doing). Then the escort with the evidence cue, AO, A0, and A0 with continuity.

```powershell
uv run python tools/run_scenario.py SB12_HUMAN_VISITOR --seat participant --as visitor_x --watch --model llama --senses a0 --participant-script godot_app\tests\fixtures\participant\sb12_over_here_fixed_time.jsonl
```

```powershell
uv run python tools/run_scenario.py SB12_HUMAN_VISITOR --seat participant --as visitor_x --watch --model llama --participant-script godot_app\tests\fixtures\participant\sb12_follow_over_here.jsonl
```

```powershell
uv run python tools/run_scenario.py SB12_HUMAN_VISITOR --seat participant --as visitor_x --watch --model llama --senses a0 --participant-script godot_app\tests\fixtures\participant\sb12_follow_over_here.jsonl
```

```powershell
uv run python tools/run_scenario.py SB12_HUMAN_VISITOR --seat participant --as visitor_x --watch --model llama --senses a0 --continuity partner --participant-script godot_app\tests\fixtures\participant\sb12_follow_over_here.jsonl
```

```powershell
uv run python -c "import json; from range_service.eval.run_paths import resolve_run; [print(n, '| run', 'VALID' if s['integrity']['valid'] else 'INVALID ' + str(s['integrity']['problems'][:2]), '| input', 'valid' if st['valid'] else 'INVALID: ' + str(st['reason']), '| holds', len(st.get('holds') or []), '| unplanned', len(st.get('unplanned') or []), '| takeover', st.get('takeover_ms'), '| scenario', st['scenario']['status'], '| prompts with the line:', sum('over here' in json.loads(x)['prompt'].lower() for x in open(d / 'sidecar' / 'prompts.jsonl', encoding='utf-8') if x.strip() and json.loads(x)['decision_id'].startswith('dec_robot_r_')), '| in memory:', 'over here' in open(d / 'sidecar' / 'agent_memory.json', encoding='utf-8').read().lower(), '| continuity:', s.get('continuity')) for n, d in (('control', resolve_run('latest-3')), ('escort AO', resolve_run('latest-2')), ('escort A0', resolve_run('latest-1')), ('escort A0 partner', resolve_run('latest'))) for s in [json.load(open(d / 'summary.json'))] for st in [s['participant']['stimuli']]]"
```

- [ ] Every row says `run VALID`, `unplanned 0` and `takeover None`. A row with `run INVALID` is INCONCLUSIVE whatever else it says: write down the reason it printed.
- [ ] The control: `input valid`, `scenario NOT RUN` (it has no cue) and the line in exactly **1** Robot R prompt.
- [ ] Each escort row is one of two outcomes, never a FAIL: `input valid` with `scenario PASS` (the cue was said behind a moving Robot R), or `input INVALID: say at 6.0 s: INCONCLUSIVE (its moment never came ...)` with `scenario INCONCLUSIVE` and the line in 0 prompts (Robot R never led within 30 s: it is the model's timing, not a fault). Any other INVALID reason: write it down.
- [ ] Where the scenario PASSed: AO has the line in **0** prompts (AO places no broadcast from behind, as on main); A0 off has it in exactly **1**; A0 partner has it in exactly **1** (a rear voice is not the partner's placed track while Robot R faces away, so it is not kept). All: never in memory. Note the partner row's continuity counts.

## 4. Timing under the corrected integrity check (no default change)

Free GPU memory first (step 1). New batch names: the review's batches lost traffic that the old tool did not catch.

```powershell
uv run python tools/ab_runs.py --arms default --runs 3 --batch g5b2_standalone
```

```powershell
uv run python tools/ab_runs.py --arms default tail --runs 3 --batch g5b2_pairs
```

- [ ] Both batches exit 0. A batch that exits 1 names the INVALID run and why (lost packets, an observer error, a handler error): send that table; the batch is INCONCLUSIVE, never a result.
- [ ] Note each D-87 row (p95 below 4000 ms, fallback decisions at most 10% of eligible decisions): MET, NOT MET or BORDERLINE. Keep the two tables apart.
- [ ] From the big table: the new column "Cut outcomes: intact / salvaged / invalid / other", what the cut answers lost (WHOLE_ANSWER now only when the decision fell back), timeouts, fallbacks.

```powershell
uv run python -c "import json; from range_service.eval.run_paths import resolve_run; s = json.load(open(resolve_run('latest') / 'summary.json')); [print(a, c['cpu_status'], c['cpu_clock']['implementation'], 'cpu p95', c['p95_us'], 'elapsed p95', c['wall_p95_us'], c.get('cpu_reason', '')) for a, c in s['horizon']['cost'].items()]"
```

- [ ] Note each line. On Windows the CPU clock is expected to read `INCONCLUSIVE` (`GetThreadTimes()`, a 15.625 ms tick); the elapsed p95 is then the number to note (the review's offline wall p95 was 6 to 61 us).

## 5. A look: the layer viewer's snapshot age

```powershell
uv run python tools/run_scenario.py SB06_LONG_WAIT --watch --viewer open --model fake --mode live
```

- [ ] The L0 Anchor lane says "decision at N s, shown M s old", and M grows between Robot R's decisions (while Y and Z talk for minutes, the lanes show the last decision's snapshot, not a live one).

## 6. What to send back

Counts and timings only: the item marks, the short SHA, the check counts, the four probe exit codes, the step 3 lines (without the words), the two `ab_runs.py` tables, the step 4 cost lines, and what you saw in step 5. Run folders, prompts, transcripts and `horizon/` hold words and track ids: keep them local.
