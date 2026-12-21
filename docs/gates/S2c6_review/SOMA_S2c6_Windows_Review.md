# SOMA · S2C6 Windows review

21 December 2026 · Combined draft validation · **3 of 3 automatic checks passed**

**Recommend merging #72 first by merge commit, updating #71 from main and waiting for its new CI before merging #71.** The two orders produced identical file trees locally. This review tests the combination before GitHub integration. The owner approval item was left open.

| Unmodified S2C6 item | Result | Elapsed |
|---|---|---|
| Full Windows check | PASS. Python and contracts passed, 111 Godot tests, 58 scenario runs, all three guided conditions on firing ticks. | 949.7 s |
| Repeated CPU load | PASS. Five repetitions with four busy processes. The command stops on any failure. | 3,836.8 s |
| S2C5 reviewer controls | PASS. Also checked JSON equality independently. | 0.4 s |
| Owner decisions | NOT RUN | — |

The prior P3 failure did not recur. The full run recorded a 117 ms fake-model reply after the reveal. The retained tail of the stress log includes 467 ms and 117 ms replies. The runner keeps only the end of long logs. The successful exit verifies completion of the five repeats, but the tail cannot provide all five individual timings. No real inference speed claim follows from this check.

## What to send Claude

> The unmodified combined Windows S2C6 check passed all three automatic items, including five repeated load runs. #72 resolves FN-30 in the sampled trace. Prioritize merging it first with its original commit ancestry. Bring updated main into #71, confirm both 7db3e5a and 9eb4533 are ancestors, check the combined content against tree 0b5d9dace8cb502b242ea8ea745da5d269332f8a, and verify the new PR workflow including the repeated CPU-load step. If a squash or rebase changed the IDs, verify equivalent changes on main before replacing the pins. Please keep the original failures visible in the history.
>
> The S2C5 controls now match the expected JSON exactly. The owner’s open decisions remain separate. I recommend limiting the next PRISM work to a shadow reader once the owner approves S2-4. Freeze the equivalence fixtures before tuning, evaluate on held-out scenes and keep labels, trigger geometry and post-event corroboration out of agent inputs. Keep the live defaults, GPU guard, budget study and approvals unchanged.
>
> Two narrow follow-ups are attached. Keep failed P3 diagnostics local. Validate action names and targets before retaining anything from a proposed model action. For guided cues, either describe the current nearest-packet rule accurately or tighten corroboration if that is intended. The optional patch demonstrates one stricter version. Handle malformed list or object IDs before deduplication in a later scorer hardening pass. Do not expand the gate to include unrelated new features.

## Build identity and scope

I fetched main `a4644da`, [#72](https://github.com/DoctorWomp/SOMA_CODEC/pull/72) at `7db3e5a` and [#71](https://github.com/DoctorWomp/SOMA_CODEC/pull/71) at `12da67a` into an isolated repo. The unmodified S2C6 checklist ran on local merge `5951e14`, with both required commits in its ancestry. The merge tree matched Git’s automatic merge result. The local commit is disposable. Compare the **tree**, since GitHub’s actual merge commit will have different parents or metadata.

- No push, branch update, GitHub workflow rerun, owner approval, live inference, budget experiment or change to the owner’s checkout.
- Windows with Godot 4.7.2 and a process-local writable profile. The previous Windows virtual environment was copied, with dependency sync disabled after checking the project and lockfile were identical.
- The snippets in the handoff use simulated data. The extra probes run separately from the clean S2C6 checkout. The optional patch was never applied to the checklist run.

## Review of #72

Both [push](https://github.com/DoctorWomp/SOMA_CODEC/actions/runs/50787060268) and [PR](https://github.com/DoctorWomp/SOMA_CODEC/actions/runs/50787119089) workflows succeeded on Python 3.12, 3.13 and 3.14. On standalone #72, the three focused Windows modules passed **31 tests**.

The controller still requires ≥2.0 radians, the script’s distance and progress bounds and speed >0.2 m/s. It now records the positions it used, head angle, velocity, arming tick, target and speaker, and links the emitted line to the event. The evaluator recomputes the predicates. The guided test requires FIRING_TICK and checks the sidecar input and prompt logs for record-only fields.

| Sample age | Previous evaluator | #72 old journal without geometry | #72 firing record |
|---|---|---|---|
| 0, 16, 33 and 50 ms | PASS | PASS | PASS |
| 66 and 83 ms | FAIL | INCONCLUSIVE | PASS |

The six offsets are alternative samplings of one movement. The fixture reconstructs the arm position and velocity from the prior trace. Live-scripted fake-model trials test the actual journal writer. This validates a test measurement. It does not show faster inference, real-world sensor accuracy or better escort behavior.

The P3 diagnostic also recovered the expected sequence in all four saved S2C5 fake runs. The line was emitted at 30.133 s, reached Robot R at 30.200 s and was answered at 30.233 s. These successful replays cannot establish why the earlier failed run missed a reply. A local model handle, an anonymous track and a world actor ID can denote the same participant. Compare them through the correct mapping.

## Review of #71

The independent control output matched `S2c5_patch_results.json`. A missing or inconsistent A0 aggregate is rejected. Missing event ID is INCONCLUSIVE. The locked batch refuses a new skip and retains the original exclusions. I prefer Claude’s preservation of well-formed typed identifiers. The old [#71 push](https://github.com/DoctorWomp/SOMA_CODEC/actions/runs/50819800305) and [PR workflow](https://github.com/DoctorWomp/SOMA_CODEC/actions/runs/50819812274) both showed failures in guided rear-cue geometry before integration. Verify CI on the updated head.

## Follow-up checks

| Probe | Result on combined drafts | Recommendation |
|---|---|---|
| Only arming-era packets remain and the cue fires seconds later | PASS | Require current corroboration for a firing-time check. Missing local samples should be INCONCLUSIVE. |
| The nearest packet agrees but the next is displaced by 5 m | PASS | D-195 specifies the nearest packet. The verbal description implies both sides. Document this difference or check both neighbors. |
| Arbitrary model text in action or addressee fields | Synthetic marker copied into the local diagnostic | Drop unvalidated proposals. Keep the outcome code. No evidence of real speech leakage or external transmission. |
| A list as event ID or observer, or an object as run ID | TypeError during grouping | Validate key types before hashing. This concerns malformed external rows. Missing scalar keys already work. |

The first two cases test the checker in isolation. A complete suite also has packet-integrity checks. None of the malformed cases came from normal gameplay.

### Optional patch

The patch is scoped to the guided fixture and P3 diagnostic. It keeps the existing nearest arming-pose rule, requires an exact firing sample or both adjacent samples within one 100 ms interval, validates proposed actions and target formats, and ignores proposals from non-VALID calls. It leaves malformed scorer IDs for a separate change. It assumes this scene’s 10 Hz sample schedule and the known P3 cast. Reconsider those choices for other scenarios.

I checked that the patch applies cleanly to standalone #72 as well as the local merge. In a separate copy of the merge it passed 33 focused tests. Four additional fake-model simulations passed, including AO, A0, A0 with partner continuity and P3. The patched cue results were 3.05, 2.04 and 2.04 rad, all FIRING_TICK. P3 responded 100 simulated ms after the scripted reveal. The full load suite checks the unpatched combination only.

### Reproduce

From the combined project root, use the extracted folder instead of PATH. The edge script prints observed outcomes, including negative controls. Inspect the JSON, since process exit alone does not verify those outcomes.

```powershell
uv run python PATH/S2c6_Edges.py
git apply --check PATH/S2c6_Optional.patch
uv run python -m pytest tests/test_cue_at_fire.py tests/test_reveal_diagnostic.py tests/test_stimulus_checks.py
uv run python docs/gates/S2c5_review/S2c5_Controls.py
```
