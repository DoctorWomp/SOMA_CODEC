"""GC-01, the unfinished thought: score a reader with words as they are said against the same words in batches (D-207).

    uv run python tools/gc01_report.py                                    # the public cases, the baseline reader and its controls
    uv run python tools/gc01_report.py --cases FILE --reader MODULE:CLASS [--out results.json]    # an evaluator's own cases or reader
    uv run python tools/gc01_report.py --count FILE                       # controls only: how many cuts differ. Reads no reader.
    uv run python tools/gc01_report.py --claims [--cases FILE --reader MODULE:CLASS]   # may a benefit be claimed? (version 2 of the claim)
    uv run python tools/gc01_report.py --design                           # what the predeclared rule can tell, without any case
    uv run python tools/gc01_report.py --first-difference [--html FILE]   # both arms side by side where they first part
    uv run python tools/gc01_report.py --expect tests/fixtures/gc01/results_v1.json   # reproduce the recorded results (exit 1 if not)

Results name episodes only by id and hold no words, so an evaluator can share them without sharing the cases.
"""

from __future__ import annotations

import argparse
import importlib
import json
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from range_service.eval import gc01, gc01_cases, gc01_claims, gc01_design, gc01_reader, score_page   # noqa: E402

PUBLIC = {n: gc01_cases.FIXTURES / f"public_{n}_v1.json" for n in ("typical", "balanced")}


def reader_class(spec: str) -> Any:
    module, _, name = spec.partition(":")
    return getattr(importlib.import_module(module), name)


def steady(out: dict[str, Any]) -> dict[str, Any]:
    """The part of a result that must come out the same everywhere (no times)."""
    def tidy(x: Any) -> Any:
        if isinstance(x, float):
            return round(x, 6)
        if isinstance(x, dict):
            return {k: tidy(v) for k, v in x.items() if k != "slowest_ms"}
        return [tidy(v) for v in x] if isinstance(x, list) else x
    return tidy(out)


def show(name: str, out: dict[str, Any]) -> None:
    c, loss = out["control"], out["loss"]
    f = lambda v: "none" if v is None else f"{v:.4f}"      # noqa: E731
    print(f"\n{name}: {out['verdict']}" + (f"  ({', '.join(out['broken'])})" if out["broken"] else ""))
    print(f"  {out['episodes']} episodes in {out['families']} families; Y went on in {out['resumed']}; the arms' words differ at {c['cuts_that_differ']} questions")
    print("  loss: " + ", ".join(f"{a} {f(v)}" for a, v in loss.items()) + "   (lower is better; a constant half is 0.2500)")
    if "gain" in out:
        print(f"  gain from words as they are said: {out['gain']:+.4f}, one-sided 95% bounds {out['lower']:+.4f} and {out['upper']:+.4f} (useful: above {gc01.USEFUL})")
        print(f"  where the words differ: {f(out['gain_where_cuts_differ'])}; per family: " + ", ".join(f"{k} {v:+.3f}" for k, v in out["gain_by_family"].items()))
    if out["missing"]:
        print(f"  missing forecasts: {len(out['missing'])}, first {out['missing'][0]}")


def public() -> dict[str, Any]:
    out = {}
    for name, path in PUBLIC.items():
        eps = gc01.load(path)
        for cls in (gc01_reader.LastWord, gc01_reader.LastWordNaive, gc01_reader.Half):
            out[f"{name} / {cls.__name__}"] = gc01.evaluate(eps, cls, (*gc01.CAUSAL, "TIMING", "LEGACY") if cls is gc01_reader.LastWord else gc01.CAUSAL)
    return out


def trace(ep: dict[str, Any], arm: str, reader: Any, until: int) -> list[dict[str, Any]]:
    ps, names = gc01.packets(ep, arm)
    reader.reset({"me": "Robot R", "about": names[gc01.ASKED]})
    return [{"t": p["delivered_ms"], "words": [w for u in p["updates"] for w in u["words"]], "p": reader.observe(p)} for p in ps if p["delivered_ms"] <= until]


def cost(eps: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    """Counts a reader causes: packets, packets with words in them, words, and the most words waiting to be delivered at once."""
    out = {}
    for arm in gc01.CAUSAL:
        ps = [(gc01.packets(e, arm)[0], gc01.sounds(e)) for e in eps]
        deepest = 0
        for stream, said in ps:
            had = 0
            for p in stream:
                deepest = max(deepest, sum(1 for s in said if s.word and s.end_ms <= p["delivered_ms"]) - had)
                had += len(p["updates"])
        out[arm] = {"packets": sum(len(x) for x, _ in ps), "with_words": sum(bool(p["updates"]) for x, _ in ps for p in x),
                    "words": sum(len(p["updates"]) for x, _ in ps for p in x), "most_waiting": deepest}
    return out


def first_difference(eps: list[dict[str, Any]]) -> dict[str, Any]:
    """The first episode whose words differ at the question, followed from its first packet to its end."""
    ep = next(e for e in eps if gc01.words_at(e, "STREAM") != gc01.words_at(e, "BATCH"))
    t, y = gc01.question(ep)
    rows = {arm: trace(ep, arm, gc01_reader.LastWord(), ep["until_ms"]) for arm in gc01.CAUSAL}
    parts = next(s["t"] for s, b in zip(*rows.values()) if s["words"] != b["words"])
    return {"episode": ep, "question_ms": t, "went_on": bool(y), "first_differ_ms": parts, "rows": rows}


def page(d: dict[str, Any]) -> dict[str, Any]:
    lanes = [{"name": "Y says", "marks": [{"a": a, "b": b, "kind": "person", "label": w or "…", "word": True} for w, a, b in d["episode"]["voices"]["Y"]]}]
    caps = []
    for arm, title in (("STREAM", "Words as they are said"), ("BATCH", "The same words in batches")):
        got = [r for r in d["rows"][arm] if r["words"]]
        lanes.append({"name": title, "marks": [{"a": r["t"], "b": min(r["t"] + 900, got[i + 1]["t"] if i + 1 < len(got) else 10**9), "kind": "got",
                                                "label": " ".join(r["words"])} for i, r in enumerate(got)]})
        said: list[str] = []
        steps = []
        for r in d["rows"][arm]:
            said += r["words"]
            steps.append({"t": r["t"], "text": f"{r['p']:.0%} that Y goes on. Has: {' '.join(said) or 'nothing yet'}"})
        caps.append({"name": title, "steps": steps})
    t = d["question_ms"]
    lanes.append({"name": "The question", "marks": [{"a": t, "b": t + gc01.AHEAD_MS, "kind": "own", "label": "will Y go on in this time?"}]})
    return {"title": "The unfinished thought: one line, two ways of hearing it", "until_ms": d["episode"]["until_ms"], "start_ms": t, "ms_per_px": 4, "lanes": lanes, "captions": caps,
            "about": "A made-up public case. Both rows get the same sound at the same time. Only when the words arrive differs."}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cases", type=Path)
    ap.add_argument("--reader", default="range_service.eval.gc01_reader:LastWord")
    ap.add_argument("--count", type=Path)
    ap.add_argument("--design", action="store_true")
    ap.add_argument("--claims", action="store_true")
    ap.add_argument("--first-difference", action="store_true")
    ap.add_argument("--html", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--expect", type=Path)
    a = ap.parse_args()
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if a.design:
        print("Where Y's last sound may end, in ms after a whole second, for the arms to differ:", gc01_design.cuts_that_can_differ())
        for r in gc01_design.table():
            print("  " + ", ".join(f"{k} {v}" for k, v in r.items()))
        return 0
    if a.count:
        c = gc01.checks(gc01.load(a.count))
        print(json.dumps({k: (len(v) if k == "leaks" else v) for k, v in c.items() if k != "contrast_ids"}, indent=2))
        return 0
    if a.first_difference:
        d = first_difference(gc01.load(a.cases or PUBLIC["typical"]))
        print(f"the words first differ at {d['first_differ_ms'] / 1000:.1f} s; the question is asked at {d['question_ms'] / 1000:.1f} s; Y {'went on' if d['went_on'] else 'did not go on'}")
        for s, b in zip(*d["rows"].values()):
            if d["first_differ_ms"] - 300 <= s["t"] <= d["question_ms"]:
                print(f"  {s['t'] / 1000:4.1f} s   as said: {' '.join(s['words']):<14} {s['p']:.1f}    in batches: {' '.join(b['words']):<24} {b['p']:.1f}")
        if a.html:
            print(f"wrote {score_page.write(page(d), a.html)}")
        return 0
    if a.claims:
        jobs = [(a.cases, reader_class(a.reader))] if a.cases else [(p, c) for p in PUBLIC.values() for c in (gc01_reader.LastWord, gc01_claims.Delayed)]
        got = {f"{p.name} / {c.__name__}": steady(gc01_claims.claim(gc01.load(p), c)) for p, c in jobs}
        for name, c in got.items():
            print(f"{name}: registered verdict {c['registered_verdict']}; {c['claim']}" + (f" (not met: {', '.join(c['not_met'])})" if c["not_met"] else ""))
            print("  loss: " + ", ".join(f"{k} {v:.4f}" for k, v in c["mean_loss"].items() if v is not None))
        if a.out:
            a.out.write_text(json.dumps(got, indent=1) + "\n", encoding="utf-8", newline="\n")
        if a.expect:
            same = json.loads(a.expect.read_text(encoding="utf-8")) == json.loads(json.dumps(got))
            print("the recorded results reproduce exactly" if same else "DIFFERENT from the recorded results")
            return 0 if same else 1
        return 0
    began = time.perf_counter()
    if a.cases:
        cls = reader_class(a.reader)
        results = {f"{a.cases.name} / {cls.__name__}": gc01.evaluate(gc01.load(a.cases), cls, (*gc01.CAUSAL, "TIMING"))}
    else:
        results = public()
    for name, out in results.items():
        show(name, out)
    print(f"\nslowest single answer: {max(o['slowest_ms'] for o in results.values()):.2f} ms of CPU; whole report {time.perf_counter() - began:.1f} s")
    for arm, c in cost([e for path in ([a.cases] if a.cases else PUBLIC.values()) for e in gc01.load(path)]).items():
        print(f"  {arm}: {c['packets']} packets, {c['with_words']} with words in them, {c['words']} words, at most {c['most_waiting']} waiting (a word just said counts)")
    kept = {k: steady(v) for k, v in results.items()}
    if a.out:
        a.out.write_text(json.dumps(kept, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {a.out}")
    if a.expect:
        same = json.loads(a.expect.read_text(encoding="utf-8")) == json.loads(json.dumps(kept))
        print("the recorded results reproduce exactly" if same else "DIFFERENT from the recorded results")
        return 0 if same else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
