class_name ParticipantController
extends Node
## The Participant seat's controls (G4c-1, T10; INTERACTION_MODES §6.1, §6.2; D-120).
##
## A person drives one HUMAN_INPUT avatar. Every move, look, line and gesture is an ordinary action
## request through the world dispatcher (principal PARTICIPANT, scope OWN_AVATAR) to the unchanged
## action gate, with that body's limits: the host still owns physics and safety, the human only
## proposes (D-91). Nothing here reaches an agent except through the world: speech is heard only
## through the hearing model, gestures only seen through the observer filter (D-39, D-40).
##
## Keys (when the chat line is not focused): W A S D walk relative to the look direction; the mouse
## looks (captured). Tab or Esc frees the cursor for the panels, the view bar and the window's own
## buttons; Tab again, or a click on the world, captures it (owner, 2026-12-01: Tab alone could be
## taken by the panels' focus keys, so the cursor keys are read before the panels see them). C
## switches first and third person; G opens the gesture menu, then 1-9 picks one (Esc closes it);
## Enter focuses the chat line. A line goes to the person in front by default (owner, 2026-12-01:
## an unaddressed line reaches listeners as "someone spoke", without the words, D-12); Shift+Enter
## or unticking "to the person in front" says it to anyone nearby. Esc leaves the line.
##
## The same methods (move, look, say, gesture, open_view) are what the keys call, and what a
## participant script calls (-- --participant-script=PATH, tests only): one JSON object per line,
## {"at_s": seconds since the run started, "op": "move"|"stop"|"look"|"say"|"gesture"|"view", ...}.

signal notice(text: String)          # feedback for the person (a refusal, a limit, nobody in front)
signal chat_focus_requested
signal gesture_menu_changed(open: bool, choices: Array)

const MAX_CHAT_CHARS := 200          # also enforced by the dispatcher (TEXT_TOO_LONG)
const MOVE_AHEAD_M := 1.5            # each held-key move aims this far ahead, renewed while held
const MOVE_RENEW_S := 0.25
const LOOK_RENEW_S := 0.3
const LOOK_MIN_CHANGE := 0.15        # radians: a smaller turn of the view does not move the head
const FRONT_MAX_M := 4.0             # "the person in front": perceived, this close, ...
const FRONT_MAX_ANGLE := 0.6         # ... and within this angle of the view direction (radians)
const MOUSE_SENSITIVITY := 0.003

var world: RangeWorld
var dispatcher: WorldDispatcher
var avatar_id := ""
var look_yaw := 0.0
var look_pitch := 0.0
var typing := false                  # the chat line has focus: keys type, they do not walk
var address_front := false           # the chat toggle: next line to the person in front
var gesture_menu_open := false
var results: Array = []              # every request and its answer, newest last (tests, the HUD)
var _n := 0
var _moving := false
var _since_move := 99.0
var _since_look := 99.0
var _last_look_yaw := INF
var _last_input := Vector2.ZERO
var camera_rig: CameraRig            # D-122: the third-person camera follows where the person looks
var _script: Array = []              # [{"at_s", "op", ...}] not yet played
var _started_ms := -1


func _init() -> void:
	name = "ParticipantController"
	process_mode = Node.PROCESS_MODE_PAUSABLE


func setup(target_world: RangeWorld, seat_dispatcher: WorldDispatcher, own_avatar: String) -> void:
	world = target_world
	dispatcher = seat_dispatcher
	avatar_id = own_avatar
	var a := own()
	if a != null:
		look_yaw = a.rotation.y


func own() -> Avatar:
	return world.avatars.get(avatar_id) if world != null else null


## One action request through the dispatcher (never straight to the gate).
func request(action: String, args: Dictionary) -> Dictionary:
	_n += 1
	var req := {"schema_version": "1.0", "action_request_id": "hum_%s_%05d" % [avatar_id, _n], "agent_id": avatar_id,
		"based_on_tick_id": world.clock.tick, "action": action, "args": args}
	var result := dispatcher.seat_action(req)
	results.append({"request": req, "result": result})
	if results.size() > 200:
		results = results.slice(results.size() - 200)
	var code := String(result.get("reason_code", result.get("code", "?")))
	if code != "OK":
		notice.emit("%s refused: %s" % [action, code])
	return result


## Walk: `input` is (strafe right, forward) in -1..1, relative to the look direction. Zero stops.
## A body that can step back and sideways keeps facing the look direction (D-122); another turns to walk.
func move(input: Vector2) -> void:
	var a := own()
	if a == null:
		return
	if input.length() < 0.1:
		if _moving:
			_moving = false
			request("YIELD", {})                    # the world's stop (YIELD halts the body)
		return
	if _moving and _since_move < MOVE_RENEW_S and input.is_equal_approx(_last_input):
		return
	var fwd := Vector3(-sin(look_yaw), 0, -cos(look_yaw))
	var right := Vector3(cos(look_yaw), 0, -sin(look_yaw))
	var dir := (fwd * input.y + right * input.x).normalized()
	var to := a.global_position + dir * MOVE_AHEAD_M
	_since_move = 0.0
	_moving = true
	_last_input = input
	var args := {"destination": {"x": snappedf(to.x, 0.01), "z": snappedf(to.z, 0.01)}}
	if a.can_hold_facing():
		# D-122 (owner, 2026-12-01): like a first-person game, the body keeps facing where the person
		# looks: W forward, S back, A and D sidestep, at the body's own backward and sideways limits.
		args["face_yaw_rad"] = snappedf(look_yaw, 0.001)
	request("MOVE_TO", args)


## Look: the view's yaw and pitch. The head follows through LOOK_AT (rate-limited); the camera
## shows what the head sees in first person.
func look(yaw: float, pitch := 0.0) -> void:
	look_yaw = wrapf(yaw, -PI, PI)
	look_pitch = clampf(pitch, -1.2, 1.2)
	if camera_rig != null:
		camera_rig.follow_yaw = look_yaw
	var a := own()
	if a == null or _since_look < LOOK_RENEW_S:
		return
	if _last_look_yaw != INF and absf(wrapf(look_yaw - _last_look_yaw, -PI, PI)) < LOOK_MIN_CHANGE:
		return
	_since_look = 0.0
	_last_look_yaw = look_yaw
	var eye := SenseModel.sensor_origin(a)
	var p := eye + Vector3(-sin(look_yaw), 0, -cos(look_yaw)) * 3.0
	request("LOOK_AT", {"point": {"x": snappedf(p.x, 0.01), "y": snappedf(eye.y, 0.01), "z": snappedf(p.z, 0.01)}})


## The person in front: the one its own senses perceive now, nearest the view direction, within
## FRONT_MAX_M and FRONT_MAX_ANGLE. Its own track id (as an agent would name them), or "".
func person_in_front() -> String:
	var a := own()
	if a == null or world.senses == null:
		return ""
	var packet: Dictionary = world.senses.latest.get(avatar_id, {})
	var best := ""
	var best_angle := FRONT_MAX_ANGLE
	for item in packet.get("observations", []):
		if item["kind"] != "VISUAL_PRESENCE" or not (item["validity"] == "OBSERVED" or item["validity"] == "DEGRADED"):
			continue
		var pos = item.get("position_estimate")
		if not pos is Dictionary or float(item.get("range_m", 99.0)) > FRONT_MAX_M:
			continue
		var to := Vector3(float(pos["x"]) - a.global_position.x, 0, float(pos["z"]) - a.global_position.z)
		var angle := absf(wrapf(atan2(-to.x, -to.z) - look_yaw, -PI, PI))
		if angle <= best_angle:
			best_angle = angle
			best = String(item["track_id"])
	return best


## Say one typed line: LOCAL to anyone nearby, or to the person in front. It becomes ordinary
## speech in the world (SPEECH_EMITTED, typed: modality TEXT_TYPED in the journal only).
func say(text: String, to_front := false) -> Dictionary:
	var line := text.strip_edges()
	if line == "":
		return {"code": "EMPTY"}
	# The length cap and the rate limit are the world's (the dispatcher refuses and logs, D-120);
	# the chat line only stops typing at MAX_CHAT_CHARS.
	var args := {"channel": "LOCAL", "text": line}
	if to_front:
		var who := person_in_front()
		if who == "":
			notice.emit("nobody in front: said to anyone nearby")
		else:
			args["addressee_id"] = who
	return request("SPEAK", args)


func gestures() -> Array:
	var a := own()
	if a == null or not bool(a.body["capabilities"]["can_gesture"]):
		return []
	return Array(a.body["gestures"])


func gesture(gesture_name: String, at_front := true) -> Dictionary:
	if not gestures().has(gesture_name):
		notice.emit("this body cannot %s" % gesture_name.to_lower())
		return {"code": "CAPABILITY_DENIED"}
	var args := {"gesture": gesture_name}
	var who := person_in_front() if at_front else ""
	if who != "":
		args["target_id"] = who
	return request("GESTURE", args)


## A view or camera request (refused and logged for anything but its own avatar, D-90, D-92).
func open_view(capability: String, target := "") -> Dictionary:
	var d := dispatcher.seat_request(capability, target)
	if d["code"] != "OK":
		notice.emit("%s refused: %s" % [capability, d["code"]])
	return d


# ---------------- keys and mouse ----------------

func _process(delta: float) -> void:
	_since_move += delta
	_since_look += delta
	_play_script()
	if typing or world == null or not _keys_active():
		return
	if get_viewport().gui_get_focus_owner() is LineEdit:
		return                              # D-127: typing in the Director console (or any text line) is not walking
	var input := Vector2(Input.get_axis("cam_left", "cam_right"), Input.get_axis("cam_back", "cam_forward"))
	move(input)


func _keys_active() -> bool:
	return DisplayServer.get_name() != "headless"


## Free the cursor (for the panels and the window's buttons) or capture it again to look around.
func toggle_cursor() -> void:
	set_cursor_free(Input.mouse_mode == Input.MOUSE_MODE_CAPTURED)


func set_cursor_free(free: bool) -> void:
	if not _keys_active():
		return
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE if free else Input.MOUSE_MODE_CAPTURED
	notice.emit("cursor free: click a panel or the window's buttons · Tab or a click on the world looks again" if free
		else "")


## The cursor keys come first, before any panel can take Tab for its own focus moves.
func _input(event: InputEvent) -> void:
	if typing or world == null or not (event is InputEventKey):
		return
	var k := event as InputEventKey
	if not k.pressed or k.echo:
		return
	if k.keycode == KEY_TAB:
		toggle_cursor()
		get_viewport().set_input_as_handled()
	elif k.keycode == KEY_ESCAPE and not gesture_menu_open and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		set_cursor_free(true)
		get_viewport().set_input_as_handled()


func _unhandled_input(event: InputEvent) -> void:
	if typing or world == null:
		return
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		var rel := (event as InputEventMouseMotion).relative
		look(look_yaw - rel.x * MOUSE_SENSITIVITY, look_pitch - rel.y * MOUSE_SENSITIVITY)
	elif event is InputEventMouseButton and (event as InputEventMouseButton).pressed \
			and (event as InputEventMouseButton).button_index == MOUSE_BUTTON_LEFT and Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
		set_cursor_free(false)              # a click on the world (no panel took it): look around again
		get_viewport().gui_release_focus()  # ... and the keyboard comes back from any text line (Godot keeps it)
		get_viewport().set_input_as_handled()
	elif event is InputEventKey and (event as InputEventKey).pressed and not (event as InputEventKey).echo:
		var key := (event as InputEventKey).keycode
		if key == KEY_ENTER or key == KEY_KP_ENTER:
			chat_focus_requested.emit()
			get_viewport().set_input_as_handled()
		elif key == KEY_G:
			gesture_menu_open = not gesture_menu_open
			gesture_menu_changed.emit(gesture_menu_open, gestures())
			get_viewport().set_input_as_handled()
		elif gesture_menu_open and key == KEY_ESCAPE:
			gesture_menu_open = false
			gesture_menu_changed.emit(false, [])
		elif gesture_menu_open and key >= KEY_1 and key <= KEY_9:
			var i := key - KEY_1
			var list := gestures()
			if i < list.size():
				gesture(String(list[i]))
			gesture_menu_open = false
			gesture_menu_changed.emit(false, [])
			get_viewport().set_input_as_handled()


# ---------------- participant scripts (tests) ----------------

func load_script(path: String) -> bool:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		push_error("participant: cannot read script %s" % path)
		return false
	while not f.eof_reached():
		var line := f.get_line().strip_edges()
		if line == "" or line.begins_with("#"):
			continue
		var step = JSON.parse_string(line)
		if step is Dictionary and step.has("at_s") and step.has("op"):
			_script.append(step)
	_script.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return float(a["at_s"]) < float(b["at_s"]))
	return true


func _play_script() -> void:
	if _script.is_empty() or world == null or world.clock == null:
		return
	var now_ms := SimClock.ms_at(world.clock.tick)
	if _started_ms < 0:
		_started_ms = now_ms
	while not _script.is_empty() and (now_ms - _started_ms) >= int(float(_script[0]["at_s"]) * 1000.0):
		play_step(_script.pop_front())


## One scripted step (participant scripts; the Director's driving steps while it possesses a body, D-127).
func play_step(step: Dictionary) -> void:
	match String(step.get("op", "")):
		"move":
			_since_move = 99.0
			move(Vector2(float(step.get("right", 0.0)), float(step.get("forward", 1.0))))
		"stop":
			move(Vector2.ZERO)
		"look":
			_since_look = 99.0
			look(float(step.get("yaw", look_yaw)), float(step.get("pitch", 0.0)))
		"look_at_avatar":
			# Tests: face another avatar (as a person would turn to look at them).
			var target: Avatar = world.avatars.get(String(step.get("avatar", "")))
			var a := own()
			if target != null and a != null:
				var to := target.global_position - a.global_position
				_since_look = 99.0
				_last_look_yaw = INF
				look(atan2(-to.x, -to.z))
		"walk_toward":
			# Tests: walk up to another avatar (one MOVE_TO, stopping short of them), as a person would.
			var who: Avatar = world.avatars.get(String(step.get("avatar", "")))
			var me := own()
			if who != null and me != null:
				var gap := who.global_position - me.global_position
				var stop := float(step.get("stop_m", 1.6))
				var to := me.global_position + gap.normalized() * maxf(0.0, gap.length() - stop)
				look(atan2(-gap.x, -gap.z))
				_moving = true
				request("MOVE_TO", {"destination": {"x": snappedf(to.x, 0.01), "z": snappedf(to.z, 0.01)}})
		"walk_to":
			# Tests (G5a, FN-12): walk to a point (one MOVE_TO), looking where it goes, as a person would.
			var me2 := own()
			if me2 != null:
				var dest := Vector3(float(step.get("x", 0.0)), 0.0, float(step.get("z", 0.0)))
				var way := dest - me2.global_position
				look(atan2(-way.x, -way.z))
				_moving = true
				request("MOVE_TO", {"destination": {"x": snappedf(dest.x, 0.01), "z": snappedf(dest.z, 0.01)}})
		"say":
			say(String(step.get("text", "")), bool(step.get("to_front", false)))
		"gesture":
			gesture(String(step.get("gesture", "WAVE")), bool(step.get("at_front", true)))
		"view":
			open_view(String(step.get("capability", "")), String(step.get("target", "")))
