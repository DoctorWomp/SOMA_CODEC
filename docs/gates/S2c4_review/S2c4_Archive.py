"""From the #70 repo root with the 24 Windows folders available.
Independently cross-check availability against packets in sidecar_received.jsonl.
Print only anonymous counts and aggregate times.
"""
from pathlib import Path
from collections import Counter
import sys, json
sys.path.insert(0, str(Path.cwd()))
from range_service.eval.utterance_labels import utterance_labels, load_labels, freeze_read
def lines(f):
    with f.open(encoding="utf-8") as src:
        for line in src:
            if line.strip(): yield json.loads(line)
def rev(t):
    return [{"candidate":"TO_ME","strength":"COMMIT","revision":1,"at_ms":t}]
def audit():
    stats=Counter()
    gaps=[]
    paths={d.resolve() for pattern in ("review_G5_S2C_*_20261219_200235","s2c_sched_20261219_221205_*","review_G5_S2C2_*_20261220_121357") for d in Path("runs").glob(pattern) if d.is_dir()}
    assert len(paths)==24
    for d in sorted(paths):
        stats["folders"]+=1
        first={}
        for rec in lines(d/"sidecar/sidecar_received.jsonl"):
            if rec["type"]!="world.observation": continue
            p=rec["payload"]
            if p["observer_id"]!="robot_r": continue
            for o in p["observations"]:
                if o["kind"]=="AUDIO_SPEECH":
                    first.setdefault(o["event_id"],p["sim_time_ms"])
        scen=json.loads((d/"run_manifest.json").read_text(encoding="utf-8"))["scenario_id"]
        rows=utterance_labels(list(lines(d/"journal.jsonl")),labels=load_labels(scen),run=d.name,scene=scen)
        for row in rows:
            t=first[row["event_id"]]
            stats["rows"]+=1
            stats["scored"]+=int(row["scored"])
            stats["matches_received_sample"]+=row.get("available_ms")==t
            stats["both_keys"]+=row["run"]==d.name and row["scene"]==scen
            gaps.append(t-row["at_ms"])
            due=row["at_ms"]+4000
            for name,clock,expected in [("one_before",t-1,"PREMATURE"),("at_delivery",t,"READ"),
                                        ("at_deadline",due,"READ"),("one_after",due+1,"LATE")]:
                stats[name+"_correct"]+=freeze_read(row,rev(clock))["status"]==expected
    stats["gap_min_ms"]=min(gaps)
    stats["gap_max_ms"]=max(gaps)
    return dict(stats)
if __name__=="__main__":
    result=audit()
    print(json.dumps(result,indent=2))
    assert result["rows"]==322 and result["scored"]==276
    assert all(result[k]==322 for k in result if k.endswith("_correct") or k in ("matches_received_sample","both_keys"))
