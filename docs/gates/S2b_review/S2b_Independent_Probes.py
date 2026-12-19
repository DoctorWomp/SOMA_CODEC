"""Independent S2b checks for SOMA_CODEC 6976f02. Synthetic only.
From the repo root, run uv run python PATH/TO/S2b_Independent_Probes.py
Exit 3 flags any discrepancy against the proposed behavior. No models needed.
"""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
sys.path.insert(0, str(Path.cwd()))
from tools import ab_runs, review_run


def exported(value):
    with TemporaryDirectory() as d:
        root = Path(d)
        f = root / 'evidence' / 'sample' / 'facts.json'
        f.parent.mkdir(parents=True)
        f.write_text(json.dumps(review_run.typed(value)), encoding='utf-8')
        archive = review_run.pack_audited(root)
        if archive is None:
            return False
        with ZipFile(archive) as z:
            return b'CANARY_SPEECH' in z.read(f.relative_to(root).as_posix())


def censored(calls):
    # The current scenario_summary rounds timeout_share to three places.
    return ab_runs.p95_censored(dict(calls=calls, timeouts=6, timeout_share=round(6 / calls, 3)))


def sufficient(complete, external_mib):
    # Interpret the public flag literally. If it only describes sample size,
    # rename it and use a separate guard for default-selection eligibility.
    row = dict(per_run=[(30, 0)] * 5, runs=5, calls=150, decisions=150, fallbacks=0,
               timeout_share=0.0, total_ms_p95=2700, vram={'other_programs_mib_max': external_mib})
    out = ab_runs.verdict_record(row, complete, 5 if complete else 10)
    return out['sample']['sufficient_for_a_default_change']


def audit():
    cases = [
        ('known speech field reaches final ZIP', exported({'what': 'CANARY_SPEECH'}), False),
        ('unlisted free-text field reaches final ZIP', exported({'debug_note': 'CANARY_SPEECH'}), False),
        ('p95 withheld at 6/120 timeouts', censored(120), False),
        ('p95 withheld at 6/119 timeouts', censored(119), True),
        ('incomplete batch eligible for a default', sufficient(False, 512), False),
        ('loaded batch eligible for a default', sufficient(True, 3100), False),
    ]
    for label, got, expected in cases:
        print(f'{label}: observed {got}, proposed {expected}')
    return sum(got != expected for _, got, expected in cases)


if __name__ == '__main__':
    n = audit()
    print('Unexpected against proposed behavior', n)
    sys.exit(3 if n else 0)
