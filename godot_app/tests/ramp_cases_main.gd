extends SceneTree
## G5b A4 (D-153): run the ramp approach cases and print one RAMP_CASE line of measures per case, then
## RAMP_CASES_DONE. Used by tools/ramp_cases.py:
##   godot --headless --path godot_app --fixed-fps 60 --script res://tests/ramp_cases_main.gd -- [--no-repair] [--only NAME]
## --no-repair turns the A3 repair off (main's behaviour, for comparison). Exit 0 when every case is
## CLEAN or OBSERVE, 3 when any case needs investigating, 2 on a setup error.

const Cases := preload("res://tests/ramp_cases.gd")


func _initialize() -> void:
	call_deferred("_go")


func _go() -> void:
	var args := OS.get_cmdline_user_args()
	if args.has("--no-repair"):
		Avatar.local_repair = false
	var only := ""
	var i := args.find("--only")
	if i >= 0 and i + 1 < args.size():
		only = args[i + 1]
	var flagged := 0
	var count := 0
	for spec in Cases.all_specs():
		if only != "" and not String(spec["name"]).contains(only):
			continue
		count += 1
		var m: Dictionary = await Cases.run_case(self, root, spec)
		if String(m["status"]) == "ERROR":
			print("RAMP_CASE ", JSON.stringify(m))
			quit(2)
			return
		if not String(m["status"]) in ["CLEAN", "OBSERVE"]:
			flagged += 1
		print("RAMP_CASE ", JSON.stringify(m))
	print("RAMP_CASES_DONE cases=%d flagged=%d repair=%s" % [count, flagged, Avatar.local_repair])
	quit(3 if flagged else 0)
