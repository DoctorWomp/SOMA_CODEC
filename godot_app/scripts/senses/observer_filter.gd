class_name ObserverFilter
extends Node
## Builds each avatar's observation packet (contracts/observation.schema.json) from what its
## simulated senses could perceive (D-39, D-40). Runs after every avatar has moved, every
## 60 / sample_hz physics ticks; packets carry the 60 Hz tick (D-33).
##
## Rules:
## - A target the observer has never seen is absent: a packet never reveals that someone
##   hidden exists.
## - Seen with every sampled part → OBSERVED; some parts → DEGRADED / PARTLY_OCCLUDED.
## - Seen before, not now, within TRACK_TTL_MS → OCCLUDED (blocked) or MISSING (left the field of
##   view or range), at the last known position, with no quality: missing is never zero.
## - Track ids are anonymous, random and per observer; source_entity_id stays null until
##   identity is legitimately introduced (G3+).
## - Speech is an event: delivered once, at the first sample after it was spoken, to those who
##   could hear it then. Nothing is backfilled.
## - G5a: the run's named conditions (RangeWorld.conditions) can put an observer on the honest
##   arm A0 (D-137, D-138: no addressee, the line's onset and end, its voice), turn on HAZE
##   perturbations (D-142) and re-associate a returning person by where and when (D-143). With
##   none of them (main's default) every packet is as before, item for item.

signal sampled(tick: int, packets: Dictionary)

const TRACK_TTL_MS := 3000
## Expressions (G3a, D-52): a glyph is readable within 8 m (times the zone's visual range factor),
## a visor glyph only from within 75 degrees of the visor's facing, a light-strip symbol within
## 110 degrees. Ear-pod lights show from every side; a quadruped's strip light within 110 degrees.
const GLYPH_LEGIBLE_RANGE_M := 8.0
const VISOR_VIEW_COS := 0.2588     # cos 75 deg
const STRIP_VIEW_COS := -0.3420    # cos 110 deg
const EXPIRES_AFTER_MS := 1000
const VISUAL_PROVENANCE := "synthetic_visual_multipoint_v1"
const AUDIO_PROVENANCE := "synthetic_acoustic_v1"
## G5a (D-143): a dropped track is remembered this long after it was dropped, and a person who comes
## into view within 1.0 m + 0.8 m a second since it was last seen (at most 4 m) of exactly one may
## take it back.
const REASSOCIATE_WINDOW_MS := 6000
const REASSOCIATE_BASE_M := 1.0
const REASSOCIATE_M_PER_S := 0.8
const REASSOCIATE_MAX_M := 4.0

var world: RangeWorld
var latest: Dictionary = {}        # observer id -> last packet
## For the spectator UI only: the last speech each avatar heard, {"text", "ms", "validity"}.
var last_heard: Dictionary = {}
## Other senders of perceivable items (the COMMS router: device messages, PA). Each is called as
## source.call(observer: Avatar, now_ms: int) -> Array of observation items, at every sample.
var extra_sources: Array[Callable] = []
var _tracks: Dictionary = {}       # observer id -> {target id -> {"track_id", "last_seen_ms", "last_pos"}}
## EVALUATOR ONLY (G4a, D-93): every track id ever issued, never dropped: observer -> {track id -> avatar id}.
var _issued: Dictionary = {}
var _rng := RandomNumberGenerator.new()
## G5a: per observer, lines still to arrive {"deliver_ms", "speech", "echo"?} (late_arrival,
## self_echo); speech ends still to arrive {"end_ms", "speech", "echo"?} (A0); the look direction at
## the last sample {"yaw", "ms"} (head_turn_blur); dropped tracks {track id: {"pos", "last_seen_ms",
## "dropped_ms", "target"}} (re-association; "target" is evaluator truth, never used to match).
var _pending: Dictionary = {}
var _ends: Dictionary = {}
var _last_look: Dictionary = {}
var _dropped: Dictionary = {}
## EVALUATOR ONLY (G5a, D-143): every re-association: {observer id: [{"track_id", "at_ms", "was", "now",
## "same_person"}]}; and every ambiguous return: [{"track_id", "at_ms", "possibly_same_as", "now"}].
var _reassociated: Dictionary = {}
var _obs_counter := 0
var _last_sample_tick := -1


func _init() -> void:
	name = "ObserverFilter"
	process_physics_priority = 100   # after avatars and scripted controllers


func setup(target_world: RangeWorld, seed_value: int) -> void:
	world = target_world
	_rng.seed = seed_value


func _physics_process(_delta: float) -> void:
	if world == null or world.clock == null or not world.sensing_enabled:
		return
	if world.clock.tick % world.sample_period_ticks() == 0 and world.clock.tick != _last_sample_tick:
		sample()


## Observe for every avatar now. Returns {observer id: packet}.
func sample() -> Dictionary:
	var tick := world.clock.tick
	var packets := {}
	for observer in world.avatar_list():
		packets[(observer as Avatar).avatar_id] = observe(observer)
	world.clear_spoken_before(tick)
	_last_sample_tick = tick
	latest = packets
	for observer_id in packets:
		world.journal_write("OBSERVATION_DELIVERED", observer_id, packets[observer_id])
	sampled.emit(tick, packets)
	return packets


## One observer's packet for the current tick.
func observe(observer: Avatar) -> Dictionary:
	var tick := world.clock.tick
	var now_ms := SimClock.ms_at(tick)
	var eye := SenseModel.sensor_origin(observer)
	var tracks: Dictionary = _tracks.get(observer.avatar_id, {})
	_tracks[observer.avatar_id] = tracks
	var items: Array = []
	var seen_now := {}
	var fresh: Array = []          # G5a (D-143): avatars that came into view this sample with no track
	for target in world.avatar_list():
		var t := target as Avatar
		if t == observer:
			continue
		var gesture := t.active_gesture(tick)
		var visual_range := float(observer.body["sensors"]["visual_range_m"]) * world.visual_range_factor(observer.global_position, t.global_position)
		var seen := SenseModel.look(observer, t, visual_range, String(gesture.get("gesture", "")))
		var visible: Array = seen["visible"]
		var body_parts := visible.filter(func(part: String) -> bool: return part != "HAND")
		if not visible.is_empty():
			if _reassociating() and not tracks.has(t.avatar_id):
				fresh.append(t.avatar_id)
			var track := _track(tracks, t.avatar_id)
			track["last_seen_ms"] = now_ms
			track["last_pos"] = t.global_position
			seen_now[t.avatar_id] = track["track_id"]
			var quality := _visual_quality(eye, t, visual_range, body_parts.size() if not body_parts.is_empty() else 1)
			var presence := _item("VISUAL_PRESENCE", null, track["track_id"], observer, eye, t.global_position, {}, now_ms,
				"OBSERVED" if body_parts.size() == SenseModel.PARTS.size() else "DEGRADED", quality, VISUAL_PROVENANCE)
			if body_parts.size() < SenseModel.PARTS.size():
				presence["validity_reason"] = "PARTLY_OCCLUDED"
			presence["visible_parts"] = visible.duplicate()
			items.append(presence)
			if not gesture.is_empty() and visible.has("HAND") \
					and eye.distance_to(seen["points"]["HAND"]) <= SenseModel.GESTURE_LEGIBLE_RANGE_M * world.visual_range_factor(observer.global_position, t.global_position):
				# Toward whom a gesture is made follows the gesturer's head (D-72).
				var facing := SenseModel.head_forward_of(t).dot((observer.global_position - t.global_position).normalized())
				var g := _item("VISUAL_GESTURE", gesture["event_id"], track["track_id"], observer, eye, t.global_position,
					{"gesture": gesture["gesture"], "direction": "TOWARD_OBSERVER" if facing > 0.5 else "AWAY_FROM_OBSERVER"},
					now_ms, "OBSERVED", quality, VISUAL_PROVENANCE)
				items.append(g)
			var shown := t.active_expression(tick)
			if not shown.is_empty() and visible.has("HEAD"):
				var e := _expression_item(observer, eye, t, shown, seen["points"]["HEAD"], track["track_id"], now_ms, quality)
				if not e.is_empty():
					items.append(e)
		elif tracks.has(t.avatar_id):
			var track: Dictionary = tracks[t.avatar_id]
			if now_ms - int(track["last_seen_ms"]) > TRACK_TTL_MS:
				tracks.erase(t.avatar_id)
				if _reassociating():
					_remember_dropped(observer.avatar_id, track, t.avatar_id, now_ms)
				continue
			var lost := _item("VISUAL_PRESENCE", null, track["track_id"], observer, eye, track["last_pos"], {},
				int(track["last_seen_ms"]), "OCCLUDED", null, VISUAL_PROVENANCE)
			lost["expires_at_ms"] = int(track["last_seen_ms"]) + TRACK_TTL_MS
			if seen["in_view"]:
				lost["validity_reason"] = "OCCLUDED_SINCE_LAST_SEEN"
			else:
				lost["validity"] = "MISSING"
				lost["validity_reason"] = "LEFT_FIELD_OF_VIEW" if seen["in_range"] else "OUT_OF_RANGE"
			lost["visible_parts"] = []
			items.append(lost)
	if not fresh.is_empty():
		_reassociate(observer.avatar_id, tracks, fresh, seen_now, items, now_ms)
	if _reassociating():
		_mark_possibly_same(tracks, items, now_ms)
	var blur := _haze(observer.avatar_id, "head_turn_blur")
	if not blur.is_empty():
		_blur_while_turning(observer, eye, blur, items, now_ms)
	for source in extra_sources:
		items.append_array(source.call(observer, now_ms))
	for speech in world.spoken_since(_last_sample_tick):
		_hear_line(observer, eye, speech, seen_now, tracks, now_ms, items)
	_deliver_pending(observer, eye, seen_now, tracks, now_ms, items)
	var pose := {"x": _r(observer.global_position.x), "y": _r(observer.global_position.y),
		"z": _r(observer.global_position.z), "yaw_rad": _r(wrapf(observer.rotation.y, -PI, PI))}
	if observer.has_neck():
		# Own head pose (D-72): relative to the body, so bearings stay relative to the body.
		pose["head_yaw_rad"] = _r(observer.head_yaw)
		pose["head_pitch_rad"] = _r(observer.head_pitch)
	var issued: Dictionary = _issued.get(observer.avatar_id, {})   # evaluator only (truth_tracks)
	_issued[observer.avatar_id] = issued
	for target_id in tracks:
		issued[String(tracks[target_id]["track_id"])] = String(target_id)
	var packet := {
		"schema_version": "1.0",
		"observer_id": observer.avatar_id,
		"based_on_tick_id": tick,
		"sim_time_ms": now_ms,
		"coordinate_frame": "world_meters_xyz",
		"observer_pose": pose,
		"observations": items,
	}
	if observer.blocked:
		# G4d (D-134): one fact about its own motion, from its own body: it stopped short of its goal.
		packet["self_motion"] = {"state": "BLOCKED", "since_ms": observer.blocked_since_ms,
			"goal": {"x": _r(observer.goal.x), "y": _r(observer.goal.y), "z": _r(observer.goal.z)}}
	return packet


func _speech_item(listener: Avatar, eye: Vector3, speech: Dictionary, seen_now: Dictionary, tracks: Dictionary, now_ms: int) -> Dictionary:
	if speech["speaker_id"] == listener.avatar_id or not world.avatars.has(speech["speaker_id"]):
		return {}
	var speaker: Avatar = world.avatars[speech["speaker_id"]]
	var mouth := SenseModel.mouth_of(speaker)
	var heard := SenseModel.hear(world, mouth, listener, float(speech["level_db"]))
	if not heard["heard"]:
		return {}
	var value := _speech_value(listener, speech, heard)
	var quality := clampf(float(heard["snr_db"]) / 20.0, 0.05, 1.0)
	var reason := ""
	if float(heard["wall_loss_db"]) > 0.0:
		reason = "THROUGH_WALL"
	elif float(heard["snr_db"]) < SenseModel.CLEAR_SPEECH_SNR_DB:
		reason = "LOW_SIGNAL_TO_NOISE"
	var item: Dictionary
	var occluded := _haze(listener.avatar_id, "occluded_speaker")
	if not occluded.is_empty() and (occluded.get("speakers", []) as Array).has(speaker.avatar_id):
		# HAZE occluded_speaker (D-142): heard, from a direction, but never tied to anyone in view.
		item = _item("AUDIO_SPEECH", speech["event_id"], null, listener, eye, mouth, value, now_ms,
			"UNKNOWN_SOURCE", quality, AUDIO_PROVENANCE)
		item["position_estimate"] = null
		item["range_m"] = null
		reason = "NOT_ASSOCIATED"
	elif seen_now.has(speaker.avatar_id):
		var placed_on := _swapped_source(listener.avatar_id, speaker, speech, seen_now)
		item = _item("AUDIO_SPEECH", speech["event_id"], tracks[placed_on.avatar_id]["track_id"], listener, eye,
			placed_on.global_position, value, now_ms, "OBSERVED" if reason == "" else "DEGRADED", quality, AUDIO_PROVENANCE)
	else:
		# Heard but not seen: a direction, no position and no track (UNKNOWN_SOURCE).
		item = _item("AUDIO_SPEECH", speech["event_id"], null, listener, eye, mouth, value, now_ms,
			"UNKNOWN_SOURCE", quality, AUDIO_PROVENANCE)
		item["position_estimate"] = null
		item["range_m"] = null
		if reason == "":
			reason = "SPEAKER_NOT_IN_VIEW"
	if reason != "":
		item["validity_reason"] = reason
	return item


## The value of a speech item. AO (main's): the words and whether the line was addressed to this
## observer. A0 (D-137, D-138): the words, when the line began, and the voice as heard; whom it was
## for is not in the senses, so the key is absent. Typed lines have no voice (TEXT_TYPED).
func _speech_value(listener: Avatar, speech: Dictionary, heard: Dictionary) -> Dictionary:
	if world.senses_arm(listener.avatar_id) != "A0":
		var addressee = speech["addressee_id"]
		return {"channel": "LOCAL", "text": speech["text"],
			"addressed_to_observer": null if addressee == null else addressee == listener.avatar_id}
	var value := {"channel": "LOCAL", "text": speech["text"], "onset_ms": int(speech["onset_ms"])}
	if bool(speech["typed"]):
		value["voice"] = null
		value["voice_reason"] = "TEXT_TYPED"
	else:
		var v := HonestSenses.perceived_voice(speech["voice"], heard, world.seed_value, String(speech["event_id"]), listener.avatar_id)
		value["voice"] = v["voice"]
		if String(v["reason"]) != "":
			value["voice_reason"] = v["reason"]
	return value


## One heard line for one observer, under the HAZE conditions that apply to it (D-142). Appends the
## item now, queues it (late_arrival, self_echo), or drops it (dropout). In A0 its end is queued.
func _hear_line(observer: Avatar, eye: Vector3, speech: Dictionary, seen_now: Dictionary, tracks: Dictionary,
		now_ms: int, items: Array) -> void:
	var observer_id := observer.avatar_id
	if speech["speaker_id"] == observer_id:
		var echo := _haze(observer_id, "self_echo")
		if not echo.is_empty():
			_queue(_pending, observer_id, {"deliver_ms": int(speech["onset_ms"]) + int(echo.get("delay_ms", 300)),
				"speech": speech, "echo": echo})
		return
	var dropout := _haze(observer_id, "dropout")
	if not dropout.is_empty() and HonestSenses.unit(world.seed_value, String(speech["event_id"]), observer_id, "dropout") \
			< float(dropout.get("share", 0.0)):
		return
	var late := _haze(observer_id, "late_arrival")
	if not late.is_empty():
		_queue(_pending, observer_id, {"deliver_ms": int(speech["onset_ms"]) + int(late.get("delay_ms", 500)), "speech": speech})
		return
	_deliver_line(observer, eye, speech, seen_now, tracks, now_ms, items)


func _deliver_line(observer: Avatar, eye: Vector3, speech: Dictionary, seen_now: Dictionary, tracks: Dictionary,
		now_ms: int, items: Array) -> void:
	var item := _speech_item(observer, eye, speech, seen_now, tracks, now_ms)
	if item.is_empty():
		return
	items.append(item)
	last_heard[observer.avatar_id] = {"text": speech["text"], "ms": now_ms, "validity": item["validity"]}
	if world.senses_arm(observer.avatar_id) == "A0":
		# The end is placed on whoever the onset was placed on, if still in view (HAZE included).
		var placed_on := "" if item["track_id"] == null else entity_for_track(observer.avatar_id, String(item["track_id"]))
		_queue(_ends, observer.avatar_id, {"end_ms": int(speech["onset_ms"]) + int(speech["duration_ms"]),
			"speech": speech, "placed_on": placed_on})


## Lines whose time has come (late arrivals, echoes of its own lines) and, in A0, the ends of lines
## it heard: AUDIO_SPEECH_END at the first sample after the line's estimated end (D-138).
func _deliver_pending(observer: Avatar, eye: Vector3, seen_now: Dictionary, tracks: Dictionary, now_ms: int,
		items: Array) -> void:
	var observer_id := observer.avatar_id
	for p in _due(_pending, observer_id, "deliver_ms", now_ms):
		if p.has("echo"):
			_deliver_echo(observer, eye, p["speech"], p["echo"], now_ms, items)
		else:
			_deliver_line(observer, eye, p["speech"], seen_now, tracks, now_ms, items)
	for e in _due(_ends, observer_id, "end_ms", now_ms):
		var speech: Dictionary = e["speech"]
		var value := {"channel": "LOCAL", "onset_ms": int(speech["onset_ms"])}
		var item: Dictionary
		var placed_on := String(e.get("placed_on", ""))
		if placed_on == "" or not seen_now.has(placed_on) or not world.avatars.has(placed_on):
			item = _item("AUDIO_SPEECH_END", speech["event_id"], null, observer, eye, null, value, now_ms,
				"UNKNOWN_SOURCE", null, AUDIO_PROVENANCE)
		else:
			item = _item("AUDIO_SPEECH_END", speech["event_id"], tracks[placed_on]["track_id"], observer, eye,
				(world.avatars[placed_on] as Avatar).global_position, value, now_ms, "OBSERVED", null, AUDIO_PROVENANCE)
		items.append(item)


## HAZE self_echo (D-142): the observer's own line comes back to it, unplaced, after a fixed delay
## and a fixed level drop, like a reflection its hearing cannot tell from someone else's voice.
func _deliver_echo(observer: Avatar, eye: Vector3, speech: Dictionary, echo: Dictionary, now_ms: int, items: Array) -> void:
	var level := float(speech["level_db"]) - float(echo.get("drop_db", 12.0))
	var snr := level - float(world.environment_at(observer.global_position)["noise_floor_db"])
	if snr < 0.0:
		return
	var heard := {"level_db": level, "snr_db": snr, "wall_loss_db": 0.0, "distance_m": 0.0}
	var value := _speech_value(observer, speech, heard)
	if value.has("onset_ms"):
		value["onset_ms"] = int(speech["onset_ms"]) + int(echo.get("delay_ms", 300))
	if value.has("addressed_to_observer"):
		var addressee = speech["addressee_id"]
		value["addressed_to_observer"] = null if addressee == null else addressee == observer.avatar_id
	var item := _item("AUDIO_SPEECH", speech["event_id"], null, observer, eye, null, value, now_ms,
		"UNKNOWN_SOURCE", clampf(snr / 20.0, 0.05, 1.0), AUDIO_PROVENANCE)
	item["validity_reason"] = "SOURCE_NOT_LOCALISED"
	items.append(item)
	if world.senses_arm(observer.avatar_id) == "A0":
		_queue(_ends, observer.avatar_id, {"end_ms": int(value["onset_ms"]) + int(speech["duration_ms"]),
			"speech": speech, "echo": true})


## HAZE source_swap (D-142): a share of the lines placed on someone in view are placed on another
## person in view instead (the one nearest the true speaker). Returns whom the line is placed on.
func _swapped_source(observer_id: String, speaker: Avatar, speech: Dictionary, seen_now: Dictionary) -> Avatar:
	var swap := _haze(observer_id, "source_swap")
	if swap.is_empty() or HonestSenses.unit(world.seed_value, String(speech["event_id"]), observer_id, "swap") \
			>= float(swap.get("share", 0.0)):
		return speaker
	var best: Avatar = speaker
	var best_d := INF
	var ids := seen_now.keys()
	ids.sort()
	for other_id in ids:
		if other_id == speaker.avatar_id or not world.avatars.has(other_id):
			continue
		var d := (world.avatars[other_id] as Avatar).global_position.distance_to(speaker.global_position)
		if d < best_d:
			best_d = d
			best = world.avatars[other_id]
	return best


## HAZE head_turn_blur (D-142): while its own look direction turns faster than `rate_rad_s`, people in
## view are DEGRADED (SELF_MOTION_BLUR), at a position off by `blur_m` in a seeded direction.
func _blur_while_turning(observer: Avatar, eye: Vector3, blur: Dictionary, items: Array, now_ms: int) -> void:
	var look := wrapf(observer.rotation.y + (observer.head_yaw if observer.has_neck() else 0.0), -PI, PI)
	var last: Dictionary = _last_look.get(observer.avatar_id, {})
	_last_look[observer.avatar_id] = {"yaw": look, "ms": now_ms}
	if last.is_empty() or now_ms <= int(last["ms"]):
		return
	var rate := absf(wrapf(look - float(last["yaw"]), -PI, PI)) / (float(now_ms - int(last["ms"])) / 1000.0)
	if rate <= float(blur.get("rate_rad_s", 1.5)):
		return
	for item in items:
		if item["kind"] != "VISUAL_PRESENCE" or not (item["validity"] in ["OBSERVED", "DEGRADED"]):
			continue
		var p: Dictionary = item["position_estimate"]
		var angle := TAU * HonestSenses.unit(world.seed_value, "%s@%d" % [item["track_id"], now_ms], observer.avatar_id, "blur")
		var at := Vector3(float(p["x"]), float(p["y"]), float(p["z"])) \
			+ Vector3(cos(angle), 0.0, sin(angle)) * float(blur.get("blur_m", 0.4))
		item["position_estimate"] = {"x": _r(at.x), "y": _r(at.y), "z": _r(at.z)}
		item["bearing_rad"] = _r(SenseModel.bearing(observer, eye, at))
		item["range_m"] = _r(Vector2(at.x - eye.x, at.z - eye.z).length())
		item["validity"] = "DEGRADED"
		item["validity_reason"] = "SELF_MOTION_BLUR"
		item["quality"] = _r(float(item["quality"]) * 0.5)


## The HAZE condition of `kind` that applies to this observer, or {}.
func _haze(observer_id: String, kind: String) -> Dictionary:
	for h in world.conditions.get("haze", []):
		if String(h.get("kind", "")) == kind and (h.get("observers", []) as Array).has(observer_id):
			return h
	return {}


static func _queue(store: Dictionary, observer_id: String, entry: Dictionary) -> void:
	if not store.has(observer_id):
		store[observer_id] = []
	(store[observer_id] as Array).append(entry)


## The entries of `store` for this observer whose `key` time has come, in order; they are removed.
static func _due(store: Dictionary, observer_id: String, key: String, now_ms: int) -> Array:
	var waiting: Array = store.get(observer_id, [])
	if waiting.is_empty():
		return []
	var due := waiting.filter(func(e: Dictionary) -> bool: return int(e[key]) <= now_ms)
	store[observer_id] = waiting.filter(func(e: Dictionary) -> bool: return int(e[key]) > now_ms)
	return due


func _reassociating() -> bool:
	return String(world.conditions.get("tracks", "DROP")) == "REASSOCIATE"


func _remember_dropped(observer_id: String, track: Dictionary, target_id: String, now_ms: int) -> void:
	if not _dropped.has(observer_id):
		_dropped[observer_id] = {}
	_dropped[observer_id][String(track["track_id"])] = {"pos": track["last_pos"], "last_seen_ms": int(track["last_seen_ms"]),
		"dropped_ms": now_ms, "target": target_id}


## G5a (D-143): people who came into view with no track, matched to dropped tracks by where and when
## only. A unique fit on both sides takes the dropped id back; anything else keeps the new id and
## holds the question open (`possibly_same_as`). Evaluator truth records each outcome.
func _reassociate(observer_id: String, tracks: Dictionary, fresh: Array, seen_now: Dictionary, items: Array,
		now_ms: int) -> void:
	var dropped: Dictionary = _dropped.get(observer_id, {})
	for track_id in dropped.keys():
		if now_ms - int(dropped[track_id]["dropped_ms"]) > REASSOCIATE_WINDOW_MS:
			dropped.erase(track_id)
	if dropped.is_empty():
		return
	var fits := {}          # fresh avatar id -> [dropped track ids that fit]
	var fitted_by := {}     # dropped track id -> [fresh avatar ids it fits]
	var ids := dropped.keys()
	ids.sort()
	for target_id in fresh:
		var pos: Vector3 = (world.avatars[target_id] as Avatar).global_position
		fits[target_id] = []
		for track_id in ids:
			var d: Dictionary = dropped[track_id]
			var gap_s := float(now_ms - int(d["last_seen_ms"])) / 1000.0
			var radius := minf(REASSOCIATE_BASE_M + REASSOCIATE_M_PER_S * gap_s, REASSOCIATE_MAX_M)
			var last: Vector3 = d["pos"]
			if Vector2(pos.x - last.x, pos.z - last.z).length() <= radius:
				fits[target_id].append(track_id)
				if not fitted_by.has(track_id):
					fitted_by[track_id] = []
				fitted_by[track_id].append(target_id)
	var record: Array = _reassociated.get(observer_id, [])
	_reassociated[observer_id] = record
	for target_id in fresh:
		var candidates: Array = fits[target_id]
		if candidates.is_empty():
			continue
		var track: Dictionary = tracks[target_id]
		var new_id := String(track["track_id"])
		if candidates.size() == 1 and (fitted_by[candidates[0]] as Array).size() == 1:
			var old_id := String(candidates[0])
			track["track_id"] = old_id
			seen_now[target_id] = old_id
			for item in items:
				if item["track_id"] == new_id:
					item["track_id"] = old_id
			record.append({"track_id": old_id, "at_ms": now_ms, "was": String(dropped[old_id]["target"]),
				"now": String(target_id), "same_person": String(dropped[old_id]["target"]) == String(target_id)})
			dropped.erase(old_id)
		else:
			track["possibly_same_as"] = candidates.duplicate()
			track["possibly_until_ms"] = now_ms + REASSOCIATE_WINDOW_MS
			record.append({"track_id": new_id, "at_ms": now_ms, "possibly_same_as": candidates.duplicate(),
				"now": String(target_id), "truth": candidates.map(func(c): return String(dropped[c]["target"]))})


## A track held open as possibly someone seen before says so on its presence items for a while.
func _mark_possibly_same(tracks: Dictionary, items: Array, now_ms: int) -> void:
	for target_id in tracks:
		var track: Dictionary = tracks[target_id]
		if not track.has("possibly_same_as"):
			continue
		if now_ms > int(track["possibly_until_ms"]):
			track.erase("possibly_same_as")
			continue
		for item in items:
			if item["kind"] == "VISUAL_PRESENCE" and item["track_id"] == track["track_id"]:
				item["possibly_same_as"] = (track["possibly_same_as"] as Array).duplicate()


## EVALUATOR ONLY (G5a, D-143): every re-association and every held-open return, per observer.
func reassociations() -> Dictionary:
	return _reassociated.duplicate(true)


## EVALUATOR ONLY (tests, journal analysis): which anonymous track an observer uses for a
## target. Never part of anything an agent receives.
func track_id_for(observer_id: String, target_id: String) -> String:
	var tracks: Dictionary = _tracks.get(observer_id, {})
	return String(tracks[target_id]["track_id"]) if tracks.has(target_id) else ""


## HOST ONLY (action gate): which avatar an observer's anonymous track refers to, or "".
func entity_for_track(observer_id: String, track_id: String) -> String:
	var tracks: Dictionary = _tracks.get(observer_id, {})
	for target_id in tracks:
		if tracks[target_id]["track_id"] == track_id:
			return String(target_id)
	return ""


## EVALUATOR ONLY (G4a, D-93): every track each observer was ever given, including tracks since
## dropped, as {observer id: {track id: avatar id}}. Read through the world dispatcher (Evaluator
## seat) or written at run end to viewer/truth_tracks.json; never in the journal or a packet.
func truth_tracks() -> Dictionary:
	var out := {}
	var observers := _issued.keys()
	observers.sort()
	for observer_id in observers:
		out[String(observer_id)] = (_issued[observer_id] as Dictionary).duplicate()
	return out


func _track(tracks: Dictionary, target_id: String) -> Dictionary:
	if not tracks.has(target_id):
		var token := ""
		for i in 10:
			token += "abcdefghijklmnopqrstuvwxyz0123456789"[_rng.randi_range(0, 35)]
		tracks[target_id] = {"track_id": "anon_" + token, "last_seen_ms": 0, "last_pos": Vector3.ZERO}
	return tracks[target_id]


func _visual_quality(eye: Vector3, t: Avatar, visual_range: float, parts_seen: int) -> float:
	var fraction := float(parts_seen) / SenseModel.PARTS.size()
	var distance_factor := 1.0 - 0.5 * clampf(eye.distance_to(t.global_position) / visual_range, 0.0, 1.0)
	var light := float(world.environment_at(t.global_position)["light_level"])
	return _r(clampf(fraction * distance_factor * (0.5 + 0.5 * light), 0.0, 1.0))


## What `observer` can make out of the expression `t` is showing, under the same sight rules as
## everything else: the display (HEAD point) must be in view and unblocked. Returns {} if nothing.
func _expression_item(observer: Avatar, eye: Vector3, t: Avatar, shown: Dictionary, head: Vector3, track_id: String,
		now_ms: int, quality) -> Dictionary:
	var to_observer := Vector3(eye.x - head.x, 0, eye.z - head.z).normalized()
	var facing := SenseModel.head_forward_of(t).dot(to_observer)   # the visor turns with the head (D-72)
	var glyph_display := BeaconRules.glyph_display(t.body)
	var light_display := BeaconRules.light_display(t.body)
	var factor := world.visual_range_factor(observer.global_position, t.global_position)
	var legible: bool = String(shown["glyph_id"]) != "" and eye.distance_to(head) <= GLYPH_LEGIBLE_RANGE_M * factor \
		and facing >= (VISOR_VIEW_COS if glyph_display == "VISOR" else STRIP_VIEW_COS)
	var lit: bool = String(shown["light"]) != "OFF" and (light_display == "EAR_PODS" or facing >= STRIP_VIEW_COS)
	if not legible and not lit:
		return {}
	var value := {}
	if legible:
		value["glyph"] = shown["glyph_id"]
		value["display"] = glyph_display
	if lit:
		value["light"] = shown["light"]
		value["light_pattern"] = shown["light_pattern"]
		if not legible:
			value["display"] = light_display
	return _item("VISUAL_EXPRESSION", shown["event_id"], track_id, observer, eye, t.global_position, value, now_ms,
		"OBSERVED", quality, VISUAL_PROVENANCE)


func _item(kind: String, event_id, track_id, observer: Avatar, eye: Vector3, at, value: Dictionary,
		observed_ms: int, validity: String, quality, provenance: String) -> Dictionary:
	return make_item(kind, event_id, track_id, observer, eye, at, value, observed_ms, validity, quality, provenance)


## Build one observation item. `at` (Vector3) is where the source is perceived, or null when
## it cannot be located (device messages): then position, bearing and range are null.
func make_item(kind: String, event_id, track_id, observer: Avatar, eye: Vector3, at, value: Dictionary,
		observed_ms: int, validity: String, quality, provenance: String) -> Dictionary:
	_obs_counter += 1
	var position = null
	var bearing_rad = null
	var range_m = null
	if at is Vector3:
		position = {"x": _r(at.x), "y": _r(at.y), "z": _r(at.z)}
		bearing_rad = _r(SenseModel.bearing(observer, eye, at))
		range_m = _r(Vector2(at.x - eye.x, at.z - eye.z).length())
	return {
		"observation_id": "obs_%06d" % _obs_counter,
		"event_id": event_id,
		"kind": kind,
		"track_id": track_id,
		"source_entity_id": null,
		"position_estimate": position,
		"bearing_rad": bearing_rad,
		"range_m": range_m,
		"value": value,
		"observed_at_ms": observed_ms,
		"expires_at_ms": observed_ms + EXPIRES_AFTER_MS,
		"validity": validity,
		"quality": quality,
		"provenance": provenance,
	}


static func _r(x: float) -> float:
	return snappedf(x, 0.0001)
