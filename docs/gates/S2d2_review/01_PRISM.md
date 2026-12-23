# 01 · PRISM Q-A | Correct evidence first

## Reproduce both defects on #77

From a clean disposable checkout of the reviewed #77 head, set HANDOFF to the absolute path of the extracted folder. With PowerShell use the following commands.

```powershell
uv run python tools/prism_freeze.py
uv run python "$env:HANDOFF/review/extra_probes.py"
```

Compare decoded JSON with `review/extra_results.json`. Also check the freeze at the evaluation pin. The public script explicitly selects v1 and depends on files from #77. On #75 test the shared helper directly. For the successor adapt the test factory explicitly and log the selected rule version. Keep the archived probe untouched.

| Diagnostic | Recorded behavior | Required regression check |
|---|---|---|
| conflict_far | Reversing duplicates flips LEAN TO_ME to HELD_OPEN | Same merged evidence and same later read in every order |
| inconsistent | Reversal also changes a held candidate and its basis | Compare candidate, strength, listener, basis and supporting evidence, with IDs mapped back |
| coincident | Mirroring equal prior speakers selects a different named listener | Preserve ties through ranking. No specific listener without distinguishing evidence |
| prior_partner | Changing only partner history converts a held read into LEAN TO_ME | Measure this dependence. This pair alone defines no universal correct answer |
| two_events_with_copy | Two distinct events, one copy, one initial revision each | Preserve both events and allow legitimate later revisions |

### Shared helper

Inspect `range_service/horizon/prism.py` and `one_per_event`. Reconcile all copies before using any for history. Distinguish missing from contradictory. Keep compatible fields, discard conflicting components, and derive a fallback only from remaining consistent evidence in one frame. Avoid first/last wins, ID tie-breaks and counted copies as independent support. Include three copies with one missing and two conflicting, permutations, track conflicts and observer rotation. Check downstream turns as well as the merged record. Retain intact/missing/empty replay and legacy-cut tests.

### Simultaneous speakers

Inspect `prism_v1.py` and `_timing_items`. Process same-onset evidence together. Compare mirror, ID permutation, packet item permutation and equal-time insertion order. A general TO_OTHER may be justified while `other` remains empty. Add a positive control with a uniquely supported alternative listener. Always abstaining from naming must be visible in the report.

## Preserve the experiment

`tools/prism_freeze.py` fingerprints `prism.py` as well as `prism_v1.py`. A shared fix can change v1 even when its own file stays untouched. Preserve the original manifest, reports, checks and immutable commit. Prefer a separate integration branch for corrected code and a distinct successor identity. Keep the original check runnable at the original pin and the successor check runnable on the new head. Document how existing CI verifies each. Never silently regenerate the old fingerprints, loosen a test or call the patched pipeline frozen v1.

## Development comparison

Use the same A0 opportunities, independent reader instances, evidence windows and deadlines. Freeze the development matrix and metrics before selecting a candidate.

| Arm | What changes |
|---|---|
| F | Exact v1 at the original pin |
| C | Shared reconciliation and tie fixes only |
| P− | C with the prior-partner contribution removed |
| Pctx | C with prior interaction treated as revisable context for this line |

Compare C−F for correctness changes and P−/Pctx against C for the partner effect. Use only evidence available before each read. The robot's own reply must never retroactively establish who a line was for. Test the partner flag alone, then the distinct value of observed recent turns. Include continuity, asides, self-talk, explicit robot bids in company, conflicting evidence, cue age and interruption. Keep lexical and geometric conditions matched within each pair. Vary distance and layout across pairs. Give group bids a separate diagnostic stratum under the existing scoring policy.

Report coverage, false engagement and its existing bound, effective misses by type, open clear bids, held ambiguity, LEAN/COMMIT distribution, and correct/wrong/absent alternate listener identification. When no names are asserted, conditional accuracy is undefined. Include paired gains, regressions and counts by layout and partner status. R1's 19 of 23 true engagements were LEAN. Removing all LEANs would be costly.

Keep `reads_v6` and all gates unchanged. Development examples in this bundle are public. Only an independent reviewer supplies a fresh blind bank after the successor is frozen. Do not optimize for the archived cases or ask Claude to author the blind bank.

## SB-15

The second question at 56.1 s yielded identical observations through the deadline in two runs with opposite scripted recipients. The visitor's idle look-back also undid a staged turn. Preserve scripted intent and the original CLEAR baseline. Record the non-identifiability finding. A parallel observer-specific annotation needs owner approval and genuinely blind raters. For a future facing study, create a separate held-turn fixture and verify what actually reached the observer.
