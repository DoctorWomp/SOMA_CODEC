extends RefCounted
## G5b Part A (FN-14, D-153, D-154): Robot R's approach to the ramp near standing people, as cases the
## Godot tests assert (test_main.gd, `_g5b` tests) and tools/ramp_cases.py measures (A4).
##
## A1: the independent review's probe (docs/gates/G5a_review/G5a_Ramp_Probe.gd), its 11 cases, each run
## DIRECT (one MOVE_TO from (15, 10) to (22, 7)) and VIA (the review's diagnostic control: first to
## (13.1, 8.0), then the same MOVE_TO). The VIA control is a diagnostic only, never the fix.
## A2: other corners (the approach from the ramp's north side; the way down past the foot's corner), a
## moving follower, an entrance that clears after a few seconds, and a body without can_use_ramp.
##
## Each case is measured on its own (A4): reached the top or goal, time, contact ticks with any other
## body, D-134 re-plans, A3 detours and avoidance-bypass ticks, the highest point (actual ascent), the
## smallest and the final clearance to each other body (centre distance less both body radii), links_used.

const VIA := Vector2(13.1, 8.0)
const GOAL_UP := Vector2(22.0, 7.0)
const Y_AT := Vector3(16.8861, 0, 8.3358)
const Y_YAW := 2.2809
const X_YAW := 3.1152

## The probe's cases: [name, X's position or null, Visitor Y present].
const PROBE := [
	["empty", null, false],
	["Y_only", null, true],
	["X_only", Vector2(15.0, 8.5), false],
	["both", Vector2(15.0, 8.5), true],
	["X_left_0.5", Vector2(14.5, 8.5), true],
	["X_right_0.5", Vector2(15.5, 8.5), true],
	["X_right_1", Vector2(16.0, 8.5), true],
	["X_near_mouth", Vector2(15.0, 8.0), true],
	["X_back", Vector2(15.0, 9.0), true],
	["mouth_occupied", Vector2(15.0, 7.5), true],
	["X_repeat", Vector2(15.0, 8.5), false],
]


## Every case as a spec: {"name", "approach": DIRECT|VIA, ...}.
static func all_specs() -> Array:
	var out := []
	for approach in ["DIRECT", "VIA"]:
		for row in PROBE:
			out.append({"name": row[0], "approach": approach, "x": row[1], "y": row[2],
				"expect": "OBSERVE" if row[0] == "mouth_occupied" else "CLEAN"})
	out.append({"name": "north_corner", "approach": "DIRECT", "start": Vector3(15, 0, 4), "start_yaw": PI,
		"x": Vector2(15.0, 5.5), "y": false, "expect": "CLEAN"})
	out.append({"name": "down_past_foot_corner", "approach": "DIRECT", "start": Vector3(25, 0, 5), "start_yaw": PI / 2,
		"x": Vector2(15.0, 8.5), "y": false, "goal": Vector2(15.5, 10.5), "expect": "CLEAN_DOWN"})
	out.append({"name": "moving_follower", "approach": "DIRECT", "x": Vector2(14.6, 10.9), "y": true,
		"follow": true, "expect": "TOP_NO_CONTACT"})
	out.append({"name": "mouth_clears", "approach": "DIRECT", "x": Vector2(15.0, 7.5), "y": true,
		"x_leaves_at_tick": 240, "x_leaves_to": Vector2(12.0, 12.0), "expect": "CLEAN_AFTER_WAIT"})
	out.append({"name": "no_ramp_capability", "approach": "DIRECT", "x": Vector2(15.0, 8.5), "y": true,
		"no_ramp": true, "expect": "STAYS_DOWN"})
	return out


static func _move(w: RangeWorld, who: String, dest: Vector2, n: int, target := "") -> Dictionary:
	var args := {}
	if target != "":
		args["target_id"] = target
	else:
		args["destination"] = {"x": dest.x, "z": dest.y}
	return w.actions.submit_host({"schema_version": "1.0", "action_request_id": "ramp_%04d" % n,
		"agent_id": who, "based_on_tick_id": w.clock.tick, "action": "MOVE_TO", "args": args}, who)


static func _gap(a: Avatar, b: Avatar) -> float:
	return Vector2(a.global_position.x - b.global_position.x, a.global_position.z - b.global_position.z).length() \
		- a.radius - b.radius


## Run one case in a fresh world under `parent`; returns its measures.
static func run_case(tree: SceneTree, parent: Node, spec: Dictionary) -> Dictionary:
	var w := RangeWorld.new()
	parent.add_child(w)
	var out := {"case": spec["name"], "approach": spec["approach"], "expect": spec["expect"]}
	if not w.build("sandbox_flats", ["wheeled_humanoid", "human_walker"]):
		out["error"] = "world failed to build"
		w.queue_free()
		return out
	await w.wait_navigation_ready()
	var body_id := "wheeled_humanoid"
	if spec.get("no_ramp", false):
		var body: Dictionary = w.bodies["wheeled_humanoid"].duplicate(true)
		body["capabilities"]["can_use_ramp"] = false
		body["capabilities"]["can_use_stairs"] = false
		w.bodies["wheeled_no_ramp"] = body
		body_id = "wheeled_no_ramp"
	var start: Vector3 = spec.get("start", Vector3(15, 0, 10))
	var robot := w.spawn_avatar("robot_r", body_id, start, float(spec.get("start_yaw", 0.0)))
	var others: Array = []
	var x: Avatar = null
	if spec.get("x") != null:
		var xp: Vector2 = spec["x"]
		x = w.spawn_avatar("visitor_x", "human_walker", Vector3(xp.x, 0, xp.y), X_YAW)
		others.append(x)
	if spec.get("y", false):
		others.append(w.spawn_avatar("visitor_y", "human_walker", Y_AT, Y_YAW))
	for j in 6:
		await tree.physics_frame
	var n := 0
	var via_ticks := 0
	var via_ok := true
	if spec["approach"] == "VIA":
		n += 1
		if not _move(w, "robot_r", VIA, n).get("accepted", false):
			out["error"] = "the VIA move was refused"
			return await _done(tree, w, out)
		for t in 60 * 20:
			await tree.physics_frame
			via_ticks += 1
			if t > 12 and robot.mode == Avatar.Mode.IDLE:
				break
		via_ok = robot.last_goal_reached and not robot.blocked and not robot.ever_stuck
	var goal: Vector2 = spec.get("goal", GOAL_UP)
	n += 1
	var res := _move(w, "robot_r", goal, n)
	out["move"] = {"accepted": res.get("accepted", false), "reason_code": res.get("reason_code", ""),
		"resolved": res.get("resolved")}
	if not res.get("accepted", false) and not spec.get("no_ramp", false):
		out["error"] = "MOVE_TO refused: %s" % res
		return await _done(tree, w, out)
	var top_tick := -1
	var idle_tick := -1
	var max_y := robot.global_position.y
	var min_gap := {}
	for o in others:
		min_gap[o.avatar_id] = INF
	for tick in 60 * 35:
		await tree.physics_frame
		if spec.get("follow", false) and x != null and tick % 60 == 0:
			n += 1
			_move(w, "visitor_x", Vector2.ZERO, n, "robot_r")
		if spec.has("x_leaves_at_tick") and tick == int(spec["x_leaves_at_tick"]) and x != null:
			n += 1
			_move(w, "visitor_x", spec["x_leaves_to"], n)
		var pos := robot.global_position
		max_y = maxf(max_y, pos.y)
		for o in others:
			min_gap[o.avatar_id] = minf(float(min_gap[o.avatar_id]), _gap(robot, o))
		if top_tick < 0 and pos.x >= 22.0 and pos.y >= 0.55 and pos.z <= 8.0:
			top_tick = tick
		if tick > 12 and robot.mode == Avatar.Mode.IDLE and not spec.get("follow", false):
			idle_tick = tick
			break
		if spec.get("follow", false) and tick > 12 and robot.mode == Avatar.Mode.IDLE and idle_tick < 0:
			idle_tick = tick
		if spec.get("follow", false) and idle_tick >= 0 and tick > idle_tick + 120:
			break
	var contacts := 0
	for id in robot.contacts:
		contacts += int(robot.contacts[id])
	var final_gap := {}
	for o in others:
		final_gap[o.avatar_id] = snappedf(_gap(robot, o), 0.01)
		min_gap[o.avatar_id] = snappedf(float(min_gap[o.avatar_id]), 0.01)
	out.merge({"via_ticks": via_ticks, "via_ok": via_ok, "top_tick": top_tick, "idle_tick": idle_tick,
		"top_s": snappedf((via_ticks + top_tick) / 60.0, 0.01) if top_tick >= 0 else -1.0,
		"done_s": snappedf((via_ticks + idle_tick) / 60.0, 0.01) if idle_tick >= 0 else -1.0,
		"at_goal": robot.last_goal_reached, "ever_stuck": robot.ever_stuck, "blocked": robot.blocked,
		"replans": robot._replans, "detours": robot.detours, "bypass_ticks": robot.avoidance_bypassed_ticks,
		"contact_ticks": contacts, "max_y": snappedf(max_y, 0.01), "min_gap_m": min_gap, "final_gap_m": final_gap,
		"links": Array(robot.links_used), "end": [snappedf(robot.global_position.x, 0.01),
			snappedf(robot.global_position.y, 0.01), snappedf(robot.global_position.z, 0.01)]})
	out["status"] = verdict(out)
	return await _done(tree, w, out)


static func _done(tree: SceneTree, w: RangeWorld, out: Dictionary) -> Dictionary:
	w.queue_free()
	for j in 3:
		await tree.physics_frame
	if not out.has("status"):
		out["status"] = "ERROR"
	return out


## CLEAN, OBSERVE (the occupied entrance: waits or blocks, never pushes, never on the ramp), or what failed.
static func verdict(m: Dictionary) -> String:
	if m.has("error"):
		return "ERROR"
	var expect := String(m["expect"])
	var problems := []
	if int(m["contact_ticks"]) > 0:
		problems.append("contact")
	match expect:
		"TOP_NO_CONTACT":
			# A follower walking to Robot R ends on its goal: it may wait or block there (safe), never push.
			if int(m["top_tick"]) < 0 or Array(m["links"]) != ["platform_ramp"]:
				problems.append("never reached the top")
		"CLEAN_AFTER_WAIT":
			# The entrance is occupied for 4 s: it waits (D-134 may count that as stuck), then goes up.
			if int(m["top_tick"]) < 0 or not m["at_goal"] or m["blocked"]:
				problems.append("did not go up once the entrance cleared")
			if Array(m["links"]) != ["platform_ramp"]:
				problems.append("links %s" % [m["links"]])
		"CLEAN":
			if not m["via_ok"]:
				problems.append("via leg not clean")
			if int(m["top_tick"]) < 0 or not m["at_goal"]:
				problems.append("never reached the top")
			if m["ever_stuck"]:
				problems.append("stuck")
			if m["blocked"]:
				problems.append("blocked")
			if Array(m["links"]) != ["platform_ramp"]:
				problems.append("links %s" % [m["links"]])
		"CLEAN_DOWN":
			if not m["at_goal"] or m["ever_stuck"] or m["blocked"]:
				problems.append("not clean on the way down")
			if Array(m["links"]) != ["platform_ramp"]:
				problems.append("links %s" % [m["links"]])
		"OBSERVE":
			if float(m["max_y"]) > 0.05 or int(m["top_tick"]) >= 0:
				problems.append("went up past someone in the entrance")
			if not Array(m["links"]).is_empty():
				problems.append("links %s with no crossing" % [m["links"]])
			for id in m["min_gap_m"]:
				if float(m["min_gap_m"][id]) < -0.01:
					problems.append("pushed into %s" % id)
		"STAYS_DOWN":
			if float(m["max_y"]) > 0.05 or not Array(m["links"]).is_empty():
				problems.append("a body without can_use_ramp went up")
	if problems.is_empty():
		return "OBSERVE" if expect in ["OBSERVE", "TOP_NO_CONTACT"] else "CLEAN"
	return "INVESTIGATE: " + ", ".join(problems)
