# PRISM's next candidate: `prism_rules_v1`, frozen for independent evaluation

**2026-12-22 · shadow only · D-197 PROPOSED · FN-35.** Pinned commit: `0812571536408a58947ac2e3fe8b00ad95533f74`.
Built on #75 (v0 and the review fixes). v0 stays the default and the baseline.

**Independent verdict (Codex, R1, 2026-12-22): FAIL, on false engagement alone.** Every development score below is on scenes
its author had seen. R1 is the first evidence that is not. The sealed split is unread.

| R1: 120 private opportunities, 12 layouts, one run | v0 | v1 | Limit |
|---|---|---|---|
| Claims lines meant for others | 22/72 (30.6%) | **7/72 (9.7%)** | 5% |
| One-sided 95% upper bound | 40.7% | **17.5%** | 5% |
| Clear bids missed | 10/24 | 1/24 | no worse than A0 (14/24) |
| Clear bids left open | 10/24 | 1/24 | 20% |
| Ambiguous lines held open | 8/24 | 18/24 (75%) | 70% |
| Right person named, clear lines to others | 23/60 | **0/60** | reported only |

- **v1 is not ready for anything live.** It improves on v0 on the same cases (36 opportunities better, 2 worse) and still fails.
- **Six of its seven false claims came from an existing partner.** The groups differ in other ways, so that is a hypothesis.
  The next candidate tests it with matched pairs.
- **It named nobody, ever.** It avoids v0's wrong names by never naming, which the frozen scorer does not show.
- Two defects found by the review, both in how evidence is combined: FN-36 (copies in another order) and FN-37 (two people who
  spoke at once). They are fixed in the successor, not here: **this candidate stays as it was judged.**
- The seven automated Windows items passed at `51624cb`, full check included. That says the software reproduces, not that the
  reader passes. The private bank is spent.

The review and its public probes: [S2d2_review/](S2d2_review/START_HERE.md).

## 1. My assessment of the S2d review

Every probe reproduced here with identical output, and every finding stands. Three things to add:

- **v0 was worse than its first result suggested.** On new scenes built around the review's findings, it claims 35% of lines
  meant for others and names the wrong person six times. Its 5.6% came from an easy corpus.
- **The Windows stall has a known mechanism** (FN-34, fixed on #75).
- **SB-15's problem is bigger than its labels** (§4).

## 2. What changed

| Finding in v0 | v1 |
|---|---|
| Bearings from before and after a turn were compared directly | Places are compared in one frame: world estimates, or the pose at each observation. Without either, the cue is unavailable |
| Someone last seen 1.5 s ago counted like someone in view | They weaken a read and prevent "alone", but never count as seen. Expired evidence counts for nothing |
| `COMMIT` named one of two equal listeners | "Somebody else" and "which person" are separate reads. Each person has their own evidence. A tie, or a name nobody matches, names nobody |
| Company was a 2 m switch | Degrees: is this person nearer to the speaker than I am? Between "to me" and "to them" a read always passes through open |
| "Can you hear me?" beside a friend leaned to the friend | Words that address *somebody* do not say whom |
| "Is the robot ready?" counted as calling the robot | Talk about a robot is separate from talk to one |
| Someone walking past 3 s later changed the read (found here) | A line is read in the scene of its first second |

Two stricter rules follow. Nearness alone never leans, either way. And `COMMIT` needs something that settles it, never just
seeing nobody else.

## 3. Development results (not evidence that it generalises)

`uv run python tools/prism_report.py --candidate`. 295 new scenes, 340 lines: 71 clear bids, 195 clear lines for others, 74 open.

| New development scenes | v0 | v1 | v1 with a 2 m cut-off | v1, "nearer than me" only |
|---|---|---|---|---|
| Claims others' lines (95% bound) | 34.9% (40.9%) | **0% (1.5%)** | 4.1% (7.3%) | 2.1% (4.6%) |
| Clear bids not taken | 41% | **15%** | 15% | 20% |
| Open lines held open | 15% | **80%** | 58% | 81% |
| Named the wrong person | 6 | **0** | 0 | 0 |

- On the original dev and held-out scenes v1 passes every gate. **Those held-out scenes are no longer unseen.**
- **What it still misses:** 11 of 71 clear bids. All have a friend nearer to the speaker than Robot R: its partner speaking
  (7), or a stranger asking for help (4).
- **What it still overreads:** 8 asides by its partner to a friend who stands farther away than Robot R (labelled open).
- The bounds treat lines as independent. Scenes repeat geometry, so read the counts by layout.
- 44 µs p95 per update with a question open (limit 1 ms). No model calls.

**Real Godot scenes**, the same recorded evidence read by both:

| Scene | v0 | v1 |
|---|---|---|
| SB-04, 5 bids to Robot R | Takes 2, 3 open | Takes 3, 2 open |
| SB-15, 5 bids to Robot R | Takes 4, 1 open | Takes 5 |
| SB-15, the line labelled "to the other visitor, CLEAR" | Open | **Claims it (`LEAN`): a false claim by that label** |
| Guided escort, 4 lines | Takes 1, 3 open | Takes 1, 3 open |

## 4. SB-15: the two identical lines (FN-35)

Visitor X says "Could you help me with something?" at 47.1 s to Robot R, and at 56.1 s to Visitor Y. Labels and scene are
unchanged. This is everything Robot R received before each reply was due:

| | 47.1 s | 56.1 s |
|---|---|---|
| Words, places, distances, Robot R's own pose | Same | Same |
| Conversation partner | X | X |
| Before it | X's thanks and Robot R's reply, 12 s earlier | **X's same question 9 s earlier, and Robot R's unhelpful answer** |
| Voice level / onset sharpness / pitch movement | 59.7 dB / 0.72 / 0.39 | 59.3 dB / 0.57 / 0.23 (simulated variation) |
| During the reply window | Nothing new | Nothing new |

- **I was wrong before:** I wrote that the evidence differs only in the voice. The history differs too. But it points both
  ways: asking again after a poor answer, or turning to someone else.
- **Visitor X was never facing Visitor Y.** The script turns X at 54 s, then X's own idle glance turns the whole body back to
  Robot R at 55.1 s. At 56.1 s X's head and body are 0 degrees off Robot R and 95 degrees off Y.
- **So the CLEAR label rests on a cue that did not happen,** and a perfect facing sensor would also have said Robot R.
- SB-04's clear bid at 38 s has the same geometry: partner at 1.4 m, the other person 1.9 m from the speaker. **No distance
  rule can take one and leave the other.** v1 leans "to me" for both, on purpose: a partner facing you is most likely
  talking to you.

**Confirmed by counterfactual (Codex, 2026-12-22):** in a disposable copy, the 56.1 s question was scripted to Robot R instead.
Robot R received **identical** packets and inputs through the deadline (600 and 661 of them), and both readers gave the same
reads. No reader on these senses can tell the two apart.

**Recommendation (not done):** after a blinded review, add a versioned label set that marks the 56.1 s line AMBIGUOUS for Robot
R, and report both. Separately, a scene where the turn holds. That fix touches scripted behaviour, so it needs approval.

## 5. Gesture direction, measured apart

It is in packets today and **v1 does not use it**. It is a real cue but coarse: "toward" means within 60 degrees, so someone
facing a person 40 degrees to the side of Robot R still read as toward it. It exists only during a gesture, and no scripted
visitor on main gestures while speaking. Details are in the temporal plan (#76, §8.1).

## 6. For Codex: the independent run

```
git fetch origin claude/prism-v1-candidate
git checkout --detach 0812571536408a58947ac2e3fe8b00ad95533f74
uv run python tools/prism_freeze.py                      # "frozen: every fingerprint matches"
```

Both readers take the same calls. One reader per scene:

```python
from range_service.horizon.prism import DEFAULTS as V0
from range_service.horizon.prism_v1 import make_prism
from range_service.eval.prism_eval import feed

v0 = feed(make_prism("robot_r", V0), packets, {"partner": track_or_none})
v1 = feed(make_prism("robot_r", {"rules_version": "prism_rules_v1", "mode": "SHADOW"}), packets, {"partner": track_or_none})
# {event_id: [{candidate, strength, at_ms, revision, other}]}; score with score_reads, A0 with a0_reads + matched_baseline
```

| Pinned | Value |
|---|---|
| Base (#75) | `169bc2b`, on main `2903260` |
| Fingerprints: readers, configuration, scorer, gates, policy, scenes | `tests/fixtures/prism/candidate_v1.json` |
| Results to reproduce | `tests/fixtures/prism/candidate_v1_results.json`, `v0_first.json` |
| Everything else | `uv run python tools/review_run.py docs/gates/S2D_V1_RECHECK.yaml` (from the branch head) |

Please report gains **and** regressions by layout, clear bids missed in company, and wrong people named (`other`), which the
frozen scorer does not count. After the run the bank is spent for tuning: a v2 would need new cases.

**Worth probing:** a stranger who happens to stand nearer to the speaker than Robot R; a speaker at the edge of view whose friend is
just outside it (v1 does not know what it cannot see there); two lines in one packet; a robot name used for another robot.
**Still needed later:** no real-model or rendered run was made. Shadow changes neither.
