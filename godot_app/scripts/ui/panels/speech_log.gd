class_name SpeechLogPanel
extends TextPanel
## The speech log (G4c-1, D-117), bottom right, F7: every spoken line as it happens.
##   GLOBAL  everything said in the venue (Spectator, Director, Evaluator: VIEW_SPEECH_GLOBAL)
##   LOCAL   what the focused avatar heard, from its own hearing records (VIEW_SPEECH_LOCAL; a
##           participant: its own avatar only), faint or partial when the hearing model says so
## Filters per avatar and per channel; a color per speaker; Director-made lines tagged [DIRECTOR].
## The Participant seat types its chat in this panel's input line (Enter sends; "to: front").
## G4c-2 (D-129): after a run, `tools/view_run.py RUN --rate` opens it in rating mode (RatingSession):
## every line shown, Robot R's with 👍 / 👎 / unsure after them (keys 1 2 3, or click), Up / Down move
## between them and seek the timeline, Q W E R T Y give a reason after 👎.

signal tab_changed(tab: String)
signal rating_changed                # G4c-2 (D-129): a rating or the selected line changed (the dock redraws)

var tab := "GLOBAL"
var global_button: Button
var local_button: Button
var who_filter: OptionButton
var channel_filter: OptionButton
var chat: LineEdit
var chat_history: InputHistory        # Up / Down bring back lines sent before (owner, 2026-12-03)
var to_front: CheckBox
var status: Label
var participant: ParticipantController
var dispatcher: WorldDispatcher
var _speakers: Array = []
var rating: RatingSession           # G4c-2 (D-129): rating mode (a replay with --rate), else null
var _rating_version := -1


func _init() -> void:
	super._init()
	name = "SpeechLog"


func setup(seat_dispatcher: WorldDispatcher, participant_controls: ParticipantController) -> void:
	dispatcher = seat_dispatcher
	participant = participant_controls
	build("SPEECH LOG", Color("#3fc1d0"))
	global_button = _tab_button("GLOBAL")
	local_button = _tab_button("LOCAL")
	header.move_child(global_button, 1)
	header.move_child(local_button, 2)
	var filters := HBoxContainer.new()
	filters.name = "Filters"
	box.add_child(filters)
	box.move_child(filters, 1)
	who_filter = OptionButton.new()
	who_filter.name = "WhoFilter"
	who_filter.add_theme_font_size_override("font_size", UiStyle.fs(10))
	who_filter.focus_mode = Control.FOCUS_NONE
	who_filter.add_item("everyone")
	filters.add_child(who_filter)
	channel_filter = OptionButton.new()
	channel_filter.name = "ChannelFilter"
	channel_filter.add_theme_font_size_override("font_size", UiStyle.fs(10))
	channel_filter.focus_mode = Control.FOCUS_NONE
	for c in ["all channels", "LOCAL", "PA"]:
		channel_filter.add_item(c)
	filters.add_child(channel_filter)
	status = Label.new()
	status.name = "Status"
	status.add_theme_color_override("font_color", DIM)
	status.add_theme_font_size_override("font_size", UiStyle.fs(10))
	status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	box.add_child(status)
	if participant != null:
		var row := HBoxContainer.new()
		row.name = "ChatRow"
		box.add_child(row)
		chat = LineEdit.new()
		chat.name = "Chat"
		chat.placeholder_text = "say something · Enter: to the person in front · Shift+Enter: to anyone nearby · Up: lines sent before · Esc leaves"
		chat.max_length = WorldDispatcher.MAX_CHAT_CHARS
		chat.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		chat.add_theme_font_size_override("font_size", UiStyle.body())
		chat.text_submitted.connect(_send)
		chat.focus_entered.connect(func() -> void: participant.typing = true)
		chat.focus_exited.connect(func() -> void: participant.typing = false)
		chat.gui_input.connect(_chat_keys)
		chat_history = InputHistory.create("participant_chat")
		row.add_child(chat)
		to_front = CheckBox.new()
		to_front.name = "ToFront"
		to_front.text = "to the person in front"
		# Owner, 2026-12-01: two typed lines went unanswered. A line to nobody in particular reaches
		# listeners as "someone spoke", without the words (D-12), so the person in front is the default.
		to_front.button_pressed = true
		to_front.focus_mode = Control.FOCUS_NONE
		to_front.add_theme_font_size_override("font_size", UiStyle.fs(10))
		row.add_child(to_front)
		participant.notice.connect(func(t: String) -> void: status.text = t)
		participant.chat_focus_requested.connect(focus_chat)
		participant.gesture_menu_changed.connect(_gesture_menu)
		tab = "LOCAL"                       # a participant hears only through its own avatar
	_mark_tabs()


func _tab_button(label: String) -> Button:
	var b := Button.new()
	b.name = label.capitalize()
	b.text = label
	b.toggle_mode = true
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_font_size_override("font_size", UiStyle.fs(10))
	b.pressed.connect(func() -> void: request_tab(label))
	header.add_child(b)
	return b


## Switch tabs, asking the dispatcher: GLOBAL is refused for a participant and the refusal logged.
func request_tab(wanted: String, observer := "") -> bool:
	var cap := "VIEW_SPEECH_GLOBAL" if wanted == "GLOBAL" else "VIEW_SPEECH_LOCAL"
	var target := "" if wanted == "GLOBAL" else observer
	if dispatcher != null and wanted == "GLOBAL" and dispatcher.seat_request(cap, target)["code"] != "OK":
		status.text = "GLOBAL is not for this seat: you hear only what your avatar hears"
		_mark_tabs()
		return false
	tab = wanted
	_mark_tabs()
	tab_changed.emit(tab)
	return true


func _mark_tabs() -> void:
	if global_button != null:
		global_button.button_pressed = tab == "GLOBAL"
		local_button.button_pressed = tab == "LOCAL"


## G4c-2 (D-129): rating mode. Every line stays shown (the timeline only seeks); GLOBAL only.
func enable_rating(session: RatingSession) -> void:
	rating = session
	tab = "GLOBAL"
	_mark_tabs()
	_rating_status()


func _rating_status() -> void:
	if rating == null or status == null:
		return
	var sel := rating.selected()
	status.text = ("RATING Robot R's lines as %s: %d of %d rated · Up/Down choose · 1 👍  2 👎  3 unsure" % [
		rating.rater, rating.rated_count(), rating.lines.size()]
		+ (" · reason? Q too early  W too late  E wrong person  R wrong words  T too much  Y too little"
			if rating.awaiting_reason != "" else "")
		+ ("" if sel.is_empty() else " · selected %s" % lines_stamp(int(sel["t_ms"]))))


static func lines_stamp(ms: int) -> String:
	return "%.1f s" % (ms / 1000.0)


## A rating key (tests and the keyboard): UP, DOWN, 1, 2, 3, Q W E R T Y. Returns what it did.
func rating_key(key: String) -> Dictionary:
	if rating == null:
		return {}
	var out := {}
	match key:
		"UP_ARROW":
			out = rating.move(-1)
		"DOWN_ARROW":
			out = rating.move(1)
		"1":
			out = rating.rate("UP")
		"2":
			out = rating.rate("DOWN")
		"3":
			out = rating.rate("UNSURE")
		_:
			out = rating.reason(key)
	_rating_status()
	if (key == "UP_ARROW" or key == "DOWN_ARROW") and not out.is_empty():
		line_clicked.emit(int(out["t_ms"]))            # the timeline seeks to the chosen line
	rating_changed.emit()
	return out


func _unhandled_input(event: InputEvent) -> void:
	if rating == null or not visible or not (event is InputEventKey):
		return
	var k := event as InputEventKey
	if not k.pressed or k.echo:
		return
	var names := {KEY_UP: "UP_ARROW", KEY_DOWN: "DOWN_ARROW", KEY_1: "1", KEY_2: "2", KEY_3: "3", KEY_KP_1: "1",
		KEY_KP_2: "2", KEY_KP_3: "3", KEY_Q: "Q", KEY_W: "W", KEY_E: "E", KEY_R: "R", KEY_T: "T", KEY_Y: "Y"}
	if names.has(k.keycode):
		rating_key(names[k.keycode])
		get_viewport().set_input_as_handled()


## Rating mode: the selected line is marked ▶, Robot R's lines carry their buttons and rating.
func _bbcode(rec: Dictionary, handles: Dictionary, real: Dictionary) -> String:
	var line := super._bbcode(rec, handles, real)
	if rating == null or rec.get("line_id") == null or TextPanel.text_of(rec.get("who")) != rating.robot:
		return line
	var id := String(rec["line_id"])
	var sel := rating.selected()
	var chosen: String = rating.ratings.get(id, {}).get("rating", "")
	var buttons := PackedStringArray()
	for r in ["UP", "DOWN", "UNSURE"]:
		var face := String(RatingSession.RATINGS[r])
		buttons.append(("[url=rate:%s:%s][b][color=#ffd060]%s[/color][/b][/url]" if chosen == r else "[url=rate:%s:%s]%s[/url]")
			% [id, r, face])
	var mark := rating.mark(id)
	return ("▶ " if not sel.is_empty() and String(sel["line_id"]) == id else "") + line + "   " + " ".join(buttons) \
		+ (("  [color=#ffd060]%s[/color]" % mark) if mark != "" and chosen == "DOWN" and mark != "👎" else "")


func _on_meta(meta) -> void:
	var s := String(meta)
	if rating != null and s.begins_with("rate:"):
		var parts := s.split(":")
		if not rating.select_line(parts[1]).is_empty():
			rating_key({"UP": "1", "DOWN": "2", "UNSURE": "3"}.get(parts[2], ""))
		return
	if rating != null and s.begins_with("t:"):
		for r in rating.lines:
			if int(r["t_ms"]) == int(s.substr(2)):
				rating.select_line(String(r["line_id"]))
				_rating_status()
				rating_changed.emit()
				break
	super._on_meta(meta)


## The lines to show now: the tab's, filtered, up to `until_ms` (replay follows the timeline).
func lines_for(store: LinesStore, observer: String, until_ms: int) -> Array:
	if rating != null:
		rating.set_lines(store.global_lines)
		until_ms = -1                                  # rating: every line stays shown
		if rating.version != _rating_version:
			_rating_version = rating.version
			_shown_key = ""                            # a mark changed: redraw every line
	var src: Array = store.global_lines if tab == "GLOBAL" else store.local_lines.get(observer, [])
	_refresh_speakers(store)
	var who := "" if who_filter.selected <= 0 else who_filter.get_item_text(who_filter.selected)
	var channel := "" if channel_filter.selected <= 0 else channel_filter.get_item_text(channel_filter.selected)
	var out: Array = []
	for r in src:
		if until_ms >= 0 and int(r["t_ms"]) > until_ms:
			continue
		if who != "" and TextPanel.text_of(r.get("who")) != who:
			continue
		if channel != "" and not TextPanel.text_of(r.get("text")).contains("[%s]" % channel):
			continue
		out.append(r)
	return out


func _refresh_speakers(store: LinesStore) -> void:
	var names: Array = store.speakers() if tab == "GLOBAL" else []
	if names == _speakers:
		return
	_speakers = names
	var keep := who_filter.get_item_text(who_filter.selected) if who_filter.selected > 0 else ""
	who_filter.clear()
	who_filter.add_item("everyone")
	for n in names:
		who_filter.add_item(String(n))
		if String(n) == keep:
			who_filter.select(who_filter.item_count - 1)


func focus_chat() -> void:
	if chat != null:
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		chat.grab_focus()


func _send(text: String) -> void:
	if participant == null:
		return
	var front := to_front.button_pressed != Input.is_key_pressed(KEY_SHIFT)     # Shift says it the other way
	if chat_history != null:
		chat_history.add(text)            # sent, whatever the world answers: Up brings it back to send again
	var before := status.text
	var r := participant.say(text, front)
	if bool(r.get("accepted", false)):
		chat.clear()
		if status.text == before:          # say() already explained "nobody in front" if so
			status.text = "said to the person in front" if front else \
				"said to anyone nearby: people it was not addressed to hear that someone spoke, not the words"


func _chat_keys(event: InputEvent) -> void:
	if chat_history != null and chat_history.handle(chat, event):
		chat.accept_event()
		return
	if event is InputEventKey and (event as InputEventKey).pressed and (event as InputEventKey).keycode == KEY_ESCAPE:
		chat.release_focus()
		if DisplayServer.get_name() != "headless":
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
		chat.accept_event()


func _gesture_menu(open: bool, choices: Array) -> void:
	if not open:
		status.text = ""
		return
	var parts := PackedStringArray()
	for i in mini(9, choices.size()):
		parts.append("%d %s" % [i + 1, String(choices[i]).to_lower()])
	status.text = "Gestures: " + "  ".join(parts) + "  (Esc closes)"
