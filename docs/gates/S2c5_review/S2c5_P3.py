"""Run only the original fake-model SB12 P3 fixture four times. No real runs."""
import sys,os,json,tempfile
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from tools.godot_check import g4c2_specs,run_many,reveal_checks
from range_service.eval.runner import read_journal
from range_service.eval.participant import is_reveal
def summarize(r):
    j=read_journal(r.run_dir/'journal.jsonl')
    p,details=reveal_checks(r)
    rev=r.summary['participant']['reveal'] or {}
    lines=[e for e in j if e['kind']=='SPEECH_EMITTED']
    said=next((e for e in lines if e['actor_id']=='visitor_x' and is_reveal(e['payload']['text'])),None)
    event=said['payload']['event_id'] if said else None
    heard=[e['sim_time_ms'] for e in j if e['kind']=='OBSERVATION_DELIVERED' and e['actor_id']=='robot_r'
           and any(o.get('event_id')==event and o['kind']=='AUDIO_SPEECH' for o in e['payload']['observations'])]
    return dict(errors=len(p),revealed_ms=rev.get('at_ms'),to_robot=bool(said and said['payload'].get('addressee_id')=='robot_r'),
                heard_ms=min(heard,default=None),first_reply_ms=rev.get('first_reply_ms'),repair_ms=rev.get('repair_latency_ms'))
if __name__=="__main__":
    spec=g4c2_specs()[0]["SB12_p3"]
    root=Path(tempfile.mkdtemp(prefix='reveal_',dir=Path("review").resolve()))
    result=run_many(os.environ["GODOT_BIN"],root,{f'P3_{i+1}':spec for i in range(4)},4)
    print(json.dumps({k:summarize(v) for k,v in result.items()},indent=2))
