"""tools/review_run.py (G5 sprint 2a, S2-8): a checklist the reviewer runs, with machine-readable results.

Each item's command here is a tiny Python one-liner that writes a run folder's summary.json (and prompts), so
every status can be produced without Godot or a model: PASS, FAIL, INCONCLUSIVE, BLOCKED, NOT RUN, and a
timing result marked PROVISIONAL when run under GPU load."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest

from tools import review_run as rr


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
    assert "results.json" in names and "REVIEW.md" in names and "evidence/good/summary.json" in names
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
    (tmp_path / "evidence").mkdir()
    (tmp_path / "evidence" / "prompts.jsonl").write_text("{}", encoding="utf-8")
    (tmp_path / "evidence" / "note.txt").write_text("seen anon_zz99zz99", encoding="utf-8")
    (tmp_path / "evidence" / "ok.json").write_text('{"p95": 3}', encoding="utf-8")
    problems = rr.privacy_problems(tmp_path)
    assert any("prompts.jsonl" in p for p in problems) and any("note.txt" in p for p in problems)
    assert not any("ok.json" in p for p in problems)


def test_the_sprint_2a_checklist_is_valid():
    path = Path(rr.REPO) / "docs" / "gates" / "G5_S2A_CHECKLIST.yaml"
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
