class_name LinesStore
extends Node
## The readable lines of the speech log and the inner cues panel (G4c-1, D-117, D-118), read from the
## run's viewer folder as Python's one formatter writes them (range_service/viewer/lines.py): live
## while the run grows them, or whole on replay. Godot formats nothing: it shows `text` as written.
##
## The seat decides what is stored at all (D-90): GLOBAL needs VIEW_SPEECH_GLOBAL; an avatar's LOCAL
## and CUES lines need VIEW_SPEECH_LOCAL / VIEW_CUES for that avatar (a participant: its own only).
## Display only: nothing here is ever sent anywhere.

const GLOBAL_FILE := "speech_global.jsonl"
const OBSERVER_FILE := "lines_observer.jsonl"
const POLL_MS := 250
const MAX_POLL_BYTES := 1 << 18

var dir := ""
var dispatcher: WorldDispatcher
var live := false
var global_lines: Array = []            # [{"t_ms", "text", "who", "style", "director", ...}]
var local_lines := {}                   # observer -> [line]
var cue_lines := {}                     # observer -> [line]
var handles := {}                       # observer -> {track id: handle} (its own, D-111/D-116)
var version := 0                        # bumped when anything new is stored
var _offsets := {}
var _partial := {}
var _next_poll_ms := 0


func _init() -> void:
	name = "LinesStore"
	process_mode = Node.PROCESS_MODE_ALWAYS


func open(viewer_dir: String, seat_dispatcher: WorldDispatcher, is_live: bool) -> void:
	dir = viewer_dir
	dispatcher = seat_dispatcher
	live = is_live
	_offsets = {GLOBAL_FILE: 0, OBSERVER_FILE: 0}
	_partial = {GLOBAL_FILE: PackedByteArray(), OBSERVER_FILE: PackedByteArray()}
	if not live:
		while poll(1 << 40) > 0:
			pass


func _process(_delta: float) -> void:
	if not live or dir == "":
		return
	var now := Time.get_ticks_msec()
	if now >= _next_poll_ms:
		_next_poll_ms = now + POLL_MS
		poll()


func poll(limit := MAX_POLL_BYTES) -> int:
	var stored := 0
	if dispatcher == null or dispatcher.allows("VIEW_SPEECH_GLOBAL"):
		stored += _read(GLOBAL_FILE, limit)
	stored += _read(OBSERVER_FILE, limit)
	if stored > 0:
		version += 1
	return stored


func _read(file_name: String, limit: int) -> int:
	var path := dir.path_join(file_name)
	if not FileAccess.file_exists(path):
		return 0
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return 0
	var length := f.get_length()
	var start: int = _offsets[file_name]
	if length <= start:
		f.close()
		return 0
	f.seek(start)
	var chunk := f.get_buffer(mini(length - start, limit))
	f.close()
	_offsets[file_name] = start + chunk.size()
	var data: PackedByteArray = _partial[file_name] + chunk
	var cut := data.rfind(10)
	if cut < 0:
		_partial[file_name] = data
		return 0
	_partial[file_name] = data.slice(cut + 1)
	var stored := 0
	for line in data.slice(0, cut).get_string_from_utf8().split("\n", false):
		var rec = JSON.parse_string(line)
		if rec is Dictionary and ingest(rec):
			stored += 1
	return stored


## Store one line if this seat may read it (D-90). Returns whether it was stored.
func ingest(rec: Dictionary) -> bool:
	var panel := TextPanel.text_of(rec.get("panel"))
	var observer := TextPanel.text_of(rec.get("observer"))
	match panel:
		"GLOBAL":
			if dispatcher != null and not dispatcher.allows("VIEW_SPEECH_GLOBAL"):
				return false
			global_lines.append(rec)
		"LOCAL":
			if dispatcher != null and not dispatcher.allows("VIEW_SPEECH_LOCAL", observer):
				return false
			if not local_lines.has(observer):
				local_lines[observer] = []
			local_lines[observer].append(rec)
		"HANDLES":
			if dispatcher != null and not (dispatcher.allows("VIEW_CUES", observer) or dispatcher.allows("VIEW_SPEECH_LOCAL", observer)):
				return false
			if not handles.has(observer):
				handles[observer] = {}
			var given = rec.get("handles")
			if given is Dictionary:
				for h in given:
					if not handles[observer].has(String(given[h])):
						handles[observer][String(given[h])] = String(h)
		"CUES":
			if dispatcher != null and not dispatcher.allows("VIEW_CUES", observer):
				return false
			if not cue_lines.has(observer):
				cue_lines[observer] = []
			cue_lines[observer].append(rec)
		_:
			return false
	return true


## The speakers in the GLOBAL lines, for the per-avatar filter.
func speakers() -> Array:
	var seen := {}
	for r in global_lines:
		seen[TextPanel.text_of(r.get("who"))] = true
	var out := seen.keys()
	out.sort()
	return out
