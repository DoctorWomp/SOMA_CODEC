# PRISM's candidate after v1: `prism_rules_v2`, frozen for a fresh independent bank

**2026-12-22 · shadow only · D-198 PROPOSED · FN-36 to FN-39.** Pinned commit: `cf1effb8a6fd12289bce093c31498c6071e4b939`.
Built on #77. v0 stays the default. v1 stays exactly as R1 judged it.

**Independent verdict (R2, 2026-12-22): INCONCLUSIVE, `FALSE_ENGAGEMENT_UNDERPOWERED`** (§6). It is neither a pass nor a fail, and it changes no
default. Every other score here is on public scenes the author has seen. R1 is spent and was not used to tune.

## 1. The answer to R1's question

Six of v1's seven false claims came from its existing partner. Was the partnership the cause? On 90 matched cells (same words,
same places, same final packet, only the history differs):

| Arm | Claims lines not meant for it (95% bound) | Clear bids left open | Open lines held open |
|---|---|---|---|
| **F**: v1 as judged | 24.0% (29.8%) | 13.8% | 78% |
| **C**: v1 with its two evidence defects fixed | 24.0% (29.8%) | 13.8% | 78% |
| **P−**: C without the partner | **3.3%** (6.4%) | **41.3%** | 70% |
| **v2**: the partner as context, "alone" corrected, a called robot is called | 10.9% (15.5%) | 15.9% | **91%** |

- **Yes, it is the cause.** Removing the partner cue removes six of every seven false claims.
- **And it cannot simply go.** Without it the reader leaves 41% of clear bids open, mostly ordinary follow-ups.
- **The two fixes change no read on these pairs** except who is named: v1 names somebody without grounds six times, C never.
- v2 against C: 49 lines better, 7 worse, 403 the same. **It does not meet the 5% gate on these pairs**, which are built to be hard.

## 2. What changed

| Defect or cause | v2 |
|---|---|
| Copies of one line, in another order, changed a later read (FN-36) | Every part is reconciled before use. Missing is not contradiction. A contradicted part is rebuilt only from a part the copies agree on |
| Two people who spoke together: one was named (FN-37) | Both stay possible. "Somebody else" may be supported; nobody is named |
| **"Alone" with somebody in plain view 2.7 m away (FN-38, found here)** | "Alone" means nobody visible within conversational distance (3.6 m) |
| **"Robot, when you're free?" held open because somebody else had just spoken (FN-39, found by the repair episodes)** | Called by its own kind, it was called, whoever spoke just before |
| A partner's every line counted as said to the robot | With others there, a partnership claims a line only if the words fit the robot or carry the exchange on. It still counts in full *against* reading the line as somebody else's |

**Where I depart from the brief.** It asks for the copy fix in the shared helper on #75. v0 never reads the part that is wrong (a
test shows it), so editing that file would change nothing for v0 and would silently alter the frozen v1. The fix is in v2, and
v1's original check still passes on this head.

## 3. How the arm was chosen, including what I changed afterwards

The matrix, labels and selection rule were committed (`04c6cf4`) before any arm ran on them.

1. **Round 1** (`b61a238`): my first context arm claimed 18.0% and lost a gate on the older development set. The rule kept C.
2. The errors showed FN-38. **Round 2** corrected "alone" and tightened the context rule. Neither change does it alone: "alone"
   by itself leaves claims at 24.0%, the context rule by itself at 17.5%.
3. **Round 2 still left 25% of clear bids open on the older set, over the 20% limit.** Seven of those 71 "clear" bids turned out
   to have the same evidence, packet for packet, as lines labelled AMBIGUOUS. That was my labelling error, the same kind as SB-15.
4. **I amended the rule** to skip contradicted lines, for every arm: v2 leaves 11 of 64 open (17%), C 10 of 64. The set stays
   frozen, and both counts are printed. Without that amendment the rule would have kept C.

5. **Round 3**, after a first freeze (`b5a4c3b`) and before any independent run was asked for: the repair episodes showed FN-39. It was
   fixed and frozen again. False claims did not move; clear bids left open fell from 18.8% to 15.9%. **`b5a4c3b` is superseded.**

So v2 was chosen on three looks and one amendment, all on public scenes. **Please run C as a control beside it.**

## 4. What it still gets wrong

- **Alone with its partner, it takes thinking aloud for an answer.** "Just ticking things off my list" and "It's the blue one" are
  the same to word patterns. Telling them apart needs meaning, or knowing that the robot had just asked something.
- **Beyond 3.6 m, a companion is nobody.**
- **It leaves more partner answers open in company** (7 lines worse than C, all of this kind).
- **It rarely names anyone:** 19 of 49 clear lines to others that it recognised, all from turn-taking or talk about a robot. It named nobody
  wrongly here.
- **SB-15's 56.1 s line is still claimed.** Its evidence is identical to a real bid's, so no reader here can do better.

My view: the word-and-distance approach is near its limit. The next real gains are facing (POSE-0) and meaning, not more rules.

**Real Godot scenes:** v2 takes the same lines as v1 on SB-04, SB-15 and the guided escort, with fewer COMMITs. 66 µs p95 per
update (limit 1 ms). No model calls.

## 5. For Codex: the independent run

```
git fetch origin claude/prism-v2-candidate
git checkout --detach cf1effb8a6fd12289bce093c31498c6071e4b939
uv run python tools/prism_freeze.py                     # v1, still as judged
uv run python tools/prism_freeze.py --candidate v2      # "frozen: every fingerprint matches"
```

```python
from range_service.horizon.prism import DEFAULTS as V0
from range_service.horizon.prism_v2 import PrismV2, make_prism

shadow = lambda rules: {"rules_version": rules, "mode": "SHADOW"}
v0, v1, v2 = make_prism("robot_r", V0), make_prism("robot_r", shadow("prism_rules_v1")), make_prism("robot_r", shadow("prism_rules_v2"))
c = PrismV2("robot_r", {"partner": "flag", "reach": False, "called": False})          # arm C, for the comparison only
# one fresh reader per scene: feed(reader, packets, {"partner": track_or_none})
```

| Pinned | |
|---|---|
| Base and order | #75, then #77, then this |
| Fingerprints | `tests/fixtures/prism/candidate_v2.json` (v1's are in `candidate_v1.json`, untouched) |
| Results to reproduce | `uv run python tools/prism_pairs_report.py --expect tests/fixtures/prism/candidate_v2_results.json` |
| Everything | `uv run python tools/review_run.py docs/gates/S2D2_V2_RECHECK.yaml` (from the branch head) |

**A fresh bank would tell us most if it had:** two plausible listeners, with and without evidence linking one to the line; scenes with
real history before the line (R1 was static); partners who think aloud; a companion between 2 m and 4 m from the speaker; and
partner status varied within matched groups.

## 6. The independent run (R2), recorded once

Codex ran a fresh private bank once per reader on `cf1effb8a6fd12289bce093c31498c6071e4b939`, both fingerprint checks passing. Copied from
[S2d2_R2_review/R2_summary.json](S2d2_R2_review/R2_summary.json); a test holds this table to it.

| Reader | False claims / 208 | 95% upper | Clear bids missed / 112 | Ambiguous held / 144 | Verdict |
|---|---:|---:|---:|---:|---|
| v0 | 104 (50.00%) | 55.92% | 48 | 32 | FAIL |
| v1 | 44 (21.15%) | 26.35% | 34 | 88 | FAIL |
| C | 44 (21.15%) | 26.35% | 34 | 88 | FAIL |
| v2 | 9 (4.33%) | 7.43% | 20 | 118 | INCONCLUSIVE |

**Reason, verbatim: `FALSE_ENGAGEMENT_UNDERPOWERED`.** The rate passes (4.33% against 5%), and so does every other gate. The one-sided 95%
bound must also be at or below 5%, and it is 7.43%.

- **R1 stands.** v1's FAIL (7 of 72) is a separate bank and a separate result. The two are not pooled, for any reader.
- **R2 is spent.** It is not rerun, not asked for and not tuned on. The sealed split is untouched.
- **C is v1 with its two evidence defects fixed.** Equal totals, so those fixes did not move the headline here either; some choices of listener did.
- **81 lines better than C, 2 worse.** Both of the worse ones are clear partner bids left open.
- **All nine false claims are self-talk with nobody visible**; 8 of the 9 come from a partner. In company it claimed 0 of 192. That is the first
  weakness in §4, now measured by somebody else.
- **All nine are LEAN**, and so are 60 of its 92 right claims. Acting only on COMMIT would lose most of what it gets right. How much evidence a
  move needs is a question for the response, not the reader (D-202, on the repair branch).
- **Not a field rate.** Synthetic English, repeated templates, 20 layouts, correlated cases, and a reviewer who knew the project.

**What a future candidate has to answer**, on a newly authored bank that is sized before anybody looks at a result:

1. Self-talk from a partner with nobody else in view. The honest read may be *open*, since an unseen listener looks the same.
2. **Its own name (FN-41, found after R2 by the repair series).** v1 and v2 read "Robot, can you help me?" as theirs and "Robot R, can you help me?"
   as somebody else's. No reader is told its own name.
3. A stated size. With the registered bound (exact, one-sided), 208 independent lines may hold at most 5 false claims, so a reader whose true rate
   is 3% passes that size only about 4 times in 10. It needs about 370 lines for an even chance and about 680 for four in five. At a true 4% it
   needs about 2,800. Lines that share a template or a layout count for less than one each.

None of this is started. v2 stays frozen.
