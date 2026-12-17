extends SceneTree
## SOMA RANGE / G5a independent diagnostic, 2026-12-17.
## Run in an imported godot_app with Godot 4.7.2:
##   godot --headless --path godot_app --fixed-fps 60 --script <absolute-path-to-this-file>
## Append -- --via for a two-move control via (13.1, 8.0), leaving the same ramp and avoidance live.
## top_tick is zero-based from the final MOVE_TO. Add via_ticks for the two-move comparison.
## -1 means unavailable or never reached. min_gap_xz_m measures distance to the waypoint at tick 30.
## Read-only with respect to the project. No language models, private logs or user input.
## Status 0 = all unobstructed controls and stationary-bystander cases reached the top cleanly.
## Status 3 = investigate flagged cases. Status 2 = fixture/setup issue.
## This proposed regression target has no authority to approve a gate.
##
## These are controlled variants of SB-12, not a replay of its decisions or movement.
## A stationary person in the entrance may legitimately force a safe wait.
## That is a separate observation, never a demand to bypass collision or body limits.

const CASES := [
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

func _initialize() -> void:
	call_deferred("_inspect")

func _inspect() -> void:
	var flags := 0
	var via := OS.get_cmdline_user_args().has("--via")
	for i in CASES.size():
		var row: Array = CASES[i]
		var w := RangeWorld.new()
		root.add_child(w)
		if not w.build("sandbox_flats", ["wheeled_humanoid", "human_walker"]):
			printerr("SETUP ERROR sandbox_flats")
			quit(2)
			return
		await w.wait_navigation_ready()
		var robot := w.spawn_avatar("robot_r", "wheeled_humanoid", Vector3(15, 0, 10), 0.0)
		if row[1] != null:
			var x: Vector2 = row[1]
			w.spawn_avatar("visitor_x", "human_walker", Vector3(x.x, 0, x.y), 3.1152)
		if row[2]:
			w.spawn_avatar("visitor_y", "human_walker", Vector3(16.8861, 0, 8.3358), 2.2809)
		for j in 6:
			await physics_frame
		var via_ticks := 0
		var via_ok := true
		if via:
			var stage: Dictionary = w.actions.submit_host({
				"schema_version": "1.0", "action_request_id": "stage_%04d" % i,
				"agent_id": "robot_r", "based_on_tick_id": w.clock.tick,
				"action": "MOVE_TO", "args": {"destination": {"x": 13.1, "z": 8.0}}}, "robot_r")
			if not stage.get("accepted", false):
				printerr("SETUP ERROR approach rejected ", row[0])
				quit(2)
				return
			for t in 60 * 20:
				await physics_frame
				via_ticks += 1
				if t > 12 and robot.mode == Avatar.Mode.IDLE:
					break
			via_ok = robot.last_goal_reached and not robot.blocked and not robot.ever_stuck
		var result: Dictionary = w.actions.submit_host({
			"schema_version": "1.0", "action_request_id": "audit_%04d" % i,
			"agent_id": "robot_r", "based_on_tick_id": w.clock.tick,
			"action": "MOVE_TO", "args": {"destination": {"x": 22.0, "z": 7.0}}}, "robot_r")
		if not result.get("accepted", false):
			printerr("SETUP ERROR move rejected ", row[0], " ", result)
			quit(2)
			return
		var top_tick := -1
		var idle_tick := -1
		var first_waypoint := Vector3.ZERO
		var nearest_waypoint_gap := INF
		var min_x_distance := INF
		for tick in 60 * 32:
			await physics_frame
			var pos := robot.global_position
			if row[1] != null:
				min_x_distance = minf(min_x_distance, Vector2(pos.x, pos.z).distance_to(row[1]))
			if tick == 30:
				var nav := robot.nav_agent
				var path := nav.get_current_navigation_path()
				var idx := nav.get_current_navigation_path_index()
				if idx >= 0 and idx < path.size():
					first_waypoint = path[idx]
			if tick >= 30 and first_waypoint != Vector3.ZERO:
				nearest_waypoint_gap = minf(nearest_waypoint_gap, Vector2(pos.x, pos.z).distance_to(Vector2(first_waypoint.x, first_waypoint.z)))
			if top_tick < 0 and pos.x >= 22.0 and pos.y >= 0.55 and pos.z <= 8.0:
				top_tick = tick
			if tick > 12 and robot.mode == Avatar.Mode.IDLE:
				idle_tick = tick
				break
		var at_goal := idle_tick >= 0 and top_tick >= 0 and robot.last_goal_reached
		var clean := via_ok and at_goal and not robot.ever_stuck and not robot.blocked
		var status := "CLEAN" if clean else "INVESTIGATE"
		if row[0] == "mouth_occupied":
			status = "OBSERVE"
		elif not clean:
			flags += 1
		print("RAMP_AUDIT ", JSON.stringify({
			"case": row[0], "status": status, "via_ticks": via_ticks, "via_ok": via_ok, "top_tick": top_tick, "idle_tick": idle_tick,
			"at_goal": at_goal, "ever_stuck": robot.ever_stuck, "blocked": robot.blocked,
			"links": robot.links_used, "end": str(robot.global_position),
			"waypoint_at_tick_30": str(first_waypoint),
			"min_gap_xz_m": nearest_waypoint_gap if nearest_waypoint_gap < INF else -1.0,
			"min_distance_to_X_start_m": min_x_distance if row[1] != null else -1.0
		}))
		w.queue_free()
		for j in 3:
			await physics_frame
	print("RAMP_AUDIT_DONE cases=", CASES.size(), " flagged=", flags)
	quit(3 if flags else 0)

