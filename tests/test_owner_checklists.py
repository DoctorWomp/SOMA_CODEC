"""G5b Part 0 (D-152): every owner checklist from G5a on names what it tests.

The G5a review found G5a_OWNER_CHECKLIST.md step 1 checked out the build branch, so results could not be
tied to a reviewed commit. A checklist now starts from main: ``git checkout main``, ``git pull`` and
``git rev-parse --short HEAD``, compared with the reviewed SHA it states; it never checks out a build branch.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

GATES = Path(__file__).resolve().parent.parent / "docs" / "gates"
CHECKLISTS = sorted(p for p in GATES.glob("G5*_OWNER_CHECKLIST.md"))


def test_there_are_g5_checklists():
    assert {p.name for p in CHECKLISTS} >= {"G5a_OWNER_CHECKLIST.md", "G5b_OWNER_CHECKLIST.md"}


@pytest.mark.parametrize("path", CHECKLISTS, ids=lambda p: p.name)
def test_a_checklist_starts_from_main_and_states_its_sha(path):
    text = path.read_text(encoding="utf-8")
    head = text[:text.find("## 2.")] if "## 2." in text else text
    for needed in ("git checkout main", "git pull", "git rev-parse --short HEAD"):
        assert needed in head, f"{path.name}: the first step lacks {needed!r}"
    assert re.search(r"\*\*Reviewed SHA:\*\* `[0-9a-f]{7,40}`", text), f"{path.name}: no reviewed SHA"
    assert not re.search(r"git checkout claude/", text), f"{path.name}: checks out a build branch"


@pytest.mark.parametrize("path", CHECKLISTS, ids=lambda p: p.name)
def test_no_placeholders(path):
    text = path.read_text(encoding="utf-8")
    assert not re.search(r"<[A-Z_ ]{3,}>|TODO|TBD|XXX", text), f"{path.name} has a placeholder"
