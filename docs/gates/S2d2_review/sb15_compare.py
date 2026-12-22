"""From the #77 repo run uv run python PATH/sb15_compare.py ORIGINAL_RUN FLIPPED_RUN.
Use two fake A0 runs. Change only the intended recipient at tick 560 in a disposable copy.
This checks availability, not whether a human viewer interprets the speech as clear.
"""
from pathlib import Path
import sys, json, hashlib, collections
sys.path.insert(0,str(Path.cwd()))
from range_service.horizon.replay import replay_run,maker_for_run,replay_observer,load_streams
R='robot_r'
def sha(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def data(folder):
    def load(f):return [json.loads(l) for l in (folder/f).read_text(encoding="utf8").splitlines()]
    assert json.loads((folder/'summary.json').read_text(encoding='utf8'))['integrity']['valid']
    assert replay_run(folder)['match']
    j=load('journal.jsonl')
    line,=[e for e in j if e['kind']=='SPEECH_EMITTED' and 56000<=e['sim_time_ms']<56100 and e['actor_id']=='visitor_x']
    eid=line['payload']['event_id']
    t=line['sim_time_ms']
    stream=load_streams(folder)[R]
    delivery=min(k for k,p in stream['packets'].items() if any(o.get('event_id')==eid and o['kind']=='AUDIO_SPEECH' for o in p['observations']))
    reads={}
    for v in ['prism_rules_v0','prism_rules_v1']:
        h=replay_observer(R,stream,maker_for_run(folder,v))
        reads[v]=[r for r in h.prism.reads()[eid] if r['at_ms']<=t+4000]
    poses={a['sim_time_ms']:a['payload']['observer_pose']['yaw_rad'] for a in j if a['actor_id']=='visitor_x' and a['kind']=='OBSERVATION_DELIVERED'}
    meta=dict(emission=t,delivery=delivery,deadline=t+4000,target=line['payload']['addressee_id'],reads=reads,
              speaker_body_yaw_rad={str(x):poses[x] for x in (55000,55100,56000,56100)})
    def cut(end):
        inputs=[x for x in stream['inputs'] if x['t']<=end]
        packets=[p for k,p in sorted(stream['packets'].items()) if k<=end]
        prompt_ids={x['decision_id'] for x in inputs if x['k']=='C'}
        prompts=[x['prompt'] for x in load('sidecar/prompts.jsonl') if x['agent_id']==R and x['decision_id'] in prompt_ids]
        assert prompts
        return dict(inputs=inputs,packets=packets,prompts=prompts)
    return meta,{'at_delivery':cut(delivery),'at_deadline':cut(t+4000)}
def compare(x,y):
    out={}
    for when,view in x.items():
        out[when]={}
        for k,a in view.items():
            b=y[when][k]
            d=dict(n=[len(a),len(b)],equal=a==b,hashes=[sha(a),sha(b)])
            if a!=b and k=='packets':
                d['differing_times_ms']=[p['sim_time_ms'] for p,q in zip(a,b) if p!=q]
                def trim(p):
                    return {**p,'observations':[{k:v for k,v in o.items() if k!='observation_id'} for o in p['observations']]}
                d['equal_ignoring_observation_ids']=list(map(trim,a))==list(map(trim,b))
            out[when][k]=d
    return out
if __name__=='__main__':
    a,x=data(Path(sys.argv[1]))
    b,y=data(Path(sys.argv[2]))
    assert a['target']=='visitor_y' and b['target']==R
    print(json.dumps(dict(original=a,flip=b,paired=compare(x,y)),indent=2))
