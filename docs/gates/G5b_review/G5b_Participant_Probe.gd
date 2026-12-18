extends SceneTree
## Independent G5b regression test. Use a separate scratch folder for this file.
## From an imported SOMA_CODEC root with GODOT_BIN set, run BOTH ways.
##   & $env:GODOT_BIN --headless --path godot_app --fixed-fps 60 --script $probe
##   & $env:GODOT_BIN --path godot_app --fixed-fps 60 --resolution 640x360 --script $probe
## The two runs should move the same distance. No agent, speech, server or input needed.
## Exit 3 = unexpected stop or missed target, 2 = setup error, 0 = reached both goals.

func _initialize() -> void:
	call_deferred("_test")

func _test() -> void:
	var failed := 0
	for op in ["walk_to", "walk_toward"]:
		var w := RangeWorld.new()
		root.add_child(w)
		if not w.build("sandbox_flats", ["wheeled_humanoid", "human_walker"]):
			printerr("SETUP: sandbox_flats")
			quit(2)
			return
		await w.wait_navigation_ready()
		var x := w.spawn_avatar("visitor_x", "human_walker", Vector3(5,0,15), 0.0)
		var robot := w.spawn_avatar("robot_r", "wheeled_humanoid", Vector3(9.5,0,15), 0.0)
		robot.controller = "LLM_AGENT"
		for t in 4:
			await physics_frame
		var folder := "user://gesture_regression_" + str(OS.get_process_id()) + "_" + str(Time.get_ticks_usec())
		DirAccess.make_dir_recursive_absolute(folder)
		if not w.start_run(9, folder.path_join("test.jsonl"), 10):
			printerr("SETUP: journal")
			quit(2)
			return
		w.dispatcher.operator_log_path = folder.path_join("operator.jsonl")
		w.set_controller("visitor_x", "HUMAN_INPUT")
		w.dispatcher.set_seat("PARTICIPANT", "visitor_x")
		var pc := ParticipantController.new()
		root.add_child(pc)
		pc.setup(w,w.dispatcher,"visitor_x")
		var start := x.global_position
		var step := {"at_s":0.2, "op":op, "x":8.0, "z":15.0, "avatar":"robot_r", "stop_m":1.5}
		var input_path := folder.path_join("input.jsonl")
		var f := FileAccess.open(input_path, FileAccess.WRITE)
		f.store_line(JSON.stringify(step))
		f.close()
		if not pc.load_script(input_path):
			printerr("SETUP: input")
			quit(2)
			return
		for t in 300:
			await physics_frame
		var moves: Array = []
		var stops: Array = []
		for record in pc.results:
			var req: Dictionary = record["request"]
			if record["result"].get("accepted", false):
				if req["action"] == "MOVE_TO":
					moves.append(req["based_on_tick_id"])
				if req["action"] == "YIELD":
					stops.append(req["based_on_tick_id"])
		var gap := Vector2(x.global_position.x-8.0, x.global_position.z-15.0).length()
		var duplicate_stop := false
		for tick in moves:
			if stops.has(tick):
				duplicate_stop = true
		var ok := moves.size() == 1 and not duplicate_stop and gap <= 0.75
		if not ok:
			failed += 1
		print("INPUT_PROBE ",JSON.stringify({"display":DisplayServer.get_name(),"op":op,
			"moves":moves,"stops":stops,"displacement_m":snappedf(x.global_position.distance_to(start),0.001),
			"goal_gap_m":snappedf(gap,0.001),"pass":ok}))
		w.end_run()
		pc.queue_free()
		w.queue_free()
		for t in 3:
			await physics_frame
	print("INPUT_PROBE_DONE cases=2 flagged=",failed)
	quit(3 if failed else 0)

