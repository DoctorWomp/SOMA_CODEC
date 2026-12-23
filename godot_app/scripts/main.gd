extends Node3D
## Sandbox Flats (G1): builds the world from configs/maps/sandbox_flats.yaml (via the
## exported JSON, D-30), places Robot R and three visitors, and plays the walk-to-goal demo.
## Press F5 in the Godot editor to run it.
##
## Scenario mode (G3a, D-48), used by tools/run_scenario.py:
##   -- --scenario=SB04_POLITE_BID [--run-mode=STEPPED|LIVE] [--seed=N] [--journal=PATH]
##      [--bodies=robot_r:quadruped,...] [--link-port=PORT --link-agents=a,b] [--quit-when-done]
##
## Either mode: -- --no-pose keeps every robot in its rest pose (D-54: posing is presentation and
## the journal is the same with it on or off). -- --frame-stats=PATH writes frame pacing and
## Godot's video-memory peak to PATH when the scenario ends (G3d, D-69; never in the journal).
##
## G4a (D-90 to D-93): -- --seat=spectator|director|evaluator (default spectator) is this client's
## seat; every camera, view and request goes through the world dispatcher. --operator-log=PATH
## writes the seat's requests and refusals (never the journal). --truth-tracks=PATH writes, at the
## end of a scenario, which avatar each observer's tracks were (evaluator only), and beside it
## reassociations.json when tracks re-associate (G5a, D-143). --viewer-dir=DIR
## reads the run's live viewer feed; --viewer=open|closed opens the layer viewer at start (F3
## toggles it, F4 the EVALUATOR TRUTH panel for the Evaluator seat); --observer=ID selects the avatar.
## Replay: -- --replay=RUN/viewer opens the layer viewer on a finished run without a world
## (tools/view_run.py); --viewer-self-test scrubs to every decision of the observer, prints a summary
## line and quits (tools/godot_check.py).
##
## G4c-1 (D-120, D-121): -- --seat=participant --as=AVATAR drives that avatar (HUMAN_INPUT) through
## the action gate; --spawn=AVATAR:SPAWN starts an avatar at another spawn point (a P2 entrance);
## --participant-script=PATH plays a participant's moves and lines (tests only).
## G5a (D-137): --world-conditions=PATH reads the run's named conditions (world_conditions.json, written by
## the runner): which observers are on the honest senses arm A0, track re-association, HAZE.
## G4c-2 (D-125): --join-at=SECONDS: a P2 participant's avatar is not in the world until then, and
## enters at its entrance (out of Robot R's view). Replay: --rate [--rater=NAME] [--blind=LABEL] opens the
## speech log in rating mode (D-129; --rate-script=PATH for tests). --tape=ID --tape-as=AVATAR (D-128) replays a
## replay tape (data/tapes/ID.json) as that avatar; --director-script=PATH (tests, D-127) types Director
## console lines and drives a possessed body.

const MAP_ID := "sandbox_flats"

@export var run_demo := true
## Where to write the event journal: "auto" = a new file in user://journals (the newest 10 are
## kept), "" = no journal, anything else = that file path.
@export var journal_path := "auto"
@export var run_seed := 1
## Scenario mode: the scenario to run instead of the demo (empty = the demo).
@export var scenario_id := ""
@export var run_mode := "LIVE"
@export var quit_when_done := false
## Scenario mode: {avatar_id: body_id} overrides, e.g. Robot R played by the quadruped.
@export var body_overrides := {}
## Scenario mode without --link-port (tests): connect to this port when above 0.
@export var link_port := 0
## Skeleton poses (gestures, gaze, wheels; D-54). Off with -- --no-pose.
@export var posing := true
## The presence dial for every robot (G3e, D-74): below 0 = each avatar's configured baseline.
## -- --presence-amplitude=0.2 (subtle) ... 1.0 (performative). Presentation only.
@export var presence_amplitude := -1.0

var world: RangeWorld
var demo: DemoRoutes
var camera_rig: CameraRig
var hud: Hud
var sense_view: SenseView
var link: LinkClient
var scenario_player: ScenarioPlayer
var frame_stats: FrameStats
var frame_stats_path := ""
var _seed_given := false
## G4a: the seat and the viewer.
var seat_name := "SPECTATOR"
var operator_log_path := ""
var truth_tracks_path := ""
var viewer_dir := ""
var viewer_mode := "off"
var viewer_observer := ""
var replay_dir := ""
var viewer_self_test := false
var screenshot_path := ""               # replay: save the window to PNG after selecting --decision=N
var screenshot_decision := -1
var recipe_id := ""                     # G4b (D-102): a recipe's interventions, scheduled on the tape
var dispatcher: WorldDispatcher        # the world's, or a stand-alone one in replay
var viewer_store: ViewerStore
var layer_viewer: LayerViewer
var evaluator_panel: EvaluatorPanel
var director_panel: DirectorPanel       # G4b: the Director console (Director seat only, F6)
var participant_as := ""                # G4c-1: the avatar a participant drives (HUMAN_INPUT)
var participant_script := ""
var world_conditions_path := ""      # G5a (D-137): the run's named conditions (senses arm, tracks, HAZE)
var spawn_overrides := {}
var participant: ParticipantController
var lines_store: LinesStore             # G4c-1 (D-117, D-118): the speech log and inner cues lines
var panel_dock: PanelDock
var view_bar: ViewBar                   # owner, 2026-12-01: a button per window, beside the panels
var panels_initial := ""                # --panels=open|collapsed (tests); else the viewer preference
var join_at_s := 0.0                    # G4c-2 (D-125): -- --join-at=SECONDS, a P2 participant joins then
var director_script_path := ""          # G4c-2 (D-127): -- --director-script=PATH (tests): console lines and driving
var tape_id := ""                       # G4c-2 (D-128): -- --tape=ID --tape-as=AVATAR replays a tape as that avatar
var rate_mode := false                  # G4c-2 (D-129): replay with -- --rate: rate Robot R's lines (RUN/ratings.jsonl)
var rater_name := "owner"               # -- --rater=NAME
var blind_label := ""                   # -- --blind=LABEL: tools/rate_batch.py hides which run (arm) this is
var rate_script := ""                   # tests: -- --rate-script=PATH, rating keys from a file, then quit
var rating_session: RatingSession
var tape_as := ""
var _director_script: Array = []
var possession_driver: ParticipantController   # D-127: the controls of the body the Director possesses
var panels_dump := ""                   # replay: write the panels' rendered text to PATH and quit (tests)
var viewer_open_s := 0.0


func _ready() -> void:
	_read_args()
	if replay_dir != "":
		_run_replay()
		return
	Stage.add_lighting(self)
	if scenario_id != "":
		_run_scenario()
		return
	DisplayServer.window_set_title("SOMA RANGE — Sandbox Flats (G1)")
	world = RangeWorld.new()
	world.posing_enabled = posing
	world.presence_override = presence_amplitude
	add_child(world)
	if frame_stats != null:
		frame_stats.world = world          # sprint 2b: frames beside model calls
	if not world.build(MAP_ID, DemoRoutes.body_ids()):
		push_error("main: could not build %s; see the errors above" % MAP_ID)
		return
	demo = DemoRoutes.new()
	world.add_child(demo)
	demo.spawn_cast(world)

	_take_seat()
	camera_rig = CameraRig.new()
	camera_rig.dispatcher = dispatcher
	add_child(camera_rig)
	camera_rig.set_targets(world.avatar_list())
	camera_rig.look_from(Vector3(15, 24, 33), Vector3(15, 0, 9))

	hud = Hud.new()
	hud.setup(world, camera_rig, demo)
	add_child(hud)

	sense_view = SenseView.new()
	sense_view.setup(world, camera_rig)
	add_child(sense_view)

	var path := journal_path
	if path == "auto":
		path = Journal.new_default_path("run_" + Time.get_datetime_string_from_system().replace(":", "-"))
	world.start_run(run_seed, path)
	_start_link_if_asked()

	await world.wait_navigation_ready()
	if run_demo:
		demo.start()


func _read_args() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--scenario="):
			scenario_id = arg.trim_prefix("--scenario=")
		elif arg.begins_with("--run-mode="):
			run_mode = arg.trim_prefix("--run-mode=").to_upper()
		elif arg.begins_with("--seed="):
			run_seed = int(arg.trim_prefix("--seed="))
			_seed_given = true
		elif arg.begins_with("--journal="):
			journal_path = arg.trim_prefix("--journal=")
		elif arg.begins_with("--bodies="):
			for pair in arg.trim_prefix("--bodies=").split(",", false):
				var parts := pair.split(":")
				if parts.size() == 2:
					body_overrides[parts[0]] = parts[1]
		elif arg == "--quit-when-done":
			quit_when_done = true
		elif arg == "--no-pose":
			posing = false
		elif arg.begins_with("--frame-stats="):
			frame_stats_path = arg.trim_prefix("--frame-stats=")
		elif arg.begins_with("--presence-amplitude="):
			presence_amplitude = clampf(float(arg.trim_prefix("--presence-amplitude=")), 0.0, 1.0)
		elif arg.begins_with("--seat="):
			seat_name = arg.trim_prefix("--seat=").to_upper()
		elif arg.begins_with("--operator-log="):
			operator_log_path = arg.trim_prefix("--operator-log=")
		elif arg.begins_with("--truth-tracks="):
			truth_tracks_path = arg.trim_prefix("--truth-tracks=")
		elif arg.begins_with("--viewer-dir="):
			viewer_dir = arg.trim_prefix("--viewer-dir=")
		elif arg.begins_with("--viewer="):
			viewer_mode = arg.trim_prefix("--viewer=")
		elif arg.begins_with("--observer="):
			viewer_observer = arg.trim_prefix("--observer=")
		elif arg.begins_with("--replay="):
			replay_dir = arg.trim_prefix("--replay=")
		elif arg == "--viewer-self-test":
			viewer_self_test = true
		elif arg.begins_with("--screenshot="):
			screenshot_path = arg.trim_prefix("--screenshot=")
		elif arg.begins_with("--recipe="):
			recipe_id = arg.trim_prefix("--recipe=")
		elif arg.begins_with("--panels-dump="):
			panels_dump = arg.trim_prefix("--panels-dump=")
		elif arg.begins_with("--panels="):
			panels_initial = arg.trim_prefix("--panels=")
		elif arg.begins_with("--as="):
			participant_as = arg.trim_prefix("--as=")
		elif arg == "--rate":
			rate_mode = true
		elif arg.begins_with("--rater="):
			rater_name = arg.trim_prefix("--rater=")
		elif arg.begins_with("--blind="):
			blind_label = arg.trim_prefix("--blind=")
		elif arg.begins_with("--rate-script="):
			rate_script = arg.trim_prefix("--rate-script=")
		elif arg.begins_with("--tape="):
			tape_id = arg.trim_prefix("--tape=")
		elif arg.begins_with("--tape-as="):
			tape_as = arg.trim_prefix("--tape-as=")
		elif arg.begins_with("--director-script="):
			director_script_path = arg.trim_prefix("--director-script=")
		elif arg.begins_with("--join-at="):
			join_at_s = float(arg.trim_prefix("--join-at="))
		elif arg.begins_with("--world-conditions="):
			world_conditions_path = arg.trim_prefix("--world-conditions=")
		elif arg.begins_with("--participant-script="):
			participant_script = arg.trim_prefix("--participant-script=")
		elif arg.begins_with("--spawn="):
			for pair in arg.trim_prefix("--spawn=").split(",", false):
				var parts := pair.split(":")
				if parts.size() == 2:
					spawn_overrides[parts[0]] = parts[1]
		elif arg.begins_with("--decision="):
			screenshot_decision = int(arg.trim_prefix("--decision="))


## Scenario mode: build the scenario's world and cast, link the agents, play the tape, end the run.
func _run_scenario() -> void:
	var scen := WorldData.load_scenario(scenario_id)
	if scen.is_empty():
		_fail("main: unknown scenario '%s'" % scenario_id)
		return
	if run_mode != "LIVE" and run_mode != "STEPPED":
		_fail("main: run mode must be LIVE or STEPPED, not '%s'" % run_mode)
		return
	DisplayServer.window_set_title("SOMA RANGE — %s (%s)" % [scenario_id, run_mode.to_lower()])
	if frame_stats_path != "":
		frame_stats = FrameStats.new()
		add_child(frame_stats)
	world = RangeWorld.new()
	world.posing_enabled = posing
	world.presence_override = presence_amplitude
	add_child(world)
	if frame_stats != null:
		frame_stats.world = world
	world.sensing_enabled = false
	if not world.build(String(scen["map"]), ScenarioPlayer.body_ids(scen, body_overrides)):
		_fail("main: could not build the world for %s" % scenario_id)
		return
	if world_conditions_path != "":
		var parsed = JSON.parse_string(FileAccess.get_file_as_string(world_conditions_path))
		if not parsed is Dictionary:
			_fail("main: could not read the world conditions %s" % world_conditions_path)
			return
		world.conditions = parsed
	scenario_player = ScenarioPlayer.new()
	scenario_player.run_seed = run_seed if _seed_given else int(scen["default_seed"])
	scenario_player.recipe_id = recipe_id
	scenario_player.spawn_overrides = spawn_overrides
	if seat_name == "PARTICIPANT":
		scenario_player.participant_avatar = participant_as
		scenario_player.join_at_s = join_at_s
	scenario_player.tape_id = tape_id
	scenario_player.tape_avatar = tape_as
	scenario_player.journal_path = journal_path
	if journal_path == "auto":
		scenario_player.journal_path = Journal.new_default_path("%s_%s" % [scenario_id, Time.get_datetime_string_from_system().replace(":", "-")])
	if not scenario_player.setup(world, scen, body_overrides):
		_fail("main: could not place the cast of %s" % scenario_id)
		return
	world.add_child(scenario_player)
	_take_seat()
	camera_rig = CameraRig.new()
	camera_rig.dispatcher = dispatcher
	add_child(camera_rig)
	camera_rig.set_targets(world.avatar_list())
	camera_rig.look_from(Vector3(15, 24, 33), Vector3(15, 0, 9))
	if viewer_observer != "" and seat_name != "PARTICIPANT":
		camera_rig.select_avatar(viewer_observer)
	hud = Hud.new()
	hud.setup(world, camera_rig, null)
	add_child(hud)
	_setup_participant()
	sense_view = SenseView.new()
	sense_view.setup(world, camera_rig)
	add_child(sense_view)
	if viewer_dir != "" and viewer_mode != "off":
		_setup_viewer(viewer_dir, true, camera_rig.selected_id())
		sense_view.store = viewer_store
	_setup_director_panel()
	_setup_view_bar()
	_start_link_if_asked()
	if link == null and link_port > 0:
		var cast: Array = scen["cast"].keys()
		cast.sort()
		link = LinkClient.new()
		add_child(link)
		link.setup(world, link_port, cast, "", run_mode)
		hud.link = link
	scenario_player.link = link
	world.director.link = link
	scenario_player.finished_run.connect(_on_scenario_finished)


func _on_scenario_finished() -> void:
	var digest := world.end_run()
	if truth_tracks_path != "":
		_write_json(truth_tracks_path, world.senses.truth_tracks())   # evaluator only, never the journal (D-93)
		var returns := world.senses.reassociations()
		if not returns.is_empty():
			# G5a (D-143), evaluator only: each re-association and held-open return, and whether it was the same person.
			_write_json(truth_tracks_path.get_base_dir().path_join("reassociations.json"), returns)
	if frame_stats != null:
		frame_stats.extra = {"viewer_mode": viewer_mode, "viewer_open_s": snappedf(viewer_open_s, 0.1),
			"viewer_draws": layer_viewer.draws if layer_viewer != null else 0}
	print("SCENARIO DONE %s ticks=%d held=%d journal_sha256=%s" % [scenario_id, world.clock.tick, world.held_samples, digest])
	if frame_stats != null:
		frame_stats.write(frame_stats_path)
	# S2-1 (sprint 2a R1): the journal is closed; drain the link before quitting so every packet the world sent
	# reaches the sidecar (link.end and its ACK). Nothing here touches the journal.
	if link != null and link.is_connected_to_sidecar():
		var acked: bool = await link.drain()
		print("LINK END %s sent=%s dropped=%d send_failed=%d" % ["ACKED" if acked else "NO ACK", JSON.stringify(link.obs_sent),
			int(link.stats["dropped"]), int(link.stats["send_failed"])])
	if quit_when_done:
		get_tree().quit(0)


func _fail(message: String) -> void:
	push_error(message)
	if quit_when_done:
		get_tree().quit(2)


## The Python link starts only when asked on the command line (tools/run_link_demo.py does
## this): "-- --link-port=PORT --link-agents=robot_legged,robot_quadruped". The session token
## comes from the RANGE_SESSION_TOKEN environment variable, never the command line.
func _start_link_if_asked() -> void:
	var port := 0
	var agents: Array = []
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--link-port="):
			port = int(arg.trim_prefix("--link-port="))
		elif arg.begins_with("--link-agents="):
			agents = Array(arg.trim_prefix("--link-agents=").split(",", false))
	if port <= 0 or agents.is_empty():
		return
	link = LinkClient.new()
	add_child(link)
	link.setup(world, port, agents, "", run_mode)
	hud.link = link
	world.director.link = link


# ---------------- G4a: seat, viewer, replay ----------------

## The client's seat (D-90): the world's dispatcher, with the operator log (never the journal, D-92).
func _take_seat() -> void:
	dispatcher = world.dispatcher
	dispatcher.operator_log_path = operator_log_path
	if seat_name == "PARTICIPANT":
		# G4c-1 (D-120): a participant takes a body; only a HUMAN_INPUT one (D-91).
		var joins_later := scenario_player != null and scenario_player.join_pending(participant_as)   # D-125
		if participant_as == "" or not (joins_later or world.set_controller(participant_as, "HUMAN_INPUT")):
			push_warning("main: a participant needs --as=AVATAR (one of the cast); taking the SPECTATOR seat")
			seat_name = "SPECTATOR"
		else:
			dispatcher.set_seat("PARTICIPANT", participant_as)
			seat_name = dispatcher.seat
			return
	if not dispatcher.set_seat(seat_name if seat_name != "PARTICIPANT" else "SPECTATOR"):
		push_warning("main: unknown seat '%s'; taking the SPECTATOR seat" % seat_name)
		dispatcher.set_seat("SPECTATOR")
	seat_name = dispatcher.seat


## G4c-1 (D-120): the participant's controls, its own avatar's third-person camera (C: first person).
func _setup_participant() -> void:
	if seat_name != "PARTICIPANT":
		return
	participant = ParticipantController.new()
	add_child(participant)
	participant.setup(world, dispatcher, participant_as)
	participant.camera_rig = camera_rig
	camera_rig.follow_yaw = participant.look_yaw
	camera_rig.select_avatar(participant_as)
	camera_rig.set_mode(CameraRig.Mode.FOLLOW)
	scenario_player.avatar_joined.connect(func(a: Avatar) -> void:
		# D-125: the person's avatar entered after the start: the cameras follow it from now on.
		camera_rig.set_targets(world.avatar_list())
		if a.avatar_id == participant_as:
			participant.look_yaw = a.rotation.y
			camera_rig.follow_yaw = a.rotation.y
			camera_rig.select_avatar(participant_as)
			camera_rig.set_mode(CameraRig.Mode.FOLLOW))
	if participant_script != "":
		participant.load_script(participant_script)
	elif DisplayServer.get_name() != "headless":
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _setup_viewer(dir: String, live: bool, first_observer: String) -> void:
	viewer_store = ViewerStore.new()
	add_child(viewer_store)
	viewer_store.open(dir, dispatcher, live)
	if first_observer == "" and not viewer_store.observers.is_empty():
		first_observer = String(viewer_store.observers[0])
	var layer := CanvasLayer.new()
	layer.name = "ViewerLayer"
	layer.layer = 5
	add_child(layer)
	layer_viewer = LayerViewer.new()
	layer_viewer.setup(viewer_store, dispatcher, first_observer)
	layer_viewer.anchor_left = 0.42
	layer_viewer.anchor_right = 1.0
	layer_viewer.anchor_bottom = 1.0
	layer_viewer.visible = false
	layer.add_child(layer_viewer)
	evaluator_panel = EvaluatorPanel.create(viewer_store, dispatcher)   # null unless the seat may (D-90)
	if evaluator_panel != null:
		evaluator_panel.anchor_top = 0.45
		evaluator_panel.anchor_right = 0.41
		evaluator_panel.anchor_bottom = 1.0
		evaluator_panel.offset_left = 8
		evaluator_panel.offset_bottom = -8
		layer.add_child(evaluator_panel)
		evaluator_panel.show_for(first_observer, "")
		layer_viewer.decision_selected.connect(func(id: String) -> void: evaluator_panel.show_for(layer_viewer.observer, id))
	if viewer_mode == "open" or replay_dir != "":
		toggle_viewer()
	_setup_panels(dir, live)


## G4c-1 (D-117, D-118): the speech log (F7) and the inner cues panel (F8), from the run's lines.
func _setup_panels(dir: String, live: bool) -> void:
	lines_store = LinesStore.new()
	add_child(lines_store)
	lines_store.open(dir, dispatcher, live)
	var layer := CanvasLayer.new()
	layer.name = "PanelLayer"
	layer.layer = 7
	add_child(layer)
	panel_dock = PanelDock.new()
	layer.add_child(panel_dock)
	panel_dock.setup(lines_store, dispatcher, camera_rig, layer_viewer, participant, replay_dir != "", panels_initial)


## Owner, 2026-12-01: one button per window (ui/view_bar.gd), beside the speech log and the cues.
func _setup_view_bar() -> void:
	view_bar = ViewBar.new()
	add_child(view_bar)
	view_bar.setup(self)
	if layer_viewer != null:
		# The viewer's time axis ends above the bar, not under it.
		layer_viewer.offset_bottom = -(view_bar.row.get_combined_minimum_size().y + 2 * ViewBar.EDGE)
	if sense_view != null:
		sense_view.refused.connect(func() -> void: view_bar.refused_key("sensor"))


## G4b: the Director console, created only for the Director seat (F6 shows it).
func _setup_director_panel() -> void:
	director_panel = DirectorPanel.create(world, camera_rig)
	if director_panel == null:
		return
	world.director.possession_changed.connect(_on_possession_changed)
	if director_script_path != "":
		_load_director_script(director_script_path)
	var layer := CanvasLayer.new()
	layer.name = "DirectorLayer"
	layer.layer = 6
	add_child(layer)
	DirectorPanel.place(director_panel)
	layer.add_child(director_panel)


## G4c-2 (D-127): possessing a body gives the Director the participant controls for it (W A S D, the
## mouse, the console's speak and gesture), through the world dispatcher like a participant's; the
## camera follows it. A release takes the controls away.
func _on_possession_changed(avatar_id: String) -> void:
	if possession_driver != null:
		possession_driver.move(Vector2.ZERO)
		possession_driver.queue_free()
		possession_driver = null
		world.director.driver = null
		if DisplayServer.get_name() != "headless":
			Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	if avatar_id == "":
		return
	possession_driver = ParticipantController.new()
	possession_driver.name = "PossessionController"
	add_child(possession_driver)
	possession_driver.setup(world, dispatcher, avatar_id)
	possession_driver.camera_rig = camera_rig
	world.director.driver = possession_driver
	camera_rig.select_avatar(avatar_id)
	camera_rig.follow_yaw = possession_driver.look_yaw
	camera_rig.set_mode(CameraRig.Mode.FOLLOW)
	if director_panel != null:
		possession_driver.notice.connect(func(t: String) -> void: director_panel.say(t))


## Tests (D-127): a Director's session from a file, one JSON object per line: {"at_s", "console": LINE}
## types a console line; {"at_s", "drive": {op...}} drives the possessed body with a participant-script step.
## D-200: a step with "after_reply": AVATAR and "no_later_than_s" waits, from its at_s, until AVATAR has answered the
## possessed body's last line, and at the latest until no_later_than_s. The steps after it wait with it.
func _load_director_script(path: String) -> void:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		push_error("main: cannot read director script %s" % path)
		return
	while not f.eof_reached():
		var line := f.get_line().strip_edges()
		if line == "" or line.begins_with("#"):
			continue
		var step = JSON.parse_string(line)
		if step is Dictionary and step.has("at_s"):
			_director_script.append(step)
	_director_script.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return float(a["at_s"]) < float(b["at_s"]))


func _play_director_script() -> void:
	if _director_script.is_empty() or world == null or world.clock == null or scenario_player == null \
			or scenario_player.phase != ScenarioPlayer.Phase.RUNNING:
		return
	var now_ms := SimClock.ms_at(world.clock.tick - scenario_player.start_tick)
	while not _director_script.is_empty() and now_ms >= int(float(_director_script[0]["at_s"]) * 1000.0):
		var step: Dictionary = _director_script[0]
		if step.has("after_reply") and not world.director.has_replied(String(step["after_reply"])) \
				and now_ms < int(float(step.get("no_later_than_s", step["at_s"])) * 1000.0):
			return
		_director_script.pop_front()
		if step.has("console") and director_panel != null:
			director_panel.say(director_panel.run(String(step["console"])))
		elif step.has("drive") and possession_driver != null:
			possession_driver.play_step(step["drive"])


## F3: open or close the layer viewer for the selected observer (VIEW_LAYERS, D-90).
func toggle_viewer() -> bool:
	if layer_viewer == null:
		return false
	if layer_viewer.visible:
		layer_viewer.visible = false
		return true
	if dispatcher.seat_request("VIEW_LAYERS", layer_viewer.observer)["code"] != "OK":
		return false
	layer_viewer.visible = true
	return true


func _process(delta: float) -> void:
	_play_director_script()
	if layer_viewer == null:
		return
	if layer_viewer.visible:
		viewer_open_s += delta
	if camera_rig != null and camera_rig.selected_id() != "" and camera_rig.selected_id() != layer_viewer.observer:
		layer_viewer.set_observer(camera_rig.selected_id())
		if evaluator_panel != null:
			evaluator_panel.show_for(layer_viewer.observer, "")


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("director_toggle") and director_panel != null:
		director_panel.visible = not director_panel.visible
		if director_panel.visible:
			director_panel.input.grab_focus()
	elif event.is_action_pressed("director_toggle") and view_bar != null:
		view_bar.refused_key("director")
	elif event.is_action_pressed("viewer_toggle"):
		if not toggle_viewer() and view_bar != null:
			view_bar.refused_key("layers")
	elif event.is_action_pressed("evaluator_toggle") and evaluator_panel != null:
		evaluator_panel.visible = not evaluator_panel.visible
		if evaluator_panel.visible:
			evaluator_panel.refresh()
	elif event.is_action_pressed("evaluator_toggle") and view_bar != null:
		view_bar.refused_key("truth")
	elif replay_dir != "" and layer_viewer != null and (event.is_action_pressed("select_next") or event.is_action_pressed("select_prev")):
		var obs := viewer_store.observers
		if not obs.is_empty():
			var i := obs.find(layer_viewer.observer)
			i = (i + (1 if event.is_action_pressed("select_next") else -1) + obs.size()) % obs.size()
			layer_viewer.set_observer(String(obs[i]))
			if evaluator_panel != null:
				evaluator_panel.show_for(layer_viewer.observer, "")


## Replay a finished run (tools/view_run.py): the layer viewer alone, no world. The seat's
## dispatcher stands alone; it reads the same permissions file.
func _run_replay() -> void:
	DisplayServer.window_set_title("SOMA RANGE — layer viewer (replay)")
	dispatcher = WorldDispatcher.new()
	add_child(dispatcher)
	dispatcher.setup(null)
	dispatcher.operator_log_path = operator_log_path
	if not dispatcher.set_seat(seat_name if seat_name != "PARTICIPANT" else "SPECTATOR"):
		dispatcher.set_seat("SPECTATOR")
	seat_name = dispatcher.seat
	var bg := CanvasLayer.new()
	add_child(bg)
	var back := ColorRect.new()
	back.color = Color(0.04, 0.05, 0.07)
	back.anchor_right = 1.0
	back.anchor_bottom = 1.0
	bg.add_child(back)
	var help := Label.new()
	help.text = "SOMA RANGE · layer viewer · REPLAY · seat %s\n[ ] observer · F3 viewer · F4 EVALUATOR TRUTH (Evaluator seat)\n, . step 1 s (Shift 10 s) · N / P decision · - = zoom · F7 speech log · F8 inner cues (click a line to seek)" % seat_name
	help.position = Vector2(12, 12)
	help.add_theme_color_override("font_color", Color("#e6eef2"))
	help.add_theme_font_size_override("font_size", UiStyle.body())
	bg.add_child(help)
	_setup_viewer(replay_dir, false, viewer_observer)
	_setup_view_bar()
	if rate_mode:
		_setup_rating(help)
	if rate_script != "":
		await _play_rate_script(rate_script)
		get_tree().quit(0)
	elif panels_dump != "":
		# G4c-1 (D-117, D-118): the panels' text exactly as rendered, for the comparison with transcript.py.
		var observer := layer_viewer.observer
		var out := {"observer": observer, "global": TextPanel.rendered(lines_store.global_lines, lines_store.handles),
			"local": TextPanel.rendered(lines_store.local_lines.get(observer, []), lines_store.handles),
			"cues": TextPanel.rendered(lines_store.cue_lines.get(observer, []), lines_store.handles)}
		_write_json(panels_dump, out)
		get_tree().quit(0)
	elif viewer_self_test:
		await get_tree().process_frame
		await get_tree().process_frame
		var code := self_test()
		get_tree().quit(code)
	elif screenshot_path != "":
		await get_tree().process_frame
		var list := layer_viewer.decisions()
		if screenshot_decision >= 0 and screenshot_decision < list.size():
			layer_viewer.select_decision(String(list[screenshot_decision]["data"]["decision_id"]))
			if evaluator_panel != null:
				evaluator_panel.show_for(layer_viewer.observer, layer_viewer.selected_decision)
		for i in 5:
			await get_tree().process_frame
		get_viewport().get_texture().get_image().save_png(screenshot_path)
		get_tree().quit(0)


## G4c-2 (D-129): after-run ratings in the speech log. The ratings go to RUN/ratings.jsonl, beside the
## journal (never in it); with --blind the run's name is never shown (tools/rate_batch.py).
func _setup_rating(help: Label) -> void:
	var run_dir := replay_dir.trim_suffix("/").get_base_dir()
	var manifest = JSON.parse_string(FileAccess.get_file_as_string(run_dir.path_join("run_manifest.json")))
	rating_session = RatingSession.new()
	rating_session.setup(run_dir.path_join("ratings.jsonl"), rater_name,
		String(manifest.get("run_id", "")) if manifest is Dictionary else "")
	panel_dock.set_collapsed("speech", false)
	panel_dock.speech.enable_rating(rating_session)
	panel_dock.refresh(true)
	var shown := blind_label if blind_label != "" else "this run"
	DisplayServer.window_set_title("SOMA RANGE — rating %s" % shown)
	help.text += "
RATING %s as %s · Up/Down: Robot R's lines · 1 👍 · 2 👎 · 3 unsure · after 👎: Q W E R T Y reason" % [
		shown, rating_session.rater]


## Tests: rating keys from a file, one per line ("DOWN_ARROW", "1", "2", "Q", ...), then a dump of what
## was rated next to the file (PATH + ".done.json").
func _play_rate_script(path: String) -> void:
	await get_tree().process_frame
	await get_tree().process_frame
	panel_dock.refresh(true)
	var done := []
	for line in FileAccess.get_file_as_string(path).split("\n", false):
		var key := line.strip_edges()
		if key == "" or key.begins_with("#") or panel_dock.speech.rating == null:
			continue
		var out := panel_dock.speech.rating_key(key)
		done.append({"key": key, "result": out})
		await get_tree().process_frame
	_write_json(path + ".done.json", {"lines": panel_dock.speech.rating.lines.size() if panel_dock.speech.rating else 0,
		"steps": done, "status": panel_dock.speech.status.text})


## G4a end-to-end check on a finished run (tools/godot_check.py): select the observer, scrub to every
## one of its decisions, build the "why" text, and check the per-observer labels, the empty HORIZON
## lanes, the disabled Bypass, and that the EVALUATOR TRUTH panel exists for the Evaluator seat only
## and no evaluator record was stored for any other seat.
func self_test() -> int:
	var problems: Array[String] = []
	var lv := layer_viewer
	var obs := lv.observer
	var list := lv.decisions()
	var drops := 0
	var with_calls := 0
	var changes := 0          # G4b: decisions whose panel lists what changed since the previous one
	for rec in list:
		if not lv.select_decision(String(rec["data"]["decision_id"])):
			problems.append("could not select %s" % rec["data"]["decision_id"])
			continue
		if lv.playhead_ms != int(rec["t_ms"]):
			problems.append("scrub did not move to %s" % rec["data"]["decision_id"])
		var text := lv.decision_text()
		if not text.contains("seen by %s" % obs) or not text.contains("Triggers:") or not text.contains("Actions:"):
			problems.append("decision text of %s lacks its observer, triggers or actions" % rec["data"]["decision_id"])
		drops += text.count("DROPPED before sending")
		if text.contains("new since its previous decision"):
			changes += 1
		if not rec["data"]["calls"].is_empty():
			with_calls += 1
			if not text.contains("Model call"):
				problems.append("decision %s: model call missing from the text" % rec["data"]["decision_id"])
		for other in viewer_store.observers:
			if String(other) != obs and text.contains(String(other)):
				problems.append("decision %s's text names %s by its real id" % [rec["data"]["decision_id"], other])
	var not_built := 0
	for row in lv.lane_rows:
		if not bool(row["built"]):
			if lv.lane_note(String(row["key"])).contains("not built (G5)"):
				not_built += 1
		if not lv.buttons[row["key"]]["bypass"].disabled:
			problems.append("Bypass is enabled for %s" % row["key"])
	if not_built != 2:                       # G5b/G5c: L6 PRISM and L7 HAZE only
		problems.append("%d HORIZON lanes say 'not built (G5)', expected 2" % not_built)
	# G5b/G5c: every built HORIZON lane has this observer's records when the run has them (live or replay).
	var hz := viewer_store.records(obs, "horizon")
	if hz.size() != list.size():
		problems.append("%d HORIZON records for %s, expected one per decision (%d)" % [hz.size(), obs, list.size()])
	for rec in hz:
		for key in LayerViewer.HORIZON_BUILT:
			if String(rec["data"].get(key, "")) == "":
				problems.append("HORIZON lane %s has no words for %s at %d ms" % [key, obs, int(rec["t_ms"])])
				break
	var truth_allowed := dispatcher.allows("VIEW_EVALUATOR_TRUTH")
	if (evaluator_panel != null) != truth_allowed:
		problems.append("EVALUATOR TRUTH panel present=%s for seat %s" % [evaluator_panel != null, seat_name])
	if not truth_allowed and not viewer_store.evaluator.is_empty():
		problems.append("the %s seat stored evaluator records" % seat_name)
	if truth_allowed and evaluator_panel != null and not list.is_empty():
		evaluator_panel.show_for(obs, String(list[list.size() - 1]["data"]["decision_id"]))
		if not evaluator_panel.text_for().contains("Private goals:"):
			problems.append("the EVALUATOR TRUTH panel shows no private goals")
	if lv.capability_card().find("[%s |" % obs) < 0:
		problems.append("no capability card for %s" % obs)
	var markers := viewer_store.records("", "intervention").size()
	if truth_allowed and markers > 0 and evaluator_panel != null and not evaluator_panel.text_for().contains("Interventions (before → after)"):
		problems.append("the EVALUATOR TRUTH panel does not show the interventions' before/after")
	print("VIEWER SELF TEST observer=%s seat=%s decisions=%d with_model_calls=%d drops_shown=%d horizon_not_built=%d evaluator_panel=%s evaluator_records=%d refused=%d intervention_markers=%d decisions_with_changes=%d problems=%d" % [
		obs, seat_name, list.size(), with_calls, drops, not_built, "present" if evaluator_panel != null else "absent",
		viewer_store.evaluator.size(), viewer_store.refused, markers, changes, problems.size()])
	for p in problems:
		print("VIEWER PROBLEM " + p)
	return 0 if problems.is_empty() and not list.is_empty() else 1


static func _write_json(path: String, data) -> void:
	DirAccess.make_dir_recursive_absolute(path.get_base_dir())
	var f := FileAccess.open(path, FileAccess.WRITE)
	if f == null:
		push_error("main: cannot write %s" % path)
		return
	f.store_string(JSON.stringify(data, "", true))
	f.close()
