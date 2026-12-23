# Speech in progress: CT-0A, SPEECH-0 and GC-01

**Gate:** G5, offline development. **Status:** draft for review; nothing here is approved. **Build order:** Codex's *CT-0A + SPEECH-0 + GC-01* (23 December 2026). **Decisions:** D-205, D-206, D-207 (PROPOSED). **Finding:** FN-44.

> A robot must act before it knows how the moment ends, notice when it guessed wrong, and change course while it can still help.

**Owner's decision (2026-12-23):** after Enter, a visitor's typed line plays out at a natural speaking pace, and a key cuts it short. Typing stays private.

**Not in this draft:** the live world, packets, prompts, contracts, defaults, a model call, sound, or a verdict on any earlier result.

**Base:** main `2903260`, not #80. Nothing here imports the repair evaluator, so this is an independent draft against main (the standing rule on stacked PRs). The 34 and 14 repair episodes are reproduced on #80's own head (§5).

## 1. The fault this starts from (FN-44)

The host gives a listener a line's **whole text with its first sound**. A robot can answer a question before it has been asked. Results that used these packets stand as they are, and each of them had this advantage: the PRISM readers, the repair arms and every live run.

## 2. CT-0A: the timeline

`uv run python tools/speech_timeline.py RUN [--observer robot_r] [--words] [--html FILE]`

One observer's packets, its own requests and their results, on one axis. Two labels keep an old recording honest:

- `LEGACY_FULL_TEXT`: when each word was heard is unknown.
- `HOST_ESTIMATE`: the end is 70 ms a character, not a measurement. On the oracle arm no end is delivered at all.

A stretch with no packets is shown as unknown, never as quiet. No word times are invented for an old recording.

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
