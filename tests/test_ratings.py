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


def _batch(tmp_path, monkeypatch, codes, names=("s2c_budget_01_budget_200", "s2c_budget_02_budget_90")):
    """rate_batch with a fake viewer: each window's exit code comes from ``codes`` in turn; a window that exits 0 rates
    every line of its run unless ``rate_on_close`` is False (``_run_batch``). Returns (module, runs, rated, outputs seen
    before each window, codes)."""
    import subprocess
    import sys
    sys.path.insert(0, str(REPO / "tools"))
    import rate_batch   # noqa: PLC0415

    runs = []
    for name in names:
        d = tmp_path / name
        d.mkdir(parents=True, exist_ok=True)
        runs.append(d)
    return rate_batch, runs, {}, [], list(codes)


def _run_batch(rate_batch, runs, rated, seen, codes, capsys, monkeypatch, argv=(), rate_on_close=True):
    import subprocess

    def fake_run(cmd, **kw):
        seen.append(capsys.readouterr().out)
        code = codes.pop(0)
        if code == 0 and rate_on_close:
            rated[cmd[2]] = 2
        return subprocess.CompletedProcess(cmd, code)
    monkeypatch.setattr(rate_batch.subprocess, "run", fake_run)
    monkeypatch.setattr(rate_batch, "shares", lambda run, rater: {
        "rated": rated.get(str(run), 0), "lines": 2, "up": rated.get(str(run), 0), "down": 0, "unsure": 0})
    code = rate_batch.main([str(r) for r in runs] + ["--seed", "1", *argv])
    return code, capsys.readouterr().out


def test_rate_batch_gives_the_key_only_after_every_window_closed(tmp_path, monkeypatch, capsys):
    """The S2c3 review: the folder (so the arm) was printed after each window closed, before the next was rated."""
    rb, runs, rated, seen, codes = _batch(tmp_path, monkeypatch, [0, 0])
    code, tail = _run_batch(rb, runs, rated, seen, codes, capsys, monkeypatch)
    assert code == 0 and len(seen) == 2
    assert not any("budget_" in out for out in seen)            # no arm before the last window closed
    assert tail.index("Key (the batch is locked)") < tail.index("budget_")


def test_a_failed_or_unrated_batch_withholds_the_key_and_a_retry_keeps_the_order(tmp_path, monkeypatch, capsys):
    """The S2c4 review: a window that exited 1, and a batch with no ratings, both printed the key and exited 0."""
    rb, runs, rated, seen, codes = _batch(tmp_path, monkeypatch, [1, 0])
    code, out = _run_batch(rb, runs, rated, seen, codes, capsys, monkeypatch)
    assert code == 1 and "INCOMPLETE" in out and "VIEWER_FAILED" in out
    assert "budget_" not in out and "compare_runs" not in out and "Key" not in out
    assert "lines without a rating: 2; runs skipped: 0" in out
    order = json.loads(next(tmp_path.glob(".rate_batch_*.json")).read_text(encoding="utf-8"))["order"]
    # The retry (a different seed is ignored) reopens only the unfinished run, under its first label.
    seen.clear()
    codes += [0]
    import subprocess
    opened = []

    def fake_run(cmd, **kw):
        opened.append((cmd[2], cmd[cmd.index("--blind") + 1]))
        rated[cmd[2]] = 2
        return subprocess.CompletedProcess(cmd, 0)
    monkeypatch.setattr(rb.subprocess, "run", fake_run)
    assert rb.main([str(r) for r in runs] + ["--seed", "99"]) == 0
    out = capsys.readouterr().out
    assert len(opened) == 1 and opened[0][1] == f"run {order.index(opened[0][0]) + 1} of 2"
    assert "Key (the batch is locked)" in out
    # No ratings at all: incomplete, with each run's missing lines.
    rb, runs, rated, seen, codes = _batch(tmp_path / "b", monkeypatch, [0, 0])
    code, out = _run_batch(rb, runs, rated, seen, codes, capsys, monkeypatch, rate_on_close=False)
    assert code == 1 and "budget_" not in out and "lines without a rating: 4; runs skipped: 0" in out


def test_an_explicit_skip_finishes_a_batch_and_is_counted_apart(tmp_path, monkeypatch, capsys):
    rb, runs, rated, seen, codes = _batch(tmp_path, monkeypatch, [0, 1])
    code, _ = _run_batch(rb, runs, rated, seen, codes, capsys, monkeypatch)
    assert code == 1
    order = json.loads(next(tmp_path.glob(".rate_batch_*.json")).read_text(encoding="utf-8"))["order"]
    failed = next(i for i, p in enumerate(order, 1) if p not in rated)
    code, out = _run_batch(rb, runs, rated, seen, [], capsys, monkeypatch, argv=("--skip", str(failed)))
    assert code == 0 and "runs skipped: 1" in out and "; skipped" in out
    assert rb.main([str(runs[0]), "--skip", "1"]) == 2       # --skip needs a started batch


def test_no_skip_once_the_key_was_shown(tmp_path, monkeypatch, capsys):
    """The S2c5 review: a finished, revealed batch accepted --skip 1, exited 0 and changed its saved skips."""
    rb, runs, rated, seen, codes = _batch(tmp_path, monkeypatch, [0, 0])
    code, _ = _run_batch(rb, runs, rated, seen, codes, capsys, monkeypatch)
    assert code == 0
    path = rb.batch_file(runs, "owner")
    before = path.read_bytes()
    code, out = _run_batch(rb, runs, rated, seen, [], capsys, monkeypatch, argv=("--skip", "1"))
    assert code == 2 and path.read_bytes() == before and "Key (" not in out
