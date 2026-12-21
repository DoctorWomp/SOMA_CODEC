"""The Sprint 2a Windows review's probes, run as handed over (docs/gates/S2a_review/).

It exits 3 when any of its synthetic verdicts is unexpected (a stop that moved 0.5 m out and back, a move after the
stop, scripted speech in an approved log, D-87 met at 21/209) and 0 when all are as the review expects. On main
3c9a3d8 it reported 4 unexpected verdicts."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_sprint_2a_review_probes_pass():
    probe = ROOT / "docs" / "gates" / "S2a_review" / "S2a_Independent_Probes.py"
    r = subprocess.run([sys.executable, str(probe)], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, f"exit {r.returncode}\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}"


def test_the_sprint_2b_review_probes_pass():
    """docs/gates/S2b_review/S2b_Independent_Probes.py as handed over: an unlisted single word reaching the
    archive, p95 at 6/119, and a default-change flag true for incomplete or loaded batches. On 6976f02 it
    reported 4 unexpected verdicts."""
    probe = ROOT / "docs" / "gates" / "S2b_review" / "S2b_Independent_Probes.py"
    r = subprocess.run([sys.executable, str(probe)], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, f"exit {r.returncode}\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}"


def test_the_sprint_2c_tokenizer_probe_accepts_every_real_name_shape():
    """docs/gates/S2c_review/S2c_Tokenizer_Contract.py as handed over. On 847ff4b every real shape (focal, NPC, with
    the fallback suffix, the longest) was refused. Its ':' separator control is refused on purpose now: a colon is not
    part of a model id, and the revision keeps its '@'."""
    import json
    probe = ROOT / "docs" / "gates" / "S2c_review" / "S2c_Tokenizer_Contract.py"
    r = subprocess.run([sys.executable, str(probe)], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    cases = json.loads(r.stdout)
    for name in ("shipped", "focal", "focal_approx", "npc", "npc_approx", "no_revision", "no_revision_approx",
                 "long", "long_approx"):
        assert cases[name]["accepted"], name


def test_the_s2c2_recheck_edges_now_come_out_as_proposed():
    """docs/gates/S2c2_review/S2c2_Edges.py as handed over (it prints; it has no exit code). On d419b79 a premature
    or unstamped revision passed, a string timestamp and a null revision crashed, ten copies of one line passed, a
    loaded control let a candidate be promoted, and the escort counted two moves 'after' completion."""
    import json
    probe = ROOT / "docs" / "gates" / "S2c2_review" / "S2c2_Edges.py"
    r = subprocess.run([sys.executable, str(probe)], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    out = json.loads(r.stdout)
    # The probe's rows carry no run key and no evidence clock. Since S2c4 (reads_v5) a missing run key is invalid
    # input: INCONCLUSIVE (RUN_KEY_MISSING; the probe prints no reasons), never a PASS. The same defects on keyed rows still FAIL
    # (tests/test_utterance_labels.py::test_reads_are_frozen_between_availability_and_the_deadline and
    # ::test_absence_is_never_restraint).
    for case in ("missing_output", "late", "before_line", "unstamped_revision", "bad_timestamp", "malformed_entry",
                 "positive_control"):
        assert out[case].get("verdict") == "INCONCLUSIVE", (case, out[case])
    assert out["positive_control"]["read_status"] == {"NO_EVIDENCE": 30}
    assert out["one_distinct_line_per_class_repeated"]["verdict"] != "PASS"
    assert out["loaded_control"]["alternative"]["eligible"] is False
    e = out["escort"]
    assert (e["moves_before"], e["moves_crossing"], e["moves_after"], e["moves_unlinked"]) == (1, 1, 1, 0)


def test_the_s2c3_review_probes_now_come_out_as_proposed():
    """docs/gates/S2c3_review/: on 22dc4b2 a reader missing a clear positive passed against an empty or malformed A0,
    59 runs of one script counted as 59 scenes, and the recheck selected the budget experiment by default."""
    import json
    probe = ROOT / "docs" / "gates" / "S2c3_review" / "S2c3_Probe.py"
    r = subprocess.run([sys.executable, str(probe)], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    s = json.loads(r.stdout)["synthetic"]
    assert s["timing"] == {"1001": "PREMATURE", "1100": "READ", "5000": "READ", "5001": "LATE"}
    assert s["complete_control"]["verdict"] == "PASS" and s["weaker_vs_complete"]["verdict"] == "FAIL"
    for case in ("weaker_vs_empty", "weaker_vs_malformed"):
        assert s[case]["verdict"] == "INCONCLUSIVE" and "A0_INCOMPLETE" in s[case]["reasons"], case
    assert s["untagged_repeats"]["verdict"] == "INCONCLUSIVE" and "SCENE_KEY_MISSING" in s["untagged_repeats"]["reasons"]
    sel = ROOT / "docs" / "gates" / "S2c3_review" / "S2c3_Checklist_Selection.py"
    r = subprocess.run([sys.executable, str(sel)], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    picked = json.loads(r.stdout)
    assert picked["mock_default"] == picked["mock_narrow"] == ["check", "old_runs", "recheck_runs", "escort_reread"]


def test_the_s2c4_review_controls_now_come_out_as_proposed():
    """docs/gates/S2c4_review/S2c4_Controls.py as handed over. On a4644da (main after #69 and #70) an A0 computed on
    clocks shifted 100 ms matched the candidate's ids and passed, one missing run key raised TypeError, and a batch
    whose window failed or that had no ratings printed the arm key and exited 0. The handed-over results file keeps
    the before state."""
    import json
    probe = ROOT / "docs" / "gates" / "S2c4_review" / "S2c4_Controls.py"
    r = subprocess.run([sys.executable, str(probe)], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    out = json.loads(r.stdout)
    s = out["scoring"]
    assert (s["perfect"]["verdict"], s["worse"]["verdict"], s["valid_absence"]["verdict"]) == ("PASS", "FAIL", "PASS")
    for case in ("partial", "empty", "late_on_original_clock"):
        assert s[case]["verdict"] == "INCONCLUSIVE" and "A0_INCOMPLETE" in s[case]["reasons"], case
    assert s["same_keys_changed_clock"]["verdict"] == "INCONCLUSIVE"
    assert s["same_keys_changed_clock"]["reasons"] == ["A0_WINDOWS_DIFFER"]
    assert s["mixed_missing_and_present_run"] == "INCONCLUSIVE"
    assert out["mock_blind_complete"] == {"return_code": 0, "windows": 2, "names_before_last_close": False,
                                          "names_at_exit": True}
    for case in ("mock_blind_viewer_error", "mock_blind_unrated"):
        assert out[case]["return_code"] == 1 and out[case]["windows"] == 2, case
        assert not out[case]["names_before_last_close"] and not out[case]["names_at_exit"], case
    assert out["mock_budget_default"] == [] and out["mock_budget_named"] == ["budget"]


def test_the_s2c5_review_controls_now_come_out_as_proposed():
    """docs/gates/S2c5_review/S2c5_Controls.py as handed over: on #71's first head a changed A0 summary let a weaker
    reader pass, a removed one and a missing event id raised KeyError, and --skip changed a revealed batch. Its
    expected output after the fix is the reviewer's S2c5_patch_results.json."""
    import json
    folder = ROOT / "docs" / "gates" / "S2c5_review"
    r = subprocess.run([sys.executable, str(folder / "S2c5_Controls.py")], cwd=ROOT, capture_output=True, text=True,
                       timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    expected = json.loads((folder / "S2c5_patch_results.json").read_text(encoding="utf-8-sig"))
    assert json.loads(r.stdout) == expected


def test_the_s2c6_review_edges_now_come_out_as_proposed():
    """docs/gates/S2c6_review/S2c6_Edges.py as handed over: on main 52cc8e7 a firing-tick record passed with only
    arming-era packets or a displaced next packet, model text reached the P3 diagnostic, and ids that are not
    scalars raised TypeError."""
    import json
    folder = ROOT / "docs" / "gates" / "S2c6_review"
    r = subprocess.run([sys.executable, str(folder / "S2c6_Edges.py")], cwd=ROOT, capture_output=True, text=True,
                       timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    out = json.loads(r.stdout)
    assert out == json.loads((folder / "S2c6_edges_fixed.json").read_text(encoding="utf-8"))
    assert out["cue"]["six_offsets"] == ["PASS"] * 6 and out["cue"]["contradictory_next_pose_5m"] == "FAIL"
    assert out["cue"]["only_old_packets"] == "INCONCLUSIVE"
    assert not out["diagnostic"]["malformed_output_has_canary"]
    assert set(out["scorer"].values()) == {"INCONCLUSIVE"}


def test_the_s2c7_review_extra_cases_now_come_out_as_proposed():
    """docs/gates/S2c7_review/S2c7_Extra.py as handed over: on #74's head 344ecea a missing run with a list or mapping
    event id crashed the scorer, list-wrapped scenes passed, and a list or mapping action crashed the diagnostic. Its
    expected output is the reviewer's S2c7_after.json (the cue's 150 ms bracket unchanged)."""
    import json
    folder = ROOT / "docs" / "gates" / "S2c7_review"
    r = subprocess.run([sys.executable, str(folder / "S2c7_Extra.py")], cwd=ROOT, capture_output=True, text=True,
                       timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    assert json.loads(r.stdout) == json.loads((folder / "S2c7_after.json").read_text(encoding="utf-8-sig"))
