class_name NameColors
extends RefCounted
## A color for each name in the speech log and the inner cues panel (owner, 2026-11-30): picked at
## random when the window opens, then kept for the whole session, so a name is easy to follow at a
## glance. Display only: it uses its own random generator (never the world's seeded one), it is never
## saved, and it says nothing about who anyone is: an observer's handle (P1) is keyed by that
## observer's own track, so two observers' "P1" are two colors, and a handle's color never matches
## the real avatar's (only the Evaluator seat may connect them, D-90).
##
## Hues step around the color wheel by the golden ratio from a random start, so the first names get
## colors far apart; saturation and value keep them readable on the panels' dark background.

const GOLDEN := 0.618033988749895
const SATURATION := 0.55
const VALUE := 1.0
## Names keep clear of the [DIRECTOR] tag's purple (TextPanel.DIRECTOR), so a name is never read as a tag.
const RESERVED_HUE := 0.81           # Color("#d070e0").h
const RESERVED_WIDTH := 0.07

static var _colors := {}
static var _start := -1.0
static var _steps := 0


## The color of `key` this session ("avatar:visitor_x", "track:robot_r:anon_…"), assigned on first use.
static func color(key: String) -> Color:
	if _start < 0.0:
		var rng := RandomNumberGenerator.new()
		rng.randomize()
		_start = rng.randf()
	if not _colors.has(key):
		var hue := fposmod(_start + _steps * GOLDEN, 1.0)
		_steps += 1
		while absf(hue - RESERVED_HUE) < RESERVED_WIDTH:
			hue = fposmod(_start + _steps * GOLDEN, 1.0)
			_steps += 1
		_colors[key] = Color.from_hsv(hue, SATURATION, VALUE)
	return _colors[key]


## Tests: start a new session's colors (a random start, or `start` in 0..1).
static func reset(start := -1.0) -> void:
	_colors = {}
	_start = start
	_steps = 0
