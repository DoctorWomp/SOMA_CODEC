class_name PanelDock
extends Control
## Where the speech log (F7) and the inner cues panel (F8) live, and how they collapse (G4c-1,
## D-117, D-118; owner, 2026-11-29).
##
## - Each panel's "–" collapses it to a small tab at the bottom-right screen edge ("Speech", "Cues"),
##   clear of the Director console (bottom left), the status panel (top left) and each other.
##   Clicking a tab restores that panel only, with its size, position and scroll place. The button,
##   the key and the tab always agree: they all call set_collapsed().
## - Collapsed, a panel keeps reading lines; its tab counts the new ones since it was collapsed.
## - The cues panel and its tab exist only while focus is locked on an avatar (the camera follows,
##   orbits or looks through one; a participant's own body; on replay, the viewer's observer).
##   Releasing focus hides both; locking it again shows the panel as it was left.
## - Open or collapsed is a viewer preference in user:// (PREFS_PATH): never the journal, never the
##   operator log, never an agent. A run plays the same with the panels open or collapsed.

const PREFS_PATH := "user://viewer_prefs.cfg"
const EDGE := 8.0
const REFRESH_MS := 200

var store: LinesStore
var dispatcher: WorldDispatcher
var rig: CameraRig
var layer_viewer: LayerViewer           # replay: the timeline the panels follow
var replay := false
var participant: ParticipantController
var speech: SpeechLogPanel
var cues: CuesPanel
var speech_tab: Button
var cues_tab: Button
var collapsed := {"speech": false, "cues": false}
var prefs_path := PREFS_PATH
var tab_height := float(UiStyle.small() + 12)   # grows with the text (UiStyle)
var tabs_external := false       # G4c-1 follow-up: the view bar shows Speech and Cues instead
var _counts := {"speech": 0, "cues": 0}     # lines when collapsed
var _last_key := ""
var _next_ms := 0


func _init() -> void:
	name = "PanelDock"
	process_mode = Node.PROCESS_MODE_ALWAYS
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_preset(Control.PRESET_FULL_RECT)


func setup(lines: LinesStore, seat_dispatcher: WorldDispatcher, camera_rig: CameraRig, viewer: LayerViewer,
		participant_controls: ParticipantController, is_replay: bool, initial := "") -> void:
	store = lines
	dispatcher = seat_dispatcher
	rig = camera_rig
	layer_viewer = viewer
	participant = participant_controls
	replay = is_replay
	speech = SpeechLogPanel.new()
	add_child(speech)
	speech.setup(dispatcher, participant)
	speech.anchor_left = 0.70
	speech.anchor_right = 1.0
	speech.anchor_top = 0.58
	speech.anchor_bottom = 1.0
	speech.offset_right = -EDGE
	speech.offset_bottom = -(tab_height + 2 * EDGE)
	cues = CuesPanel.new()
	add_child(cues)
	cues.setup()
	cues.anchor_left = 0.42
	cues.anchor_right = 0.70
	cues.anchor_top = 0.58
	cues.anchor_bottom = 1.0
	cues.offset_right = -EDGE
	cues.offset_bottom = -(tab_height + 2 * EDGE)
	speech_tab = _tab("Speech")
	cues_tab = _tab("Cues")
	speech_tab.pressed.connect(func() -> void: set_collapsed("speech", false))
	cues_tab.pressed.connect(func() -> void: set_collapsed("cues", false))
	speech.collapse_requested.connect(func() -> void: set_collapsed("speech", true))
	cues.collapse_requested.connect(func() -> void: set_collapsed("cues", true))
	speech.line_clicked.connect(_seek)
	cues.line_clicked.connect(_seek)
	speech.tab_changed.connect(func(_t: String) -> void: refresh(true))
	speech.rating_changed.connect(func() -> void: refresh(true))
	speech.who_filter.item_selected.connect(func(_i: int) -> void: refresh(true))
	speech.channel_filter.item_selected.connect(func(_i: int) -> void: refresh(true))
	_load_prefs()
	if initial == "open" or initial == "collapsed":
		collapsed = {"speech": initial == "collapsed", "cues": initial == "collapsed"}
	_apply()
	refresh(true)


func _tab(label: String) -> Button:
	var b := Button.new()
	b.name = label + "Tab"
	b.text = label
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_font_size_override("font_size", UiStyle.fs(11))
	b.visible = false
	add_child(b)
	return b


## Collapse or restore one panel. Every way in (its "–", its tab, F7/F8) comes through here.
func set_collapsed(which: String, value: bool) -> void:
	if not collapsed.has(which):
		return
	collapsed[which] = value
	if value:
		_counts[which] = _line_count(which)
	_apply()
	_save_prefs()
	if not value:
		refresh(true)


func toggle(which: String) -> void:
	set_collapsed(which, not collapsed[which])


func focus_locked() -> bool:
	if participant != null or replay:
		return true
	return rig != null and rig.selected_id() != "" and rig.mode != CameraRig.Mode.FREE


func focused() -> String:
	if participant != null:
		return participant.avatar_id
	if replay and layer_viewer != null:
		return layer_viewer.observer
	return rig.selected_id() if rig != null else ""


## Whether a seat may see the cues of the focused avatar (asked, and logged when refused).
func _cues_allowed(observer: String) -> bool:
	return dispatcher == null or dispatcher.allows("VIEW_CUES", observer)


func _apply() -> void:
	var locked := focus_locked() and _cues_allowed(focused())
	speech.visible = not collapsed["speech"]
	cues.visible = locked and not collapsed["cues"]
	speech_tab.visible = collapsed["speech"] and not tabs_external
	cues_tab.visible = locked and collapsed["cues"] and not tabs_external
	_place_tabs()


## Tabs sit at the bottom-right edge, right to left: Speech, then Cues.
func _place_tabs() -> void:
	var view := get_viewport_rect().size if is_inside_tree() else Vector2(1280, 720)
	var x := view.x - EDGE
	for b in [speech_tab, cues_tab]:
		if not b.visible:
			continue
		var w := maxf(b.get_combined_minimum_size().x, 72.0)
		b.size = Vector2(w, tab_height)
		x -= w
		b.position = Vector2(x, view.y - EDGE - tab_height)
		x -= 6.0


func _notification(what: int) -> void:
	if what == NOTIFICATION_RESIZED and speech_tab != null:
		_place_tabs()


func _process(_delta: float) -> void:
	if store == null:
		return
	var now := Time.get_ticks_msec()
	if now < _next_ms:
		return
	_next_ms = now + REFRESH_MS
	refresh(false)


func _until() -> int:
	return layer_viewer.playhead_ms if replay and layer_viewer != null else -1


## Redraw the panels when something they show changed.
func refresh(force: bool) -> void:
	var observer := focused()
	var locked := focus_locked()
	var key := "%d|%s|%s|%d|%s" % [store.version, observer, locked, _until(), speech.tab]
	if not force and key == _last_key:
		return
	_last_key = key
	_apply()
	var real := {}
	if dispatcher != null and dispatcher.allows("VIEW_EVALUATOR_TRUTH", observer):
		real = dispatcher.truth_tracks(observer) if dispatcher.world != null else _replay_truth(observer)
	if not collapsed["speech"]:
		speech.show_lines(speech.lines_for(store, observer, _until()), store.handles, real)
	if cues.visible:
		if cues.observer != observer:
			cues.set_observer(observer)
		cues.show_lines(cues.lines_for(store, _until()), store.handles, real)
	for which in ["speech", "cues"]:
		var b: Button = speech_tab if which == "speech" else cues_tab
		var new := maxi(0, _line_count(which) - int(_counts[which]))
		b.text = ("Speech" if which == "speech" else "Cues") + (" (+%d)" % new if collapsed[which] and new > 0 else "")
	_place_tabs()


func _replay_truth(observer: String) -> Dictionary:
	if layer_viewer == null or layer_viewer.store == null:
		return {}
	var recs: Array = layer_viewer.store.evaluator_records(observer, "truth_tracks")
	return recs[-1]["data"].get("tracks", {}) if not recs.is_empty() else {}


func _line_count(which: String) -> int:
	if which == "speech":
		return speech.lines_for(store, focused(), _until()).size()
	return store.cue_lines.get(focused(), []).size()


func _seek(t_ms: int) -> void:
	if layer_viewer != null:
		layer_viewer.scrub_to(t_ms)


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("speech_toggle"):
		toggle("speech")
		get_viewport().set_input_as_handled()
	elif event.is_action_pressed("cues_toggle") and focus_locked():
		toggle("cues")
		get_viewport().set_input_as_handled()


func _load_prefs() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(prefs_path) == OK:
		collapsed["speech"] = bool(cfg.get_value("panels", "speech_collapsed", false))
		collapsed["cues"] = bool(cfg.get_value("panels", "cues_collapsed", false))


func _save_prefs() -> void:
	var cfg := ConfigFile.new()
	cfg.load(prefs_path)
	cfg.set_value("panels", "speech_collapsed", collapsed["speech"])
	cfg.set_value("panels", "cues_collapsed", collapsed["cues"])
	cfg.save(prefs_path)
