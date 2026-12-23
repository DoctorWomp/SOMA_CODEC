class_name ScenarioPlayer
extends Node
## Runs a scenario in the world (G3a, D-48): spawns the cast, then plays the event tape at exact
## ticks through the action gate, with each actor's own body limits. The scenario file Godot reads
## (godot_app/data/scenarios/) is a world-only view: no evaluator labels, measures or personas.
##
## Timing: at_tick and duration_ticks count scenario ticks at tick_hz; the world tick is 60 Hz
## (D-33), so one scenario tick is 60 / tick_hz world ticks, counted from the start tick.
##
## Start: navigation must be ready and, in a stepped run, the sidecar must have answered
## link.hello. The world always holds for one step at that point and starts on the next tick,
## whether the link was already ready or not, so the start tick never depends on timing. A live
## run never waits for the sidecar (D-44); agents that connect late miss the first samples.
## Event types mirror range_service/scenarios.py.

signal finished_run
signal avatar_joined(avatar: Avatar)   # G4c-2 (D-125): a participant who joins after the start

enum Phase { WAIT_NAV, STARTING, RUNNING, DONE }

const ROBOT_TRIMS := ["robot_trim_green", "robot_trim_teal", "robot_trim_brown"]
const VISITOR_COLORS := ["visitor_sand", "visitor_slate", "visitor_mauve"]

var world: RangeWorld
var scenario: Dictionary = {}
var link: LinkClient
var run_seed := 0
var journal_path := ""
var phase: Phase = Phase.WAIT_NAV
var start_tick := -1
var finished := false
var results: Array = []          # [{"index", "event_type", "actor_id", "reason_code"}] (evaluator)
var _events: Array = []          # [{"index", "at", "event"}] sorted by world tick
var _next := 0
var _per := 6                    # world ticks per scenario tick
## G4b (D-102): a recipe's interventions, played on the tape as the Director's pre-scheduled work.
var recipe_id := ""
## G4c-1 (D-121): {avatar_id: spawn_id} in place of the cast's spawn (a P2 participant enters out of
## Robot R's view), and the avatar a participant drives (HUMAN_INPUT: the tape never acts for it).
var spawn_overrides := {}
var participant_avatar := ""
## G4c-2 (D-125): a P2 participant joins after the start: not in the world until this many seconds
## after the run starts (0: at the start, as before). Then it is spawned at its (P2) entrance.
var join_at_s := 0.0
var _pending_join := {}          # {"avatar_id", "body_id", "spawn_id", "appearance", "presence", "controller"} until it joins
## G4c-2 (D-128): a replay tape (data/tapes/<tape_id>.json) plays `tape_avatar` (controller REPLAY_TAPE):
## its steps at their recorded sim ms, as host requests through the action gate. It does not react.
var tape_id := ""
var routes := {}                 # S2-2 (sprint 2a R4): avatar_id -> {"start", "points", "arrive_m", "leg", "done"}
var _route_entries := 0
var _route_journal := 0
var tape_avatar := ""


func _init() -> void:
	name = "ScenarioPlayer"
	process_physics_priority = -50   # after the clock, before avatars and senses


## Body ids the world must load for this scenario (with any overrides {avatar_id: body_id}).
static func body_ids(scen: Dictionary, overrides := {}) -> Array:
	var ids := []
	for avatar_id in scen["cast"]:
		var body_id := String(overrides.get(avatar_id, scen["cast"][avatar_id]["body"]))
		if not ids.has(body_id):
			ids.append(body_id)
	ids.sort()
	return ids


var tape := {}


func setup(target_world: RangeWorld, scen: Dictionary, overrides := {}) -> bool:
	world = target_world
	scenario = scen
	if tape_id != "":
		tape = WorldData.load_config("tapes", tape_id)
		if tape.is_empty() or not scen["cast"].has(tape_avatar):
			push_error("ScenarioPlayer: no tape '%s', or '%s' is not in the cast" % [tape_id, tape_avatar])
			return false
		if String(overrides.get(tape_avatar, scen["cast"][tape_avatar]["body"])) != String(tape["body_id"]):
			push_error("ScenarioPlayer: tape '%s' was recorded in a %s body" % [tape_id, tape["body_id"]])
			return false
	_per = roundi(float(SimClock.TICK_HZ) / int(scen["tick_hz"]))
	var cast_ids: Array = scen["cast"].keys()
	cast_ids.sort()
	var robots := 0
	var visitors := 0
	for avatar_id in cast_ids:
		var body_id := String(overrides.get(avatar_id, scen["cast"][avatar_id]["body"]))
		var appearance := {}
		if String(world.bodies[body_id]["kind"]) in ["HUMAN_WALKER", "SCRIPTED_CROWD"]:
			appearance = {"color": VISITOR_COLORS[visitors % VISITOR_COLORS.size()]}
			visitors += 1
		else:
			appearance = {"badge": str(robots + 1), "trim": ROBOT_TRIMS[robots % ROBOT_TRIMS.size()], "bands": robots % 3 + 1}
			robots += 1
		var spawn_id := String(spawn_overrides.get(avatar_id, scen["cast"][avatar_id]["spawn"]))
		var later := join_at_s if String(avatar_id) == participant_avatar else 0.0
		if String(avatar_id) == tape_avatar and not tape.is_empty():
			later = float(tape["start"]["at_ms"]) / 1000.0
		if later > 0.0:
			# D-125: nowhere until it joins (no body, no track, no packets).
			_pending_join = {"avatar_id": String(avatar_id), "body_id": body_id, "spawn_id": spawn_id,
				"appearance": appearance, "presence": float(scen["cast"][avatar_id].get("presence_amplitude", -1.0)),
				"controller": "REPLAY_TAPE" if String(avatar_id) == tape_avatar else "HUMAN_INPUT", "at_s": later}
			continue
		var spawned := world.spawn_at(String(avatar_id), body_id, spawn_id, appearance)
		if spawned == null:
			return false
		# The presence dial's baseline (G3e, D-74), resolved by Python from persona and directive.
		spawned.controller = String(scen["cast"][avatar_id].get("controller", "SCRIPTED"))   # D-91
		if String(avatar_id) == participant_avatar:
			spawned.controller = "HUMAN_INPUT"
		if String(avatar_id) == tape_avatar:
			spawned.controller = "REPLAY_TAPE"
		spawned.presence_baseline = float(scen["cast"][avatar_id].get("presence_amplitude", spawned.presence_baseline))
		spawned.voice = scen["cast"][avatar_id].get("voice", {})   # G5a (D-138)
	for avatar_id in cast_ids:
		var gr = scen["cast"][avatar_id].get("guided_route")
		if gr is Dictionary:
			routes[String(avatar_id)] = {"start": roundi(float(gr["start_s"]) * SimClock.TICK_HZ), "points": gr["points"],
				"arrive_m": float(gr.get("arrive_m", 0.6)), "leg": -1, "done": false}
	for operator_id in scen.get("pa_operators", []):
		world.comms.pa_operators[String(operator_id)] = true
	for i in scen["events"].size():
		var e: Dictionary = scen["events"][i]
		if participant_avatar != "" and String(e.get("actor", "")) == participant_avatar:
			continue                     # a person drives that body: the tape does not speak or move for them
		if tape_avatar != "" and String(e.get("actor", "")) == tape_avatar:
			continue                     # D-128: a replay tape plays that body
		_events.append({"index": i, "at": int(e["at_tick"]) * _per, "event": e})
	if recipe_id != "":
		var recipe := WorldData.load_config("recipes", recipe_id)
		if recipe.is_empty():
			return false
		var n: int = scen["events"].size()
		for i in recipe["interventions"].size():
			var it: Dictionary = recipe["interventions"][i]
			_events.append({"index": n + i, "at": int(it["at_tick"]) * _per, "intervention": it})
	if not tape.is_empty():
		# Journal indices after the scenario's events and the recipe's interventions.
		var base: int = scen["events"].size() + _events.filter(func(x: Dictionary) -> bool: return x.has("intervention")).size()
		for i in tape["steps"].size():
			var step: Dictionary = tape["steps"][i]
			_events.append({"index": base + i, "at": roundi(float(step["at_ms"]) * SimClock.TICK_HZ / 1000.0),
				"tape_step": step, "step": i})
	_events.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		return a["at"] < b["at"] or (a["at"] == b["at"] and a["index"] < b["index"]))
	return true


func duration_world_ticks() -> int:
	return int(scenario["duration_ticks"]) * _per


func _physics_process(_delta: float) -> void:
	match phase:
		Phase.WAIT_NAV:
			if world.is_navigation_ready():
				world.hold("link")
				if link == null or link.sidecar_ready or link.run_mode != "STEPPED":
					world.release("link")
				else:
					link.ready_changed.connect(_on_link_ready)
				phase = Phase.STARTING
		Phase.STARTING:
			_start()
			_tick()
		Phase.RUNNING:
			_tick()


func _on_link_ready(is_ready: bool) -> void:
	if is_ready:
		link.ready_changed.disconnect(_on_link_ready)
		world.release("link")


func _start() -> void:
	world.start_run(run_seed, journal_path, int(scenario["tick_hz"]))
	world.sensing_enabled = true
	start_tick = world.clock.tick
	phase = Phase.RUNNING


## Is `avatar_id` a participant still waiting to join (D-125)?
func join_pending(avatar_id: String) -> bool:
	return not _pending_join.is_empty() and String(_pending_join["avatar_id"]) == avatar_id


func _tick() -> void:
	var now := world.clock.tick - start_tick
	if not _pending_join.is_empty() and now >= roundi(float(_pending_join["at_s"]) * SimClock.TICK_HZ):
		_join()
	while _next < _events.size() and int(_events[_next]["at"]) <= now:
		if _events[_next].has("intervention"):
			world.director.from_recipe(recipe_id, _events[_next]["intervention"])
		elif _events[_next].has("tape_step"):
			_play_tape_step(int(_events[_next]["index"]), int(_events[_next]["step"]), _events[_next]["tape_step"])
		else:
			_play(int(_events[_next]["index"]), _events[_next]["event"])
		_next += 1
	_drive_routes(now)
	if now >= duration_world_ticks():
		phase = Phase.DONE
		finished = true
		finished_run.emit()


## D-125: the participant's avatar enters now, at its entrance; journaled like a tape event.
func _join() -> void:
	var j := _pending_join
	_pending_join = {}
	var a := world.spawn_at(String(j["avatar_id"]), String(j["body_id"]), String(j["spawn_id"]), j["appearance"])
	var reason := "INVALID_SCHEMA"
	if a != null:
		a.controller = String(j["controller"])
		if float(j["presence"]) >= 0.0:
			a.presence_baseline = float(j["presence"])
		reason = "OK"
	var entry := {"index": scenario["events"].size(),
		"event_type": "participant_joins" if String(j["controller"]) == "HUMAN_INPUT" else "replay_joins", "actor_id": String(j["avatar_id"]),
		"reason_code": reason}
	results.append(entry)
	world.journal_write("SCENARIO_EVENT", entry["actor_id"], entry)
	if a != null:
		avatar_joined.emit(a)


## D-128: one replay-tape step, a host request through the action gate (`tape_<id>_NNNN`), journaled
## like a tape event. A step before the body joined, or the gate's refusal, is recorded, never retried.
func _play_tape_step(index: int, step_index: int, step: Dictionary) -> void:
	var reason := "TARGET_UNKNOWN"
	var event_ids: Array = []
	if world.avatars.has(tape_avatar):
		var request_id := ("tape_%s_%04d" % [tape_id, step_index + 1]).left(64)
		var result := world.dispatcher.host_request({"schema_version": "1.0", "action_request_id": request_id,
			"agent_id": tape_avatar, "based_on_tick_id": world.clock.tick, "action": String(step["action"]),
			"args": step["args"]}, tape_avatar)
		reason = String(result["reason_code"])
		event_ids = result["resulting_event_ids"]
	var entry := {"index": index, "event_type": "replay_tape", "actor_id": tape_avatar, "reason_code": reason,
		"resulting_event_ids": event_ids}
	results.append(entry)
	world.journal_write("SCENARIO_EVENT", tape_avatar, entry)


## S2-2 (sprint 2a R4): a guided route. From its start the host walks the body through its points in order
## (one MOVE_TO per leg, through the action gate as the host), and the gate refuses the avatar's own MOVE_TO,
## YIELD and TURN_TO until the last point is reached. Each leg and the end are journaled as SCENARIO_EVENTs
## (guided_route, guided_route_end), so a replay and the evaluator see that the body was guided.
func _drive_routes(now: int) -> void:
	for avatar_id in routes:
		var r: Dictionary = routes[avatar_id]
		if r["done"] or now < int(r["start"]) or not world.avatars.has(avatar_id):
			continue
		var a: Avatar = world.avatars[avatar_id]
		if int(r["leg"]) >= 0:
			var p: Dictionary = r["points"][int(r["leg"])]
			if Vector2(a.global_position.x - float(p["x"]), a.global_position.z - float(p["z"])).length() > float(r["arrive_m"]):
				continue
		r["leg"] = int(r["leg"]) + 1
		if int(r["leg"]) >= r["points"].size():
			r["done"] = true
			world.guided.erase(avatar_id)
			_route_entry(avatar_id, "guided_route_end", "OK", [])
			continue
		world.guided[avatar_id] = true
		var q: Dictionary = r["points"][int(r["leg"])]
		_route_entries += 1
		var result := world.dispatcher.host_request({"schema_version": "1.0",
			"action_request_id": "route_%s_%02d" % [avatar_id, _route_entries], "agent_id": avatar_id,
			"based_on_tick_id": world.clock.tick, "action": "MOVE_TO",
			"args": {"destination": {"x": float(q["x"]), "z": float(q["z"])}}}, avatar_id)
		_route_entry(avatar_id, "guided_route", String(result["reason_code"]), result["resulting_event_ids"])


func _route_entry(avatar_id: String, kind: String, reason: String, event_ids: Array) -> void:
	_route_journal += 1
	var entry := {"index": scenario["events"].size() + 900 + _route_journal, "event_type": kind, "actor_id": avatar_id,
		"reason_code": reason, "resulting_event_ids": event_ids}
	results.append(entry)
	world.journal_write("SCENARIO_EVENT", avatar_id, entry)


static func _destination(w: RangeWorld, e: Dictionary) -> Dictionary:
	var args: Dictionary = e.get("args", {})
	if args.has("x"):
		return {"x": float(args["x"]), "z": float(args["z"])}
	var spawn := w.spawn_point(String(e.get("where", "")))
	if not spawn.is_empty():
		return {"x": spawn["position"].x, "z": spawn["position"].z}
	for zone in w.map_data["zones"]:
		if zone["zone_id"] == e.get("where"):
			var a: Dictionary = zone["area"]
			return {"x": (float(a["x_min"]) + float(a["x_max"])) / 2, "z": (float(a["z_min"]) + float(a["z_max"])) / 2}
	return {}


## One tape event as an action request: {"action", "args"}, or {} for an unknown event. Shared by
## the tape and the Director's TRIGGER_EVENT (G4b, D-99).
static func event_request(w: RangeWorld, e: Dictionary) -> Dictionary:
	var args: Dictionary = e.get("args", {})
	match String(e["event_type"]):
		"move_to", "avatar_approaches", "leave":
			var dest := _destination(w, e)
			return {} if dest.is_empty() else {"action": "MOVE_TO", "args": {"destination": dest}}
		"turn_to":
			return {"action": "TURN_TO", "args": {"target_id": String(args.get("target", ""))}}
		"gesture", "wave", "small_wave":
			var gesture: String = {"wave": "WAVE", "small_wave": "SMALL_WAVE"}.get(String(e["event_type"]), String(args.get("gesture", "")))
			var gargs := {"gesture": gesture}
			if args.has("target"):
				gargs["target_id"] = String(args["target"])
			return {"action": "GESTURE", "args": gargs}
		"say":
			var line := {"action": "SPEAK", "args": {"channel": "LOCAL", "text": String(args.get("text", "")), "addressee_id": args.get("to")}}
			var voice := {}
			for key in args:
				if String(key).begins_with("voice_"):      # G5a (D-138): voice_level_db, voice_rate_sps, ...
					voice[String(key).trim_prefix("voice_")] = float(args[key])
			if not voice.is_empty():
				line["voice"] = voice
			return line
		"pa_announcement":
			return {"action": "SPEAK", "args": {"channel": "PA", "text": String(args.get("text", ""))}}
	return {}


## One tape event becomes one host action request, checked by the action gate like any other.
func _play(index: int, e: Dictionary) -> void:
	var actor := String(e.get("actor", ""))
	var conv := event_request(world, e)
	var action := String(conv.get("action", ""))
	var action_args: Dictionary = conv.get("args", {})
	var reason := "INVALID_SCHEMA"
	var event_ids: Array = []
	if action != "" and world.avatars.has(actor) and (world.avatars[actor] as Avatar).controller == "HUMAN_INPUT":
		reason = "DRIVEN_BY_A_PERSON"     # G4c-2 (D-127): a possessed body; the tape does not act for it
	elif action != "" and world.avatars.has(actor):
		if conv.has("voice"):
			world.line_voice[actor] = conv["voice"]   # host only: the line's voice (G5a, D-138)
		var result := world.dispatcher.host_request({"schema_version": "1.0", "action_request_id": "tape_%04d" % (index + 1),
			"agent_id": actor, "based_on_tick_id": world.clock.tick, "action": action, "args": action_args}, actor)
		reason = String(result["reason_code"])
		event_ids = result["resulting_event_ids"]
		world.line_voice.erase(actor)
		var held = e.get("args", {}).get("hold_s")
		if action == "TURN_TO" and reason == "OK" and held != null:       # D-204: a turn that lasts
			world.held_facing[actor] = world.clock.tick + int(float(held) * SimClock.TICK_HZ)
	var entry := {"index": index, "event_type": String(e["event_type"]), "actor_id": null,
		"reason_code": reason, "resulting_event_ids": event_ids}
	if actor != "":
		entry["actor_id"] = actor
	results.append(entry)
	world.journal_write("SCENARIO_EVENT", entry["actor_id"], entry)
