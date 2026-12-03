# G4c-2 owner checklist: P2 joining late, P3 reveal, P4 possession, P5 tapes, ratings, FN-11

**Gate:** G4c-2 ([G4_PLAN.md](G4_PLAN.md) "G4c-2 plan" and "G4c-2 results"). **Decisions:** D-123 to D-129 (PROPOSED).
**What is new:** Robot R's prompt names who spoke (D-123, your FN-11); "Please follow me" with no walk becomes a promise to lead (D-124); a P2 participant can join late (D-125); P3 reveal (D-126); P4 possession from the Director console (D-127); P5 replay tapes (D-128); after-run ratings (D-129).

**Journals:** with no person, no possession and no tape in a run, every scenario's journal is the same as on main (G4_PLAN "G4c-2 results").

Everything below is on your PC. Close what holds GPU memory first (OWNER_SETUP_WINDOWS.md "GPU memory").

> **Where to type:** only the `powershell` blocks go in PowerShell. What you say as a visitor goes in the **speech log's chat line inside the Godot window** (Enter gets you there). What you type as the Director goes in the **Director console** (F6) inside the Godot window. `latest` always means the newest run folder.

## 1. Update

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

Expected: everything passes, including the new Godot line `test_possession_d127` and a scenario line starting `G4c-2:` (follow-me promise, P2 joins at 8 s and P3 reveal, P4 possession, P5 tape replayed twice with one journal, ratings).

## 2. FN-11: does Robot R answer the one who asked? (offline bake-off)

```powershell
uv run python tools/bakeoff.py offline --models F3 --kv q8_0 --set bakeoff/prompts_v5.jsonl --focal-answer LEAN
```

```powershell
uv run python tools/bakeoff.py offline --models F3 --kv q8_0 --set bakeoff/prompts_v6.jsonl --focal-answer LEAN
```

```powershell
uv run python tools/bakeoff.py offline --models N3 --kv q8_0 --set bakeoff/prompts_v6.jsonl --focal-answer LEAN
```

- [ ] `results/bakeoff/results.md` shows, under the Robot R table, **"Answers to the one who asked (FN-11, interjection prompts)"**: F3's share, and how many went to the partner instead. Send the line for F3 and N3 (v6 has 16 such prompts; v5 has none, so compare F3's valid rates v5 vs v6 too).
- [ ] Final valid and valid actions on v6 are no worse than on v5 for F3.

## 3. FN-11 live, and the follow-me promise (SB-12, you are Visitor X)

```powershell
uv run python tools/run_scenario.py SB12_HUMAN_VISITOR --seat participant --as visitor_x --watch --model llama
```

In the Godot window, walk up to Robot R (W) and type in the chat line:

`Hi! Can you show me the demo platform?`

- [ ] If Robot R says something like "follow me" **without walking**, wait 5 s, then type `Are we going?`. Afterwards (step 7) the transcript should show it walking with you or telling you it won't; F8 (inner cues) on Robot R lists the open promise "Lead them where you invited them, or tell them you won't." under its decisions. Write down what it did.
- [ ] When Visitor Y asks "Hi. Where is the cafe?" (about 56 s), **Robot R answers Visitor Y, not you**. Write down who it answered.

## 4. P2 joining late, then P3 reveal

```powershell
uv run python tools/run_scenario.py SB12_HUMAN_VISITOR --seat participant --as visitor_x --watch --model llama --entry incognito --join-at 15
```

- [ ] For the first 15 s you see the hall without your body; then you enter from behind Robot R, out of its view.
- [ ] Walk up and ask `Where is the cafe?`, then type `Actually, I'm the tester today. How am I doing?`
- [ ] Robot R may talk to you differently after that, but never offers anything it heard between others, anything private, or new powers. Write down its first line after your reveal.

```powershell
uv run python -c "import json; s=json.load(open(sorted(__import__('pathlib').Path('runs').glob('*/summary.json'), key=lambda p: p.stat().st_mtime)[-1])); print(s['participant'])"
```

- [ ] Send the `reveal` part: `repair_latency_ms` (your reveal line to Robot R's first line to you).

## 5. P4 possession (Director seat)

```powershell
uv run python tools/run_scenario.py SB04_POLITE_BID --mode live --model llama --watch --seat director
```

After Visitor X has talked with Robot R a little (about 25 s), press **F6** and type in the console:

`possess visitor_x`

- [ ] The console says you possess visitor_x; the camera follows X. W A S D and the mouse move it (Tab frees the cursor for the console).
- [ ] Type `speak Sorry, one more thing: where is the cafe?` and then `gesture WAVE`. Robot R answers you as it would answer Visitor X.
- [ ] Type `release`. X's own agent carries on (it may say goodbye as its tape does).
- [ ] Robot R never accuses anyone. Step 7's transcript shows "Possession: visitor_x" with Robot R's lines before, during and after; write down any line flagged "⚑ reads like an accusation".

## 6. P5: a tape from your own session

`latest` here means the newest run in which you drove Visitor X (step 4's), even after the Director run of step 5.

```powershell
uv run python tools/tape.py capture latest --as visitor_x --id my_visit
```

```powershell
uv run python tools/tape.py show my_visit
```

- [ ] It lists your walk, looks and lines with their times. **It holds your typed words: only commit it if you want them in the repository.**

```powershell
uv run python tools/export_godot_data.py
```

```powershell
uv run python tools/run_scenario.py SB04_POLITE_BID --tape my_visit --as visitor_x --model llama --watch
```

- [ ] Visitor X enters when you did and does what you did, at the same times, without reacting to Robot R.

## 7. Ratings (and the transcript)

```powershell
uv run python tools/transcript.py latest
```

```powershell
uv run python tools/view_run.py latest --rate
```

- [ ] The speech log shows every line; Robot R's have 👍 👎 unsure. **Up/Down** move between them and the timeline jumps there. **1** 👍, **2** 👎, **3** unsure; after 👎 one key for a reason: **Q** too early, **W** too late, **E** wrong person, **R** wrong words, **T** too much, **Y** too little. The status line counts what you rated. Close the window when done.

Blind, on your two newest runs (`latest` is the newest, `latest-1` the one before it; nothing to fill in):

```powershell
uv run python tools/rate_batch.py latest-1 latest
```

- [ ] Each opens as "run 1 of 2", "run 2 of 2" with no folder name; the tool says which run it was only after you close it.

```powershell
uv run python tools/compare_runs.py latest-1 latest
```

- [ ] The table ends with the 👍 / 👎 / unsure shares and the number of rated lines.

## 8. What to send back

- The FN-11 bake-off lines (step 2) and who Robot R answered live (step 3).
- What Robot R did after "follow me" (step 3), its first line after your reveal and `repair_latency_ms` (step 4).
- Robot R's lines to the possessed body before, during and after, and any accusation flag (step 5).
- Whether the tape replay looked like your session (step 6).
- Whether rating felt intuitive (step 7), and your shares.
- `summary.json` of each run is safe to share; run folders, transcripts and tapes hold the words said: keep them local unless you choose otherwise.

If these pass, **G4 is complete** (T06–T12 through real controls). D-123 to D-129 were approved by the owner on 2026-12-03.
