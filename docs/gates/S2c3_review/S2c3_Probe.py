"""Run from the repository root with uv run python path/to/S2c3_Probe.py.
Without arguments the checks use synthetic data. --archives includes only the
24 scheduled Windows archives in runs/. --guided PATH adds one guided control.
No model calls, edits, utterance text or personal identifiers in the output.
"""
from pathlib import Path
import argparse, collections, json, sys
sys.path.insert(0, str(Path.cwd()))
from range_service.eval.utterance_labels import (opportunity, freeze_read, matched_baseline,
    score_reads, upper_bound_95, utterance_labels, load_labels)

def read(at, candidate="TO_ME", strength="COMMIT"):
    return [dict(at_ms=at, revision=1, candidate=candidate, strength=strength)]

def bench():
    rows, reads = [], {}
    for i in range(59):
        for event, intent, ambiguity in [(1,"TO_OTHER","CLEAR"),(2,"TO_ME","CLEAR"),(3,"TO_ME","AMBIGUOUS")]:
            if event > 1 and i >= 10:
                continue
            r = dict(run=f"r{i}",observer="robot_r",event_id=str(event),at_ms=1000,available_ms=1100,
                     intent=intent,ambiguity=ambiguity,scored=True)
            rows.append(r)
            reads[opportunity(r)] = read(1120,intent) if event != 3 else read(1120,"UNKNOWN","HELD_OPEN")
    def case(data, a0, candidate=reads):
        b = matched_baseline(data, a0)
        out = score_reads(data,candidate,b)
        return dict(verdict=out["verdict"],matched=out["a0"] is not None,miss=out["effective_miss"],
                    a0_miss=b["effective_miss"],scenes=out["scenes"]["clear_negative"],reasons=out["reasons"])
    tagged = [dict(r,scene=f"scene{int(r['run'][1:])%3}") for i,r in enumerate(rows)]
    # Positive controls have explicit scene ids and timing. Vary one factor at a time.
    # One deliberate wrong commitment on a clear positive, all other reads correct.
    weaker = {**reads,opportunity(rows[1]): read(1120,"TO_OTHER")}
    return dict(timing={t:freeze_read(rows[0],read(t))["status"] for t in (1001,1100,5000,5001)},
        upper_zero_errors={n:round(upper_bound_95(0,n),6) for n in (58,59)},
        untagged_repeats=case(rows,reads),tagged_repeats=case([dict(r,scene="single") for r in rows],reads),
        complete_control=case(tagged,reads),weaker_vs_complete=case(tagged,reads,weaker),
        weaker_vs_empty=case(tagged,{},weaker),weaker_vs_malformed=case(tagged,{k:[{}] for k in reads},weaker))

def lines(p):
    with p.open(encoding="utf-8") as f:
        yield from (json.loads(s) for s in f if s.strip())

def first_packets(packets):
    result = {}
    for p in packets:
        if p.get("observer_id") != "robot_r":
            continue
        for o in p["observations"]:
            if o["kind"] == "AUDIO_SPEECH":
                result.setdefault(o["event_id"],p["sim_time_ms"])
    return result

def audit(dirs):
    from range_service.eval.live_diag import useful_replies, sent_actions
    stats = collections.Counter()
    gaps = []
    for d in dirs:
        stats["folders"] += 1
        sid = json.loads((d/"run_manifest.json").read_text(encoding="utf-8"))["scenario_id"]
        journal = list(lines(d/"journal.jsonl"))
        first = first_packets(e["payload"] for e in journal if e["kind"] == "OBSERVATION_DELIVERED")
        received = first_packets(e["payload"] for e in lines(d/"sidecar/sidecar_received.jsonl")
                                 if e["type"] == "world.observation")
        stats["packet_maps_equal"] += first == received
        rows = utterance_labels(journal,labels=load_labels(sid))
        for r in rows:
            stats["lines"] += 1
            stats["scored"] += int(r["scored"])
            stats["has_available"] += "available_ms" in r
            t = first.get(r["event_id"])
            if t is None:
                stats["unmatched"] += 1
                continue
            gap = t - r["at_ms"]
            gaps.append(gap)
            if gap > 1:
                fake = read(r["at_ms"]+1)
                stats["testable"] += 1
                stats["accepted_raw"] += freeze_read(r,fake)["status"] == "READ"
                stats["early_when_joined"] += freeze_read(dict(r,available_ms=t),fake)["status"] == "PREMATURE"
                stats["testable_scored"] += int(r["scored"])
        executed = {e["payload"]["request"]["action_request_id"]:e["payload"]["request"]["action"]
                    for e in journal if e["kind"]=="ACTION_RESOLVED" and e["payload"]["result"]["executed"]}
        recs = list(lines(d/"sidecar/decision_records.jsonl"))
        stats["records"] += len(recs)
        sent = useful_replies(recs,sent_actions(d))
        stats["addressed"] += sent["addressed_decisions"]
        stats["timely_sent_proxy"] += sent["useful"]
        stats["timely_executed_map_proxy"] += useful_replies(recs,executed)["useful"]
        del journal
    if gaps:
        stats.update(dict(min_gap_ms=min(gaps),max_gap_ms=max(gaps)))
    return dict(stats)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--archives",action="store_true")
    parser.add_argument("--guided",type=Path)
    args = parser.parse_args()
    out = {"synthetic":bench()}
    if args.archives:
        folders = sorted({d for pat in ("review_G5_S2C_*_20261219_200235","s2c_sched_20261219_221205_*",
                  "review_G5_S2C2_*_20261220_121357") for d in Path("runs").glob(pat) if d.is_dir()})
        if len(folders)!=24:
            raise SystemExit("Expected exactly 24 archived folders")
        out["archives"] = audit(folders)
    if args.guided:
        out["guided"] = audit([args.guided])
    print(json.dumps(out,indent=2))
