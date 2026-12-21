"""S2C6 focused, offline checks. Run with the PR checkout as your working directory."""
from pathlib import Path
import json,runpy,tempfile,sys
sys.path[:0]=[str(Path.cwd()),str(Path.cwd()/'tools')]
from godot_check import reveal_diagnostic

def cues():
    f=runpy.run_path('tests/test_cue_at_fire.py')
    t=f['CUE_MS']
    def check(j,rec):
        result=f['_judge'](j+[f['_speech']()], f['_cue'](rec))
        return result['status']
    def pack(): return f['_packets'](0)
    results={'six_offsets':[check(f['_packets'](i),f['_record']()) for i in range(6)]}
    j=pack()
    after=min((e for e in j if e['actor_id']=='robot_r' and e['sim_time_ms']>t),key=lambda e:e['sim_time_ms'])
    after['payload']['observer_pose']=dict(after['payload']['observer_pose'],x=after['payload']['observer_pose']['x']+5)
    results['contradictory_next_pose_5m']=check(j,f['_record']())
    results['only_old_packets']=check([e for e in pack() if e['sim_time_ms']<8100],f['_record']())
    results['missing_all_packets']=check([],f['_record']())
    return results

def diagnostic():
    f=runpy.run_path('tests/test_reveal_diagnostic.py')
    with tempfile.TemporaryDirectory() as td:
        r=f['_run'](Path(td))
        normal=reveal_diagnostic(r)
        p=r.run_dir/'sidecar'/'decision_records.jsonl'
        row=json.loads(p.read_text(encoding='utf-8'))
        call=row['model_calls'][0]
        call['outcome']='INVALID_OUTPUT'
        call['response_text']=json.dumps({'actions':[{'action':f['CANARY'],'args':{'addressee_id':f['CANARY']}}]})
        p.write_text(json.dumps(row),encoding='utf-8')
        damaged=reveal_diagnostic(r)
        return dict(valid_output_has_canary=f['CANARY'] in json.dumps(normal),
                    malformed_output_has_canary=f['CANARY'] in json.dumps(damaged))

def scorer():
    from range_service.eval.utterance_labels import matched_baseline,score_reads
    rows,reads=runpy.run_path("tests/test_utterance_labels.py")["_bench"]()
    a0=matched_baseline(rows,reads)
    tests={}
    for key,value in [('event_id',None),('event_id',[]),('run',{}),('observer',[])]:
        test=[dict(rows[0],**{key:value})]+rows[1:]
        try: result=score_reads(test,reads,a0)['verdict']
        except Exception as err: result=type(err).__name__
        tests[key+'_'+type(value).__name__]=result
    return tests
if __name__=='__main__':
    print(json.dumps({'cue':cues(),'diagnostic':diagnostic(),'scorer':scorer()},indent=2))