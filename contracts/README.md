# Contracts v1

JSON Schema (draft 2020-12) files that define every message, record and config format (D-27). Python validates them with `jsonschema`; Godot validates the same files from G1–G2. **These files are the source of truth:** change a schema first, then its examples, the Python code, the Godot consumers and the tests (CLAUDE.md).

## Files

| Contract | Audience | What it is |
|---|---|---|
| `common` | shared | Building blocks: ids, ticks, `validity`, read labels, scopes, channels, layer mask, poses, the evaluator-only field list |
| `envelope` | transport | WebSocket wrapper; the payload is checked against the schema its `type` names |
| `observation` | **agent** | What one observer's simulated senses received at one tick |
| `delta_feature` | **agent** | One ΔP channel: `normalized_delta`, or `null` plus `null_reason` |
| `hypothesis` | **agent** | One candidate reading with a read label (`COMMIT`/`LEAN`/`HELD_OPEN`/`UNKNOWN`) |
| `action_request` | **agent** | An action an agent proposes; arguments are checked per action |
| `action_result` | **agent** | The host's accept/reject answer with a reason code |
| `memory_item` | **agent** | One item in an agent's own memory stores, with scope and source |
| `comms_event` | evaluator | Router record of a message, including who it was and wasn't delivered to |
| `intervention` | evaluator | A journaled Director action; taints the run unless pre-scheduled |
| `run_manifest` | evaluator | How a run was set up: seed, versions, per-avatar policy/mask/sensors |
| `journal_entry` | evaluator | One line of the JSONL event journal |
| `decision_record` | evaluator | One agent decision: triggers, context sizes per section, model calls with responses (record and replay), the requests it made (G3a, D-49–D-51) |
| `map`, `persona`, `body`, `scenario`, `preset`, `expression`, `directive` | config | The YAML content files in `configs/` |
| `pulse` | config | The pulse protocol settings, configs/pulse.yaml (G3c-2, D-61) |
| `permissions` | config | Who may do what: seats, internal principals, capabilities and scopes, configs/permissions.yaml (G4a, D-90) |
| `recipe` | config | Director interventions saved to be scheduled again, configs/recipes/ (G4b, D-102) |
| `replay_tape` | config | One body's accepted actions and lines from a Participant run, replayed through the action gate, configs/tapes/ (G4c-2, D-128) |
| `rating` | evaluator | One after-run rating of a Robot R line, RUN/ratings.jsonl beside the journal (G4c-2, D-129) |
| `viewer_record` | viewer | One line of a run's viewer feed: `OBSERVER` (one observer's own records) or `EVALUATOR` (evaluator truth) (G4a, D-93) |
| `model_catalog`, `inference`, `model_registry` | config | The pinned model files, the real-model settings and the local (git-ignored) list of model files on this machine (G3b, D-57) |

`x-audience` in each file records its audience. **Agent-facing contracts can never carry evaluator-only fields** (private goals, scenario labels, delivery lists; the list is `common.schema.json#/$defs/evaluator_only_field`). Tests insert every one of those names at every level of every agent-facing example and check that each is rejected.

## Shared rules

- Unknown fields are rejected everywhere (`additionalProperties: false`). Where an object's shape depends on a `kind`, `action` or `type`, it is marked `x-closed-by` and closed by one rule per value; a test checks that every value has a rule.
- Ticks and times are non-negative integers. Seeds are capped at 2^53−1 so Godot reads them exactly.
- Missing or stale evidence is `null` with a reason, never `0`.
- Enum values are `UPPER_SNAKE`; envelope `type` values are dotted lowercase (`world.observation`), as in the Blueprint.
- Positions use Godot's frame: floor is x/z, y is up, yaw 0 faces −z, positive yaw and bearing turn left (D-29).
- Every top-level contract has a `schema_version`. An incompatible change bumps it. All contracts are at `1.0` except **`body`, at `2.0`** (D-37); `common.schema.json` holds each version.
- The link between Godot and Python (D-44) adds envelope types `link.hello` and `link.heartbeat`; the session token is never in an envelope.
- Expressions (D-46, D-52): one shared `expression` object (gesture, glyph, light state) used by GESTURE-channel `comms_event`s and `VISUAL_EXPRESSION` observations. The `EXPRESS` action names an entry of the expression catalog (`configs/expressions/`, contract `expression`).
- G3a (D-48): envelope type `link.step` for stepped runs; journal kinds `SCENARIO_EVENT` and `EXPRESSION_SHOWN`; optional scenario fields `pa_operators`, `directive`, `pin_cognition`, `task_goal`. All backward-compatible, versions unchanged.
- Rig step A (D-56): optional `amplitude` and `tempo` (`prosody_factor`, 0.5–1.5) on `GESTURE` and `EXPRESS` actions, on catalog entries and on the `GESTURE_PERFORMED` journal payload (only when given); an optional `rig` block in `body`. All backward-compatible, versions unchanged.
- G3b (D-57): new config contracts `model_catalog` (configs/models/catalog.yaml), `model_registry` (the git-ignored models/registry.local.yaml) and `inference` (configs/inference.yaml). No message contract changed.
- G3c-1 (D-59): `inference` gains optional `vram` (budget, reserve, compute buffer, FALLBACK/WARN) and `personas` (snapshots, prewarm, system_prefix); `decision_record` model calls gain optional `server`, `slot` and `prefix_state`, and `activity` is reserved (null only) for G3c-2. All backward-compatible, versions unchanged.
- G3c-2 (D-60, D-61): `decision_record.activity` now holds an activity (`common` `activity_kind`, `wake_condition`, with `horizon` reserved for G5); new trigger values `WAKE_CONDITION` and `PULSE_REVIEW`; optional model-call field `other_server_busy_ms`; scenario fields `pulse` and `post_duty`; new config contract `pulse`. All backward-compatible, versions unchanged.
- G3f/G3g (D-77, D-78, D-85, D-86, D-89): `inference` `focal.answer` takes FULL, SHORT or LEAN; optional `gpu_guard.hold` (ALL, DECISIONS) and top-level `salvage`; `decision_record` model calls gain optional `salvaged` (the field cut off, the actions used). All backward-compatible, versions unchanged.
- G3h (D-110): `decision_record` model calls gain optional `activity_dropped` (the rule kind an answer's activity broke, the actions kept); `fallback.reason` gains `FN1_HELD`. Observer-local handles (D-111) never reach a contract: requests, packets and the journal keep the anonymous ids. All backward-compatible, versions unchanged.
- G4a (D-90, D-93): new config contract `permissions` and the record contract `viewer_record` (audience `viewer`: never sent to an agent; its `OBSERVER` records may not use an evaluator lane, and its `sight` tracks are anonymous ids only). No message contract changed; the live viewer feed is files, not link messages.
- G4b (D-97 to D-103): journal kind `INTERVENTION` (the request, `APPLIED` or `REFUSED` with a reason, and the existing `intervention` record); envelope types `director.request`, `director.result` and `director.intervention`; `run_manifest.interventions` (intervention-assisted, counts by type, recipes); `viewer_record` kinds `intervention` (observer audience, a run-level marker without a directive's text) and `intervention_detail` (evaluator: before and after); permissions capabilities `INFLUENCE` and `INSPECT_AGENT`; new config contract `recipe`. The `intervention` contract itself is unchanged. All backward-compatible (a run without interventions writes none of them), versions unchanged.
- G4c-1 (D-117, D-118, D-120, D-121): `journal_entry` `speech_emitted` gains optional `modality` (TEXT_TYPED for a participant's typed line; journal only, never in an observation); `run_manifest` gains optional `participant` (seat, avatar, entry, how declared, spawn, live, not repeatable, exploratory, scripted); `permissions` gains `VIEW_SPEECH_GLOBAL`, `VIEW_SPEECH_LOCAL`, `VIEW_CUES`. The panels' line files (`viewer/speech_global.jsonl`, `viewer/lines_observer.jsonl`) are display files with no contract of their own (range_service/viewer/lines.py). All backward-compatible, versions unchanged.
- G4c-2 (D-125 to D-129): `journal_entry` `speech_emitted.modality` gains REPLAY_TAPE (a replay tape's line), and `intervention_journal.reason` gains NOT_POSSESSABLE, ALREADY_POSSESSING, NOT_POSSESSED; `envelope` `director_request` gains type POSSESS with operations POSSESS and RELEASE (and the same reasons in `director_result`); `run_manifest` gains `participant.join_at_s`, `tape`, and POSSESS in `interventions.by_type`; `viewer_record` gains the evaluator lane `truth_controller` (join, reveal, possession, tape); `permissions`: POSSESS built, ACT_IN_WORLD for the Director's possessed body; new config contract `replay_tape` and record contract `rating`. A participant's join and a tape's steps are `SCENARIO_EVENT`s (`participant_joins`, `replay_joins`, `replay_tape`). All backward-compatible (a run without a person, possession or tape writes none of them), versions unchanged.
- G4d (D-130 to D-134): `action_result` gains optional `resolved` (a MOVE_TO goal on a ramp or the stairs, as the point the body goes to: ON_LINK or NEAREST_REACHABLE); `observation` gains optional `self_motion` (BLOCKED: the observer's own body could not reach its goal); `journal_entry` gains the kind `MOVE_BLOCKED`; `decision_record` gains the trigger `MOVE_BLOCKED`; `body` gains optional `motion.max_step_down_m`. All backward-compatible (written only when they happen), versions unchanged.
- G5a (D-137 to D-149): `observation`: `AUDIO_SPEECH.value.addressed_to_observer` becomes optional (absent on the honest arm A0, D-137); on A0 a speech item's `value` carries `onset_ms` and `voice` (or `null` with `voice_reason`, D-138); a new item kind `AUDIO_SPEECH_END` (D-138); `validity_reason` gains NOT_ASSOCIATED, SOURCE_NOT_LOCALISED and SELF_MOTION_BLUR (HAZE, D-142); `VISUAL_PRESENCE` gains optional `possibly_same_as` (D-143). `common` gains `$defs/voice`; `persona` and `body` gain optional `voice` (D-138). `scenario` gains optional `haze_conditions` (D-142). `journal_entry`: `RUN_STARTED` gains optional `conditions` (only when not main's default), `SPEECH_EMITTED` optional `voice` (a line whose voice the scenario set). `decision_record` gains the trigger `SPEECH_NEARBY` (D-141) and a call's optional `cut_at_cap` (D-147). `action_result`: `resolved.how` gains LINK_LANDING (D-146). All backward-compatible (AO packets and journals are unchanged byte for byte), versions unchanged.
- Gestures come from one shared vocabulary, `common.schema.json#/$defs/gesture`, used by `body`, `action_request` and `observation` (D-36). Expression channels likewise (`SPEECH`, `FACE`, `LIGHT`).
- S2c (D-184): `decision_record` model calls gain optional `stream` (`first_content_ms`, `content_chunks`, `server_tokens`; sprint 2b had written it without the schema, FN-25) and `wall` (`started_unix_ms`, `ended_unix_ms`). All backward-compatible, versions unchanged.
- S2c round 2 (D-187): `decision_record` `context.tokenizer` gets its own grammar (`approx_chars_v1`, or `llama_tokenize:<model>[@<revision>][+approx_fallback]`; the general pattern had refused every real model's name, FN-27) and `model_call.provider` gains `SIMGPU` (FN-28). Names recorded earlier still validate. Backward-compatible, versions unchanged.
- S2c5 (D-195): `journal_entry` `scenario_event` gains optional `cue`, the participant controller's geometry at a cue's firing tick (evaluator truth, journal only). Backward-compatible (written only when a cue fires), versions unchanged.
- S2-4 (D-196): `hypothesis` gains optional fields for PRISM's question (`question_id`, `candidate`, `candidate_track_id`, `competing_candidates`, `contradicting_evidence`, `evidence_time_ms`, `revises_hypothesis_id`, `revision_cause`, `basis`, `coverage`, `unavailable_evidence`, `would_resolve`, `rules_version`); `horizon` gains optional `prism` (mode OFF or SHADOW). Backward-compatible, versions unchanged.
- S2d (D-197): `hypothesis` gains optional `recipient_tracks` (whom a line may have been for, each with their own evidence and read); `horizon` `prism` also accepts `prism_rules_v1`, named whole (`rules_version` and `mode` only). Backward-compatible, versions unchanged.
- S2d2 (D-198): `horizon` `prism` also accepts `prism_rules_v2`, named whole. Version unchanged.

## Examples

`examples/<contract>/valid/*.json` must pass. `examples/<contract>/invalid/*.json` must fail, and `invalid/_expect.json` names the JSON Schema keyword each one should fail on (for example `additionalProperties` or `minimum`), so an example can't "pass" by failing for an unrelated reason.

Check everything with `uv run python tools/check.py` (see [docs/BUILD_AND_RUN.md](../docs/BUILD_AND_RUN.md)).
