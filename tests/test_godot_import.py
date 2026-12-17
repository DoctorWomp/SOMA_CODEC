"""G5b Part 0 (D-150): a run imports the Godot project first when a class_name script is new.

The owner's three December 6 timing runs failed before world creation with an undeclared
``HonestSenses``: G5a had added that class, and run_scenario.py / ab_runs.py launched Godot without an
import. These tests use a fresh class in a scratch project, with the real engine where it is installed.
"""

from __future__ import annotations

import asyncio
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from range_service.eval import godot_import as gi
from range_service.eval.runner import RunError, RunOptions, run_scenario
from tools.godot_check import find_godot

PROJECT = """config_version=5

[application]
config/name="import_probe"
"""
USER = """extends SceneTree

func _initialize() -> void:
\tprint("PROBE ", FreshProbeClass.answer())
\tquit(0)
"""
FRESH = """class_name FreshProbeClass
extends RefCounted

static func answer() -> int:
\treturn 42
"""


def _project(tmp_path: Path) -> Path:
    p = tmp_path / "proj"
    p.mkdir()
    (p / "project.godot").write_text(PROJECT, encoding="utf-8")
    (p / "old.gd").write_text("class_name OldProbeClass\nextends RefCounted\n", encoding="utf-8")
    return p


def _cache(p: Path, classes: dict[str, str]) -> None:
    (p / ".godot").mkdir(exist_ok=True)
    body = ", ".join('{\n"base": &"RefCounted",\n"class": &"%s",\n"icon": "",\n"path": "res://%s"\n}' % (c, path)
                     for c, path in classes.items())
    (p / gi.CACHE).write_text(f"list=[{body}]\n", encoding="utf-8")


def test_a_new_class_name_script_makes_the_cache_stale(tmp_path):
    p = _project(tmp_path)
    assert gi.import_state(p) == (False, "the project was never imported (no class cache)")
    _cache(p, {"OldProbeClass": "old.gd"})
    assert gi.import_state(p)[0] is True
    (p / "fresh.gd").write_text(FRESH, encoding="utf-8")
    fresh, reason = gi.import_state(p)
    assert not fresh and "FreshProbeClass" in reason
    (p / "fresh.gd").unlink()
    (p / "old.gd").unlink()
    fresh, reason = gi.import_state(p)
    assert not fresh and "gone: OldProbeClass" in reason


def test_a_moved_class_is_stale(tmp_path):
    p = _project(tmp_path)
    _cache(p, {"OldProbeClass": "elsewhere/old.gd"})
    assert gi.import_state(p)[0] is False


def test_the_real_project_cache_is_read(tmp_path):
    classes = gi.declared_classes(Path(__file__).resolve().parent.parent / "godot_app")
    assert classes["HonestSenses"].endswith("honest_senses.gd")


@pytest.mark.skipif(sys.platform == "win32", reason="a POSIX shell script stands in for Godot")
def test_a_failed_import_raises_a_clear_message(tmp_path):
    p = _project(tmp_path)
    fake = tmp_path / "fake_godot"
    fake.write_text("#!/bin/sh\necho 'ERROR: boom'\nexit 1\n", encoding="utf-8")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    with pytest.raises(gi.ImportProblem) as err:
        gi.ensure_imported(str(fake), p)
    msg = str(err.value)
    assert "needs an import" in msg and "tools/godot_check.py" in msg and "exited 1" in msg


def test_nothing_is_imported_when_the_cache_is_fresh(tmp_path):
    p = _project(tmp_path)
    _cache(p, {"OldProbeClass": "old.gd"})
    assert gi.ensure_imported(str(tmp_path / "no_such_godot"), p) == "fresh"


def test_a_run_stops_before_godot_when_the_import_fails(monkeypatch):
    def boom(godot, project, timeout_s=600):
        raise gi.ImportProblem("the Godot project needs an import (test)")
    monkeypatch.setattr(gi, "ensure_imported", boom)
    with pytest.raises(RunError, match="needs an import"):
        asyncio.run(run_scenario(RunOptions("SB04_POLITE_BID", "godot")))


@pytest.mark.skipif(find_godot() is None, reason="Godot not installed (tools/install_godot.py)")
def test_a_freshly_added_class_runs_after_ensure_imported(tmp_path):
    godot = find_godot()
    p = _project(tmp_path)
    assert gi.ensure_imported(godot, p).startswith("imported")        # first import
    (p / "fresh.gd").write_text(FRESH, encoding="utf-8")
    (p / "user.gd").write_text(USER, encoding="utf-8")

    def run() -> str:
        proc = subprocess.run([godot, "--headless", "--path", str(p), "--script", "res://user.gd"],
                              capture_output=True, text=True, timeout=120, env=dict(os.environ))
        return (proc.stdout or "") + (proc.stderr or "")
    before = run()
    assert "PROBE 42" not in before                                  # the failure the owner's runs hit
    assert gi.import_state(p)[0] is False
    assert gi.ensure_imported(godot, p).startswith("imported: not in the class cache: FreshProbeClass")
    assert "PROBE 42" in run()
    assert gi.ensure_imported(godot, p) == "fresh"
