class_name InputHistory
extends RefCounted
## Up / Down in a text line bring back what was sent from it before (owner, 2026-12-03: "push the up
## arrow to queue the last message that was sent", 5-10 back): the participant's chat line and the
## Director console each keep their own last MAX lines.
##
##   Up     the line sent before the one shown (the newest first); the line being typed is kept
##   Down   the next newer one; past the newest, the line that was being typed comes back
##   Enter  sends what is shown, as typed; sending it again moves it to the newest place
##
## A viewer convenience, like the panels' open/closed state (D-117): kept on this PC in user:// (PATH),
## one list per line, never in the journal, a run folder or a prompt. What is in it was already sent:
## a participant's lines are in the run's journal, the Director's commands in the operator log.
## Delete the file to forget them (Windows: %APPDATA%\Godot\app_userdata\SOMA RANGE\input_history.cfg).

const MAX := 10
const PATH := "user://input_history.cfg"

## Where new histories keep their lines ("" keeps them in memory only). Tests point it elsewhere.
static var default_path := PATH

var key := ""
var path := ""
var entries := PackedStringArray()      # oldest first
var _pos := -1                          # the entry shown, -1 when not browsing
var _draft := ""                        # what was being typed when browsing started


static func create(key_name: String) -> InputHistory:
	var h := InputHistory.new()
	h.key = key_name
	h.path = default_path
	h._load()
	return h


## A line was sent: it becomes the newest (once: an older copy moves up), the oldest past MAX go.
func add(text: String) -> void:
	_pos = -1
	_draft = ""
	var t := text.strip_edges()
	if t == "":
		return
	var i := entries.find(t)
	if i >= 0:
		entries.remove_at(i)
	entries.append(t)
	while entries.size() > MAX:
		entries.remove_at(0)
	_save()


## Up: the line before the one shown. `current` is what the line holds now (kept as the draft).
func older(current: String) -> String:
	if entries.is_empty():
		return current
	if _pos < 0:
		_draft = current
		_pos = entries.size() - 1
	elif _pos > 0:
		_pos -= 1
	return entries[_pos]


## Down: the next newer line; past the newest, the draft.
func newer(current: String) -> String:
	if _pos < 0:
		return current
	_pos += 1
	if _pos >= entries.size():
		_pos = -1
		return _draft
	return entries[_pos]


## Up or Down pressed in `line`: show the older or newer line, the caret at its end. Returns true
## when the key was used (the caller accepts the event, so focus never moves to another control).
func handle(line: LineEdit, event: InputEvent) -> bool:
	if not (event is InputEventKey) or not (event as InputEventKey).pressed:
		return false
	var k := (event as InputEventKey).keycode
	if k != KEY_UP and k != KEY_DOWN:
		return false
	line.text = older(line.text) if k == KEY_UP else newer(line.text)
	line.caret_column = line.text.length()
	return true


func _load() -> void:
	if path == "":
		return
	var cfg := ConfigFile.new()
	if cfg.load(path) != OK:
		return
	for t in cfg.get_value("history", key, []):
		entries.append(String(t))
	while entries.size() > MAX:
		entries.remove_at(0)


func _save() -> void:
	if path == "":
		return
	var cfg := ConfigFile.new()
	cfg.load(path)                       # keep the other lines' histories
	cfg.set_value("history", key, Array(entries))
	DirAccess.make_dir_recursive_absolute(path.get_base_dir())
	cfg.save(path)
