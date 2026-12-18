class_name Avatar
extends CharacterBody3D
## An avatar's body: collider, navigation and movement limits from its body config
## (configs/bodies/*.yaml). Controllers (scripted demo now; agents from G3) only set goals.
## The body enforces its own speed, acceleration and turn rate, whatever asks it to move.
##
## Movement happens only in the fixed physics step (60 Hz). Avatars move along their
## facing direction and turn at a limited rate, turning on the spot when facing away.
##
## The head (G3e, D-72): a body with a neck (the legged and wheeled humanoids, config `head`) has
## a head yaw and pitch that are world state, like position: they turn toward the gaze target at
## the neck's speed, within its limits, every physics tick, and the sight cone, the direction of a
## gesture and the visor's visibility follow them. A body without a neck (the quadrupeds, people
## until rig step C) keeps its head fixed to the body (head_yaw = head_pitch = 0).

signal goal_reached(avatar: Avatar)
signal move_blocked(avatar: Avatar)   # G4d (D-134): it stopped: stuck after one re-plan

enum Mode { IDLE, NAVIGATE, DIRECT, TURN }

const GRAVITY := 9.8
const ARRIVE_DISTANCE_M := 0.25
const PERSON_GAP_M := 0.4            # G4d (D-134): a MOVE_TO toward a person stops this far from their body
const STUCK_WINDOW_TICKS := 180
const STUCK_MIN_PROGRESS_M := 0.05
## G4d (D-133): how far a body may step down when its config does not say (one stair step).
const DEFAULT_STEP_DOWN_M := 0.20
## D-134: a body that moves but gets no nearer its goal (pushed back and forth beside an edge) for this
## long, by less than this, is stuck too. Long enough for an avoidance sidestep to pass.
const NO_PROGRESS_TICKS := 540
const NO_PROGRESS_M := 0.25
const EDGE_PROBE_M := 0.06           # how far past its footprint the step-down guard looks
const GESTURE_DURATION_TICKS := RigSpec.GESTURE_BASE_TICKS   # 1.5 s at tempo 1; tempo divides it (D-56)
const GAZE_HOLD_TICKS := 180              # a LOOK_AT holds the head on its target for 3 s
const AMBIENT_HOLD_TICKS := 1 << 40        # an ambient display is held until replaced (D-73)
## Local avoidance (D-42): RVO on the world's shared avoidance map, so bodies of every size
## steer around each other even though each size plans paths on its own navigation map.
const AVOID_MARGIN_M := 0.15
const AVOID_NEIGHBOR_DISTANCE_M := 5.0
const AVOID_TIME_HORIZON_S := 2.0
# G5b A3 (D-153, FN-14): poor progress toward one path point. Checked every WAYPOINT_CHECK_TICKS while
# following a navigation path (not on a link's leg); "poor" is less than WAYPOINT_MIN_PROGRESS_M nearer.
const WAYPOINT_CHECK_TICKS := 45
const WAYPOINT_MIN_PROGRESS_M := 0.10
const MAX_DETOURS := 2                    # bounded retry per goal; then D-134's re-plan and block, as before
const DETOUR_MARGIN_M := 0.10             # the alternative point lies this far beyond the avoidance clearance
const DETOUR_MAX_PATH_M := 4.0            # the way round must be this short (a local repair)
const RING_POINTS := 12                   # points round a standing body considered for the way round
const DETOUR_LINK_END_M := 0.6            # a link's end is never displaced (the entrance waits or blocks)
const STANDING_SPEED := 0.15              # a body slower than this counts as standing
const HELD_SHARE := 0.8                   # the stall is avoidance's: it held the body back this share of the window

var avatar_id := ""
## Who drives this body (D-91): SCRIPTED, LLM_AGENT, HUMAN_INPUT or REPLAY_TAPE. Swapping it changes
## only who may send this body's actions (the world dispatcher checks it); the body, its senses,
## COMMS and the action gate stay the same. Not in the journal: it changes nothing the world does.
var controller := "SCRIPTED"
var voice: Dictionary = {}           # G5a (D-138): its persona's voice features, resolved by Python at export
var body: Dictionary = {}
var kind := ""
var radius := 0.25                   # turning radius: the circle the body sweeps turning on the spot
var nav_radius := 0.25               # turning radius on the navigation grid; selects the navigation map
var footprint := Vector2(0.5, 0.5)   # collider length (along facing) and width, meters
var height := 1.7
var sensor_mount_height := 1.6
var max_speed := 1.0
var max_accel := 1.0
var max_turn_rate := 1.0
var max_backward_speed := 0.0      # D-122: 0 = cannot walk backward keeping its facing
var max_sideways_speed := 0.0      # D-122: 0 = cannot step sideways
var hold_yaw := NAN                # D-122: the facing a MOVE_TO keeps while walking (NAN: face the path)
var max_step_down := DEFAULT_STEP_DOWN_M   # D-133: the deepest edge it may go down (motion.max_step_down_m)
## G4d (D-131): a straight drive along a link's centre line ({"to": Vector3, "then": Vector3 or null}), and
## a link leg to take after the navigation in progress ({} when none).
var _leg := {}
var _then := {}                      # G5a C2: {"face": yaw | Avatar | null} after finishing a link first
var _leg_after_nav := {}
var blocked := false                 # D-134: it stopped because it could not reach its goal
var _arrive_m := ARRIVE_DISTANCE_M     # D-134: how near the goal counts as there (farther for a person)
var blocked_since_ms := -1
var _replans := 0
## G5b A3 (D-153): the host's local repair of a stalled approach; off only for comparisons (tools/ramp_cases.py).
static var local_repair := true
var detours := 0                     # G5b A3 (D-153): reachable alternatives taken for this goal
var avoidance_bypassed_ticks := 0    # G5b A3: ticks it followed its path past an avoidance stall, nothing in the way
var _detour := {}                    # {"resume": Vector3, "desired": float, "around": avatar id} while detouring
var _wp := Vector3.INF               # the path point it is heading for, and how far it was at the last check
var _wp_dist := 0.0
var _wp_ticks := 0
var _wp_held_ticks := 0              # ticks in this check window that local avoidance held it back
var _avoid_bypass := false
var nav_mask := Layers.NAV_FLOOR
var mode: Mode = Mode.IDLE
var goal := Vector3.ZERO
var last_goal_reached := false       # whether the last navigation ended at its goal
var links_used: Array[String] = []   # every nav link entered, in order (e.g. "platform_ramp")
var _link_here := ""                  # the link under the body last tick (G5b A6)
var stuck := false
var ever_stuck := false
var speed := 0.0                     # current forward speed, m/s
var contacts: Dictionary = {}        # other avatar id -> ticks in contact (from physics)
var current_gesture := ""            # last gesture the body accepted
var refused_gestures: Array[String] = []
var current_expression := ""         # last expression shown (G3a, D-52)
var avoidance_enabled := true
var world: RangeWorld
var nav_agent: NavigationAgent3D
var model: Node3D
## Skeleton settings (RigSpec.for_body); empty for bodies without a skeleton yet (visitors).
var rig_spec: Dictionary = {}

var _direct_velocity := Vector3.ZERO
var _turn_yaw := 0.0
var _hold_dir := Vector3.ZERO      # D-122: the last walking direction while holding a facing
var _gesture := {}                   # {"gesture", "event_id", "start_tick", "duration", "until_tick", "amplitude", "tempo"}
var _previous_gesture := {}          # the gesture the current one replaced, while it fades out
var _gaze := {}                      # {"target_id" or "point", "until_tick"}: the head's target (world state with a neck, D-72)
var head_yaw := 0.0                  # host-owned head yaw relative to the body, radians, positive left (D-29, D-72)
var head_pitch := 0.0                # host-owned head pitch, radians, positive up
var neck := {}                       # {} = no neck; else {"yaw", "pitch_min", "pitch_max", "speed"} in radians
var presence_baseline := 0.5         # the presence dial's configured baseline (G3e, D-74), 0 subtle ... 1 performative
var _expression := {}                # {"expression_id", "event_id", "until_tick", "glyph_id", "light", ...}
var _last_expression_tick := -1000
var _avoid_rid: RID
var _safe_velocity := Vector3.ZERO
var _has_safe_velocity := false
var _progress_anchor := Vector3.ZERO
var _progress_left := 0.0
var _progress_ticks := 0
var _slow_ticks := 0


func setup(id: String, body_config: Dictionary, appearance := {}) -> void:
	avatar_id = id
	name = id
	body = body_config
	kind = String(body_config["kind"])
	var collider: Dictionary = body_config["dimensions"]["collider"]
	footprint = Vector2(float(collider["length_m"]), float(collider["width_m"]))
	radius = Bodies.turning_radius(body_config)
	nav_radius = Bodies.nav_radius(body_config)
	height = float(body_config["dimensions"]["height_m"])
	sensor_mount_height = float(body_config["sensors"]["mount_height_m"])
	var motion: Dictionary = body_config["motion"]
	max_step_down = float(motion.get("max_step_down_m", DEFAULT_STEP_DOWN_M))
	max_speed = float(motion["max_speed_m_s"])
	max_accel = float(motion["max_accel_m_s2"])
	max_turn_rate = float(motion["max_turn_rate_rad_s"])
	max_backward_speed = float(motion.get("max_backward_speed_m_s", 0.0))
	max_sideways_speed = float(motion.get("max_sideways_speed_m_s", 0.0))
	nav_mask = Layers.nav_mask_for(body_config)
	var head: Dictionary = body_config.get("head", {})
	if bool(head.get("neck", false)):
		neck = {"yaw": deg_to_rad(float(head["yaw_limit_deg"])),
			"pitch_min": deg_to_rad(float(head["pitch_limit_deg"]["min"])),
			"pitch_max": deg_to_rad(float(head["pitch_limit_deg"]["max"])),
			"speed": deg_to_rad(float(head["turn_speed_deg_s"]))}

	collision_layer = Layers.AVATARS
	collision_mask = Layers.collision_mask_for(body_config)
	motion_mode = CharacterBody3D.MOTION_MODE_GROUNDED
	floor_max_angle = deg_to_rad(46.0)
	floor_snap_length = 0.3
	floor_constant_speed = true

	var cs := CollisionShape3D.new()
	cs.name = "Collider"
	match String(collider["shape"]):
		"BOX":
			cs.shape = box_collider(footprint, height, Layers.has_capability(body_config, "can_use_stairs"))
		"CYLINDER":
			var cylinder := CylinderShape3D.new()
			cylinder.radius = footprint.y / 2
			cylinder.height = height
			cs.shape = cylinder
		_:
			var capsule := CapsuleShape3D.new()
			capsule.radius = footprint.y / 2
			capsule.height = height
			cs.shape = capsule
	cs.position.y = height / 2
	add_child(cs)

	rig_spec = RigSpec.for_body(body_config)
	match kind:
		"LEGGED_HUMANOID", "WHEELED_HUMANOID":
			model = HumanoidModel.create(height, rig_spec, appearance)
		"QUADRUPED":
			model = QuadrupedModel.create(footprint.x, rig_spec, appearance)
		_:
			model = VisitorModel.create(footprint.y / 2, height, String(appearance.get("color", "visitor_slate")), id)
	add_child(model)
	if kind != "HUMAN_WALKER" and kind != "SCRIPTED_CROWD":
		RobotParts.name_tag(model, id, height / model.scale.y)

	# Where the observer filter (G2) will cast sight lines from.
	var mount := Marker3D.new()
	mount.name = "SensorMount"
	mount.position = Vector3(0, sensor_mount_height, 0)
	add_child(mount)

	nav_agent = NavigationAgent3D.new()
	nav_agent.name = "NavAgent"
	nav_agent.navigation_layers = nav_mask
	nav_agent.radius = nav_radius
	nav_agent.height = height
	nav_agent.path_desired_distance = 0.4
	nav_agent.target_desired_distance = ARRIVE_DISTANCE_M
	nav_agent.avoidance_enabled = false
	nav_agent.link_reached.connect(_on_link_reached)
	add_child(nav_agent)


## Collider for a BOX body. Bodies that can use stairs step over edges with their legs, so the
## lower front and back edges are bevelled by BEVEL_M and the body glides onto the stairs'
## walking surface. Wheeled boxes stay flat-bottomed, so the real steps stop them (D-37).
const BEVEL_M := 0.10


static func box_collider(size_lw: Vector2, h: float, legged: bool) -> Shape3D:
	if not legged:
		var flat := BoxShape3D.new()
		flat.size = Vector3(size_lw.y, h, size_lw.x)
		return flat
	var half_l := size_lw.x / 2
	var half_w := size_lw.y / 2
	var bevel := minf(BEVEL_M, h / 3)
	var pts := PackedVector3Array()
	for sx in [-half_w, half_w]:
		pts.append_array([
			Vector3(sx, h / 2, -half_l), Vector3(sx, h / 2, half_l),
			Vector3(sx, -h / 2 + bevel, -half_l), Vector3(sx, -h / 2 + bevel, half_l),
			Vector3(sx, -h / 2, -half_l + bevel), Vector3(sx, -h / 2, half_l - bevel)])
	var shape := ConvexPolygonShape3D.new()
	shape.points = pts
	return shape


func attach_navigation(map: RID) -> void:
	nav_agent.set_navigation_map(map)


## Join a world: its journal, events and shared avoidance map.
func attach_world(target_world: RangeWorld) -> void:
	world = target_world
	_link_here = world.link_at(position)
	_avoid_rid = NavigationServer3D.agent_create()
	NavigationServer3D.agent_set_map(_avoid_rid, world.avoidance_map)
	NavigationServer3D.agent_set_use_3d_avoidance(_avoid_rid, false)
	NavigationServer3D.agent_set_radius(_avoid_rid, radius + AVOID_MARGIN_M)
	NavigationServer3D.agent_set_height(_avoid_rid, height)
	NavigationServer3D.agent_set_max_speed(_avoid_rid, max_speed)
	NavigationServer3D.agent_set_neighbor_distance(_avoid_rid, AVOID_NEIGHBOR_DISTANCE_M)
	NavigationServer3D.agent_set_max_neighbors(_avoid_rid, 16)
	NavigationServer3D.agent_set_time_horizon_agents(_avoid_rid, AVOID_TIME_HORIZON_S)
	NavigationServer3D.agent_set_position(_avoid_rid, global_position)
	NavigationServer3D.agent_set_avoidance_callback(_avoid_rid, _on_safe_velocity)
	NavigationServer3D.agent_set_avoidance_enabled(_avoid_rid, true)


func _exit_tree() -> void:
	if _avoid_rid.is_valid():
		NavigationServer3D.free_rid(_avoid_rid)
		_avoid_rid = RID()


func _on_safe_velocity(safe: Vector3) -> void:
	_safe_velocity = Vector3(safe.x, 0, safe.z)
	_has_safe_velocity = true


## Walk to a point using navigation (only links this body's capabilities allow). With `face_yaw`
## (D-122), the body keeps turning toward that yaw instead of the path, and walks backward or
## sideways where the path asks, within its backward and sideways speed limits.
func navigate_to(target: Vector3, face_yaw := NAN, arrive_m := ARRIVE_DISTANCE_M) -> void:
	hold_yaw = wrapf(face_yaw, -PI, PI) if not is_nan(face_yaw) else NAN
	_arrive_m = arrive_m
	nav_agent.target_desired_distance = arrive_m
	goal = target
	last_goal_reached = false
	blocked = false
	_replans = 0
	detours = 0
	_detour = {}
	_wp = Vector3.INF
	_avoid_bypass = false
	_leg = {}
	_leg_after_nav = {}
	_then = {}
	mode = Mode.NAVIGATE
	_plan_with_links(target)
	_reset_progress()                     # after planning: progress counts toward this goal


## G4d (D-131): links (a ramp, the stairs) are driven along their centre line. A body on a link finishes
## it to the end that makes the trip shorter before a new path starts (never over a side); a goal on a
## link (D-130, ON_LINK) is reached by navigating to the link's entry end, then driving the line to it.
func _plan_with_links(target: Vector3) -> void:
	var here := world.link_at(global_position) if world != null else ""
	var there := world.link_at(target) if world != null else ""
	if here != "" and there == here:
		_leg = {"to": world.on_link_line(here, target), "then": null, "link": here}
		_record_link(here)
		return
	if here != "":
		# G5a C2: a goal on another link is reached by that link's entry: leave this one by the end that leads there.
		var next := world.link_entry(there, global_position) if there != "" else target
		_leg = {"to": world.link_exit(here, global_position, next), "then": target, "link": here}
		_record_link(here)
		return
	if there != "":
		var entry := world.link_entry(there, global_position)
		nav_agent.target_position = entry
		# G5a C2: the walk to the entry ends at the entry (a person's arrival distance is for the leg's end): ended
		# a metre short, the leg started beside the link and drove into its side or its curb (owner's SB-04 run).
		nav_agent.target_desired_distance = ARRIVE_DISTANCE_M
		_leg_after_nav = {"to": world.on_link_line(there, target), "then": null, "link": there}
		return
	nav_agent.target_position = target


## G5a C1, amended by G5b A6 (D-154): links_used lists each crossing once. A link is recorded when the
## body's centre enters its footprint (_note_link), whoever moves it: a leg it drives (D-131), a path through
## the NavigationLink3D, or a person walking. G5a recorded it when a leg started and when navigation reached
## the link's start (link_reached), so a body waiting at an occupied entrance listed the ramp twice with no
## crossing (FN-14, the review's probe). A new goal mid-ramp continues the same crossing.
func _record_link(_link_id: String) -> void:
	pass


func _note_link() -> void:
	if world == null:
		return
	var here := world.link_at(global_position)
	if here != _link_here and here != "":
		links_used.append(here)
	_link_here = here


## Push the body in a direction without navigation. For tests: shows that the host's
## collision and body limits hold even when navigation is bypassed.
func drive(velocity_request: Vector3) -> void:
	_direct_velocity = Vector3(velocity_request.x, 0, velocity_request.z)
	mode = Mode.DIRECT
	_reset_progress()


## D-122: whether this body can walk while keeping a facing (it declares a backward or sideways speed).
func can_hold_facing() -> bool:
	return max_backward_speed > 0.0 or max_sideways_speed > 0.0


## D-122: the fastest this body may move in `dir` while facing `yaw`: forward at max_speed, backward
## and sideways at their own limits, and in between on the ellipse those limits make.
func directional_speed_limit(dir: Vector3, yaw: float) -> float:
	var facing := Vector3(-sin(yaw), 0, -cos(yaw))
	var side := Vector3(cos(yaw), 0, -sin(yaw))
	var f := dir.dot(facing)
	var s := dir.dot(side)
	var vf := max_speed if f >= 0.0 else max_backward_speed
	var terms := 0.0
	for pair in [[f, vf], [s, max_sideways_speed]]:
		if absf(float(pair[0])) > 0.001:
			if float(pair[1]) <= 0.0:
				return 0.0
			terms += pow(float(pair[0]) / float(pair[1]), 2)
	return max_speed if terms <= 0.0 else minf(max_speed, 1.0 / sqrt(terms))


func stop() -> void:
	mode = Mode.IDLE
	hold_yaw = NAN
	_then = {}
	_direct_velocity = Vector3.ZERO
	_leg = {}
	_leg_after_nav = {}


## Turn on the spot to face `yaw` (D-29), at the body's turn rate.
func turn_to(yaw: float) -> void:
	hold_yaw = NAN
	_then = {}
	_turn_yaw = wrapf(yaw, -PI, PI)
	mode = Mode.TURN


## G5a C2 (extends D-131): a body told to turn (TURN_TO) or to stop (YIELD) while on a link first finishes the
## link to the end in its direction of travel, then turns toward `face` (a yaw, or an Avatar it faces as it is
## then) or stops. Standing in a ramp blocks it: a follower behind then pushes into its side (the owner's SB-04
## run). Off a link, at once, as before. Returns true when it is finishing a link first.
func turn_or_stop_off_link(face) -> bool:
	var here := world.link_at(global_position) if world != null else ""
	if here == "":
		if face is Avatar:
			turn_to(_yaw_toward((face as Avatar).global_position))
		elif face == null:
			stop()
		else:
			turn_to(float(face))
		return false
	var info: Dictionary = world.registry["links"][here]
	var axis := Vector3(info["to"].x - info["from"].x, 0, info["to"].z - info["from"].z).normalized()
	var heading := Vector3(velocity.x, 0, velocity.z)
	if heading.length() < 0.05:
		heading = Vector3(-sin(rotation.y), 0, -cos(rotation.y))
	var high := heading.dot(axis) >= 0.0
	navigate_to(world.link_landing(here, high))     # toward the landing, clear of its mouth, as G5a C3
	_then = {"face": face, "link": here, "high": high}
	return true


## G5a C2: the whole body is past the link's end (`high`) or before its foot, by its radius and a margin.
func _clear_of_link(link_id: String, high: bool) -> bool:
	var info: Dictionary = world.registry["links"][link_id]
	var a: Vector3 = info["from"]
	var b: Vector3 = info["to"]
	var d := Vector2(b.x - a.x, b.z - a.z)
	var along := Vector2(global_position.x - a.x, global_position.z - a.z).dot(d.normalized())
	return along >= d.length() + radius + 0.1 if high else along <= -(radius + 0.1)


func _yaw_toward(p: Vector3) -> float:
	return atan2(-(p.x - global_position.x), -(p.z - global_position.z))


## Host-side gesture check (D-36): a body only performs gestures its config lists. Returns
## false and records the refusal otherwise. Optional `amplitude` and `tempo` (0.5-1.5; below 0
## means not given) are clamped to the body's rig range; the world computes the gesture's
## duration from the tempo (D-56), and the pose plays inside it.
func perform_gesture(gesture: String, event_id := "", amplitude := -1.0, tempo := -1.0) -> bool:
	if not Bodies.supports_gesture(body, gesture):
		refused_gestures.append(gesture)
		if world != null:
			world.journal_write("GESTURE_REFUSED", avatar_id, {"avatar_id": avatar_id, "gesture": gesture,
				"reason_code": "CAPABILITY_DENIED"})
		return false
	current_gesture = gesture
	if world != null:
		if event_id == "":
			event_id = world.next_event_id()
		var tick := world.clock.tick
		var amp := RigSpec.clamp_prosody(rig_spec, "amplitude", amplitude)
		var tem := RigSpec.clamp_prosody(rig_spec, "tempo", tempo)
		var duration := RigSpec.gesture_duration_ticks(tem)
		_previous_gesture = _gesture if not active_gesture(tick).is_empty() else {}
		_gesture = {"gesture": gesture, "event_id": event_id, "start_tick": tick, "duration": duration,
			"until_tick": tick + duration, "amplitude": amp, "tempo": tem}
		var payload := {"avatar_id": avatar_id, "event_id": event_id, "gesture": gesture,
			"duration_ms": SimClock.ms_at(duration)}
		# Only when asked for, so journals of runs without prosody stay byte-identical (D-56).
		if amplitude >= 0.0:
			payload["amplitude"] = amp
		if tempo >= 0.0:
			payload["tempo"] = tem
		world.journal_write("GESTURE_PERFORMED", avatar_id, payload)
	return true


## The gesture being shown at `tick` ({"gesture", "event_id", ...}), or {} if none.
func active_gesture(tick: int) -> Dictionary:
	if _gesture.is_empty() or tick > int(_gesture["until_tick"]):
		return {}
	return _gesture


## What the pose plays at `tick` (presentation, D-54): [{"gesture", "t" (0..1 of its duration),
## "weight"}], the replaced gesture first while it fades out over the new one's attack.
func gesture_layers(tick: int) -> Array:
	var out := []
	if active_gesture(tick).is_empty():
		return out
	var t := Poser.progress(_gesture, tick)
	if not _previous_gesture.is_empty():
		var tp := Poser.progress(_previous_gesture, tick)
		var keep := 1.0 - smoothstep(0.0, Poser.ATTACK, t)
		if tp < 1.0 and keep > 0.0:
			out.append({"gesture": _previous_gesture, "t": tp, "weight": keep})
	out.append({"gesture": _gesture, "t": t, "weight": 1.0})
	return out


## Turn the head toward another avatar (an id) or a point, for `hold_ticks`. With a neck this is
## world state (D-72): the head turns in the physics step and the sight cone follows it. Without
## one it only poses the body (D-54); LOOK_AT turns such a body itself (action gate).
func look_toward(target, hold_ticks := GAZE_HOLD_TICKS) -> void:
	if world == null:
		return
	_gaze = {"until_tick": world.clock.tick + hold_ticks}
	if target is String:
		_gaze["target_id"] = target
	elif target is Vector3:
		_gaze["point"] = target


## Where the head should look at `tick` (global), or null to look ahead.
func gaze_point(tick: int):
	if _gaze.is_empty() or tick > int(_gaze["until_tick"]):
		return null
	if _gaze.has("point"):
		return _gaze["point"]
	var other: Avatar = world.avatars.get(_gaze["target_id"]) if world != null else null
	if other == null or other == self:
		return null
	return SenseModel.sample_points(other)["HEAD"]


func has_neck() -> bool:
	return not neck.is_empty()


## The yaw the head (and its sight cone) faces, in world terms (D-29).
func head_world_yaw() -> float:
	return wrapf(rotation.y + head_yaw, -PI, PI)


## The head's yaw relative to the body that would face `point` (unclamped), radians.
func head_yaw_toward(point: Vector3) -> float:
	var v := point - global_position
	return wrapf(atan2(-v.x, -v.z) - rotation.y, -PI, PI)


## The head turns toward the gaze target (or back to the front) at the neck's speed, clamped to its
## limits: deterministic world state, updated after the body moved (D-72).
func _update_head(delta: float) -> void:
	if neck.is_empty() or world == null:
		return
	var want := Vector2.ZERO
	var point = gaze_point(world.clock.tick)
	if point != null:
		var eye := SenseModel.sensor_origin(self)
		var v: Vector3 = point - eye
		var flat := Vector2(v.x, v.z).length()
		if flat > 0.05:
			want.x = clampf(wrapf(atan2(-v.x, -v.z) - rotation.y, -PI, PI), -float(neck["yaw"]), float(neck["yaw"]))
			want.y = clampf(atan2(v.y, flat), float(neck["pitch_min"]), float(neck["pitch_max"]))
	var step := float(neck["speed"]) * delta
	head_yaw = move_toward(head_yaw, want.x, step)
	head_pitch = move_toward(head_pitch, want.y, step)


## The presence dial now (G3e, D-74), 0 subtle ... 1 performative: the command-line override, else
## the zone's override, else the configured baseline. G5 hook: HORIZON adapts it here (EXPRESSION_
## PRINCIPLES §5; range_service/agents/presence_dial.py adapt()). Presentation only: it scales the
## ambient display and presence motion and never changes what the world simulates.
func presence_amplitude() -> float:
	if world == null:
		return presence_baseline
	if world.presence_override >= 0.0:
		return world.presence_override
	var zone := world.zone_at(global_position)
	if zone.has("presence_amplitude"):
		return float(zone["presence_amplitude"])
	return presence_baseline


## Whether the Beacon shows an ambient state display now (G3e, D-73): presence motion lives with it.
func showing_ambient(tick: int) -> bool:
	return bool(active_expression(tick).get("ambient", false))


## Pose the skeleton for `tick` (called by the world after every avatar moved, if posing is on).
func update_pose(tick: int) -> void:
	var b := beacon()
	if b != null:
		b.amplitude = presence_amplitude()
		b.seed_value = hash([avatar_id, world.seed_value if world != null else 0])
	if model != null and "poser" in model and model.poser != null:
		(model.poser as Poser).update(self, tick)


func rig() -> Rig:
	if model != null and "rig" in model:
		return model.rig
	return null


## Show an expression from the catalog (EXPRESS; EXPRESSION_PRINCIPLES §1, D-14, D-52): its
## gesture, glyph and light together, or nothing. Returns "OK", "CAPABILITY_DENIED" (the body
## lacks a part) or "RATE_LIMITED" (less than 1/3 s since the last change: light safety, D-14).
## The gesture shares the expression's event id, so observers' reports tie together.
func show_expression(expression: Dictionary, event_id: String, amplitude := -1.0, tempo := -1.0) -> String:
	if BeaconRules.refusal(body, expression) != "":
		return "CAPABILITY_DENIED"
	var tick := world.clock.tick if world != null else 0
	if tick - _last_expression_tick < BeaconRules.MIN_CHANGE_TICKS:
		return "RATE_LIMITED"
	if amplitude < 0.0 and expression.has("amplitude"):
		amplitude = float(expression["amplitude"])
	if tempo < 0.0 and expression.has("tempo"):
		tempo = float(expression["tempo"])
	if expression.has("gesture") and not perform_gesture(String(expression["gesture"]), event_id, amplitude, tempo):
		return "CAPABILITY_DENIED"
	_last_expression_tick = tick
	current_expression = String(expression["expression_id"])
	var glyph_text := BeaconRules.glyph_text(body, expression)
	# An ambient state display (G3e, D-73) stays until the next expression replaces it.
	var hold_ticks := AMBIENT_HOLD_TICKS if expression.has("ambient") \
		else int(roundf(float(expression["hold_ms"]) * SimClock.TICK_HZ / 1000.0))
	_expression = {"expression_id": current_expression, "event_id": event_id,
		"until_tick": tick + hold_ticks, "ambient": expression.has("ambient"),
		"glyph_id": String(expression["glyph"]["glyph_id"]) if expression.has("glyph") else "",
		"glyph_text": glyph_text, "light": String(expression["light"]),
		"light_pattern": String(expression["light_pattern"])}
	var b := beacon()
	if b != null:
		b.show_expression(glyph_text, String(expression["light"]), String(expression["light_pattern"]),
			BeaconRules.glyph_frames(body, expression), BeaconRules.frame_hz(expression))
	return "OK"


## The expression being shown at `tick`, or {} if none.
func active_expression(tick: int) -> Dictionary:
	if _expression.is_empty() or tick > int(_expression["until_tick"]):
		return {}
	return _expression


func beacon() -> Beacon:
	if model != null and "beacon" in model:
		return model.beacon
	return null


## Say something out loud (LOCAL speech). Who hears it is decided by the observer filter at the
## next sample (D-40). `addressee_id` may be null. Returns the event id, or "" if this body
## cannot speak.
func say(text: String, addressee_id = null) -> String:
	if world == null or not Layers.has_capability(body, "can_speak"):
		return ""
	return world.emit_speech(self, text, addressee_id, SenseModel.SPEECH_LEVEL_DB)


func supports_gesture(gesture: String) -> bool:
	return Bodies.supports_gesture(body, gesture)


func supports_channel(channel: String) -> bool:
	return Bodies.supports_channel(body, channel)


func horizontal_distance_to(p: Vector3) -> float:
	return Vector2(global_position.x - p.x, global_position.z - p.z).length()


func _physics_process(delta: float) -> void:
	if not _expression.is_empty() and world != null and world.clock.tick > int(_expression["until_tick"]):
		_expression = {}
		var b := beacon()
		if b != null:
			b.clear()
	var dir := Vector3.ZERO
	var wanted_speed := 0.0
	match mode:
		Mode.NAVIGATE:
			if not _then.is_empty() and _clear_of_link(String(_then["link"]), bool(_then["high"])):
				_arrive()                                   # G5a C2: off the link, its whole body past the end
			elif not _leg.is_empty():
				var to_end := Vector3(_leg["to"].x - global_position.x, 0, _leg["to"].z - global_position.z)
				if to_end.length() <= (ARRIVE_DISTANCE_M if _leg["then"] != null else _arrive_m):
					var then = _leg["then"]
					_leg = {}
					if then == null:
						_arrive()
					else:
						nav_agent.target_position = then      # off the link: plan from its end
						_progress_left = minf(_progress_left, _left_to_go() + NO_PROGRESS_M)
				else:
					dir = to_end.normalized()
					var rest := to_end.length() + (horizontal_distance_to(goal) if _leg["then"] != null else 0.0)
					wanted_speed = minf(max_speed, sqrt(2.0 * max_accel * maxf(rest - 0.05, 0.0)))
			elif nav_agent.is_navigation_finished():
				if not _detour.is_empty():
					_end_detour()                                # G5b A3: round the standing body; on to the goal
				elif not _leg_after_nav.is_empty():
					_leg = _leg_after_nav                       # at the link's entry end: drive the line
					_leg_after_nav = {}
					_record_link(String(_leg.get("link", "")))
					_progress_left = minf(_progress_left, _left_to_go() + NO_PROGRESS_M)
				else:
					_arrive()
			else:
				var next := nav_agent.get_next_path_position()
				var to_next := Vector3(next.x - global_position.x, 0, next.z - global_position.z)
				if to_next.length() > 0.001:
					dir = to_next.normalized()
					var remaining := horizontal_distance_to(goal)
					wanted_speed = minf(max_speed, sqrt(2.0 * max_accel * maxf(remaining - 0.05, 0.0)))
				_check_waypoint(next)
		Mode.TURN:
			if absf(wrapf(_turn_yaw - rotation.y, -PI, PI)) < 0.02:
				mode = Mode.IDLE
			else:
				dir = Vector3(-sin(_turn_yaw), 0, -cos(_turn_yaw))
		Mode.DIRECT:
			if _direct_velocity.length() > 0.001:
				dir = _direct_velocity.normalized()
				wanted_speed = minf(_direct_velocity.length(), max_speed)
	# Avoidance: tell the shared avoidance map where this body wants to go (zero when idle, so
	# others steer around it) and, when navigating, follow the safe velocity it returned for the
	# previous tick. Direct drive bypasses avoidance (tests of raw collision).
	if _avoid_rid.is_valid():
		NavigationServer3D.agent_set_position(_avoid_rid, global_position)
		NavigationServer3D.agent_set_velocity(_avoid_rid, dir * wanted_speed if mode == Mode.NAVIGATE else Vector3.ZERO)
		var bypass := _avoid_bypass and mode == Mode.NAVIGATE and _leg.is_empty() and _corridor_clear(_wp)
		if bypass:
			avoidance_bypassed_ticks += 1
		elif _avoid_bypass:
			_avoid_bypass = false                        # someone stepped into the way: avoidance again
		if avoidance_enabled and mode == Mode.NAVIGATE and _has_safe_velocity and wanted_speed > 0.0 and not bypass:
			var safe := _safe_velocity
			# D-131: on a link a body keeps to the link's lane: avoidance may still slow it or move it aside to
			# let someone pass, but never sideways past the lane's edge (inside the curbs, D-132).
			var link_id := world.link_at(global_position) if world != null else ""
			if link_id != "":
				safe = world.keep_in_lane(link_id, global_position, safe, footprint.y / 2)
			# G5b A3: avoidance held it back this tick (much slower, or turned well off the way it wanted to go).
			if safe.length() < 0.5 * wanted_speed or (safe.length() > 0.001 and dir != Vector3.ZERO and safe.normalized().dot(dir) < 0.5):
				_wp_held_ticks += 1
			if safe.length() > 0.001:
				dir = safe.normalized()
			wanted_speed = minf(safe.length(), wanted_speed)
	_steer(dir, wanted_speed, delta)
	_update_head(delta)
	_track_progress()
	_note_link()


func _steer(dir: Vector3, wanted_speed: float, delta: float) -> void:
	if mode == Mode.NAVIGATE and not is_nan(hold_yaw):
		_steer_holding(dir, wanted_speed, delta, true)
		return
	if dir == Vector3.ZERO and _hold_dir != Vector3.ZERO and speed > 0.0:
		_steer_holding(Vector3.ZERO, 0.0, delta, false)     # D-122: slow down along the step, not the facing
		return
	_hold_dir = Vector3.ZERO
	if dir != Vector3.ZERO:
		var target_yaw := atan2(-dir.x, -dir.z)
		var err := wrapf(target_yaw - rotation.y, -PI, PI)
		var step := max_turn_rate * delta
		rotation.y = wrapf(rotation.y + clampf(err, -step, step), -PI, PI)
		err = wrapf(target_yaw - rotation.y, -PI, PI)
		wanted_speed *= maxf(cos(err), 0.0)
	speed = move_toward(speed, wanted_speed, max_accel * delta)
	var forward := Vector3(-sin(rotation.y), 0, -cos(rotation.y))
	velocity.x = forward.x * speed
	velocity.z = forward.z * speed
	_hold_edges()
	if is_on_floor():
		velocity.y = 0.0
	else:
		velocity.y -= GRAVITY * delta
	move_and_slide()
	for i in get_slide_collision_count():
		var other := get_slide_collision(i).get_collider()
		if other is Avatar:
			var other_id := (other as Avatar).avatar_id
			contacts[other_id] = int(contacts.get(other_id, 0)) + 1


## D-122: walk along `dir` while turning toward hold_yaw (backpedal, strafe), at the speed the
## body allows in that direction relative to its facing.
func _steer_holding(dir: Vector3, wanted_speed: float, delta: float, turning: bool) -> void:
	if turning:
		var err := wrapf(hold_yaw - rotation.y, -PI, PI)
		var step := max_turn_rate * delta
		rotation.y = wrapf(rotation.y + clampf(err, -step, step), -PI, PI)
	if dir != Vector3.ZERO:
		wanted_speed = minf(wanted_speed, directional_speed_limit(dir, rotation.y))
		_hold_dir = dir
	speed = move_toward(speed, wanted_speed, max_accel * delta)
	if speed <= 0.0 and not turning:
		_hold_dir = Vector3.ZERO
	velocity.x = _hold_dir.x * speed
	velocity.z = _hold_dir.z * speed
	_hold_edges()
	if is_on_floor():
		velocity.y = 0.0
	else:
		velocity.y -= GRAVITY * delta
	move_and_slide()
	for i in get_slide_collision_count():
		var other := get_slide_collision(i).get_collider()
		if other is Avatar:
			var other_id := (other as Avatar).avatar_id
			contacts[other_id] = int(contacts.get(other_id, 0)) + 1


## G4d (D-133): the world never lets a body go over an edge deeper than its step-down limit, whoever
## moves it (navigation, DIRECT drive, a participant's walking, a possession): the part of this tick's
## motion that would carry its leading edge over such a drop is held back (it may still slide along the
## edge). Pushes from other bodies go through move_and_slide too, so the same hold applies to them.
func _hold_edges() -> void:
	if world == null:
		return
	var v := Vector2(velocity.x, velocity.z)
	if v.length() < 0.0001:
		return
	if _safe_step(v.normalized()):
		return
	var keep := Vector2.ZERO
	for axis in [Vector2(v.x, 0.0), Vector2(0.0, v.y)]:
		if axis.length() > 0.0001 and _safe_step(axis.normalized()):
			keep += axis
	velocity.x = keep.x
	velocity.z = keep.y


func _safe_step(dir: Vector2) -> bool:
	var reach := radius + EDGE_PROBE_M
	var here := Vector2(global_position.x, global_position.z)
	# The ground under the body, not its origin: on a slope a box rests a few cm above the surface point
	# below its centre, which read a ramp's own slope as a drop.
	var base := minf(global_position.y, world.ground_height(here.x, here.y))
	var side := Vector2(-dir.y, dir.x) * minf(footprint.y, footprint.x) * 0.5
	for offset in [Vector2.ZERO, side, -side]:
		var p: Vector2 = here + dir * reach + offset
		if base - world.ground_height(p.x, p.y) > max_step_down + 0.01:
			return false
	return true


func _arrive() -> void:
	mode = Mode.IDLE
	hold_yaw = NAN
	last_goal_reached = horizontal_distance_to(goal) <= _arrive_m + 0.15 and absf(global_position.y - goal.y) < 0.3
	goal_reached.emit(self)
	if not _then.is_empty():
		# G5a C2: off the link now; the turn (or the stop) it was told to make on it.
		var face = _then["face"]
		_then = {}
		if face is Avatar and is_instance_valid(face):
			turn_to(_yaw_toward((face as Avatar).global_position))
		elif face is float:
			turn_to(face)


func _on_link_reached(_details: Dictionary) -> void:
	pass                                          # G5b A6: a crossing is recorded on entering the link (_note_link)


func _reset_progress() -> void:
	_progress_anchor = global_position
	_progress_left = _left_to_go()
	_progress_ticks = 0
	_slow_ticks = 0
	stuck = false


## G4d (D-134): how far the body still has to go: along the current link leg and the goal beyond it, or
## along its navigation path (to the next path point, then the rest of the path). Progress is this
## getting shorter, not the body moving: a body pushed back and forth beside an edge moves but gets nowhere.
func _left_to_go() -> float:
	if not _leg.is_empty():
		var rest := horizontal_distance_to(_leg["to"])
		return rest + (Vector2(_leg["to"].x - goal.x, _leg["to"].z - goal.z).length() if _leg["then"] != null else 0.0)
	# The link leg still to come after this navigation (D-131), so the measure does not jump when it starts.
	var after := 0.0
	if not _leg_after_nav.is_empty():
		var t := nav_agent.target_position
		after = Vector2(_leg_after_nav["to"].x - t.x, _leg_after_nav["to"].z - t.z).length()
	if nav_agent == null or nav_agent.get_current_navigation_path().is_empty():
		return horizontal_distance_to(nav_agent.target_position if nav_agent != null else goal) + after
	var path := nav_agent.get_current_navigation_path()
	var i := clampi(nav_agent.get_current_navigation_path_index(), 0, path.size() - 1)
	var total := horizontal_distance_to(path[i])
	for k in range(i + 1, path.size()):
		total += Vector2(path[k].x - path[k - 1].x, path[k].z - path[k - 1].z).length()
	return total + after


## Flags an avatar that has tried to navigate for 3 s without moving 5 cm. G4d (D-134): a stuck body
## re-plans once from where it is; stuck again after that, it stops pushing and says so (one journal
## entry MOVE_BLOCKED; its own next packet carries the fact).
func _track_progress() -> void:
	if mode != Mode.NAVIGATE:
		_reset_progress()
		return
	_progress_ticks += 1
	_slow_ticks += 1
	var still := false
	if _progress_ticks >= STUCK_WINDOW_TICKS:
		still = horizontal_distance_to(_progress_anchor) < STUCK_MIN_PROGRESS_M     # as before G4d: did not move
		_progress_anchor = global_position
		_progress_ticks = 0
	var nowhere := false
	if _slow_ticks == 2:
		_progress_left = _left_to_go()           # the path exists now (it is computed on the first physics frames)
	if _slow_ticks >= NO_PROGRESS_TICKS:
		nowhere = _progress_left - _left_to_go() < NO_PROGRESS_M      # moved, but got no nearer (D-134)
		_progress_left = _left_to_go()
		_slow_ticks = 0
	if not (still or nowhere):
		if _progress_ticks == 0:
			stuck = false
		return
	if not stuck:
		print("STUCK %s at (%.2f, %.2f, %.2f) heading to (%.2f, %.2f, %.2f)" % [
			avatar_id, global_position.x, global_position.y, global_position.z, goal.x, goal.y, goal.z])
	stuck = true
	ever_stuck = true
	if _replans < 1:
		_replans += 1
		var keep_replans := _replans
		var keep_detours := detours
		navigate_to(goal, hold_yaw, _arrive_m)   # re-plan from where it is (links finished first, D-131)
		_replans = keep_replans
		detours = keep_detours
		stuck = true
		return
	_block()


## G5b A3 (D-153, FN-14): local avoidance keeps a body about one avoidance clearance (both radii plus
## margins) from everyone else, while path following asks it to come within the waypoint tolerance of each
## path point. A path point that lies too close to a standing body can never be reached, and the body
## stalls beside it until D-134's re-plan (the owner's SB-12 run: 7 s on the floor before the ramp). Every
## WAYPOINT_CHECK_TICKS it checks its progress toward the path point it is heading for. Only when progress
## was poor and local avoidance held it back for HELD_SHARE of that window (much slower than it wanted, or
## turned well off its way; turning on the spot does not count), it repairs:
## - a standing body that makes that point unreachable: it takes a reachable alternative, the point moved
##   out to the clearance (on its own navigation map, off every link, clear of everyone, a short way by
##   navigation), at most MAX_DETOURS times per goal. A link's end and the final point are never moved: an
##   occupied entrance still waits, then D-134 re-plans and blocks; it never pushes.
## - nothing within clearance of the straight way to that point (avoidance stalled it with nobody in the
##   way): it follows its path without the avoidance velocity until someone comes within clearance of that
##   way or the point changes. Collision, curbs and step-down limits still hold (move_and_slide, _hold_edges).
func _check_waypoint(next: Vector3) -> void:
	if not _wp.is_finite() or Vector2(next.x - _wp.x, next.z - _wp.z).length() > 0.05:
		_wp = next
		_wp_dist = horizontal_distance_to(next)
		_wp_ticks = 0
		_wp_held_ticks = 0
		_avoid_bypass = false
		return
	_wp_ticks += 1
	if _wp_ticks < WAYPOINT_CHECK_TICKS or not local_repair:
		return
	var d := horizontal_distance_to(next)
	var poor := _wp_dist - d < WAYPOINT_MIN_PROGRESS_M
	var held := _wp_held_ticks >= int(HELD_SHARE * WAYPOINT_CHECK_TICKS)
	_wp_dist = d
	_wp_ticks = 0
	_wp_held_ticks = 0
	if not poor or not held or world == null:
		return
	var blocker := _standing_blocker(next)
	if blocker != null:
		if detours < MAX_DETOURS and _detour.is_empty() and _movable_point(next):
			var route := _route_around(blocker)
			if not route.is_empty():
				_start_detour(route, blocker)
		return                                     # no reachable alternative: wait (D-134 decides)
	if _corridor_clear(next):
		_avoid_bypass = true


## The avoidance clearance between this body and `other`: both avoidance radii.
func _clearance_to(other: Avatar) -> float:
	return radius + AVOID_MARGIN_M + other.radius + AVOID_MARGIN_M


func _standing_blocker(point: Vector3) -> Avatar:
	var best: Avatar = null
	var best_d := INF
	for id in world.avatars:
		var o: Avatar = world.avatars[id]
		if o == self or not is_instance_valid(o) or Vector2(o.velocity.x, o.velocity.z).length() > STANDING_SPEED:
			continue
		var d := Vector2(point.x - o.global_position.x, point.z - o.global_position.z).length()
		if d + nav_agent.path_desired_distance < _clearance_to(o) and d < best_d:
			best = o
			best_d = d
	return best


## A path point that may be moved: not the path's last point, not near a link's end, not on a link.
func _movable_point(point: Vector3) -> bool:
	var path := nav_agent.get_current_navigation_path()
	if path.is_empty() or Vector2(point.x - path[-1].x, point.z - path[-1].z).length() < 0.05:
		return false
	if world.link_at(point) != "":
		return false
	for link_id in world.registry.get("links", {}):
		for high in [false, true]:
			var e := world.link_end(String(link_id), high)
			if Vector2(point.x - e.x, point.z - e.z).length() < DETOUR_LINK_END_M:
				return false
	return true


## The reachable alternative: a short route round the standing body at the avoidance clearance. Twelve
## points on that circle (every 30 degrees) are usable when each is on this body's navigation map, off every
## link and clear of everyone else. Going round from where this body is (either way, through usable points
## only), any usable point whose path on to the current target has no point a standing body makes
## unreachable can end the route; the shortest route (round the circle, then on) wins. [] when none does.
func _route_around(around: Avatar) -> Array:
	var map := nav_agent.get_navigation_map()
	var centre := Vector2(around.global_position.x, around.global_position.z)
	var r := _clearance_to(around) + DETOUR_MARGIN_M
	var ring := []                                 # Vector3 on the mesh, or null where unusable
	for k in RING_POINTS:
		var ang := TAU * k / RING_POINTS
		var want := Vector3(centre.x + r * cos(ang), global_position.y, centre.y + r * sin(ang))
		var on_mesh := NavigationServer3D.map_get_closest_point(map, want)
		var usable := Vector2(on_mesh.x - want.x, on_mesh.z - want.z).length() <= 0.1 and world.link_at(on_mesh) == ""
		if usable:
			for id in world.avatars:
				var o: Avatar = world.avatars[id]
				if o != self and o != around and is_instance_valid(o) \
						and Vector2(on_mesh.x - o.global_position.x, on_mesh.z - o.global_position.z).length() < _clearance_to(o):
					usable = false
					break
		if usable:
			ring.append(on_mesh)
		else:
			ring.append(null)
	var mine := Vector2(global_position.x - centre.x, global_position.z - centre.y).angle()
	var start := int(round(wrapf(mine, 0.0, TAU) / (TAU / RING_POINTS))) % RING_POINTS
	var best := []
	var best_len := INF
	for step in [1, -1]:
		var route := []
		var arc := 0.0
		var prev := global_position
		for n in range(0, RING_POINTS):
			var p = ring[posmod(start + step * n, RING_POINTS)]
			if p == null:
				break
			if n > 0 or Vector2(p.x - prev.x, p.z - prev.z).length() > ARRIVE_DISTANCE_M:
				route.append(p)
				arc += Vector2(p.x - prev.x, p.z - prev.z).length()
				prev = p
			if route.is_empty() or arc >= best_len:
				continue
			var on := NavigationServer3D.map_get_path(map, p, nav_agent.target_position, true, nav_mask)
			var onward := _path_length(on, nav_agent.target_position)
			if not is_finite(onward) or arc + onward >= best_len or arc > DETOUR_MAX_PATH_M:
				continue
			var clear := true
			for q in range(1, on.size() - 1):
				if _standing_blocker(on[q]) != null:
					clear = false
					break
			if clear:
				best = route.duplicate()
				best_len = arc + onward
	return best


## A path's length, or INF when it is empty or ends away from `to` (unreachable).
func _path_length(path: PackedVector3Array, to: Vector3) -> float:
	if path.is_empty() or Vector2(path[-1].x - to.x, path[-1].z - to.z).length() > 0.15:
		return INF
	var length := 0.0
	for k in range(1, path.size()):
		length += Vector2(path[k].x - path[k - 1].x, path[k].z - path[k - 1].z).length()
	return length


func _start_detour(route: Array, around: Avatar) -> void:
	detours += 1
	_detour = {"resume": nav_agent.target_position, "desired": nav_agent.target_desired_distance,
		"around": around.avatar_id, "points": route.slice(1)}
	var first: Vector3 = route[0]
	print("DETOUR %s at (%.2f, %.2f) round %s, %d point(s) from (%.2f, %.2f), heading to (%.2f, %.2f, %.2f)" % [
		avatar_id, global_position.x, global_position.z, around.avatar_id, route.size(), first.x, first.z, goal.x, goal.y, goal.z])
	nav_agent.target_desired_distance = ARRIVE_DISTANCE_M
	nav_agent.target_position = first
	_wp = Vector3.INF
	_reset_progress()


func _end_detour() -> void:
	var rest: Array = _detour["points"]
	if not rest.is_empty():
		nav_agent.target_position = rest.pop_front()   # the next point round
		_wp = Vector3.INF
		return
	var resume: Vector3 = _detour["resume"]
	nav_agent.target_desired_distance = float(_detour["desired"])
	_detour = {}
	nav_agent.target_position = resume
	_wp = Vector3.INF
	_reset_progress()


## Nobody within avoidance clearance of the straight way from here to `point`.
func _corridor_clear(point: Vector3) -> bool:
	if world == null or not point.is_finite():
		return false
	var a := Vector2(global_position.x, global_position.z)
	var b := Vector2(point.x, point.z)
	for id in world.avatars:
		var o: Avatar = world.avatars[id]
		if o == self or not is_instance_valid(o):
			continue
		var c := Vector2(o.global_position.x, o.global_position.z)
		var q := Geometry2D.get_closest_point_to_segment(c, a, b)
		if q.distance_to(c) < _clearance_to(o):
			return false
	return true


func _block() -> void:
	mode = Mode.IDLE
	hold_yaw = NAN
	_leg = {}
	_leg_after_nav = {}
	blocked = true
	blocked_since_ms = SimClock.ms_at(world.clock.tick) if world != null and world.clock != null else 0
	last_goal_reached = false
	speed = 0.0
	velocity = Vector3.ZERO
	print("BLOCKED %s at (%.2f, %.2f, %.2f) heading to (%.2f, %.2f, %.2f)" % [
		avatar_id, global_position.x, global_position.y, global_position.z, goal.x, goal.y, goal.z])
	if world != null:
		world.journal_write("MOVE_BLOCKED", avatar_id, {"avatar_id": avatar_id,
			"goal": {"x": snappedf(goal.x, 0.01), "y": snappedf(goal.y, 0.01), "z": snappedf(goal.z, 0.01)},
			"at": {"x": snappedf(global_position.x, 0.01), "y": snappedf(global_position.y, 0.01), "z": snappedf(global_position.z, 0.01)},
			"replans": _replans})
	move_blocked.emit(self)
