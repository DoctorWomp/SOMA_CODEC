"""A second, blind reading of a run's lines, from what one observer had (D-204; evaluator-level, keep it local).

    uv run python tools/annotate_lines.py prepare RUN [--observer robot_r] [--seed 1]     # writes the cards; prints no line and no label
    uv run python tools/annotate_lines.py read DIR --name NAME                            # the reader answers, one card at a time
    uv run python tools/annotate_lines.py lock DIR --name NAME                            # when every card is answered: fixes the answers
    uv run python tools/annotate_lines.py compare DIR --name NAME                         # only after the lock: both readings, side by side

For SB-15:  uv run python tools/run_scenario.py SB15_ADDRESSEE_CASES --model fake --senses a0     then `prepare latest`.

The reader should not have seen the scenario file, its labels, a report on them or a reader's output, and should not be told what the
line was for. Give them DIR/cards.md or this tool's ``read``, never the run folder. Labels are never edited by any of this.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

HOW = """# Whom was each line for?

You are the robot. Each card is one line you heard, with only what your own senses gave you. They are in no particular order, and each
stands alone. You cannot see which way anybody is facing: your senses do not tell you. Your own earlier replies are shown because you
would remember them. They show what you did, not that you were right to.

For each card, say **whom the line was for**: ME, SOMEBODY_ELSE, EVERYONE, NOBODY (they were not talking to anyone) or CANNOT_TELL.
Then **how sure** you are: SETTLED (what you had settles it), LEANING (it points that way) or OPEN (it does not; goes with CANNOT_TELL).
"I cannot tell" is a good answer when it is true. Do not guess what the experiment wants.
"""


def _load(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


def _save(p: Path, x: Any) -> None:
    p.write_text(json.dumps(x, indent=1) + "\n", encoding="utf-8")


def _answers(d: Path, name: str) -> Path:
    if not re.fullmatch(r"[a-z0-9_-]{1,32}", name):
        raise SystemExit("--name: a short label (a-z, 0-9, _ or -), not a person's real name")
    return d / f"answers_{name}.json"


def prepare(args: argparse.Namespace) -> int:
    from range_service.eval.annotate import cards, shuffled
    from range_service.eval.run_paths import resolve_run
    from range_service.eval.runner import read_journal

    run = resolve_run(args.run)
    rows = shuffled(cards(read_journal(run / "journal.jsonl"), args.observer), args.seed)
    d = args.dir or REPO / "runs" / "_annotation" / run.name
    if (d / "cards.md").exists():
        print(f"{d} already has cards: a new set would make its answers meaningless. Give another --dir")
        return 2
    d.mkdir(parents=True, exist_ok=True)
    (d / "cards.md").write_text(HOW + "".join(f"\n---\n\n## Card {r['card']} of {len(rows)}\n\n{r['text']}" for r in rows), encoding="utf-8")
    _save(d / "cards.json", [{"card": r["card"], "text": r["text"]} for r in rows])
    _save(d / "key_do_not_open.json", {"run": str(run), "observer": args.observer, "cards": [
        {"card": r["card"], "event_id": r["event_id"], "heard_at_ms": r["heard_at_ms"]} for r in rows]})
    print(f"{len(rows)} cards in {d}. For the reader: cards.md, or `read {d} --name NAME`. Do not give them the run folder or the key.")
    return 0


def read(args: argparse.Namespace) -> int:
    from range_service.eval.annotate import SURE, WHOM

    rows, path = _load(args.dir / "cards.json"), _answers(args.dir, args.name)
    data = _load(path) if path.exists() else {"answers": {}}
    if data.get("locked"):
        print("these answers are locked")
        return 2
    print(HOW)
    for r in rows:
        if str(r["card"]) in data["answers"]:
            continue
        print(f"\n===== Card {r['card']} of {len(rows)} =====\n\n{r['text']}")
        whom = _ask("Whom was it for?", WHOM)
        sure = "OPEN" if whom == "CANNOT_TELL" else _ask("How sure?", SURE[:2])
        data["answers"][str(r["card"])] = {"whom": whom, "sure": sure, "why": input("Why, in a few words (Enter to skip): ").strip()}
        _save(path, data)
    print(f"every card is answered. Next: lock {args.dir} --name {args.name}")
    return 0


def _ask(question: str, options: tuple[str, ...]) -> str:
    menu = "  ".join(f"{i}) {o}" for i, o in enumerate(options, start=1))
    while True:
        got = input(f"{question}  {menu}: ").strip()
        if got.isdigit() and 1 <= int(got) <= len(options):
            return options[int(got) - 1]


def lock(args: argparse.Namespace) -> int:
    from range_service.eval.annotate import answer_problems, digest

    path = _answers(args.dir, args.name)
    data = _load(path) if path.exists() else {}
    if data.get("locked"):
        print("already locked")
        return 0
    problems = answer_problems(data, len(_load(args.dir / "cards.json")))
    if problems:
        print("not locked:\n  " + "\n  ".join(problems))
        return 1
    _save(path, {**data, "locked": digest(data)})
    print(f"locked: {digest(data)[:16]}")
    return 0


def compare(args: argparse.Namespace) -> int:
    from range_service.eval.annotate import answer_problems, compare as side_by_side, digest
    from range_service.eval.run_paths import resolve_run
    from range_service.eval.runner import read_journal
    from range_service.eval.utterance_labels import load_labels, utterance_labels

    path = _answers(args.dir, args.name)
    data = _load(path) if path.exists() else {}
    if not data.get("locked") or answer_problems(data, len(_load(args.dir / "cards.json"))):
        print("refused: the answers are not complete and locked, so the labels stay closed")
        return 2
    if data["locked"] != digest(data):
        print("refused: an answer was changed after the lock")
        return 2
    key = _load(args.dir / "key_do_not_open.json")
    run = resolve_run(key["run"])
    labels = utterance_labels(read_journal(run / "journal.jsonl"), key["observer"], load_labels(_load(run / "run_manifest.json")["scenario_id"]))
    rows = side_by_side(key["cards"], data, labels)
    print(f"{'time':>7}  {'author: for':<15}{'could be told':<15}{'reader: for':<15}{'sure':<9} intent / what could be told")
    for r in rows:
        print(f"{r['heard_at_ms'] / 1000:6.1f}s  {str(r['author_intent'] or '-'):<15}{str(r['author_ambiguity'] or '-'):<15}{r['reader_whom']:<15}{r['reader_sure']:<9} "
              f"{r['intent']} / {r['what_could_be_told']}")
    _save(args.dir / f"compared_{args.name}.json", rows)
    print("Neither reading is edited. Where they differ is the finding.")
    return 0


def main(argv: list[str] | None = None) -> int:
    from range_service.console import safe_console
    safe_console()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="what", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("run")
    p.add_argument("--observer", default="robot_r")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--dir", type=Path)
    for name in ("read", "lock", "compare"):
        q = sub.add_parser(name)
        q.add_argument("dir", type=Path)
        q.add_argument("--name", required=True)
    args = ap.parse_args(argv)
    return {"prepare": prepare, "read": read, "lock": lock, "compare": compare}[args.what](args)


if __name__ == "__main__":
    sys.exit(main())
