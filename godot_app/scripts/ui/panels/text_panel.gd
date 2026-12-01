class_name TextPanel
extends PanelContainer
## A readable, append-only text panel (G4c-1, D-117, D-118): a title bar with a collapse button
## ("–"), scrollback that keeps its place when you scroll up ("jump to latest" brings you back), the
## last MAX_SHOWN lines shown and the rest buffered, names in bold in a color per name for the
## session (NameColors), faint or partial lines.
## Collapsing hides it (PanelDock shows its tab); it keeps counting new lines while collapsed.

signal collapse_requested
signal line_clicked(t_ms: int)

const MAX_SHOWN := 300
const DIM := Color("#8796a0")
const TEXT := Color("#e6eef2")
const DIRECTOR := Color("#d070e0")

var title_label: Label
var collapse_button: Button
var body: RichTextLabel
var latest_button: Button
var header: HBoxContainer
var box: VBoxContainer
var shown_count := 0                   # lines currently in the text (tests)
var new_since_collapse := 0
var _follow := true                    # keep the view at the newest line
var _shown_key := ""
var _shown_total := 0
var _accent := Color("#3fc1d0")


func _init() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	mouse_filter = Control.MOUSE_FILTER_STOP


func build(panel_title: String, accent: Color) -> void:
	_accent = accent
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.06, 0.08, 0.1, 0.98)
	style.border_color = accent
	style.set_border_width_all(2)
	style.content_margin_left = 8
	style.content_margin_right = 8
	style.content_margin_top = 6
	style.content_margin_bottom = 6
	add_theme_stylebox_override("panel", style)
	box = VBoxContainer.new()
	box.name = "Box"
	add_child(box)
	header = HBoxContainer.new()
	header.name = "Header"
	box.add_child(header)
	title_label = Label.new()
	title_label.text = panel_title
	title_label.add_theme_color_override("font_color", accent)
	title_label.add_theme_font_size_override("font_size", UiStyle.heading())
	title_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	# A long title is cut with "…" rather than widening the panel over its neighbour (owner,
	# 2026-12-01: at the larger text the cues title pushed the panel over the speech log).
	title_label.clip_text = true
	title_label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	title_label.tooltip_text = panel_title
	title_label.mouse_filter = Control.MOUSE_FILTER_PASS
	header.add_child(title_label)
	collapse_button = Button.new()
	collapse_button.name = "Collapse"
	collapse_button.text = "–"
	collapse_button.tooltip_text = "Collapse to a tab at the bottom-right edge"
	collapse_button.add_theme_font_size_override("font_size", UiStyle.fs(12))
	collapse_button.focus_mode = Control.FOCUS_NONE
	collapse_button.pressed.connect(func() -> void: collapse_requested.emit())
	header.add_child(collapse_button)
	body = RichTextLabel.new()
	body.name = "Body"
	body.bbcode_enabled = true
	body.scroll_active = true
	body.scroll_following = false
	body.selection_enabled = false
	body.meta_underlined = false
	body.size_flags_vertical = Control.SIZE_EXPAND_FILL
	body.add_theme_font_size_override("normal_font_size", UiStyle.fs(11))
	# Names in bold (owner, 2026-11-30): a bold variation of the UI font, at the same size.
	var bold := FontVariation.new()
	bold.base_font = ThemeDB.fallback_font
	bold.variation_embolden = 0.9
	body.add_theme_font_override("bold_font", bold)
	body.add_theme_font_override("bold_italics_font", bold)
	body.add_theme_font_size_override("bold_font_size", UiStyle.fs(11))
	body.add_theme_font_size_override("bold_italics_font_size", UiStyle.fs(11))
	body.add_theme_font_size_override("italics_font_size", UiStyle.fs(11))
	body.meta_clicked.connect(_on_meta)
	box.add_child(body)
	latest_button = Button.new()
	latest_button.name = "JumpToLatest"
	latest_button.text = "jump to latest ↓"
	latest_button.add_theme_font_size_override("font_size", UiStyle.fs(10))
	latest_button.focus_mode = Control.FOCUS_NONE
	latest_button.visible = false
	latest_button.pressed.connect(jump_to_latest)
	box.add_child(latest_button)
	body.get_v_scroll_bar().value_changed.connect(_on_scrolled)


## A line's text as shown: the same rule as range_service/viewer/lines.py `render`. Each ⟨track⟩ is
## the observer's handle (P1) or "someone (…ab12)"; `real` (Evaluator seat only, D-90) adds who it was.
## A ⟦name⟧ (a speaker or addressee in a GLOBAL line) is the name itself.
static func render(rec: Dictionary, handles: Dictionary, real := {}) -> String:
	var out := ""
	for piece in pieces(rec, handles, real):
		out += String(piece[0])
	return out


## The line cut into [text, name key or ""]: a name's key picks its session color (NameColors).
## An avatar is "avatar:ID"; a handle is "track:OBSERVER:TRACK" (its observer's own track, so two
## observers' "P1" are two colors and a handle never shares its real avatar's color).
static func pieces(rec: Dictionary, handles: Dictionary, real := {}) -> Array:
	var text := text_of(rec.get("text"))
	var observer := text_of(rec.get("observer"))
	var per: Dictionary = handles.get(observer, {})
	var out: Array = []
	var i := 0
	while true:
		var a := text.find("⟨", i)
		var b := text.find("⟦", i)
		var open := a if b < 0 or (a >= 0 and a < b) else b
		if open < 0:
			break
		var is_track := text[open] == "⟨"
		var close := text.find("⟩" if is_track else "⟧", open + 1)
		if close < 0:
			break
		var inner := text.substr(open + 1, close - open - 1)
		if open > i:
			out.append([text.substr(i, open - i), ""])
		if is_track:
			var shown: String = per[inner] if per.has(inner) else "someone (…%s)" % inner.right(4)
			if real.has(inner):
				shown += " (%s)" % text_of(real[inner])
			out.append([shown, "track:%s:%s" % [observer, inner]])
		else:
			out.append([inner, "avatar:" + inner])
		i = close + 1
	if i < text.length():
		out.append([text.substr(i), ""])
	return out


## Replace the shown text with `lines` (the newest MAX_SHOWN of them), keeping the scroll place
## unless the view follows the newest line. `handles`: observer -> {track: handle}; `real`: the
## Evaluator seat's {track: avatar} for the observer shown, else {}.
func show_lines(lines: Array, handles := {}, real := {}) -> void:
	var scroll := body.get_v_scroll_bar().value
	var start := maxi(0, lines.size() - MAX_SHOWN)
	# Append-only when only new lines arrived (the same first line, the same names): redrawing every
	# line each refresh cost about 2 ms of frame p95 in the cloud's software renderer (G4c-1).
	var key := "%s|%d|%d" % [JSON.stringify(lines[start]) if start < lines.size() else "", _names_size(handles), real.size()]
	if key == _shown_key and lines.size() >= _shown_total and start == 0:
		var add := PackedStringArray()
		for i in range(_shown_total, lines.size()):
			add.append(_bbcode(lines[i], handles, real))
		if not add.is_empty():
			body.append_text(("\n" if _shown_total > 0 else "") + "\n".join(add))
	else:
		var parts := PackedStringArray()
		for i in range(start, lines.size()):
			parts.append(_bbcode(lines[i], handles, real))
		body.clear()
		body.append_text("\n".join(parts))
	_shown_key = key
	_shown_total = lines.size()
	shown_count = lines.size() - start
	if _follow:
		body.scroll_to_line(maxi(0, body.get_line_count() - 1))
	else:
		body.get_v_scroll_bar().value = scroll


static func text_of(v) -> String:
	return "" if v == null else str(v)


## One line as rich text (owner, 2026-11-30): every name in bold and in its session color
## (NameColors), the rest of the line plain; [DIRECTOR] in the Director's purple; faint lines dimmed.
func _bbcode(rec: Dictionary, handles: Dictionary, real: Dictionary) -> String:
	var style := text_of(rec.get("style"))
	var faint := style == "FAINT"
	var plain := TEXT.lerp(DIM, 0.6) if faint else TEXT
	var parts := PackedStringArray()
	for piece in pieces(rec, handles, real):
		var words := String(piece[0]).replace("[", "[lb]")
		if String(piece[1]) == "":
			words = words.replace("[lb]DIRECTOR]", "[b][color=#%s][lb]DIRECTOR][/color][/b]" % DIRECTOR.to_html(false))
			parts.append("[color=#%s]%s[/color]" % [plain.to_html(false), words])
		else:
			var c := NameColors.color(String(piece[1]))
			if faint:
				c = c.lerp(DIM, 0.5)
			parts.append("[b][color=#%s]%s[/color][/b]" % [c.to_html(false), words])
	var line := "".join(parts)
	if style == "PARTIAL":
		line = "[i]%s[/i]" % line
	return "[url=t:%d]%s[/url]" % [int(rec.get("t_ms", 0)), line]


## The text shown now, one line per record, as rendered (tests, and the replay dump that
## tools/godot_check.py compares with tools/transcript.py).
static func rendered(lines: Array, handles: Dictionary, real := {}) -> Array:
	var out: Array = []
	for r in lines:
		out.append(render(r, handles, real))
	return out


static func _names_size(handles: Dictionary) -> int:
	var n := 0
	for o in handles:
		n += (handles[o] as Dictionary).size()
	return n


func jump_to_latest() -> void:
	_follow = true
	latest_button.visible = false
	body.scroll_to_line(maxi(0, body.get_line_count() - 1))


func _on_scrolled(value: float) -> void:
	var bar := body.get_v_scroll_bar()
	var at_end := value >= bar.max_value - bar.page - 4.0
	_follow = at_end
	latest_button.visible = not at_end


func _on_meta(meta) -> void:
	var s := String(meta)
	if s.begins_with("t:"):
		line_clicked.emit(int(s.substr(2)))
