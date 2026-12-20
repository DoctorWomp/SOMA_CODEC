"""tools/validate_run.py (S2c2 recheck): an expected folder count, and model runs must hold their records."""
import json
from pathlib import Path

from tools import validate_run as vr

ROOT = Path(__file__).resolve().parents[1]


def _journal_only(folder: Path) -> Path:
    folder.mkdir(parents=True)
    example = next((ROOT / "contracts" / "examples" / "journal_entry" / "valid").glob("*.json"))
    (folder / "journal.jsonl").write_text(json.dumps(json.loads(example.read_text(encoding="utf-8"))) + "\n",
                                          encoding="utf-8")
    return folder


def test_a_journal_only_folder_passes_only_without_require_records(tmp_path, capsys):
    run = _journal_only(tmp_path / "r1")
    assert vr.validate(run)[2] == []
    assert any("missing or empty" in p for p in vr.validate(run, require_records=True)[2])
    assert vr.main([str(run), "--require-records"]) == 1
    assert vr.main([str(run)]) == 0


def test_expect_refuses_a_different_number_of_folders(tmp_path, monkeypatch):
    for n in ("a_1", "a_2"):
        _journal_only(tmp_path / n)
    monkeypatch.chdir(tmp_path)
    assert vr.main(["a_*", "--expect", "2"]) == 0
    assert vr.main(["a_*", "--expect", "3"]) == 1
