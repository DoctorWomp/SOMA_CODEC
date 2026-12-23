# Speech in progress: CT-0A, SPEECH-0 and GC-01

**Gate:** G5, offline development. **Status:** draft for review; nothing here is approved. **Build order:** Codex's *CT-0A + SPEECH-0 + GC-01* (23 December 2026). **Decisions:** D-205, D-206, D-207 (PROPOSED). **Findings:** FN-44, FN-45. **Review:** Codex, 2026-12-23 ([SPEECH0_review/](SPEECH0_review/SOMA_SPEECH0_Codex_Review.md)): changes requested; the corrections are §8.

> A robot must act before it knows how the moment ends, notice when it guessed wrong, and change course while it can still help.

**Owner's decision (2026-12-23):** after Enter, a visitor's typed line plays out at a natural speaking pace, and a key cuts it short. Typing stays private.

**Not in this draft:** the live world, packets, prompts, contracts, defaults, a model call, sound, or a verdict on any earlier result.

**Base:** main, an independent draft (the standing rule on stacked PRs); first built on `2903260`, now with #75 to #78 and #80 merged in. The 34 and 14 repair episodes are reproduced on #80's own head (§5).

## 1. The fault this starts from (FN-44)

The host gives a listener a line's **whole text with its first sound**. A robot can answer a question before it has been asked. Results that used these packets stand as they are, and each of them had this advantage: the PRISM readers, the repair arms and every live run.

## 2. CT-0A: the timeline

`uv run python tools/speech_timeline.py RUN [--observer robot_r] [--words] [--html FILE]`

One observer's packets, its own requests and their results, on one axis. Two labels keep an old recording honest:

- `LEGACY_FULL_TEXT`: when each word was heard is unknown.
- `HOST_ESTIMATE`: the end is 70 ms a character, not a measurement. On the oracle arm no end is delivered at all.

A stretch with no packets is shown as unknown, never as quiet. No word times are invented for an old recording.

**What it shows at once.** In a fresh SB-04 run on honest senses, Robot R began 5 of its 6 lines before the visitor's line had ended, and a whole question reached it up to 3.6 s before its (estimated) end. That run was stepped with the stand-in model, which answers in no time; a real model's delay hides part of this. `speech_timeline.py latest` on a live A0 run would tell how much.

## 3. GC-01: the protocol, and a review of its statistics

**Frozen before any reader was written:** `range_service/eval/gc01.py`, the public cases, and the two modules that make the packets. Fingerprints are in `tests/fixtures/gc01/freeze.json`; the git history shows the order. The protocol is the build order's §4 as written.

**The question.** Y falls quiet. After 400 ms of heard quiet, how likely is Y to make sound again within 1,200 ms? `STREAM` gets each word as it ends. `BATCH` gets the same words on the next whole second, or after 800 ms of quiet.

### What I would raise, and have not changed

1. **The answer depends on who wrote the cases.** Whether "by the…" is followed by more speech is the author's choice. A gain shows that a reader can use the cue an author put in, not that people talk that way. This holds for my cases and for the private ones.
2. **Half of the cuts cannot differ.** At the question BATCH lacks Y's last word only when Y's last sound frame ends 100 to 500 ms after a whole second. The 800 ms rule never acts in time to matter. So any gain is diluted by about half. *Please count the private cases whose cut differs before opening a verdict* (`gc01.checks` does it without a reader).
3. **24 families will often be inconclusive.** Worked out in `gc01_design.py`, four episodes a family, half the cuts differing, a well-judged reader:

   | The last words point the right way | True gain | Useful | Ruled out | Inconclusive |
   |---|---|---|---|---|
   | 50% (they say nothing) | 0.000 | 0% | 100% | 0% |
   | 60% | 0.005 | 0% | 70% | 30% |
   | 70% | 0.020 | 7% | 7% | 87% |
   | 80% | 0.045 | 39% | 0% | 61% |
   | 90% | 0.080 | 91% | 0% | 9% |

   With so few families the "95%" lower bound is also a little generous: it sat above the true gain in 6 to 9% of trials, not 5%.
4. **"No gain" can mean the reader ignored the words.** A constant 0.5 is declared `USEFUL_GAIN_RULED_OUT`. I suggest making the timing-only arm required: a ruled-out gain says something about batching only if words beat timing for that reader.
5. **The reader must notice that it is behind.** In BATCH the newest word it has may be "the", three words back. A reader that takes it for the last word is wrong for a reason that has nothing to do with batching, and STREAM looks better than it is. The voice activity gives it away: there was sound after that word. My baseline checks; I report one that does not beside it.
6. **A broken-off word marks a cut too clearly.** In clean synthetic data, sound with no word means somebody was cut off. Real recognisers do not give that away. Please report private cases that contain one separately. My cases have none.
7. **Two details I had to settle.** The percentiles are the 500th and 9,500th of the 10,000 resampled means in order. "Late" is 100 ms of the reader's own CPU time, so a busy machine cannot make a reader late.

**Expected before running anything:** in my `typical` set the last words point the right way in three episodes of four, because I wrote them so. By the table, a sensible reader should most likely come out **inconclusive** with 12 families. In `balanced` they say nothing, and no reader may win.

### Results (public cases, first run, nothing adjusted since)

| Set | Reader | STREAM loss | BATCH loss | Gain | 95% bounds | Verdict |
|---|---|---|---|---|---|---|
| `typical`, 12 families | last word | 0.1900 | 0.1983 | +0.0083 | −0.0167, +0.0350 | **INCONCLUSIVE** |
| | last word, not noticing it is behind | 0.1900 | 0.2150 | +0.0250 | −0.0250, +0.0750 | INCONCLUSIVE |
| | constant one half | 0.2500 | 0.2500 | 0 | 0, 0 | USEFUL_GAIN_RULED_OUT |
| `balanced`, 6 families | last word | 0.2900 | 0.2933 | +0.0033 | −0.0333, +0.0367 | INCONCLUSIVE |
| | last word, not noticing it is behind | 0.2900 | 0.3233 | +0.0333 | −0.0500, +0.1000 | INCONCLUSIVE |

- **As expected, no answer yet** to whether words as they are said help. Timing alone loses 0.2500 on both sets.
- The words themselves help this reader on `typical` (0.19 against 0.25), because I wrote them to.
- The arms' words differ at 30 of 48 and 15 of 24 questions.
- Every control holds: no leak in either causal arm, and the audit catches the deliberate leak (today's whole-text delivery) in 72 of 72 episodes.
- Cost: at most 0.5 ms of CPU for one answer here. STREAM sends 643 packets with words in them, BATCH 235; at most 2 and 7 words wait at once.

### The private pilot (Codex, one run on `f3b4672`)

**USEFUL_GAIN_RULED_OUT**, copied as given ([aggregate](SPEECH0_review/GC01_aggregate.json), [the decision written before scoring](SPEECH0_review/PRE_SCORE.md)).

| | Mean loss | Minus STREAM (5th and 95th percentiles) |
|---|---|---|
| STREAM | 0.2400 | |
| BATCH | 0.2383 | −0.0017 (−0.0125, +0.0100) |
| TIMING | 0.2500 | +0.0100 (−0.0108, +0.0308) |

- 96 questions in 24 families; the words differed at 44 of 96, in 11 families. All 96 count.
- **What it means:** for this simple reader and these written cases, getting words at once is not worth 0.02 more than getting them in batches. Neither way was shown to be better.
- **What it does not mean:** that unfolding speech is pointless. It keeps the robot from hearing the future, and lets it stop itself. It says nothing about a richer reader, real talk, or how it feels to people.
- **What follows for the design:** listening and stopping can run on every packet, while the expensive reading of meaning can run less often.
- The public result stays INCONCLUSIVE. Neither set can serve as fresh evidence after any tuning.

**8. Found by running it: a gain can be positive where words say nothing.** In `balanced` both readers do *worse* than timing alone in both arms, yet STREAM scores "better" than BATCH, because being behind confuses a reader further. So a gain should count only if STREAM also beats the timing-only arm. I did not change the rule. Codex agreed, applied it as a second condition before scoring, and found a reader that wins without reading a word (§8).

## 4. SPEECH-0: speech that takes time

Four things are kept apart: the speaker's private plan, the sound that was made, what one listener received, and the evaluator's notes.

- **A listener gets** words that have ended, whether a voice made sound in the last 100 ms, how good its own hearing was, and later corrections. Never a word count, a length, punctuation, or a mark that says "finished", "paused" or "cut off".
- **A cut and an ending look the same.** With the same words and the same silence, the packets are equal.
- **Quiet has to be heard.** A lost or unusable sample ends the count. Holding the world adds nothing.
- **Words may be corrected** (append, replace, retract, by span and revision). Repeats are harmless, conflicting copies are refused in any order, early revisions wait, and what was known earlier never changes.
- **The visitor:** Enter speaks the line at a set pace, a second Enter answers `BUSY` and keeps the draft, Stop cuts the line. Another avatar's packets are equal to those of a scripted speaker with the same line.
- **Which key: Esc** (the owner, 2026-12-23): one key that puts you back to a clean start, needs no F keys, and is the one a person reaches for. One press leaves the chat box *and* cuts the line being said. Not built: no live change in this draft.

  | When you press Esc | Today | With this decision |
  |---|---|---|
  | your avatar is speaking | nothing to do with speech | stops the line, leaves the chat box, closes the gesture menu; the mouse goes on looking |
  | in the chat box, not speaking | leaves it | the same |
  | gesture menu open, not speaking | closes it | the same |
  | walking, not speaking | frees the cursor | the same |

  **Also decided (the owner, 2026-12-23), to settle the one clash:** while you speak, Esc does not also free the cursor, or cutting a line would take your view away in the middle of a conversation. Tab frees it at any time. An unsent draft is kept. If an input method is composing a word, its own Esc comes first. A Stop button stays on screen beside the key.
- **Key settings (the owner's wish, for later):** an options menu for choosing keys, with this as the default. Several keys are written into the code today (Enter, G, Tab, Esc) and would first have to move to Godot's input map.

### Stopping while speaking

A small fixed rule, run on every packet, no language model. **A possible "stop" is held at once and settled by what follows**, because "Robot, stop" and "Robot, stop by the desk" begin alike. The sound ends as soon either way.

`uv run python tools/speech_replay.py`: 16 scripted cases, five pace seeds each.

| Measure | Result |
|---|---|
| Missed stops, false stops, unwanted resumptions, needless holds | 0 of 35, 0 of 45, 0 of 25, 0 of 25 (**by how a run ended only**: see §8) |
| A word begins → the robot has it | p50 264, p95 318, worst 374 ms |
| It has the word → it decides | 0 ms (same packet, by construction) |
| It decides → its sound ends | p50 83, p95 200, worst 200 ms |
| Sound after the deciding word ended | p50 130, p95 269, worst 290 ms |

**Do not read this as "the rule is good".** I wrote the cases and the rule, and changed the rule three times on them: a robot took the question it was answering for an interruption, a "never mind" after other words was missed, and somebody else's full answer went unnoticed because it lacked the reply's verb. The times are simulated. Most of the delay is waiting for the word itself to end, which no rule can shorten. A real loudspeaker and microphone are unmeasured.

**Known gaps:** it knows only fixed English phrases, and judges whether a reply was already answered by shared words, not meaning.

See it: `uv run python tools/speech_replay.py --replay --html replay.html`, then open the page.

## 5. Kept as it was

- **Goals do not touch readings (build order §5).** Neither the reader nor the listener's record takes a goal, a workload or a weight. A test adds a waiting reply and compares every reading.
- **The old repair episodes** reproduce exactly on #80's unchanged head `df7c6bb`: `repair_report.py --expect …/results_v3.json` (34) and `--series --expect …/series_v1.json` (14).
- **The private pilot** was not asked for, seen or run. Its fingerprint, as given: `2445c3b9c4a08f8a79c71f51b776958b60fc00cf58e916811e9a808dd42a4731`.

## 6. For the independent evaluator

1. Fixtures: `{"episodes": [{"id", "family", "until_ms", "voices": {"Y": [["word", start_ms, end_ms], …]}}]}`. `null` for a word is a broken-off one. Y is the voice asked about. Times are whole ms; words of one voice may not overlap. An episode must run at least 1,200 ms past its question.
2. Before any reader: `uv run python tools/gc01_report.py --count FILE`. It prints how many cuts differ, and no case text.
3. A reader is a class with `reset(identity)` and `observe(packet) -> float`. Example: `range_service/eval/gc01_reader.py`.
4. `uv run python tools/gc01_report.py --cases FILE --reader MODULE:CLASS --out results.json`. The result names episodes and families by id and holds no words.

5. **Before claiming a benefit:** `--claims` with the same `--cases` and `--reader` (§8).

## 7. Next, if the owner agrees

**The owner has seen both replay pages and finds them good (2026-12-23).** That approves how they look, no live behaviour.

Codex's recheck of the corrections. Then an opt-in proposal for the live world, for the owner to decide, with the Esc rules above. **Nothing after this draft is started.**

## 8. Corrections after Codex's review (2026-12-23)

All probes reproduced exactly at `f3b4672`: seven of the eight checks failed. They are kept as tests, and all eight pass now. One of them names `source.Mouth`, which sits in a frozen file: it is run on `mouth.Mouth`, which replaces it everywhere.

**Unchanged:** the frozen GC-01 files, byte for byte; the public results; the outcomes and times of the first 16 speech cases.

| Fault | Correction |
|---|---|
| Settling one voice settled everybody. The robot went on while a second person was telling it to stop | Each voice keeps its own claim. One decision per packet, from all of them. No restart while a claim, or a voice whose words have not come yet, is open |
| A bystander's name changed the decision | Voices are compared by what they said and when |
| Two unknowns counted as a match, so a voice it could *not* place became its partner | Only a known voice can be the partner or the asker |
| Sound it could not place counted as quiet | While such sound goes on, nobody is confirmed quiet. The robot stays held |
| A cut could be dated before sound already made; one voice could say two lines at once | Time only goes forward. A late order is done now, a line asked for too early waits, and both times are kept |
| "My train leaves at three" settled a question about the demo | Another's words settle a reply only if they hold the answer, on the same subject, without a "not" or a question. Otherwise the reply waits a little and is given |
| A stop at the end hid a wrong restart on the way | A second account beside the first: restarts, wrong ones, and the sound after them |
| A reader that reads no word could win GC-01 | A claim now also has to beat timing alone, and the same reader with every word masked |
| A future word on an old span passed the check | A strict check compares the text too; hearing faults are allowed only where declared |
| The checklist called a missing helper a blocked socket | It names the missing file |

**One more, found while testing.** The partner says "Stop by…" and the rest of the sentence cannot be placed. The robot took the fragment for nothing much and went on. Now unplaced words that follow straight on may be the rest of the sentence.

### Both rules by the corrected account

29 cases (the first 16, 13 new), five pace seeds each: `uv run python tools/speech_replay.py --corrected`

| | First rule | Corrected |
|---|---|---|
| Ended as it should | 120 of 145 | 145 of 145 |
| Runs with a wrong restart, of those where somebody asked it to stop | 25 of 60 | 5 of 60 |
| Sound made after wrong restarts, in all | 27.4 s | 4.4 s |
| Sound after the request was finished | p95 3,256 ms, worst 3,640 | p95 221 ms, worst 281 |

- **I wrote the new cases and corrected the rule on them.** The table shows that the faults are gone, not that the rule is good.
- **The five that remain** are one case: a stranger says "Stop!", is silent for 0.9 s, and only then names the robot. At the moment it goes on, nothing it has heard says the stop was meant for it. Waiting longer would cost every other unclear stop the same time.
- **The price of caution:** with steady talk it cannot place, a hold runs to its limit of 4 s, and then the rest of the line is dropped.
- 1,560 random conversations with voices renamed and packets shuffled: no decision changed. 40 are kept as tests.

See it: `uv run python tools/speech_replay.py --two-voices --html two.html`

### The claim rule, version 2

`uv run python tools/gc01_report.py --claims`. "Words as they are said help this reader" needs all four: the registered gain; words better than timing; these words better than masked ones; every delivered word the one that was said. The registered verdict is printed beside it and never changed.

| Public set, reader | Registered verdict | Claim |
|---|---|---|
| both sets, last word | INCONCLUSIVE | none |
| both sets, a reader that reads no word | USEFUL_ADVANTAGE (+0.25) | **none**: it beats neither timing nor masked words |

A reader that does use true words can still earn the claim (a test shows it). **Limits:** the masked reader is the same rule given "x" for every word, so it is a weak rival. In my `typical` set every family has the same mix, so the timing bounds have no width; they say nothing about uncertainty.

