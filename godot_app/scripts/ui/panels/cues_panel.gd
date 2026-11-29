class_name CuesPanel
extends TextPanel
## The inner cues panel (G4c-1, D-118), beside the speech log, F8, only while focus is locked on an
## avatar: that avatar's observer feed in words, as Python's one formatter wrote it (heard, noticed or
## lost a person, read a sign, glanced, started an activity, decided, missed a deadline, held by FN-1,
## an action refused or dropped). Evidence and decisions only: no invented monologue, no judgment
## about people (D-13), no new model output. People by the observer's handles; real names only for
## the Evaluator seat (D-90). A participant: its own avatar only (VIEW_CUES, OWN_AVATAR).

var observer := ""


func _init() -> void:
	super._init()
	name = "CuesPanel"


func setup() -> void:
	build("INNER CUES — evidence and decisions only", Color("#a8d672"))


func set_observer(avatar_id: String) -> void:
	observer = avatar_id
	title_label.text = "INNER CUES — %s (evidence and decisions only)" % avatar_id


func lines_for(store: LinesStore, until_ms: int) -> Array:
	var out: Array = []
	for r in store.cue_lines.get(observer, []):
		if until_ms < 0 or int(r["t_ms"]) <= until_ms:
			out.append(r)
	return out
