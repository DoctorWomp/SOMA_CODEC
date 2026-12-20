"""Aggregate-only checks on the Windows folders from the first S2c review.
From the repository root, run uv run python path/to/S2c2_Archive.py.
No inference or live settings changes. Requires the original host run folders.
"""
from pathlib import Path
import collections
import json
import sys
import statistics
sys.path.insert(0,str(Path.cwd()))
from tools import ab_runs
from range_service.eval.escort import escort_phases

def read(f):
    with f.open(encoding="utf-8") as fd:
        return [json.loads(l) for l in fd if l.strip()]

def main():
    plans=[]
    done={}
    out={}
    run=Path("runs")
    stamp="s2c_sched_20261219_221205"
    for i in range(1,21):
        arm="stream" if i%2 else "stream_guard"
        name=f"{stamp}_{i:02}_{arm}"
        plans.append((arm,name))
        done[name]=run/name
    host=sorted(run.glob('review_G5_S2C_*_20261219_200235'))
    assert len(host)==2 and len(done)==20
    counts=collections.Counter()
    for d in [*host,*done.values()]:
        for k in ['journal.jsonl','sidecar/decision_records.jsonl','sidecar/prompts.jsonl']:
            with (d/k).open(encoding='utf8') as f:
                n=sum(1 for line in f if line.strip())
            assert n>0
            counts[k]+=n
    out["corpus"]=dict(counts)
    e=next(d for d in host if "escort_after_arrival" in d.name)
    # The named chair zone in the repository's escort unit tests.
    zone=dict(x_min=2,z_min=14,x_max=9,z_max=19)
    phases=escort_phases(read(e/"journal.jsonl"),read(e/"pulse.jsonl"),"robot_r","visitor_x",zone,
                         decisions=read(e/"sidecar/decision_records.jsonl"))
    out['escort']=dict(together_ms=phases['together_ms'],**phases["completion"])
    rep=ab_runs.batch_record(stamp,plans,done,{})
    for arm in ('stream','stream_guard'):
        a=rep['arms'][arm]
        out[arm]={k:a[k] for k in ('performance','default_change','load')}
        recs=[x for ar,name in plans if ar==arm for x in read(done[name]/"sidecar/decision_records.jsonl")
              if x["agent_id"]=="robot_r"]
        for key,subset in [("all",recs),("addressed",[x for x in recs if "ADDRESSED_SPEECH" in x["triggers"]])]:
            valid=[c for x in subset for c in x['model_calls'] if c["outcome"]=="VALID"]
            lengths=[c['stream']['server_tokens'] for c in valid]
            out[arm][key]=dict(valid=len(valid),over_90=sum(n>90 for n in lengths),
                over_120=sum(n>120 for n in lengths),median_tokens=statistics.median(lengths),
                extra_tokens_over_chunks=dict(collections.Counter(c['stream']['server_tokens']-c['stream']['content_chunks'] for c in valid)))
    print(json.dumps(out,indent=2))

if __name__=="__main__":
    main()
