"""tools/review_run.py (G5 sprint 2a, S2-8): a checklist the reviewer runs, with machine-readable results.

Each item's command here is a tiny Python one-liner that writes a run folder's summary.json (and prompts), so
every status can be produced without Godot or a model: PASS, FAIL, INCONCLUSIVE, BLOCKED, NOT RUN, and a
timing result marked PROVISIONAL when run under GPU load."""

from __future__ import annotations

import json
import os
import sys
import zipfile
from pathlib import Path

import pytest

from tools import review_run as rr

ROOT = Path(__file__).resolve().parents[1]


def _writer(summary: dict, prompts: list[str] | None = None, code: int = 0) -> list[str]:
    """A command that writes {run_dir}/summary.json (and prompts) and exits with ``code``."""
    body = ("import json,os,sys;d=sys.argv[1];os.makedirs(d+'/sidecar',exist_ok=True);"
            f"open(d+'/summary.json','w').write({json.dumps(json.dumps(summary))});"
            f"open(d+'/sidecar/prompts.jsonl','w').write({json.dumps(''.join(json.dumps({'decision_id': f'dec_robot_r_{i:06d}', 'prompt': p}) + chr(10) for i, p in enumerate(prompts or [])))});"
            f"sys.exit({code})")
    return ["{python}", "-c", body, "{run_dir}"]


GOOD = {"integrity": {"valid": True, "agents": {"robot_r": {"packet_age_ms": {"p95": 4.2}}}},
        "participant": {"stimuli": {"valid": True, "scenario": {"status": "PASS"}}, "reveal": {"line": "secret words"}},
        "who": "anon_abcd1234 said hello"}


def _checklist(items: list[dict], pre: dict | None = None) -> dict:
    return {"checklist_id": "T_REVIEW", "title": "Test checklist", "reviewed_sha": "0000000",
            "preconditions": pre or {"always": {"kind": "git_clean"}}, "items": items}


@pytest.fixture
def clean(monkeypatch):
    real = rr.check_precondition

    def fake(name, p, allow_load, cache):
        if p["kind"] == "git_clean":
            return {"ok": True, "why": "", "load": False}
        return real(name, p, allow_load, cache)
    monkeypatch.setattr(rr, "check_precondition", fake)
    return fake


def test_a_checklist_is_validated_on_load():
    assert rr.validate({"checklist_id": "x y", "title": "t", "items": []})
    assert rr.validate(_checklist([{"id": "a", "kind": "AUTO", "title": "t", "command": ["x"]}]))   # no accept
    assert rr.validate(_checklist([{"id": "a", "kind": "AUTO", "title": "t", "command": ["x"], "accept": [{"exit": 0}],
                                    "requires": ["nope"]}]))
    assert not rr.validate(_checklist([{"id": "a", "kind": "AUTO", "title": "t", "command": ["x"], "accept": [{"exit": 0}]},
                                       {"id": "b", "kind": "OWNER", "title": "look"}]))


def test_every_status_and_the_package(tmp_path, clean, monkeypatch):
    monkeypatch.setattr(rr, "REPO", tmp_path)
    (tmp_path / "runs").mkdir()
    items = [
        {"id": "good", "kind": "AUTO", "title": "a valid run", "run": True, "command": _writer(GOOD, ["Sorry, wait, I'm over here"]),
         "accept": [{"exit": 0}, {"path": "integrity.valid", "eq": True}, {"prompts_with": "over here", "agent": "robot_r", "eq": 1}],
         "report": ["integrity.agents.robot_r.packet_age_ms.p95"]},
        {"id": "bad", "kind": "AUTO", "title": "an invalid run", "run": True,
         "command": _writer({**GOOD, "integrity": {"valid": False}}), "accept": [{"path": "integrity.valid", "eq": True}]},
        {"id": "no_moment", "kind": "AUTO", "title": "the stimulus never came", "run": True,
         "command": _writer({**GOOD, "participant": {"stimuli": {"valid": False, "scenario": {"status": "INCONCLUSIVE"}}}}),
         "accept": [{"path": "participant.stimuli.scenario.status", "eq": "PASS"}],
         "inconclusive_if": [{"path": "participant.stimuli.scenario.status", "eq": "INCONCLUSIVE"}]},
        {"id": "skipped", "kind": "AUTO", "title": "left out", "command": ["{python}", "-c", "pass"], "accept": [{"exit": 0}]},
        {"id": "look", "kind": "OWNER", "title": "the viewer at 1080p", "look_for": "the age label is whole"},
    ]
    out, doc = rr.run_checklist(_checklist(items), ["good", "bad", "no_moment"], False, tmp_path / "review", stamp="s1")
    st = {r["id"]: r["status"] for r in doc["items"]}
    assert st == {"good": "PASS", "bad": "FAIL", "no_moment": "INCONCLUSIVE", "skipped": "NOT RUN", "look": "NOT RUN"}
    good = next(r for r in doc["items"] if r["id"] == "good")
    assert good["report"] == {"integrity.agents.robot_r.packet_age_ms.p95": 4.2}
    assert {c["criterion"]: c["value"] for c in good["checks"]}["robot_r prompts with the cue eq 1"] == 1
    # Nothing private in the package: the words, the reveal line and the track id are gone.
    with zipfile.ZipFile(out / "review_package.zip") as z:
        names = z.namelist()
        text = "".join(z.read(n).decode("utf-8", "replace") for n in names)
    assert "results.json" in names and "REVIEW.md" in names
    # The S2b Windows review: the run's summary stays local; only the fields the checklist names leave.
    assert not any(n.endswith("facts.json") for n in names) and (out / "local" / "good.facts.json").is_file()
    assert "anon_abcd1234" not in text and "secret words" not in text and "over here" not in text.lower()
    assert not any("prompts" in n for n in names)
    assert json.loads((out / "results.json").read_text(encoding="utf-8"))["counts"]["PASS"] == 1


def test_a_failed_precondition_blocks_and_load_makes_timing_provisional(tmp_path, clean, monkeypatch):
    monkeypatch.setattr(rr, "REPO", tmp_path)
    (tmp_path / "runs").mkdir()
    monkeypatch.setattr(rr, "gpu_baseline_mib", lambda: (2962, None))
    pre = {"always": {"kind": "git_clean"}, "gpu": {"kind": "gpu_baseline", "max_mib": 1024}}
    items = [{"id": "timing", "kind": "AUTO", "title": "a timing batch", "timing": True, "requires": ["gpu"],
              "command": ["{python}", "-c", "pass"], "accept": [{"exit": 0}]},
             {"id": "functional", "kind": "AUTO", "title": "integrity", "requires": ["gpu"],
              "command": ["{python}", "-c", "pass"], "accept": [{"exit": 0}]}]
    _, blocked = rr.run_checklist(_checklist(items, pre), None, False, tmp_path / "review", stamp="s2")
    assert [r["status"] for r in blocked["items"]] == ["BLOCKED", "BLOCKED"]
    assert "2962 MiB > 1024" in blocked["items"][0]["reason"]
    _, loaded = rr.run_checklist(_checklist(items, pre), None, True, tmp_path / "review", stamp="s3")
    timing, functional = loaded["items"]
    assert timing["status"] == "PASS" and timing["provisional"] and "2962" in timing["provisional_reason"]
    assert functional["status"] == "PASS" and "provisional" not in functional


def test_the_privacy_filter_refuses_private_files_and_track_ids(tmp_path):
    """Only the allowlist is packed: a prompts file or a text note is never packable; a packable JSON with a
    track id, or free text, is refused."""
    (tmp_path / "evidence" / "x").mkdir(parents=True)
    (tmp_path / "evidence" / "prompts.jsonl").write_text("{}", encoding="utf-8")
    (tmp_path / "evidence" / "x" / "note.txt").write_text("seen anon_zz99zz99", encoding="utf-8")
    (tmp_path / "evidence" / "x" / "ok.json").write_text('{"p95": 3}', encoding="utf-8")
    assert not rr.packable(Path("evidence/prompts.jsonl")) and not rr.packable(Path("evidence/x/note.txt"))
    assert rr.privacy_problems(tmp_path) == []
    (tmp_path / "evidence" / "x" / "bad.json").write_text('{"who": "anon_zz99zz99", "line": 1, "s": "two words"}',
                                                          encoding="utf-8")
    problems = rr.privacy_problems(tmp_path)
    assert any("track id" in p for p in problems) and any("free text" in p for p in problems)


@pytest.mark.parametrize("name", ["G5_S2A_CHECKLIST.yaml", "G5_S2B_CHECKLIST.yaml", "G5_S2C_CHECKLIST.yaml",
                                  "G5_S2C2_RECHECK.yaml", "G5_S2C3_RECHECK.yaml", "G5_S2C_BUDGET.yaml",
                                  "G5_S2C4_RECHECK.yaml", "G5_S2C5_RECHECK.yaml", "G5_S2C6_RECHECK.yaml", "G5_S2C7_RECHECK.yaml", "G5_S2_4_RECHECK.yaml", "S2D_V1_RECHECK.yaml", "S2D2_V2_RECHECK.yaml", "S2D2_REPAIR_RECHECK.yaml",
                                  "G5_SPEECH0_RECHECK.yaml"])
def test_the_sprint_2_checklists_are_valid(name):
    path = Path(rr.REPO) / "docs" / "gates" / name
    data = rr.load_checklist(path)
    ids = [it["id"] for it in data["items"]]
    assert len(ids) == len(set(ids)) and any(it["kind"] == "OWNER" for it in data["items"])


def test_an_item_folder_named_after_horizon_is_not_private_but_horizon_files_are():
    assert not rr.private_file(Path("evidence/horizon_cost/log_tail.txt"))
    assert rr.private_file(Path("run/horizon/cuts.jsonl")) and rr.private_file(Path("evidence/x/prompts.jsonl"))
    assert rr.private_file(Path("run/sidecar/agent_memory.json"))


def test_llama_ready_says_why_it_cannot_run_here(monkeypatch):
    import tools.install_llama as il
    monkeypatch.setattr(il, "installed_binary", lambda: None)
    assert "llama-server" in rr.llama_missing(["F3"])


# ---------- The Sprint 2a Windows review: only typed values leave (canaries) ----------

CANARY = "CANARYPHRASE"


def test_no_free_text_leaves_in_the_package(tmp_path, clean, monkeypatch):
    """The review found 11 scripted lines and the user's Windows path in a package that passed the old filter.
    Canaries in a nested summary field, stdout, stderr, a collected Markdown file and a local path: none may reach
    the zip; counts, codes and the criteria's typed values still do."""
    monkeypatch.setattr(rr, "REPO", tmp_path)
    (tmp_path / "runs").mkdir()
    (tmp_path / "results").mkdir()
    (tmp_path / "results" / "table.md").write_text(f"| a | {CANARY} in a table |", encoding="utf-8")
    (tmp_path / "results" / "verdict.json").write_text(json.dumps({"verdict": "NOT_MET", "note": f"{CANARY} words",
                                                                    "share": 0.16}), encoding="utf-8")
    summary = {"integrity": {"valid": True},
               "participant": {"stimuli": {"checks": [{"op": "say", "what": f"Sorry, {CANARY} over here", "status": "PASS"}]}},
               "run_dir": "C:\\Users\\someone\\SOMA_CODEC\\runs\\x", "where": "/home/someone/runs/x", "n": 3}
    body = ("import json,os,sys;d=sys.argv[1];os.makedirs(d,exist_ok=True);"
            f"open(d+'/summary.json','w').write({json.dumps(json.dumps(summary))});"
            f"print('SPEECH_EMITTED {CANARY}');print('{CANARY} err',file=sys.stderr)")
    items = [{"id": "run1", "kind": "AUTO", "title": "a run", "run": True, "command": ["{python}", "-c", body, "{run_dir}"],
              "accept": [{"path": "integrity.valid", "eq": True}, {"path": "participant.stimuli.checks", "exists": True}],
              "report": ["participant.stimuli.checks", "n", "run_dir"], "collect": ["results/*"]}]
    out, doc = rr.run_checklist(_checklist(items), None, False, tmp_path / "review", stamp="c1")
    assert doc["items"][0]["status"] == "PASS"
    with zipfile.ZipFile(out / "review_package.zip") as z:
        text = "".join(z.read(n).decode("utf-8", "replace") for n in z.namelist())
        names = z.namelist()
    assert CANARY not in text and "someone" not in text and "Users" not in text
    assert not any(n.endswith((".md", ".txt", ".log")) and n != "REVIEW.md" for n in names)
    facts = json.loads((out / "local" / "run1.facts.json").read_text(encoding="utf-8"))
    assert facts["n"] == 3 and facts["integrity"]["valid"] is True
    assert json.loads(z_read(out, "evidence/run1/verdict.json"))["verdict"] == "NOT_MET"
    # The raw log stays local, next to the package, never in it.
    assert CANARY in (out / "local" / "run1.log").read_text(encoding="utf-8")


def z_read(out, name):
    with zipfile.ZipFile(out / "review_package.zip") as z:
        return z.read(name).decode("utf-8")


def test_the_final_archive_is_audited_and_refused_on_a_leak(tmp_path):
    (tmp_path / "evidence" / "a").mkdir(parents=True)
    (tmp_path / "results.json").write_text('{"ok": true}', encoding="utf-8")
    (tmp_path / "evidence" / "a" / "facts.json").write_text('{"where": "C:\\\\Users\\\\x\\\\run"}', encoding="utf-8")
    assert rr.privacy_problems(tmp_path) and rr.pack_audited(tmp_path) is None
    assert not (tmp_path / "review_package.zip").exists()


def test_a_timing_item_reports_its_verdict_beside_its_execution(tmp_path, clean, monkeypatch):
    """The Sprint 2a Windows review: the timing item's PASS meant the batch ran while D-87 was NOT MET; the
    verdict is now reported from the batch's typed record, beside the execution status."""
    monkeypatch.setattr(rr, "REPO", tmp_path)
    (tmp_path / "runs").mkdir()
    (tmp_path / "results").mkdir()
    rec = {"arms": {"default": {"performance": {"verdict": "NOT MET (more than 5% timed out: p95 censored at the deadline)",
                                                "verdict_code": "NOT_MET_CENSORED", "fallback_decisions": 13,
                                                "eligible_decisions": 79}}}}
    (tmp_path / "results" / "b.json").write_text(json.dumps(rec), encoding="utf-8")
    items = [{"id": "timing", "kind": "AUTO", "title": "batch", "timing": True, "command": ["{python}", "-c", "pass"],
              "accept": [{"exit": 0}], "report_from": "results/b.json",
              "report": ["arms.default.performance.verdict", "arms.default.performance.verdict_code",
                         "arms.default.performance.fallback_decisions"]}]
    _, doc = rr.run_checklist(_checklist(items), None, False, tmp_path / "review", stamp="t1")
    row = doc["items"][0]
    assert row["status"] == "PASS" and "batch ran" in row["meaning"]
    assert row["report"]["arms.default.performance.fallback_decisions"] == 13
    assert row["report"]["arms.default.performance.verdict"] == "<withheld>"   # free text never leaves ...
    assert row["report"]["arms.default.performance.verdict_code"] == "NOT_MET_CENSORED"   # ... the code does


# ---------- The S2b Windows review: explicit fields and enumerated values ----------

def test_a_single_unfamiliar_word_does_not_leave(tmp_path):
    """The companion probe: {'debug_note': 'CANARY_SPEECH'} passed the token check. Strings now leave only when
    they are enumerated codes, cast ids or a resolution; the final archive is inspected, not just the filter."""
    assert rr.typed({"debug_note": "CANARY_SPEECH", "status": "PASS", "who": "robot_r", "res": "1920x1080",
                     "ev": "ESCORT_END:ARRIVED", "n": 3, "share": 0.05, "ok": None}) == {
        "debug_note": rr.WITHHELD, "status": "PASS", "who": "robot_r", "res": "1920x1080",
        "ev": "ESCORT_END:ARRIVED", "n": 3, "share": 0.05, "ok": None}
    for word in ("hello", "Heron", "CANARY", "over_here", "ESCORT", "anon_abcd1234"):
        assert rr.typed(word) == rr.WITHHELD, word
    # Keys that are not field-shaped (spaces, a sentence, a track id) are dropped, with their values.
    assert rr.typed({"Sorry, wait": 1, "anon_abcd1234": 2, "a b": 3, "ok_key": 4}) == {"ok_key": 4}
    f = tmp_path / "evidence" / "s" / "facts.json"
    f.parent.mkdir(parents=True)
    f.write_text(json.dumps(rr.typed({"debug_note": "CANARY_SPEECH"})), encoding="utf-8")
    archive = rr.pack_audited(tmp_path)
    with zipfile.ZipFile(archive) as z:
        assert all(b"CANARY_SPEECH" not in z.read(n) for n in z.namelist())
    # Written raw (not through typed), the same word is refused by the audit of the final files.
    f.write_text(json.dumps({"debug_note": "CANARY_SPEECH"}), encoding="utf-8")
    (tmp_path / "review_package.zip").unlink()
    assert rr.pack_audited(tmp_path) is None and "free text" in (tmp_path / "PRIVACY_REFUSED.txt").read_text(encoding="utf-8")


def test_then_runs_after_the_command_on_the_same_run_folder(tmp_path, clean, monkeypatch):
    """S2c: an item can check its own run folder afterwards (``then``); a failing step fails the item."""
    monkeypatch.setattr(rr, "REPO", tmp_path)
    (tmp_path / "runs").mkdir()
    write = ("import json,os,sys;d=sys.argv[1];os.makedirs(d,exist_ok=True);"
             "open(d+'/summary.json','w',encoding='utf-8').write(json.dumps({'integrity':{'valid':True}}))")
    check = "import os,sys;sys.exit(0 if os.path.isfile(sys.argv[1]+'/summary.json') else 4)"
    items = [{"id": "ok", "kind": "AUTO", "title": "then passes", "run": True,
              "command": ["{python}", "-c", write, "{run_dir}"], "then": [["{python}", "-c", check, "{run_dir}"]],
              "accept": [{"exit": 0}]},
             {"id": "bad", "kind": "AUTO", "title": "then fails", "run": True,
              "command": ["{python}", "-c", write, "{run_dir}"], "then": [["{python}", "-c", "import sys;sys.exit(4)"]],
              "accept": [{"exit": 0}]}]
    _, doc = rr.run_checklist(_checklist(items), None, False, tmp_path / "review", stamp="t1")
    assert {r["id"]: (r["status"], r["exit"]) for r in doc["items"]} == {"ok": ("PASS", 0), "bad": ("FAIL", 4)}
    assert rr.validate({"checklist_id": "x", "title": "t", "items": [
        {"id": "a", "kind": "AUTO", "command": ["x"], "accept": [{"exit": 0}], "then": "not a list"}]})


def test_every_timing_row_carries_its_load_even_without_the_gpu_precondition(tmp_path, clean, monkeypatch):
    """The Sprint 2c Windows review: the focused frames item ran at 3,192 MiB without a PROVISIONAL label because it
    did not require the GPU precondition. Timing rows now always measure and label their load."""
    monkeypatch.setattr(rr, "REPO", tmp_path)
    (tmp_path / "runs").mkdir()
    items = [{"id": "t", "kind": "AUTO", "title": "timing", "timing": True, "command": ["{python}", "-c", "pass"],
              "accept": [{"exit": 0}]}]
    for used, provisional in ((3192, True), (512, False), (None, True)):
        monkeypatch.setattr(rr, "gpu_baseline_mib", lambda u=used: (u, None if u is not None else "no nvidia-smi"))
        _, doc = rr.run_checklist(_checklist(items), None, False, tmp_path / "review", stamp=f"l{used}")
        row = doc["items"][0]
        assert row["load"]["baseline_mib"] == used and bool(row.get("provisional")) is provisional, used


def test_an_opt_in_item_runs_only_when_named(tmp_path, clean, monkeypatch):
    """The S2c3 review: the budget item ran by default with its preconditions met, despite needing the owner's
    approval. Opt-in items are NOT RUN unless named with --only; the recheck selects exactly its four items."""
    monkeypatch.setattr(rr, "REPO", tmp_path)
    (tmp_path / "runs").mkdir()
    items = [{"id": "plain", "kind": "AUTO", "title": "plain", "command": ["{python}", "-c", "pass"], "accept": [{"exit": 0}]},
             {"id": "exp", "kind": "AUTO", "title": "experiment", "opt_in": True, "command": ["{python}", "-c", "pass"],
              "accept": [{"exit": 0}]}]
    _, default = rr.run_checklist(_checklist(items), None, False, tmp_path / "review", stamp="o1")
    assert {r["id"]: r["status"] for r in default["items"]} == {"plain": "PASS", "exp": "NOT RUN"}
    _, named = rr.run_checklist(_checklist(items), ["exp"], False, tmp_path / "review", stamp="o2")
    assert {r["id"]: r["status"] for r in named["items"]} == {"plain": "NOT RUN", "exp": "PASS"}
    recheck = rr.load_checklist(ROOT_REPO / "docs" / "gates" / "G5_S2C3_RECHECK.yaml")
    assert [i["id"] for i in recheck["items"] if i["kind"] == "AUTO" and not i.get("opt_in")] == [
        "check", "old_runs", "recheck_runs", "escort_reread"]
    budget = rr.load_checklist(ROOT_REPO / "docs" / "gates" / "G5_S2C_BUDGET.yaml")
    assert all(i.get("opt_in") for i in budget["items"] if i["kind"] == "AUTO")


ROOT_REPO = Path(__file__).resolve().parents[1]


def test_a_timeout_ends_the_whole_command_and_never_waits_on_what_it_started(tmp_path):
    """The S2d Windows review (FN-34): ``uv run python ...`` stalled past its 20 s limit. ``subprocess.run`` ends only
    the direct child, then on Windows reads the pipe until the grandchild that still holds it exits."""
    import time

    pid = tmp_path / "pid"
    grandchild = ("import os, time; f = open(%r, 'w', encoding='utf-8'); f.write(str(os.getpid())); f.close(); "
                  "print('up', flush=True); time.sleep(60)" % str(pid))
    child = f"import subprocess, sys; subprocess.run([sys.executable, '-c', {grandchild!r}])"
    t0 = time.monotonic()
    code, out = rr.run_bounded([sys.executable, "-c", child], 3)
    assert code is None and "timed out after 3 s" in out and time.monotonic() - t0 < 20
    gone = False
    for _ in range(50):
        gone = not _alive(int(pid.read_text(encoding="utf-8")))
        if gone:
            break
        time.sleep(0.1)
    assert gone, "the grandchild is still running"
    assert rr.run_bounded([sys.executable, "-c", "print('ok'); raise SystemExit(3)"], 30) == (3, "ok\n")
    assert rr.run_bounded(["no_such_program_here"], 5)[0] is None


def _alive(pid):
    if sys.platform == "win32":
        import subprocess
        return str(pid) in subprocess.run(["tasklist", "/FI", f"PID eq {pid}"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20).stdout
    stat = Path(f"/proc/{pid}/stat")
    if stat.parent.parent.is_dir() and Path("/proc/self").exists():
        return stat.is_file() and stat.read_text(encoding="utf-8").rsplit(")", 1)[1].split()[0] != "Z"
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def test_a_stalled_precondition_is_blocked_within_its_limit():
    import time

    t0 = time.monotonic()
    res = rr.check_precondition("x", {"kind": "command_ok", "what": "a socket", "timeout_s": 2,
                                      "command": [sys.executable, "-c", "import time; time.sleep(60)"]}, False, {})
    assert not res["ok"] and "a socket failed" in res["why"] and "timed out" in res["why"] and time.monotonic() - t0 < 15


def test_the_loopback_probe_ends_itself():
    import subprocess

    tool = str(ROOT / "tools" / "loopback_check.py")
    assert subprocess.run([sys.executable, tool], timeout=30).returncode == 0
    assert subprocess.run([sys.executable, tool, "--limit", "1", "--stall"], timeout=30).returncode == 124
