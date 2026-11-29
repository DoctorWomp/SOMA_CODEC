# Bake-off prompt set

`prompts_v1.jsonl` is the offline prompt set of the model bake-off (D-55, D-58). Each line is
one decision Robot R made in SB-04, exactly as its context was assembled (G3a context assembly,
D-51), played once in each robot body:

- the prompt, its SHA-256, the tier, the decision's triggers and the output cap;
- the agent's allowed actions, its body's gestures and the expressions that body can show;
- what the Demo policy answered (`reference.demo_answer`), and whether that answer kept a promise.

The set contains only agent-facing context: no private goal or evaluator-only label (checked by
`tests/test_bakeoff.py`, T17). It is rebuilt with `uv run python tools/bakeoff.py build-set`
(needs Godot). A rebuilt set is a new version (`prompts_v2.jsonl`): results always name the
set's SHA-256, so numbers from different sets are never mixed.

## prompts_v2.jsonl (G3c-1, D-59)

96 prompts, each with a `role`:

- **ROBOT_R** (56): Robot R's SB-04 decisions in each robot body (40, rebuilt with open promises shown by id), and 16 promise situations built through the real runtime (`range_service/eval/promptset.py`): in each body, after a conversation ends, the visitor Robot R promised to help waves, asks, waits, or waits while someone else walks past. They name who the promise was made to (`reference.promised_to`), so scoring checks the flag and the behavior.
- **NPC** (40): the visitors' own C1 and C2 decisions from the same SB-04 runs, with NPCs model-driven by the fake model. Each NPC prompt holds **its own** private goal, on its labelled line (D-51); nothing else private (tested). SB-05 adds no NPC prompts: its cast is Robot R in three bodies.

Set hashes are taken over LF line endings, so a Windows checkout (CRLF) gives the same hash: prompts_v1 is `ee2b7c03be96` (the first bake-off printed `93e215698db0`, the same file with CRLF).

## prompts_v3.jsonl (G3c-2, D-60)

The same composition as v2 (96 prompts: 56 Robot R, 40 NPC), rebuilt after the NPC fixes:
- C1 prompts show argument formats and a minimal OBSERVATIONS section;
- every item carries the **answer choices** of its decision (`choices`: perceived tracks, channels, gestures, expressions), so the constrained answer sent offline is the one the run would send;
- `max_tokens` follows the new output caps (C1 170, C2 220).

v1 and v2 are unchanged: the owner's results name them (`ee2b7c03be96` and `476703d7d4a5`).

## prompts_v4.jsonl (G3h, D-113)

100 prompts (59 Robot R, 41 NPC), `7cc7a7cc27b8`, rebuilt with `uv run python tools/bakeoff.py build-set` (default `--focal-answer LEAN`, out `prompts_v4.jsonl`):
- **Robot R's prompts as a LEAN run sends them**: the pulse on (the activity offered, the situation report in DECISION), the LEAN answer-format lines and compact argument shapes (D-85, D-112), and people named by **handle** (P1, P2, ..., D-111). Each Robot R item has `answer_format: "LEAN"` and `handles` (handle → anonymous id), used offline to read answers back and to score them; `reference` stays in anonymous ids. The 43 SB-04 decisions come from fake-model runs (one per body, the pulse on); the 16 promise situations are v3's, rewritten the same way.
- **NPC prompts** as the runtime builds them now (the pulse on), anonymous ids, unchanged in kind.
- Run it with `--focal-answer LEAN` (the offline command refuses FULL or SHORT on it); compare FULL on prompts_v3. v1 to v3 are unchanged.

## prompts_v5.jsonl (G4c-1, D-116)

103 prompts (59 Robot R, 44 NPC), `ac26387ff5f2`, rebuilt with `uv run python tools/bakeoff.py build-set` (default out `prompts_v5.jsonl`):
- **NPC prompts name people by handle** (P1, P2, ..., observer-local, FN-9): the guardrails say so in one line ("People are named by handles (P1, P2, ...)."), the answer choices list handles, and each NPC item carries `handles` (handle → anonymous id) to read answers back; `reference` stays in anonymous ids. NPC items have no `answer_format` (LEAN is Robot R's).
- Robot R's items as in v4 (LEAN, handles). The SB-04 runs it comes from are today's (the pulse on, the G4b presence fix), so the decision count differs slightly from v4 (44 NPC decisions instead of 41).
- NPC validity before and after: run the offline bake-off for N3 on prompts_v4 and prompts_v5 (owner's PC; the cloud has no model files). v1 to v4 are unchanged.
