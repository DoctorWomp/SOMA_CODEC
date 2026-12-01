class_name UiStyle
extends RefCounted
## Text sizes by role, in one place (owner, 2026-11-26: "2 points larger"; 2026-12-01: still too
## small, so small text 10-12 pt, common text and the chat logs at least 14 pt, headings 16-20 pt).
##
##   SMALL    12 pt   filters, tabs, buttons, lane markers, timeline labels
##   BODY     14 pt   the speech log, inner cues, consoles, the status panel, decision text
##   HEADING  17 pt   panel titles
##   TITLE    20 pt   reserved for one top line per screen
##
## Points at 96 DPI (1 pt = 4/3 px). fs(size) maps the sizes the UI was first written with (G1 to
## G4c-1, in px) onto those roles, so every call site follows the same scale: 9-10 small, 11-13 body,
## 14 and up heading. k() is how much larger body text is than before (layouts drawn by hand, such as
## the layer viewer, grow their rows and columns by it).

const SMALL_PT := 12.0
const BODY_PT := 14.0
const HEADING_PT := 17.0
const TITLE_PT := 20.0
const PX_PER_PT := 96.0 / 72.0
const OLD_BODY_PX := 15.0          # 13 px + the old 2 px bump: what layouts were sized for


static func px(points: float) -> int:
	return roundi(points * PX_PER_PT)


static func small() -> int:
	return px(SMALL_PT)


static func body() -> int:
	return px(BODY_PT)


static func heading() -> int:
	return px(HEADING_PT)


static func title() -> int:
	return px(TITLE_PT)


## Old size → role (see above).
static func fs(size: int) -> int:
	if size <= 10:
		return small()
	if size <= 13:
		return body()
	return heading()


## How much larger body text is than the size layouts were first drawn for.
static func k() -> float:
	return float(body()) / OLD_BODY_PX
