"""Run from #80 repo root with path to a fresh, unmodified SB04_possess run.
Outputs only timings, typed counts, tier labels and booleans. Diagnostic controls
alter a temporary copy of the test inputs. Original records remain intact.
"""
import sys, json, tempfile, shutil
from types import SimpleNamespace
from pathlib import Path
sys.path[:0]=[str(Path.cwd()),str(Path.cwd()/'tools')]
import godot_check
from range_service.eval.participant import possession_report
d=Path(sys.argv[1]).resolve()
read=lambda p:json.loads((d/p).read_text(encoding='utf8'))
rows=lambda p:[json.loads(s) for s in (d/p).read_text(encoding='utf8').splitlines() if s]
s=read('summary.json')
lo,hi=s['possession']['visitor_x']['spans_ms'][0]
ev=rows('journal.jsonl')
q,=[x for x in ev if x['kind']=='SPEECH_EMITTED' and lo<=x['sim_time_ms']<=hi and x['actor_id']=='visitor_x' and x['payload']['modality']=='TEXT_TYPED']
qid=q['payload']['event_id']
delivery=min((x['sim_time_ms'] for x in ev if x['kind']=='OBSERVATION_DELIVERED' and x['actor_id']=='robot_r' and any(i.get('event_id')==qid and i['kind']=='AUDIO_SPEECH' for i in x['payload']['observations'])),default=None)
speech=[x for x in ev if x['kind']=='SPEECH_EMITTED' and x['actor_id']=='robot_r' and x['payload'].get('addressee_id')=='visitor_x' and lo<=x['sim_time_ms']<=hi]
acts=[x for x in ev if x['kind']=='ACTION_RESOLVED' and x['actor_id']=='robot_r' and x['payload']['request']['action']=='SPEAK' and lo<=x['sim_time_ms']<=hi]
recs=rows('sidecar/decision_records.jsonl')
prompts=rows('sidecar/prompts.jsonl')
rmap={x['decision_id']:x for x in recs}
by_id={x['decision_id']:x['prompt'] for x in prompts}
after=[dict(time_ms=x['based_on_tick_id']*1000//60,tier=x['tier'],prompt_present=x['decision_id'] in by_id,
             line_present=q['payload']['text'] in by_id.get(x['decision_id'],''))
       for x in recs if x['agent_id']=='visitor_x' and x['based_on_tick_id']*1000//60>hi]
res=dict(takeover_ms=lo,question_ms=q['sim_time_ms'],delivered_ms=delivery,release_ms=hi,
         speech_starts_ms=[x['sim_time_ms']for x in speech],
         actions=[dict(accepted=x['payload']['result']['accepted'],based_ms=x['payload']['request']['based_on_tick_id']*1000//60)
                  for x in acts],later_decisions=after)
def ck(folder):
    problems,note=godot_check.possession_checks(SimpleNamespace(run_dir=folder,summary=s,exit_code=0,godot_errors=[]))
    return dict(problem_count=len(problems),memory_failure=any('does not remember' in p for p in problems))
res['original']=ck(d)
# Only exercise possession_checks. These perturbations are not full, valid replay runs.
with tempfile.TemporaryDirectory() as td:
    other=Path(td)/'copy'
    shutil.copytree(d,other)
    for label,keep in [('late_only',lambda x:x['tier']=='C1'),('none',lambda x:False)]:
        def include(rec):
            return rec['agent_id']!='visitor_x' or rec['based_on_tick_id']*1000//60<=hi or keep(rec)
        for name,rr in [('prompts',[p for p in prompts if include(rmap[p['decision_id']])]),
                        ('decision_records',[row for row in recs if include(row)])]:
            (other/'sidecar'/(name+'.jsonl')).write_text(''.join(json.dumps(x)+'\n' for x in rr),encoding='utf8')
        res[label]=ck(other)
# Synthetic timing control for the summary counter only, not a full replay.
early=[dict(x,sim_time_ms=lo+100) if x in speech else x for x in ev]
res['only_pre_question_speech_counted_during']=possession_report(early)['visitor_x']['robot_lines']['during']
print(json.dumps(res,indent=2))

