"""`latest` names the newest run folder (owner's checklists, 2026-11-25: placeholders such as
runs\\<the run folder> were typed literally, twice)."""

from __future__ import annotations

import os

import pytest

from range_service.eval.run_paths import RunPathError, resolve_run
from tools import recipe


def _run(root, name, mtime):
    d = root / name
    d.mkdir(parents=True)
    m = d / "run_manifest.json"
    m.write_text("{}", encoding="utf-8")
    os.utime(m, (mtime, mtime))
    return d


def test_latest_is_the_newest_run_folder(tmp_path):
    _run(tmp_path, "sb04_a", 1000)
    newest = _run(tmp_path, "sb04_b", 3000)
    _run(tmp_path, "sb04_c", 2000)
    (tmp_path / "not_a_run").mkdir()
    assert resolve_run("latest", tmp_path) == newest.resolve()
    assert resolve_run("LATEST", tmp_path) == newest.resolve()


def test_a_path_is_made_absolute_and_a_missing_one_explains_itself(tmp_path, monkeypatch):
    d = _run(tmp_path, "sb04_a", 1000)
    monkeypatch.chdir(tmp_path)
    assert resolve_run("sb04_a") == d.resolve()
    with pytest.raises(RunPathError, match="as printed after 'Run folder:'"):
        resolve_run("runs/<the run folder>")
    with pytest.raises(RunPathError, match="no run folder"):
        resolve_run("latest", tmp_path / "empty")


def test_recipe_show_names_the_known_recipes_instead_of_a_traceback(capsys):
    assert recipe.main(["show", "no_such_recipe"]) == 2
    out = capsys.readouterr().out
    assert "no recipe 'no_such_recipe'" in out and "sign_booth_c" in out


def test_tape_capture_latest_is_the_newest_run_a_person_drove_that_avatar_in(tmp_path, monkeypatch):
    """Owner's G4c-2 checklist (2026-12-02): "tape.py capture runs\\<the step 4 run folder>" was typed
    literally, and plain "latest" would have been the Director run made after it. For capture,
    "latest" is the newest run whose manifest says a person drove that avatar."""
    import json

    from range_service.eval.run_paths import latest_participant_run

    person = _run(tmp_path, "sb12_person", 1000)
    (person / "run_manifest.json").write_text(json.dumps({"participant": {"avatar_id": "visitor_x"}}), encoding="utf-8")
    os.utime(person / "run_manifest.json", (1000, 1000))
    _run(tmp_path, "sb04_director_after", 3000)                  # newer, but nobody drove visitor_x
    assert latest_participant_run("visitor_x", tmp_path) == person.resolve()
    with pytest.raises(RunPathError, match="visitor_y"):
        latest_participant_run("visitor_y", tmp_path)


def test_latest_minus_n_counts_back_from_the_newest(tmp_path):
    """Owner's G4c-2 checklist (2026-12-02): "rate_batch.py runs\\<run A> runs\\<run B>" and the same
    for compare_runs.py were typed literally; two runs are now "latest-1 latest"."""
    oldest = _run(tmp_path, "sb04_a", 1000)
    middle = _run(tmp_path, "sb04_b", 2000)
    newest = _run(tmp_path, "sb04_c", 3000)
    assert resolve_run("latest-0", tmp_path) == newest.resolve()
    assert resolve_run("latest-1", tmp_path) == middle.resolve()
    assert resolve_run("Latest - 2", tmp_path) == oldest.resolve()
    with pytest.raises(RunPathError, match="only 3 run folders"):
        resolve_run("latest-3", tmp_path)


def test_compare_runs_explains_a_placeholder_instead_of_a_traceback(tmp_path, monkeypatch, capsys):
    from tools import compare_runs

    monkeypatch.chdir(tmp_path)
    assert compare_runs.main(["runs\\<run A>", "runs\\<run B>"]) == 2
    out = capsys.readouterr().out
    assert out.startswith("FAIL") and "latest-1" in out
    _run(tmp_path, "unfinished", 1000)                              # a manifest but no summary.json
    assert compare_runs.main(["unfinished"]) == 2
    assert "no summary.json" in capsys.readouterr().out
