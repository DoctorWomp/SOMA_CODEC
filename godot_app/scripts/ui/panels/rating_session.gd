class_name RatingSession
extends RefCounted
## After-run ratings (G4c-2, D-129; HORIZON_BUILD_STRATEGY §10 A4, HS-15): a person rates Robot R's lines
## in a replay, 👍 / 👎 / unsure, with an optional reason after 👎. Each rating is one JSON line appended
## to RUN/ratings.jsonl (contract `rating`): beside the journal, never in it, never read by an agent;
## the newest rating of a line counts. Display only: the replayed run is not touched.
##
## Keys (the speech log in rating mode): Up / Down move between Robot R's lines (the timeline seeks
## there); 1 👍, 2 👎, 3 unsure; after 👎 one reason key: Q too early, W too late, E wrong person,
## R wrong words, T too much, Y too little (another rating or line skips the reason).

const RATINGS := {"UP": "👍", "DOWN": "👎", "UNSURE": "unsure"}
const REASONS := {"Q": "TOO_EARLY", "W": "TOO_LATE", "E": "WRONG_PERSON", "R": "WRONG_WORDS", "T": "TOO_MUCH",
	"Y": "TOO_LITTLE"}
const REASON_WORDS := {"TOO_EARLY": "too early", "TOO_LATE": "too late", "WRONG_PERSON": "wrong person",
	"WRONG_WORDS": "wrong words", "TOO_MUCH": "too much", "TOO_LITTLE": "too little"}

var path := ""
var rater := "owner"
var run_id := ""
var robot := "robot_r"
var lines: Array = []            # Robot R's GLOBAL lines in time order ({"line_id", "t_ms", ...})
var index := -1                  # the selected line
var ratings := {}                # line_id -> {"rating", "reason"} (the newest)
var awaiting_reason := ""        # line_id rated 👎 whose reason may come next
var version := 0                 # bumped on every change (the panel redraws)


func setup(ratings_path: String, rater_name: String, run: String, robot_id := "robot_r") -> void:
	path = ratings_path
	rater = rater_name if rater_name != "" else "owner"
	run_id = run
	robot = robot_id
	if FileAccess.file_exists(path):
		for line in FileAccess.get_file_as_string(path).split("\n", false):
			var r = JSON.parse_string(line)
			if r is Dictionary and String(r.get("rater", "")) == rater:
				ratings[String(r["line_id"])] = {"rating": String(r["rating"]), "reason": r.get("reason")}


## Take Robot R's lines from the speech log's GLOBAL lines (those with a line id).
func set_lines(global_lines: Array) -> void:
	var mine := global_lines.filter(func(r: Dictionary) -> bool:
		return TextPanel.text_of(r.get("who")) == robot and r.get("line_id") != null)
	if mine.size() == lines.size():
		return
	lines = mine
	if index < 0 and not lines.is_empty():
		index = 0
	version += 1


func selected() -> Dictionary:
	return lines[index] if index >= 0 and index < lines.size() else {}


func move(step: int) -> Dictionary:
	if lines.is_empty():
		return {}
	index = clampi(index + step, 0, lines.size() - 1)
	awaiting_reason = ""
	version += 1
	return selected()


func select_line(line_id: String) -> Dictionary:
	for i in lines.size():
		if String(lines[i]["line_id"]) == line_id:
			index = i
			awaiting_reason = ""
			version += 1
			return lines[i]
	return {}


## Rate the selected line (UP, DOWN, UNSURE). Returns the record written, or {}.
func rate(rating: String) -> Dictionary:
	var line := selected()
	if line.is_empty() or not RATINGS.has(rating):
		return {}
	var rec := _write(line, rating, null)
	awaiting_reason = String(line["line_id"]) if rating == "DOWN" else ""
	return rec


## A reason for the 👎 just given (one key: Q W E R T Y). Returns the record written, or {}.
func reason(key: String) -> Dictionary:
	if awaiting_reason == "" or not REASONS.has(key):
		return {}
	var line := selected()
	if line.is_empty() or String(line["line_id"]) != awaiting_reason:
		return {}
	awaiting_reason = ""
	return _write(line, "DOWN", REASONS[key])


func rated_count() -> int:
	var n := 0
	for r in lines:
		if ratings.has(String(r["line_id"])):
			n += 1
	return n


## The mark a line shows after its text.
func mark(line_id: String) -> String:
	if not ratings.has(line_id):
		return ""
	var r: Dictionary = ratings[line_id]
	var out := String(RATINGS[r["rating"]])
	if r["reason"] != null:
		out += " " + String(REASON_WORDS.get(String(r["reason"]), ""))
	return out


func _write(line: Dictionary, rating: String, why) -> Dictionary:
	var rec := {"schema_version": "1.0", "rater": rater, "run_id": run_id, "line_id": String(line["line_id"]),
		"t_ms": int(line["t_ms"]), "rating": rating, "reason": why,
		"rated_at": Time.get_datetime_string_from_system(true) + "Z"}
	ratings[rec["line_id"]] = {"rating": rating, "reason": why}
	version += 1
	if path != "":
		var f := FileAccess.open(path, FileAccess.READ_WRITE if FileAccess.file_exists(path) else FileAccess.WRITE)
		if f != null:
			f.seek_end()
			f.store_line(JSON.stringify(rec, "", true))
			f.close()
	return rec
