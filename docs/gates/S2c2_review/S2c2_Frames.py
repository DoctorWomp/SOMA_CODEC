"""Separate frames by overlapping recorded model-call windows. Aggregate output only.
Use uv run python path/to/S2c2_Frames.py RUN_FOLDER [RUN_FOLDER ...] from the repo.
The call interval includes queues. This cannot establish simultaneous GPU execution.
"""
from pathlib import Path
import sys,json,collections
sys.path.insert(0,str(Path.cwd()))
from range_service.eval.run_report import _pct,warm_up_frames,frames_beside_calls

def overlaps(d):
    records=[json.loads(l) for l in (d/'sidecar/decision_records.jsonl').read_text(encoding='utf-8').splitlines()]
    frames=json.loads((d/'frames.json').read_text(encoding='utf-8'))
    stats=frames_beside_calls(d/'frames.json',records)
    assert stats['clock']=='WALL'
    rs=[(c['wall']['started_unix_ms'],c['wall']['ended_unix_ms'],r['agent_id']=='robot_r') for r in records for c in r['model_calls']]
    assert all(a<=b for a,b,_ in rs)
    skip=warm_up_frames(frames['frame_ms'])
    split=collections.defaultdict(list)
    for f,t in list(zip(frames['frame_ms'],frames['frame_unix_ms']))[skip:]:
        if t<0:continue
        active={who for a,b,who in rs if a<=t<=b}
        k=('both' if len(active)==2 else 'R_only' if True in active else 'NPC_only' if active else 'neither')
        split[k].append(f)
    assert len(split['both'])+len(split['R_only'])==stats['robot_r']['in_calls']['frames']
    assert len(split['both'])+len(split['NPC_only'])==stats['npc']['in_calls']['frames']
    return split
def summarize(dirs):
    bins=collections.defaultdict(list)
    for d in dirs:
        for key,entries in overlaps(d).items():
            bins[key].extend(entries)
    return {key:dict(frames=len(v),p95_ms=round(_pct(v,.95),2) if v else None,frames_over_25ms=sum(t>25 for t in v)) for key,v in bins.items()}
if __name__=='__main__':
    assert sys.argv[1:]
    print(json.dumps(summarize([Path(p) for p in sys.argv[1:]]),indent=2))
