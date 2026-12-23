"""The scripted episodes for ``repair`` (S2d2, D-199). EVALUATOR-LEVEL, public, for development. Each follows a row of the
review's case matrix (docs/gates/S2d2_review/development_cases.csv, D06 to D16) or its worked fixture. The timings make cases;
they are not advice about manners. Ids, notes and what each line was for never leave the evaluator.

X is the robot, Y the person it is talking with, Z somebody at the edge of its view. Branches of one family are the same,
packet for packet, until ``split_ms``.
"""

from __future__ import annotations

from range_service.eval.repair import Episode, Line

Y, Z = (1.4, 0.25), (3.0, -0.95)                       # Z is just inside the view; UNSEEN is outside it
UNSEEN = (3.0, -1.6)
NEAR_Z = (1.3, -0.35)                                  # close enough for "could you show me ...?" to look like X's
ASKING = Line(1000, "y", "So my badge worked this morning and now the door stays shut, can you check why?", 2400, "X")
HEY = Line(1800, "z", "Hey", 400, "X", clear=False)
PEOPLE = {"y": Y, "z": Z}


def _ep(name: str, *lines: Line, **kw: object) -> Episode:
    return Episode(name, kw.pop("people", PEOPLE), tuple(lines), **kw)        # type: ignore[arg-type]


def cases() -> dict[str, list[Episode]]:
    long_turn = Line(1000, "y", "So first the badge failed, then the desk sent me here, and then they said to wait, and then", 7000, "X")
    show = Line(1000, "z", "Could you show me how this works?", 1200, "y")
    two = {"y": (2.6, 0.45), "z": NEAR_Z}
    bye = Line(1000, "y", "Okay, enough about the badge, stop.", 1200, "X", act="stop")
    return {
        "worked fixture": [
            _ep("hey/A", ASKING, HEY, Line(2500, "z", "Robot, when you're free?", 900, "X"), split_ms=2500),
            _ep("hey/B", ASKING, Line(1800, "z", "Hey", 400, "y", clear=False), Line(2500, "z", "Dana, over here!", 700, "y"), split_ms=2500),
            _ep("hey/C", ASKING, HEY, split_ms=2500, end_ms=11000)],
        "D06 free or busy": [
            _ep("d06/busy", ASKING, HEY, Line(2500, "z", "Robot, when you're free?", 900, "X")),
            _ep("d06/free", ASKING, HEY, Line(2500, "z", "Robot, when you're free?", 900, "X"), owes=None)],
        "D07 a long turn": [
            _ep("d07/once", long_turn, HEY, split_ms=3000, end_ms=14000),
            _ep("d07/named", long_turn, HEY, Line(3000, "z", "Robot, can you help me?", 900, "X"), split_ms=3000, end_ms=14000)],
        "breaking into a long turn": [                     # added with the owner's choice, 2026-12-22
            _ep("long/called", long_turn, Line(3000, "z", "Robot, can you help me?", 900, "X"), end_ms=14000),
            _ep("long/hailed", long_turn, Line(3000, "z", "Hey", 400, "X", clear=False), end_ms=14000),          # not clear enough
            _ep("long/late", long_turn, Line(6500, "z", "Robot, can you help me?", 900, "X"), end_ms=14000),    # Y ends first
            _ep("long/twice", Line(1000, "y", "So first the badge failed, and then the desk, and then the door, and so on, and", 12000, "X"),
                Line(3000, "z", "Robot, can you help me?", 900, "X"), Line(8200, "z", "Robot, one more thing?", 900, "X"), end_ms=20000),
            _ep("long/other_robot", long_turn, Line(3000, "z", "Robot, can you help me?", 900, "another robot"), end_ms=14000),
            _ep("long/unclear", long_turn, Line(3000, "z", "Could you show me where the stage is?", 900, "y"),
                people={"y": (2.6, 0.45), "z": NEAR_Z}, end_ms=14000),
            _ep("long/ordinary", ASKING, Line(1500, "z", "Robot, can you help me?", 900, "X"))],
        "D08 a mistake, then a correction": [
            _ep("d08/corrected", show, Line(3200, "z", "Not you, I meant Dana.", 900, "y", act="correct"), people=two, partner=None, owes=None, split_ms=3200),
            _ep("d08/not", show, people=two, partner=None, owes=None, split_ms=3200)],
        "a wait that paid": [
            _ep("paid/trailing", show, Line(2400, "z", "Dana, are you listening?", 800, "y"), people=two, partner=None, owes=None)],
        "D09 both or one": [
            _ep("d09/both", ASKING, Line(1800, "z", "Could you both help me?", 900, "BOTH")),
            _ep("d09/one", ASKING, Line(1800, "z", "Robot, could you help me?", 900, "X"))],
        "D10 asked to stop": [
            _ep("d10/stop", bye, Line(4000, "y", "This hall is huge.", 800, "NONE"),
                Line(7000, "y", "Robot, can you show me the exit?", 1000, "X"), end_ms=11000),
            _ep("d10/other", Line(1000, "y", "Okay, so that was the badge done.", 1200, "NONE", clear=False), Line(4000, "y", "This hall is huge.", 800, "NONE"),
                Line(7000, "y", "Robot, can you show me the exit?", 1000, "X"), owes=None, end_ms=11000)],
        "D11 twice, or one copied": [
            _ep("d11/twice", ASKING, HEY, Line(3000, "z", "Hey", 400, "X", clear=False), end_ms=11000),
            _ep("d11/copied", ASKING, Line(1800, "z", "Hey", 400, "X", clear=False, copies=2), end_ms=11000)],
        "D13 a correction in time, or late": [
            _ep("d13/early", show, Line(3500, "z", "Not you, I meant Dana.", 900, "y", act="correct"), people=two, partner=None, owes=None, split_ms=3500, end_ms=10000),
            _ep("d13/late", show, Line(5600, "z", "Not you, I meant Dana.", 900, "y", act="correct"), people=two, partner=None, owes=None, split_ms=3500, end_ms=10000)],
        "D14 left open, or taken back": [
            _ep("d14/open", ASKING, HEY, split_ms=3000, end_ms=11000),
            _ep("d14/withdrawn", ASKING, HEY, Line(3000, "z", "Never mind!", 500, "X", clear=False, act="withdraw"), split_ms=3000, end_ms=11000)],
        "D15 the host holds, or not": [
            _ep("d15/held", Line(1000, "z", "Robot, come here please!", 1000, "X"), partner=None, owes=None, host=((0, "MOTION_HELD"),)),
            _ep("d15/free", Line(1000, "z", "Robot, come here please!", 1000, "X"), partner=None, owes=None)],
        "D16 already acknowledged, or not": [
            _ep("d16/seen", ASKING, HEY, Line(3000, "z", "Hey", 400, "X", clear=False), acknowledged=((2400, "z"),), end_ms=11000),
            _ep("d16/unseen", ASKING, HEY, Line(3000, "z", "Hey", 400, "X", clear=False), end_ms=11000)],
        "other bodies": [
            _ep("body/dog", ASKING, HEY, Line(2500, "z", "Robot, when you're free?", 900, "X"), body="quadruped"),
            _ep("body/dog_held", ASKING, HEY, Line(2500, "z", "Robot, when you're free?", 900, "X"), body="quadruped", host=((0, "MOTION_HELD"),)),
            _ep("body/voice", ASKING, Line(1800, "z", "Hey", 400, "X", clear=False), Line(2500, "z", "Robot, when you're free?", 900, "X"),
                people={"y": Y, "z": UNSEEN})],
    }


def swapped(ep: Episode) -> Episode:
    """The same episode seen in a mirror: everybody on the other side. Nothing about it should matter."""
    from dataclasses import replace   # noqa: PLC0415
    return replace(ep, people={k: (r, -b) for k, (r, b) in ep.people.items()})
