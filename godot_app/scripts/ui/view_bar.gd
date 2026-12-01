class_name ViewBar
extends CanvasLayer
## One button per window, in a row at the bottom-right edge beside the speech log and the cues
## (owner, 2026-12-01): hotkeys alone were easy to miss, and a key the seat may not use did nothing
## visible. Each button does exactly what its key does, through the same function, and shows whether
## its window is open:
##
##   Status H · Sensor F2 · Layers F3 · Truth F4 · Director F6 · Speech F7 · Cues F8 · Cursor Tab
##
## - A window the seat may never open (EVALUATOR TRUTH outside the Evaluator seat, the Director
##   console outside the Director seat, D-90) has no button; pressing its key says why, here.
## - Cues needs focus locked on an avatar (D-118): its button is greyed until then, and says how.
## - Speech and Cues replace the dock's collapse tabs while the bar is there; "Speech (+3)" still
##   counts the lines that arrived while it was collapsed.
## - Participant seat only: Cursor frees the mouse from looking around (Tab or Esc; a click on the
##   world looks again), so the panels and the window's own buttons can be used.
## - F11 maximizes or restores the window.
## Nothing here touches the run: buttons only open, close, collapse and restore views.

const EDGE := 8.0
const NOTICE_MS := 6000

var host: Node                 # main.gd: hud, sense_view, layer_viewer, evaluator_panel, director_panel, panel_dock, participant
var row: HBoxContainer
var notice_panel: PanelContainer
var notice_label: Label
var buttons := {}              # key -> Button
var _notice_until_ms := 0


func _init() -> void:
	name = "ViewBar"
	layer = 8
	process_mode = Node.PROCESS_MODE_ALWAYS


func setup(main_node: Node) -> void:
	host = main_node
	row = HBoxContainer.new()
	row.name = "Row"
	row.add_theme_constant_override("separation", 4)
	row.anchor_left = 1.0
	row.anchor_right = 1.0
	row.anchor_top = 1.0
	row.anchor_bottom = 1.0
	row.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	row.grow_vertical = Control.GROW_DIRECTION_BEGIN
	row.offset_right = -EDGE
	row.offset_bottom = -EDGE
	add_child(row)
	notice_panel = PanelContainer.new()
	notice_panel.name = "Notice"
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.07, 0.09, 0.12, 0.92)
	style.border_color = Color("#e0a040")
	style.border_width_left = 3
	style.content_margin_left = 10
	style.content_margin_right = 10
	style.content_margin_top = 4
	style.content_margin_bottom = 4
	notice_panel.add_theme_stylebox_override("panel", style)
	notice_panel.anchor_left = 1.0
	notice_panel.anchor_right = 1.0
	notice_panel.anchor_top = 1.0
	notice_panel.anchor_bottom = 1.0
	notice_panel.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	notice_panel.grow_vertical = Control.GROW_DIRECTION_BEGIN
	notice_panel.offset_right = -EDGE
	notice_panel.visible = false
	notice_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	notice_label = Label.new()
	notice_label.add_theme_font_size_override("font_size", UiStyle.body())
	notice_label.add_theme_color_override("font_color", Color("#e6eef2"))
	notice_panel.add_child(notice_label)
	add_child(notice_panel)
	var dock: PanelDock = host.get("panel_dock")
	if host.get("hud") != null:
		_add("status", "Status", "H", "Show or hide the status panel (H)")
	if host.get("sense_view") != null:
		_add("sensor", "Sensor", "F2", "What the selected avatar perceived at its last sample (F2)")
	if host.get("layer_viewer") != null:
		_add("layers", "Layers", "F3", "The layer viewer for the selected avatar (F3)")
	if host.get("evaluator_panel") != null:
		_add("truth", "Truth", "F4", "EVALUATOR TRUTH: real ids, labels, private goals (F4, Evaluator seat)")
	if host.get("director_panel") != null:
		_add("director", "Director", "F6", "The Director console (F6)")
	if dock != null:
		_add("speech", "Speech", "F7", "The speech log: collapse or restore (F7)")
		_add("cues", "Cues", "F8", "The focused avatar's inner cues: collapse or restore (F8)")
		dock.tabs_external = true
		dock.refresh(true)
	if host.get("participant") != null:
		_add("cursor", "Cursor", "Tab", "Free the mouse for the panels and the window's buttons (Tab or Esc); click the world to look again")
		notify("The mouse looks around · Tab or Esc frees the cursor · Enter to talk · F11 maximizes the window")
	sync()


func _add(key: String, label: String, hotkey: String, tip: String) -> void:
	var b := Button.new()
	b.name = key.capitalize()
	b.text = "%s %s" % [label, hotkey]
	b.tooltip_text = tip
	b.toggle_mode = true
	b.focus_mode = Control.FOCUS_NONE         # never takes the keyboard from the chat line or the console
	b.add_theme_font_size_override("font_size", UiStyle.small())
	# Open windows stand out: cyan text and a cyan edge; closed ones are dim.
	b.add_theme_color_override("font_color", Color("#9aa3ad"))
	b.add_theme_color_override("font_pressed_color", Color("#3fc1d0"))
	b.add_theme_color_override("font_hover_pressed_color", Color("#7fe0ea"))
	var on := StyleBoxFlat.new()
	on.bg_color = Color(0.07, 0.16, 0.19, 0.95)
	on.border_color = Color("#3fc1d0")
	on.set_border_width_all(1)
	on.border_width_bottom = 3
	var off := StyleBoxFlat.new()
	off.bg_color = Color(0.07, 0.09, 0.12, 0.88)
	off.border_color = Color(0.35, 0.4, 0.45)
	off.set_border_width_all(1)
	var hover := off.duplicate() as StyleBoxFlat
	hover.border_color = Color("#3fc1d0")
	var greyed := off.duplicate() as StyleBoxFlat
	greyed.bg_color = Color(0.07, 0.09, 0.12, 0.55)
	for st in [on, off, hover, greyed]:       # one set of margins, so the text always fits (G4c-1 follow-up)
		st.content_margin_left = 8
		st.content_margin_right = 8
		st.content_margin_top = 3
		st.content_margin_bottom = 3
	b.add_theme_stylebox_override("normal", off)
	b.add_theme_stylebox_override("hover", hover)
	b.add_theme_stylebox_override("disabled", greyed)
	b.add_theme_stylebox_override("pressed", on)
	b.add_theme_stylebox_override("hover_pressed", on)
	b.pressed.connect(func() -> void: press(key))
	row.add_child(b)
	buttons[key] = b


## What a button (or its key) does. Returns false when the seat may not open that view.
func press(key: String) -> bool:
	var ok := true
	match key:
		"status":
			var hud: Hud = host.get("hud")
			if hud != null and hud._panel != null:
				hud._panel.visible = not hud._panel.visible
		"sensor":
			var sv: SenseView = host.get("sense_view")
			ok = sv.toggle()
			if not ok:
				notify("Sensor view refused for this seat: a participant sees only its own body's (F2)")
		"layers":
			ok = host.toggle_viewer()
			if not ok:
				notify("Layer viewer refused for this avatar in this seat (F3)")
		"truth":
			var ep: EvaluatorPanel = host.get("evaluator_panel")
			ep.visible = not ep.visible
			if ep.visible:
				ep.refresh()
		"director":
			var dp: DirectorPanel = host.get("director_panel")
			dp.visible = not dp.visible
			if dp.visible:
				dp.input.grab_focus()
		"speech":
			(host.get("panel_dock") as PanelDock).toggle("speech")
		"cues":
			var dock: PanelDock = host.get("panel_dock")
			if dock.focus_locked():
				dock.toggle("cues")
			else:
				ok = false
				notify("Cues follow one avatar: lock focus first (C: follow, orbit or POV; [ ] picks the avatar)")
		"cursor":
			(host.get("participant") as ParticipantController).toggle_cursor()
	sync()
	return ok


## A key the seat may not use: say so here (D-90), instead of nothing happening.
func refused_key(key: String) -> void:
	var seat := String(host.get("seat_name"))
	match key:
		"truth":
			notify("F4 EVALUATOR TRUTH is for the Evaluator seat only (this seat: %s)" % seat)
		"director":
			notify("F6 the Director console is for the Director seat only (this seat: %s)" % seat)
		"layers":
			notify("Layer viewer refused for this avatar in this seat (F3)")
		"sensor":
			notify("Sensor view refused for this seat: a participant sees only its own body's (F2)")


func notify(text: String) -> void:
	notice_label.text = text
	notice_panel.visible = true
	_notice_until_ms = Time.get_ticks_msec() + NOTICE_MS
	_place_notice()


func _place_notice() -> void:
	var bar_h := row.get_combined_minimum_size().y
	notice_panel.offset_bottom = -EDGE - bar_h - 6
	notice_panel.offset_top = notice_panel.offset_bottom - notice_panel.get_combined_minimum_size().y


## Each button shows whether its window is open (or, for Speech and Cues, not collapsed).
func sync() -> void:
	var dock: PanelDock = host.get("panel_dock")
	for key in buttons:
		var b: Button = buttons[key]
		var on := false
		match key:
			"status":
				var hud: Hud = host.get("hud")
				on = hud != null and hud._panel != null and hud._panel.visible
			"sensor":
				on = _shown("sense_view")
			"layers":
				on = _shown("layer_viewer")
			"truth":
				on = _shown("evaluator_panel")
			"director":
				on = _shown("director_panel")
			"speech":
				on = not bool(dock.collapsed["speech"])
				var count := dock.speech_tab.text.trim_prefix("Speech")
				b.text = "Speech%s F7" % count
			"cues":
				var locked := dock.focus_locked()
				on = locked and not bool(dock.collapsed["cues"])
				b.disabled = not locked
				var count := dock.cues_tab.text.trim_prefix("Cues")
				b.text = "Cues%s F8" % count
			"cursor":
				on = Input.mouse_mode != Input.MOUSE_MODE_CAPTURED
		b.set_pressed_no_signal(on)


func _shown(prop: String) -> bool:
	var n = host.get(prop)
	return n != null and is_instance_valid(n) and bool(n.visible)


func _process(_delta: float) -> void:
	if host == null:
		return
	sync()
	if notice_panel.visible and Time.get_ticks_msec() > _notice_until_ms:
		notice_panel.visible = false


func _input(event: InputEvent) -> void:
	if event is InputEventKey and (event as InputEventKey).pressed and not (event as InputEventKey).echo \
			and (event as InputEventKey).keycode == KEY_F11:
		var mode := DisplayServer.window_get_mode()
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED if mode == DisplayServer.WINDOW_MODE_MAXIMIZED
			else DisplayServer.WINDOW_MODE_MAXIMIZED)
		get_viewport().set_input_as_handled()
