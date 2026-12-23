"""CT-0A (D-205): an old recording is told as it was, with its two weaknesses named; and the pages and the first reader (D-207)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from range_service.eval import gc01, gc01_cases, gc01_reader, score_page, speech_cases
from range_service.eval.speech_timeline import NoRecording, as_page, as_text, timeline
from range_service.speech.control import Controller, Reply, gist
from range_service.speech.source import plan

REPO = Path(__file__).resolve().parent.parent


def _obs(at: int, items: list[dict]) -> dict:
    return {"type": "world.observation", "sim_time_ms": at, "payload": {"observer_id": "robot_r", "sim_time_ms": at, "observations": items}}


def _speech(event: str, text: str | None, onset: int | None, track: str | None = "anon_a") -> dict:
    value: dict = {"channel": "LOCAL"}
    if text is not None:
        value["text"] = text
    if onset is not None:
        value["onset_ms"] = onset
    return {"kind": "AUDIO_SPEECH_END" if text is None else "AUDIO_SPEECH", "event_id": event, "track_id": track, "value": value}


@pytest.fixture()
def run(tmp_path: Path) -> Path:
    side = tmp_path / "sidecar"
    side.mkdir()
    items = {200: [_speech("e1", "Where is the stage please", 166)], 1900: [_speech("e1", None, 166)], 2500: [_speech("e2", "Over here", None, None)]}
    received = [{"type": "link.hello", "sim_time_ms": 0, "payload": {"sample_hz": 10}}]
    received += [_obs(t, items.get(t, [])) for t in range(100, 3100, 100) if t not in (1200, 1300, 1400)]
    received.append({"type": "world.observation", "sim_time_ms": 100, "payload": {"observer_id": "visitor_x", "sim_time_ms": 100,
                     "observations": [_speech("secret", "nobody told the robot this", 60)]}})
    sent = [{"type": "agent.action_request", "sim_time_ms": 300, "payload": {"agent_id": "robot_r", "action_request_id": i, "action": a, "args": g}}
            for i, a, g in (("r1", "SPEAK", {"text": "Past the desk"}), ("r2", "MOVE_TO", {}), ("r3", "WAIT", {}))]
    results = [{"agent_id": "robot_r", "action_request_id": "r1", "executed": True, "reason_code": "OK", "resolved_at_tick_id": 18},
               {"agent_id": "robot_r", "action_request_id": "r2", "executed": False, "reason_code": "PATH_BLOCKED", "resolved_at_tick_id": 18}]
    for name, rows in (("received", received), ("sent", sent), ("results", results)):
        (side / f"sidecar_{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return tmp_path


def test_the_whole_text_and_the_estimated_end_are_named(run: Path):
    tl = timeline(run, "robot_r")
    first, second = tl["heard"]
    assert (first["onset_ms"], first["text_ms"], first["end_ms"], first["text_early_ms"]) == (166, 200, 1900, 1700)
    assert first["text_access"] == second["text_access"] == "LEGACY_FULL_TEXT" and first["end_source"] == "HOST_ESTIMATE"
    assert second["end_ms"] is None and second["end_source"] == "NOT_REPORTED" and second["onset_source"] == "FIRST_DELIVERY" and second["voice"] is None


def test_what_it_proposed_and_what_was_done(run: Path):
    tl = timeline(run, "robot_r")
    assert [(r["action"], r["outcome"]) for r in tl["own"]] == [("SPEAK", "EXECUTED"), ("MOVE_TO", "REFUSED"), ("WAIT", "NO_RESULT")]
    assert tl["summary"]["own_lines_begun_before_a_heard_line_ended"] == 1 and tl["overlaps"][0]["own"] is True


def test_missing_packets_are_unknown(run: Path):
    tl = timeline(run, "robot_r")
    assert tl["coverage_gaps"] == [{"from_ms": 1100, "to_ms": 1500, "lost_samples": 3}]
    assert "it was not quiet" in as_text(tl)


def test_words_are_shown_only_when_asked_for_and_never_another_observers(run: Path):
    assert "stage" not in json.dumps(timeline(run, "robot_r")) and "stage" in as_text(timeline(run, "robot_r", words=True))
    assert "nobody told" not in json.dumps(timeline(run, "robot_r", words=True))
    with pytest.raises(NoRecording):
        timeline(run, "robot_q")


def test_the_tool_changes_nothing_in_the_run(run: Path, tmp_path: Path):
    before = {p: p.read_bytes() for p in run.rglob("*.jsonl")}
    out = tmp_path / "page.html"
    done = subprocess.run([sys.executable, "tools/speech_timeline.py", str(run), "--words", "--html", str(out)], cwd=REPO, capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0 and "Where is the stage please" in out.read_text(encoding="utf-8")
    assert {p: p.read_bytes() for p in run.rglob("*.jsonl")} == before


def test_words_cannot_break_out_of_the_page():
    text = score_page.render({"title": "<b>t</b>", "until_ms": 100, "lanes": [{"name": "x", "marks": [{"a": 0, "b": 1, "kind": "got", "label": "</script><img src=x>"}]}]})
    assert "</script><img" not in text and "&lt;b&gt;" in text


def test_the_replay_page_holds_no_unsaid_word():
    r = speech_cases.run(speech_cases.REPLAY)
    text = score_page.render(speech_cases.page(r))
    assert "right over" not in text and "on the left" not in text            # the ends that were never said
    assert "docking" in text and as_page is not None


# ---------- the recorded results and the first reader ----------

@pytest.mark.parametrize("args", [["tools/gc01_report.py", "--expect", "tests/fixtures/gc01/results_v1.json"],
                                  ["tools/speech_replay.py", "--expect", "tests/fixtures/speech/results_v1.json"]], ids=["gc01", "speech"])
def test_the_recorded_results_reproduce(args: list[str]):
    done = subprocess.run([sys.executable, *args], cwd=REPO, capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0 and "reproduce exactly" in done.stdout, done.stdout + done.stderr


def test_results_carry_no_words():
    text = (REPO / "tests/fixtures/gc01/results_v1.json").read_text(encoding="utf-8")
    words = {w for ep in gc01.load(gc01_cases.FIXTURES / "public_typical_v1.json") for ws in ep["voices"].values() for w, _, _ in ws if len(w) > 5}
    families = {ep["family"] for ep in gc01.load(gc01_cases.FIXTURES / "public_typical_v1.json")}
    assert not [w for w in words - families if f'"{w}"' in text or f" {w} " in text]


def test_equal_beginnings_get_equal_answers_until_a_word_differs():
    """Every pair of public lines in a family: the two answers part only at or after the packet that first differed."""
    for name in ("typical", "balanced"):
        eps = gc01.load(gc01_cases.FIXTURES / f"public_{name}_v1.json")
        for a in eps:
            for b in (e for e in eps if e["family"] == a["family"] and e["id"] > a["id"]):
                for arm in gc01.CAUSAL:
                    rows = []
                    for ep in (a, b):
                        reader = gc01_reader.LastWord()
                        reader.reset({"me": "Robot R", "about": "v1"})
                        rows.append([(json.dumps(p), reader.observe(p)) for p in gc01.packets(ep, arm)[0]])
                    same = next((i for i, (x, y) in enumerate(zip(*rows)) if x[0] != y[0]), min(map(len, rows)))
                    assert [p for _, p in rows[0][:same]] == [p for _, p in rows[1][:same]]


def test_a_reader_that_is_behind_says_so():
    ep = {"id": "a", "family": "a", "until_ms": 4000, "voices": {"Y": [["over", 500, 800], ["by", 800, 950], ["the", 950, 1100], ["door", 1100, 1400]]}}
    assert gc01.question(ep)[0] == 1800
    assert gc01.forecast(ep, "STREAM", gc01_reader.LastWord())["p"] == gc01_reader.ENDS
    assert gc01.forecast(ep, "BATCH", gc01_reader.LastWord())["p"] == gc01_reader.CANNOT_TELL          # it has "over by" and heard more sound
    assert gc01.forecast(ep, "BATCH", gc01_reader.LastWordNaive())["p"] == gc01_reader.GOES_ON         # wrong, for no reason of the words


def test_having_something_to_say_changes_no_reading():
    """Build order §5: a waiting reply is a pull to act. It may change what the robot does, never what it heard or how it reads it."""
    case = next(c for c in speech_cases.CASES if c.id == "answered")
    packets = [p for p in speech_cases.run(case).packets if p and not p.get("own", {}).get("speaking")]
    seen = []
    for eager in (False, True):
        c = Controller("Robot R", "v1", ("Robot B",))
        rows = []
        for p in packets:
            if eager and c.reply is None:
                c.reply = Reply(plan("It starts at two o'clock."), "v1", gist("It starts at two o'clock."))
            c.step(p)
            rows.append((c.heard.view(), [(v, c.reading(v).kind, c.reading(v).words) for v in ("v1", "v2")]))
        seen.append(rows)
    assert seen[0] == seen[1]
