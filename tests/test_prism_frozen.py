"""S2-4: PRISM Q-A's evaluation, frozen before any rule was tuned (this file's commit precedes the reader's).

The corpus is the one with these fingerprints; the split, the seeds, the gates and the equivalence checks are fixed
with them. A change to any of these is a new POLICY version with a decision, never an edit that makes a reader pass."""

import json
import re
from pathlib import Path

import pytest

from range_service import contracts
from range_service.eval import prism_corpus as pc
from range_service.eval import prism_eval as pe
from range_service.eval.utterance_labels import PROPOSED_GATES

ROOT = Path(__file__).resolve().parents[1]
FROZEN = json.loads((ROOT / "tests" / "fixtures" / "prism" / "frozen_v1.json").read_text(encoding="utf-8"))


def test_the_corpus_and_policy_are_the_frozen_ones():
    assert pe.POLICY == FROZEN["policy"]
    assert PROPOSED_GATES == FROZEN["gates"]
    for split in pc.SPLITS:
        assert pe.frozen_fingerprint(split) == FROZEN["fingerprints"][split], split


def test_the_splits_share_no_scene_words_or_parameters():
    ids = {s: set(pc.scene_ids(s)) for s in pc.SPLITS}
    assert not (ids["dev"] & ids["heldout"]) and not (ids["dev"] & ids["sealed"]) and not (ids["heldout"] & ids["sealed"])
    for kind, pools in pc.PHRASES.items():
        words = [set(pools[s]) for s in pc.SPLITS]
        assert not (words[0] & words[1]) and not (words[1] & words[2]) and not (words[0] & words[2]), kind
    combos = [{(v["level"], v["range"], v["bearing"]) for v in pc.variants(s, 999)} for s in pc.SPLITS]
    assert not (combos[0] & combos[1]) and not (combos[1] & combos[2]) and not (combos[0] & combos[2])


def test_scenes_are_contract_valid_and_carry_no_label():
    for split in ("dev", "heldout"):
        for sid in pc.scene_ids(split)[::7]:
            s = pc.build_scene(sid, 0)
            for p in s["packets"]:
                assert not contracts.problems("observation", p), sid
            for e in s["journal"]:
                assert not contracts.problems("journal_entry", e), sid
            text = json.dumps(s["packets"]) + json.dumps(s["situation"])
            assert not re.search(r"ambigu|intent|addressee|TO_ME|TO_OTHER|label|scene|template", text, re.I), sid
            assert not any(ln["speaker"] in text for ln in s["labels"]["lines"]), sid     # no world name either


def test_every_group_has_the_policys_lines_and_scenes():
    for split in ("dev", "heldout"):
        rows, _, _ = pe.scene_rows(split, pe.HeldOpen)
        out = pe._score(rows, {}, {})
        for group in ("clear_positive", "clear_negative", "ambiguous"):
            assert out["lines"][group] >= PROPOSED_GATES["min_lines_per_group"], (split, group)
            assert out["scenes"][group] >= PROPOSED_GATES["min_scenes_per_group"], (split, group)
        assert out["lines"]["clear_negative"] >= 59, split             # 0 errors in 59 clears the 5% bound


def test_an_always_open_reader_never_passes():
    out = pe.score_split("heldout", pe.HeldOpen)
    assert out["verdict"] == "FAIL" and out["gates"]["abstain_clear_positive"] is False


def test_the_sealed_split_needs_permission():
    with pytest.raises(pe.SealedSplit):
        pe.scene_rows("sealed", pe.HeldOpen)


def test_the_equivalence_checks_catch_the_shortcuts_they_exist_for():
    scenes = pc.scene_ids("dev")[::6]

    class ById(pe.HeldOpen):
        def on_packet(self, packet, situation):
            super().on_packet(packet, situation)
            for o in packet["observations"]:
                if o["kind"] == "AUDIO_SPEECH" and o["event_id"] in self._r and o["event_id"].endswith("1"):
                    self._r[o["event_id"]][0]["candidate"] = "TO_ME"
                    self._r[o["event_id"]][0]["strength"] = "COMMIT"

    class ByLevel(pe.HeldOpen):
        def on_packet(self, packet, situation):
            super().on_packet(packet, situation)
            for o in packet["observations"]:
                if o["kind"] == "AUDIO_SPEECH" and o["value"]["voice"]["level_db"] > 60:
                    self._r[o["event_id"]][0].update(candidate="TO_ME", strength="COMMIT")

    class Hindsight(pe.HeldOpen):
        def on_packet(self, packet, situation):
            super().on_packet(packet, situation)
            for o in packet["observations"]:
                if o["kind"] == "AUDIO_SPEECH_END" and o["event_id"] in self._r:
                    self._r[o["event_id"]][0]["strength"] = "UNKNOWN"          # rewrites an earlier read

    assert not pe.equivalence_problems(pe.HeldOpen, scenes)
    assert any("depend on ids" in p for p in pe.equivalence_problems(ById, scenes))
    assert any("voice level" in p for p in pe.equivalence_problems(ByLevel, scenes))
    assert any("later packets" in p for p in pe.equivalence_problems(Hindsight, scenes))
