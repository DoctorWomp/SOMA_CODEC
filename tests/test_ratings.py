"""G4c-2 Part C, after-run ratings (D-129; HORIZON_BUILD_STRATEGY §10 A4, HS-15). No Godot: the file,
its contract, the shares, the blind order, and that no agent can read ratings. The rating UI itself
is checked by tools/godot_check.py (a replay rated from a key script; the journal unchanged)."""

from __future__ import annotations

import json
from pathlib import Path

from range_service import contracts
from range_service.eval.ratings import read, shares

REPO = Path(__file__).resolve().parents[1]


def _rating(line_id, rating, reason=None, rater="owner", t=1000):
    return {"schema_version": "1.0", "rater": rater, "run_id": "r1", "line_id": line_id, "t_ms": t, "rating": rating,
            "reason": reason, "rated_at": "2026-12-02T18:00:00Z"}


def _run(tmp_path, rows, robot_lines=4):
    journal = [{"kind": "SPEECH_EMITTED", "sim_time_ms": i, "payload": {"avatar_id": "robot_r", "text": "x"}}
               for i in range(robot_lines)]
    (tmp_path / "journal.jsonl").write_text("".join(json.dumps(e) + "\n" for e in journal), encoding="utf-8")
    (tmp_path / "ratings.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows) + "not json\n", encoding="utf-8")
    return tmp_path


def test_the_newest_rating_of_a_line_counts_and_shares_name_the_number_rated(tmp_path):
    run = _run(tmp_path, [_rating("evt_1", "DOWN"), _rating("evt_1", "DOWN", "WRONG_PERSON"), _rating("evt_2", "UP"),
                          _rating("evt_3", "UNSURE"), _rating("evt_3", "UP", rater="guest"),
                          _rating("evt_4", "UP", "TOO_EARLY")])          # a reason on 👍: refused by the contract
    ratings, problems = read(run)
    assert ratings[("owner", "evt_1")]["reason"] == "WRONG_PERSON"
    assert len(problems) == 2                                           # the bad JSON line and the reason on 👍
    s = shares(run, "owner")
    assert (s["rated"], s["lines"], s["up"], s["down"], s["unsure"]) == (3, 4, 1, 1, 1)
    assert s["shares"] == {"UP": 0.333, "DOWN": 0.333, "UNSURE": 0.333} and s["reasons"] == {"WRONG_PERSON": 1}
    assert shares(run)["rated"] == 4 and shares(run)["raters"] == ["guest", "owner"]
    for r in (_rating("evt_1", "DOWN", "TOO_MUCH"), _rating("evt_2", "UNSURE")):
        assert contracts.problems("rating", r) == []


def test_compare_runs_reports_the_shares(tmp_path):
    import sys
    sys.path.insert(0, str(REPO / "tools"))
    import compare_runs   # noqa: PLC0415

    run = _run(tmp_path, [_rating("evt_1", "UP"), _rating("evt_2", "DOWN", "TOO_LATE")])
    assert compare_runs._ratings(run) == "50% / 50% / 0% (2 of 4)"
    assert compare_runs._reasons(run) == "too late 1"


def test_rate_batch_shuffles_and_a_seed_repeats_the_order():
    import sys
    sys.path.insert(0, str(REPO / "tools"))
    import rate_batch   # noqa: PLC0415

    runs = [Path(f"/runs/arm_{a}_{i}") for a in "AB" for i in range(4)]
    assert rate_batch.order(runs, 3) == rate_batch.order(runs, 3) != runs
    assert sorted(rate_batch.order(runs, 3)) == sorted(runs)


def test_no_agent_module_reads_ratings():
    import re

    word = re.compile(r"\bratings?\b", re.IGNORECASE)
    for folder in ("agents", "link", "horizon", "comms"):
        for path in (REPO / "range_service" / folder).rglob("*.py"):
            assert not word.search(path.read_text(encoding="utf-8")), path


def test_rate_batch_gives_the_key_only_after_every_window_closed(tmp_path, monkeypatch, capsys):
    """The S2c3 review: the folder (so the arm) was printed after each window closed, before the next was rated."""
    import subprocess
    import sys
    sys.path.insert(0, str(REPO / "tools"))
    import rate_batch   # noqa: PLC0415

    runs = []
    for name in ("s2c_budget_01_budget_200", "s2c_budget_02_budget_90"):
        d = tmp_path / name
        d.mkdir()
        runs.append(d)
    seen_before_close = []

    def fake_run(cmd, **kw):
        seen_before_close.append(capsys.readouterr().out)
        return subprocess.CompletedProcess(cmd, 0)
    monkeypatch.setattr(rate_batch.subprocess, "run", fake_run)
    monkeypatch.setattr(rate_batch, "shares", lambda run, rater: {"rated": 0, "lines": 0, "up": 0, "down": 0, "unsure": 0})
    assert rate_batch.main([str(r) for r in runs] + ["--seed", "1"]) == 0
    tail = capsys.readouterr().out
    assert not any("budget_" in out for out in seen_before_close)            # no arm before the last window closed
    assert tail.index("Key (the batch is locked)") < tail.index("budget_")
