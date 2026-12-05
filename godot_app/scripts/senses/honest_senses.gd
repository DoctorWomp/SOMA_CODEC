class_name HonestSenses
extends RefCounted
## G5a (D-137, D-138, D-142): what an observer on the honest arm A0 perceives of a line, beyond the
## words: when it began and ended, and how it sounded (voice features), blurred by distance and
## noise. Also the seeded draws that the named HAZE conditions use.
##
## Every draw is a hash of the run's seed, the line and the listener, never the filter's random
## number generator: one observer's blur or HAZE never shifts another observer's track ids or draws
## (D-62), and the default arm AO draws nothing at all.

## Below this signal-to-noise ratio a voice's onset and pitch movement cannot be made out (the same
## threshold that makes speech DEGRADED).
const CLEAR_SNR_DB := SenseModel.CLEAR_SPEECH_SNR_DB


## A number in [0, 1) from the seed and the given parts. Deterministic across runs and machines.
static func unit(seed_value: int, a: String, b: String, salt: String) -> float:
	var h := ("%d|%s|%s|%s" % [seed_value, a, b, salt]).sha256_text()
	return float(h.substr(0, 8).hex_to_int()) / 4294967296.0


## A number in [-1, 1) from the same parts.
static func signed(seed_value: int, a: String, b: String, salt: String) -> float:
	return unit(seed_value, a, b, salt) * 2.0 - 1.0


## How widely a feature is blurred: more with noise (a lower signal-to-noise ratio) and with
## distance. 0.05 for a clear voice at arm's length, 1.0 at the edge of hearing.
static func spread(snr_db: float, distance_m: float) -> float:
	return clampf(0.05 + (20.0 - snr_db) / 20.0 + distance_m / 20.0, 0.05, 1.0)


## The voice features a listener perceives of `voice` (the speaker's true features), heard as
## `heard` (SenseModel.hear). Returns {"voice": {...} | null, "reason": "" | reason}.
## Below clear speech, or through a wall, onset sharpness and pitch movement are null.
static func perceived_voice(voice: Dictionary, heard: Dictionary, seed_value: int, event_id: String,
		listener_id: String) -> Dictionary:
	var s := spread(float(heard["snr_db"]), float(heard["distance_m"]))
	var out := {
		"level_db": snappedf(maxf(0.0, float(heard["level_db"]) + 2.0 * s * signed(seed_value, event_id, listener_id, "level")), 0.1),
		"onset_sharpness": null,
		"pitch_movement": null,
		"rate_sps": snappedf(maxf(0.5, float(voice["rate_sps"]) * (1.0 + 0.25 * s * signed(seed_value, event_id, listener_id, "rate"))), 0.1),
	}
	var reason := ""
	if float(heard["wall_loss_db"]) > 0.0:
		reason = "THROUGH_WALL"
	elif float(heard["snr_db"]) < CLEAR_SNR_DB:
		reason = "LOW_SIGNAL_TO_NOISE"
	else:
		out["onset_sharpness"] = snappedf(clampf(float(voice["onset_sharpness"])
			+ 0.25 * s * signed(seed_value, event_id, listener_id, "onset"), 0.0, 1.0), 0.01)
		out["pitch_movement"] = snappedf(clampf(float(voice["pitch_movement"])
			+ 0.5 * s * signed(seed_value, event_id, listener_id, "pitch"), -1.0, 1.0), 0.01)
	return {"voice": out, "reason": reason}
