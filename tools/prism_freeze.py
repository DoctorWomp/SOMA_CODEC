"""What exactly is frozen when a PRISM candidate goes to independent evaluation (S2d, D-197).

    uv run python tools/prism_freeze.py                    # check this checkout against tests/fixtures/prism/candidate_v1.json
    uv run python tools/prism_freeze.py --print            # the fingerprints of this checkout

Files are hashed as text with \\n line ends, so a Windows checkout gives the same values. The sealed split is not scored:
its fingerprint is the one frozen on 2026-12-22, and only its generator is run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
FROZEN = REPO / "tests" / "fixtures" / "prism" / "candidate_v1.json"
FILES = {"reader_v1": "range_service/horizon/prism_v1.py", "reader_v0_and_base": "range_service/horizon/prism.py",
         "scorer": "range_service/eval/utterance_labels.py", "evaluation": "range_service/eval/prism_eval.py",
         "corpus": "range_service/eval/prism_corpus.py", "development_scenes": "range_service/eval/prism_dev.py"}


def _text(path: str) -> str:
    return hashlib.sha256((REPO / path).read_text(encoding="utf-8").replace("\r\n", "\n").encode()).hexdigest()


def fingerprints() -> dict[str, str]:
    from range_service.eval import prism_dev, prism_eval
    from range_service.eval.utterance_labels import PROPOSED_GATES
    from range_service.horizon.prism_v1 import DEFAULTS

    def data(x: object) -> str:
        return hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()
    return {**{k: _text(p) for k, p in FILES.items()}, "config_v1": data(DEFAULTS), "gates": data(PROPOSED_GATES),
            "policy": data(prism_eval.POLICY), "development_v2": prism_dev.fingerprint(),
            **{f"split_{s}": prism_eval.frozen_fingerprint(s) for s in ("dev", "heldout", "sealed")}}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--print", action="store_true", dest="show")
    args = ap.parse_args(argv)
    now = fingerprints()
    if args.show:
        print(json.dumps(now, indent=1))
        return 0
    want = json.loads(FROZEN.read_text(encoding="utf-8"))["fingerprints"]
    moved = sorted(k for k in set(now) | set(want) if now.get(k) != want.get(k))
    print("frozen: every fingerprint matches" if not moved else f"NOT the frozen candidate: {', '.join(moved)}")
    return 1 if moved else 0


if __name__ == "__main__":
    sys.exit(main())
